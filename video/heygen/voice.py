"""Hai bộ đọc tiếng Việt: VieNeu chạy trên máy, ElevenLabs gọi qua API."""
from pathlib import Path

from api import ElevenLabs

RATE = 48000


class VoiceError(Exception):
    pass


class VieNeuVoice:
    """Miễn phí, chạy bằng CPU. Lần đầu tự tải model từ Hugging Face."""

    def __init__(self, settings, root):
        self.name = settings.get("VIENEU_VOICE", "")
        self.sample = root / self.name if Path(self.name).suffix else None   # file giọng mẫu
        if self.sample and not self.sample.is_file():
            raise VoiceError(f"không thấy file giọng mẫu {self.sample}")
        self.engine = None

    def identity(self):
        return [self.sample.read_bytes() if self.sample else self.name]

    def load(self):
        if not self.engine:
            print("  đang nạp VieNeu...", flush=True)
            from vieneu import Vieneu
            self.engine = Vieneu(device="cpu")
        return self.engine

    def voices(self):
        return [description for description, _ in self.load().list_preset_voices()]

    def speak(self, text, target):
        import numpy as np
        import soundfile as sf
        engine = self.load()
        if self.sample:
            voice = {"ref_audio": str(self.sample)}
        elif engine.resolve_voice_name(self.name):
            voice = {"voice": self.name}
        else:
            raise VoiceError(f"VieNeu không có giọng '{self.name}'. Xem danh sách: run --voices")
        audio = np.asarray(engine.infer(text, **voice), dtype=np.float32).reshape(-1)
        if audio.size < engine.sample_rate // 5 or not np.isfinite(audio).all():
            raise VoiceError(f"VieNeu không đọc được đoạn: {text[:80]}")
        sf.write(target, audio, engine.sample_rate, format="WAV", subtype="PCM_16")


class ElevenLabsVoice:
    def __init__(self, settings, root):
        if not settings["ELEVENLABS_API_KEY"]:
            raise VoiceError("chưa có ELEVENLABS_API_KEY. Chép .env.example thành .env rồi điền "
                             "khóa vào, hoặc đặt TTS=vieneu trong config.env.")
        self.client = ElevenLabs(settings["ELEVENLABS_API_KEY"])
        self.voice_id = settings.get("ELEVENLABS_VOICE_ID", "")
        self.format = settings.get("ELEVENLABS_FORMAT") or "mp3_44100_128"
        try:
            self.stability = float(settings.get("ELEVENLABS_STABILITY") or 0.5)
        except ValueError:
            raise VoiceError("ELEVENLABS_STABILITY phải là số từ 0 đến 1") from None
        if not self.voice_id or not self.format.startswith("mp3_"):
            raise VoiceError("ELEVENLABS_VOICE_ID đang trống hoặc ELEVENLABS_FORMAT không phải mp3")

    def identity(self):
        return [self.voice_id, self.stability, self.format]

    def voices(self):
        return [f"{v['voice_id']}  {v['name']} | {v['gender']}, {v['age']}, {v['accent']}\n"
                f"    nghe thử: {v.get('preview_url')}" for v in self.client.vietnamese_voices()]

    def speak(self, text, target):
        target.write_bytes(self.client.speak(text, self.voice_id, self.stability, self.format))


ENGINES = {"vieneu": VieNeuVoice, "elevenlabs": ElevenLabsVoice}
