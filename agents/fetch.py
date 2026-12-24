"""Tải trang bài báo và lấy phần chữ của bài. Lỗi được ghi vào kết quả, không ném ra ngoài."""
from __future__ import annotations

import gzip
import io
import ipaddress
import re
import socket
import sys
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "collector"))
import collect  # noqa: E402

FULLTEXT_MAX = 20_000
FULLTEXT_MIN = 500  # ngắn hơn mức này thường là trang chặn bot hoặc bài trả phí
DOWNLOAD_MAX = 3 * 1024 * 1024
TIMEOUT = 30

BLOCKS = {"p", "h1", "h2", "h3", "li", "blockquote", "td"}
SKIPPED = {"script", "style", "nav", "header", "footer", "aside", "noscript", "title", "svg"}


# ---------- Trích chữ ----------

class _Article(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks: list[str] = []     # chữ trong các thẻ đoạn văn
        self.everything: list[str] = []  # mọi chữ, dùng khi trang không có thẻ đoạn văn nào
        self._buffer: list[str] = []
        self._open: list[str] = []
        self._hidden: list[str] = []

    def _flush(self):
        text = re.sub(r"\s+", " ", "".join(self._buffer)).strip()
        if text:
            self.blocks.append(text)
        self._buffer = []

    def handle_starttag(self, tag, attrs):
        if tag in SKIPPED:
            self._hidden.append(tag)
        elif tag in BLOCKS:
            self._flush()
            if self._open and self._open[-1] == tag:  # <p>Một<p>Hai: thẻ trước tự đóng
                self._open.pop()
            self._open.append(tag)
        elif tag == "br":
            self.handle_data(" ")

    def handle_startendtag(self, tag, attrs):
        if tag == "br":
            self.handle_data(" ")

    def handle_endtag(self, tag):
        stack = self._hidden if tag in SKIPPED else self._open if tag in BLOCKS else None
        if stack is None or tag not in stack:
            return
        if stack is self._open:
            self._flush()
        while stack.pop() != tag:
            pass

    def handle_data(self, data):
        if self._hidden:
            return
        self.everything.append(data)
        if self._open:
            self._buffer.append(data)

    def close(self):
        super().close()
        self._flush()


def extract_text(html: str) -> str:
    parser = _Article()
    parser.feed(html)
    parser.close()
    return "\n".join(parser.blocks) or re.sub(r"\s+", " ", "".join(parser.everything)).strip()


# ---------- Tải ----------

def is_public_url(url: str) -> bool:
    """Chỉ nhận trang web công khai. Link do tìm kiếm trả về không được trỏ vào mạng nội bộ."""
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
        if parts.scheme not in ("http", "https") or not re.search(r"[.:]", host):
            return False
        addresses = {info[4][0] for info in socket.getaddrinfo(host, parts.port or 443, proto=socket.IPPROTO_TCP)}
        return bool(addresses) and all(ipaddress.ip_address(a.split("%")[0]).is_global for a in addresses)
    except (ValueError, OSError):
        return False


class _PublicRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not is_public_url(newurl):
            raise ValueError(f"Trang chuyển hướng tới địa chỉ không công khai: {newurl}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": collect.USER_AGENT, "Accept": "text/html,*/*;q=0.8"})
    with urllib.request.build_opener(_PublicRedirects).open(request, timeout=TIMEOUT) as response:
        data = response.read(DOWNLOAD_MAX)
        charset = response.headers.get_content_charset() or "utf-8"
    if data[:2] == b"\x1f\x8b":
        data = gzip.GzipFile(fileobj=io.BytesIO(data)).read(DOWNLOAD_MAX)
    try:
        return data.decode(charset, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def fetch_fulltext(url: str, download=download) -> dict:
    def failed(reason: str) -> dict:
        return {"fulltext": "", "fulltext_status": "failed", "error": reason}

    if not is_public_url(url):
        return failed("Địa chỉ không mở được hoặc không công khai")
    try:
        text = extract_text(download(url))
    except Exception as exc:  # noqa: BLE001 - một trang lỗi không được làm dừng cả tuần
        return failed(f"{type(exc).__name__}: {exc}")
    if len(text) < FULLTEXT_MIN:
        return failed(f"Trang chỉ có {len(text)} ký tự, có thể bị chặn hoặc cần trả phí")
    return {"fulltext": text[:FULLTEXT_MAX], "fulltext_status": "ok", "error": None}
