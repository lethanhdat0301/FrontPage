"""Lớp duy nhất gọi Claude: tính chi phí, giữ trần ngân sách, lưu câu trả lời để dùng lại và phát lại khi demo."""
from __future__ import annotations

import hashlib
import json
import re
import threading
from pathlib import Path

MODEL = "claude-opus-5-6"
BETAS = ["server-side-fallback-2026-07-01"]
SEARCH_TOOL = "web_search_20260318"
SEARCH_PRICE = 0.01  # USD mỗi lượt tìm kiếm
# USD mỗi triệu token: (vào, ra, đọc cache, ghi cache). Dòng None dành cho model dự phòng khi MODEL từ chối.
PRICES = {MODEL: (4, 20, 0.2, 5), None: (5, 25, 0.5, 6.25)}
MAX_PAUSES = 5
PROMPTS = Path(__file__).resolve().parent / "prompts"


class LLMError(RuntimeError):
    """Lời gọi Claude không cho ra câu trả lời dùng được."""


class Refused(LLMError):
    """Claude từ chối nội dung này."""


class BudgetExceeded(LLMError):
    """Đã chạm trần chi phí của lần chạy."""


class ReplayMissing(LLMError):
    """Chế độ phát lại không tìm thấy câu trả lời đã lưu."""


class NoCredentials(LLMError):
    """Chưa đăng nhập Claude API, hoặc key không dùng được."""


def load_prompt(name: str) -> str:
    return (PROMPTS / f"{name}.md").read_text(encoding="utf-8")


def as_data(tag: str, text: str) -> str:
    """Bọc văn bản lấy từ ngoài vào thành khối dữ liệu. Văn bản không thể tự đóng khối sớm."""
    safe = re.sub(rf"<(?=\s*/?\s*{re.escape(tag)}\b)", "‹", text, flags=re.IGNORECASE)
    return f"<{tag}>\n{safe}\n</{tag}>"


def _translate(exc: Exception) -> Exception:
    """Đổi lỗi của thư viện anthropic sang lỗi của dự án. Lỗi lạ giữ nguyên."""
    if isinstance(exc, TypeError) and "resolve authentication" in str(exc):
        return NoCredentials("Chưa có thông tin đăng nhập Claude API.")
    try:
        import anthropic
    except ImportError:
        return exc
    if isinstance(exc, (anthropic.AuthenticationError, anthropic.PermissionDeniedError)):
        return NoCredentials(f"Claude API không nhận thông tin đăng nhập: {exc}")
    if isinstance(exc, anthropic.APIError):
        return LLMError(f"Lỗi Claude API: {exc}")
    if isinstance(exc, (anthropic.CredentialsError, anthropic.WorkloadIdentityError)):
        return NoCredentials(f"Phiên đăng nhập đã hết hạn hoặc hồ sơ đăng nhập không dùng được: {exc}")
    if isinstance(exc, anthropic.AnthropicError):
        return LLMError(f"Lỗi thư viện anthropic: {exc}")
    return exc


