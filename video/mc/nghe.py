"""Whisper nghe lại giọng đọc, ghi mốc từng từ: nghe.py <wav> <ra.json> <model>. Lần đầu tự tải model, khoảng 1,6 GB."""
import json, sys
import soundfile as sf, soxr
from faster_whisper import WhisperModel

tuy_chon = {"device": "cpu", "compute_type": "int8", "cpu_threads": 8}
a, sr = sf.read(sys.argv[1], dtype="float32")
try:
    m = WhisperModel(sys.argv[3], local_files_only=True, **tuy_chon)
except Exception:
    m = WhisperModel(sys.argv[3], **tuy_chon)
seg, _ = m.transcribe(soxr.resample(a, sr, 16000), language="vi", word_timestamps=True, vad_filter=False)
json.dump([[x.word.strip(), round(float(x.start), 3), round(float(x.end), 3)] for s in seg for x in s.words],
          open(sys.argv[2], "w", encoding="utf-8"), ensure_ascii=False)
