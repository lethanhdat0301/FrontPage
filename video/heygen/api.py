"""Gọi ElevenLabs (giọng đọc) và HeyGen (video)."""
import time

import requests

ELEVENLABS = "https://api.elevenlabs.io"
HEYGEN = "https://api.heygen.com"
TRIES = 5


class ApiError(Exception):
    def __init__(self, service, status, code, message):
        hint = {401: " Kiểm tra lại khóa API trong file .env.",
                402: " Tài khoản hết tiền, hãy nạp thêm."}.get(status, "")
        super().__init__(f"{service} báo lỗi {status} ({code}): {message}{hint}")
        self.code = code


def _error(service, response):
    try:
        body = response.json()
    except ValueError:
        body = {}
    detail = body.get("error") or body.get("detail") or {}
    if not isinstance(detail, dict):
        detail = {"message": detail}
    return ApiError(service, response.status_code, detail.get("code") or detail.get("status"),
                    detail.get("message") or response.text[:300])


def _call(service, method, url, **options):
    """Gọi API, tự thử lại khi mất mạng, bị giới hạn tốc độ hoặc máy chủ lỗi tạm thời."""
    for attempt in range(1, TRIES + 1):
        try:
            response = requests.request(method, url, timeout=(15, 600), **options)
        except (requests.ConnectionError, requests.Timeout) as error:
            if attempt == TRIES:
                raise ApiError(service, "kết nối", type(error).__name__, "không gọi được") from error
            time.sleep(2 ** attempt)
            continue
        if response.ok:
            return response
        error = _error(service, response)
        temporary = response.status_code in (429, 500, 502, 503, 504) \
            or error.code == "request_in_progress"
        if attempt == TRIES or not temporary or error.code == "quota_exceeded":
            raise error
        wait = response.headers.get("Retry-After", "")
        time.sleep(int(wait) if wait.isdigit() else 2 ** attempt)


class ElevenLabs:
    def __init__(self, key):
        self.headers = {"xi-api-key": key}

    def speak(self, text, voice_id, stability, audio_format):
        """Trả về dữ liệu MP3. Eleven v4 được gọi qua text-to-dialogue."""
        return _call("ElevenLabs", "POST", f"{ELEVENLABS}/v1/text-to-dialogue",
                     headers=self.headers, params={"output_format": audio_format},
                     json={"model_id": "eleven_v4", "language_code": "vi",
                           "inputs": [{"text": text, "voice_id": voice_id}],
                           "settings": {"stability": stability}}).content

    def vietnamese_voices(self):
        return _call("ElevenLabs", "GET", f"{ELEVENLABS}/v1/shared-voices", headers=self.headers,
                     params={"language": "vi", "page_size": 50,
                             "sort": "usage_character_count_1y"}).json()["voices"]


class HeyGen:
    CREATE = "/v3/models/avatars"

    def __init__(self, key):
        self.headers = {"x-api-key": key}

    def _json(self, method, path, **options):
        headers = {**self.headers, **options.pop("headers", {})}
        return _call("HeyGen", method, HEYGEN + path, headers=headers, **options).json()["data"]

    def upload(self, path):
        # Đọc cả file vào bộ nhớ để lần thử lại vẫn gửi đủ dữ liệu.
        return self._json("POST", "/v3/assets",
                          files={"file": (path.name, path.read_bytes())})["asset_id"]

    def price(self, body, seconds):
        """Giá HeyGen sẽ tính cho lệnh này; 1 api_credit = 1 USD."""
        data = self._json("POST", "/v3/pricing/estimate", json={
            "type": f"POST {self.CREATE}", "body": body, "duration_seconds": seconds})
        return data["estimated_cost"]

    def create(self, body, key):
        """`key` giống nhau thì HeyGen trả lại đúng video cũ, không tính tiền lần hai."""
        return self._json("POST", self.CREATE, json=body,
                          headers={"Idempotency-Key": key})["video_id"]

    def status(self, video_id):
        return self._json("GET", f"/v3/models/videos/{video_id}")

    def download(self, url, target):
        tmp = target.with_suffix(".tmp")
        with _call("HeyGen", "GET", url, stream=True) as response, tmp.open("wb") as file:
            for block in response.iter_content(1 << 20):
                file.write(block)
        tmp.replace(target)