class LLM:
    def __init__(self, cache_dir: Path, budget_usd: float = 20.0, replay: bool = False, force: bool = False, client=None):
        self.cache_dir = Path(cache_dir)
        self.budget_usd = budget_usd
        self.replay = replay
        self.force = force
        self.spent = 0.0
        self.calls = 0
        self.cached_calls = 0
        self._client = client
        self._lock = threading.Lock()

    def ask(self, name: str, system: str, user: str, schema: dict, *, effort: str = "medium",
            max_tokens: int = 32000, search_uses: int = 0) -> dict:
        """Hỏi Claude và nhận về JSON đúng `schema`. An toàn khi gọi từ nhiều luồng."""
        request = {"model": MODEL, "system": system, "user": user, "schema": schema, "effort": effort,
                   "search_uses": search_uses}
        digest = hashlib.sha256(json.dumps(request, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()
        path = self.cache_dir / f"{name}-{digest[:16]}.json"
        saved = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if "response" in saved and (self.replay or not self.force):
            with self._lock:
                self.cached_calls += 1
            return saved["response"]
        if "error" in saved and self.replay:  # lần chạy thật hỏng ở đây và vẫn đi tiếp, phát lại cũng vậy
            raise (Refused if saved["refused"] else LLMError)(saved["error"])
        if self.replay:
            raise ReplayMissing(f"Không có bản lưu cho bước {name}. Prompt đã đổi từ lần chạy thật, "
                                "hoặc lần chạy gần nhất chưa xong. Hãy chạy lại không có --replay.")

        kwargs = {"model": MODEL, "max_tokens": max_tokens, "betas": BETAS, "fallbacks": "default", "system": system,
                  "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": schema}}}
        if search_uses:
            kwargs["tools"] = [{"type": SEARCH_TOOL, "name": "web_search", "max_uses": search_uses}]
        try:
            answer, model, cost = self._answer(name, kwargs, user)
        except (BudgetExceeded, NoCredentials):
            raise
        except LLMError as exc:
            if "response" not in saved:
                self._save(path, {"request": request, "error": str(exc), "refused": isinstance(exc, Refused)})
            raise
        self._save(path, {"request": request, "response": answer, "served_by": model, "cost_usd": cost})
        return answer

    @staticmethod
    def _save(path: Path, record: dict) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(f".{threading.get_ident()}.tmp")
        temporary.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8")
        temporary.replace(path)

    def _answer(self, name: str, kwargs: dict, user: str) -> tuple[dict, str, float]:
        cost = 0.0
        for attempt in range(2):  # câu trả lời sai khuôn được hỏi lại một lần
            messages = [{"role": "user", "content": user}]
            for _ in range(MAX_PAUSES + 1):
                reply, price = self._send({**kwargs, "messages": messages})
                cost += price
                if reply.stop_reason != "pause_turn":
                    break
                messages = [*messages, {"role": "assistant", "content": reply.content}]
            if reply.stop_reason == "end_turn":
                texts = [block.text for block in reply.content if block.type == "text"]
                try:
                    return json.loads(texts[-1]), reply.model, cost
                except (IndexError, json.JSONDecodeError) as exc:
                    raise LLMError(f"Bước {name}: Claude không trả về JSON đọc được.") from exc
            if reply.stop_reason == "refusal":
                category = getattr(reply.stop_details, "category", None)
                raise Refused(f"Claude từ chối bước {name}" + (f" (nhóm {category})." if category else "."))
            if reply.stop_reason != "schema_enforcement_failed":
                raise LLMError(f"Bước {name}: Claude dừng giữa chừng ({reply.stop_reason}).")
        raise LLMError(f"Bước {name}: Claude trả sai khuôn hai lần liền.")

    def _send(self, kwargs: dict):
        with self._lock:
            if self.spent >= self.budget_usd:
                raise BudgetExceeded(f"Đã dùng {self.spent:.2f} USD, chạm trần {self.budget_usd:.2f} USD.")
            if self._client is None:
                self._client = self._new_client()
        try:
            with self._client.beta.messages.stream(**kwargs) as stream:
                reply = stream.get_final_message()
        except Exception as exc:
            translated = _translate(exc)
            if translated is exc:
                raise
            raise translated from exc
        price = _price(reply)
        with self._lock:
            self.spent += price
            self.calls += 1
        return reply, price

    @staticmethod
    def _new_client():
        try:
            import anthropic
        except ImportError as exc:
            raise LLMError("Chưa cài thư viện anthropic. Chạy: python -m pip install -r requirements.txt") from exc
        try:
            return anthropic.Anthropic()
        except Exception as exc:
            raise _translate(exc) from exc


def _price(reply) -> float:
    usage = reply.usage
    price_in, price_out, price_read, price_write = PRICES.get(reply.model, PRICES[None])
    tokens = (usage.input_tokens * price_in + usage.output_tokens * price_out
              + (usage.cache_read_input_tokens or 0) * price_read
              + (usage.cache_creation_input_tokens or 0) * price_write)
    searches = getattr(getattr(usage, "server_tool_use", None), "web_search_requests", 0) or 0
    return tokens / 1_000_000 + searches * SEARCH_PRICE
