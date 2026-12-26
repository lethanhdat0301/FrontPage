"""Tạo video từng đoạn bằng InfiniteTalk trên đúng một GPU.

Tiến trình chỉ nhìn thấy GPU được cấp (CUDA_VISIBLE_DEVICES do main.py đặt). Model
được nạp một lần rồi dùng cho mọi đoạn; thoát tiến trình là VRAM được trả lại hết.
"""
import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

FPS = 25
CLIP_FRAMES = 81
WORKING_GB = {"480": 14, "720": 22}  # VRAM chừa cho tính toán, phần còn lại chứa model (35 GB)

# (số bước, hệ số văn bản, hệ số âm thanh, shift 480p, shift 720p)
PRESETS = {
    "fast": (4, 1.0, 2.0, 5.0, 5.0),       # LoRA lightx2v, theo khuyến nghị của tác giả LoRA
    "quality": (40, 5.0, 4.0, 7.0, 11.0),  # mặc định của InfiniteTalk
}


class CachedText:
    """Mã hóa câu mô tả một lần rồi bỏ bộ T5 (khoảng 11 GB) khỏi bộ nhớ."""

    def __init__(self, encoder, texts, device):
        import torch
        encoder.model.to(device)
        with torch.no_grad():
            self.cache = dict(zip(texts, encoder(texts, device)))
        encoder.model.cpu()
        self.model = SimpleNamespace(to=lambda *_: None, cpu=lambda: None)

    def __call__(self, texts, device):
        return [self.cache[t] for t in texts]


def skip_unused_attention_map():
    """Bỏ bản đồ attention phân biệt nhiều người nói.

    InfiniteTalk luôn tính bản đồ này nhưng chỉ dùng khi có từ hai người. Với một người,
    bỏ đi không đổi kết quả mà đỡ được nhiều VRAM (khoảng 30 GB ở 720p).
    """
    from wan.modules import multitalk_model
    multitalk_model.get_attn_map_with_target = lambda *_, **__: None


def keep_in_vram(pipeline, params):
    """Giữ tối đa `params` tham số của model trên GPU, phần còn lại nằm ở RAM và nạp khi cần."""
    if not pipeline.vram_management:
        pipeline.model.cpu()
        pipeline.vram_management = True
        pipeline.enable_vram_management(num_persistent_param_in_dit=params)
        return
    for module in pipeline.model.modules():  # đã bật từ trước: chuyển hết về RAM
        if hasattr(module, "onload_device"):
            module.offload()
            module.onload_device = "cpu"


def fit_to_gpu(pipeline, size, total_bytes):
    """Chọn lượng model giữ trên GPU theo VRAM của card. Trả về tỷ lệ được giữ (0 đến 1)."""
    total_params = sum(p.numel() for p in pipeline.model.parameters())
    room = int((total_bytes / 2**30 - WORKING_GB[size]) * 2**30 / 2)  # bf16: 2 byte mỗi tham số
    if room >= total_params:
        return 1.0
    keep_in_vram(pipeline, max(room, 0))
    return max(room, 0) / total_params


def audio_embedding(wav_path, extractor, encoder):
    """Đặc trưng giọng nói, một vector cho mỗi khung hình (giống generate_infinitetalk.py)."""
    import librosa
    import numpy as np
    import pyloudnorm
    import torch

    speech, rate = librosa.load(wav_path, sr=16000)
    loudness = pyloudnorm.Meter(rate).integrated_loudness(speech)
    if abs(loudness) <= 100:
        speech = pyloudnorm.normalize.loudness(speech, loudness, -23)
    frames = round(len(speech) / rate * FPS)
    values = np.squeeze(extractor(speech, sampling_rate=rate).input_values)
    with torch.no_grad():
        output = encoder(torch.from_numpy(values).float().unsqueeze(0),
                         seq_len=frames, output_hidden_states=True)
    # [1, khung, chiều] cho mỗi lớp -> [khung, lớp, chiều]
    return torch.stack(output.hidden_states[1:], dim=1).squeeze(0).transpose(0, 1).contiguous()


def write_video(frames, wav, path):
    """frames: [3, T, H, W] trong khoảng [-1, 1], ghép với tiếng -> MKV, gần như không mất nét."""
    _, _, height, width = frames.shape
    tmp = path.with_suffix(".tmp.mkv")
    process = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-", "-i", wav,
         "-c:a", "copy", "-c:v", "libx264",
         "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p", str(tmp)], stdin=subprocess.PIPE)
    for i in range(frames.shape[1]):
        frame = ((frames[:, i] + 1) * 127.5).round().clamp(0, 255).byte()
        process.stdin.write(frame.permute(1, 2, 0).contiguous().cpu().numpy().tobytes())
    process.stdin.close()
    if process.wait():
        raise RuntimeError("ffmpeg không ghi được video")
    tmp.replace(path)


def load_pipeline(job):
    import torch
    import wan
    from wan.configs import WAN_CONFIGS

    models = Path(job["models"])
    base = models / "Wan2.1-I2V-14B-480P"
    lora = [str(models / job["lora"])] if job["mode"] == "fast" else None
    pipeline = wan.InfiniteTalkPipeline(
        config=WAN_CONFIGS["infinitetalk-14B"], checkpoint_dir=str(base), device_id=0,
        lora_dir=lora, lora_scales=[1.0] if lora else None,
        infinitetalk_dir=str(models / "InfiniteTalk/single/infinitetalk.safetensors"))
    pipeline.text_encoder = CachedText(
        pipeline.text_encoder, [job["prompt"], pipeline.sample_neg_prompt], pipeline.device)
    torch.cuda.empty_cache()
    skip_unused_attention_map()
    return pipeline


def main():
    job = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    sys.path.insert(0, job["infinitetalk"])
    sys.path.append(str(Path(__file__).parent / "compat"))  # cuối danh sách: ưu tiên flash_attn thật

    import torch
    if torch.cuda.device_count() != 1:
        sys.exit(f"LỖI: worker phải thấy đúng 1 GPU nhưng thấy {torch.cuda.device_count()}")

    total = torch.cuda.get_device_properties(0).total_memory
    if job.get("budget_gb"):   # GPU chạy chung: quá trần thì chính tiến trình này báo thiếu VRAM, không lấn sang phần của việc khác
        torch.cuda.set_per_process_memory_fraction(min(1.0, job["budget_gb"] * 2**30 / total), 0)
        total = min(total, job["budget_gb"] * 2**30)

    from src.audio_analysis.wav2vec2 import Wav2Vec2Model
    from transformers import Wav2Vec2FeatureExtractor

    tag = f"[GPU {job['gpu_index']}]"
    started = time.time()
    print(f"{tag} đang nạp model, mất vài phút...", flush=True)
    wav2vec = str(Path(job["models"]) / "chinese-wav2vec2-base")
    extractor = Wav2Vec2FeatureExtractor.from_pretrained(wav2vec, local_files_only=True)
    encoder = Wav2Vec2Model.from_pretrained(
        wav2vec, local_files_only=True, attn_implementation="eager").eval()
    pipeline = load_pipeline(job)
    share = fit_to_gpu(pipeline, job["size"], total)
    if share < 1:
        print(f"{tag} VRAM không chứa hết model: giữ {share:.0%} trên GPU, phần còn lại ở RAM "
              "(chậm hơn, không giảm chất lượng)", flush=True)
    print(f"{tag} nạp model xong sau {time.time() - started:.0f} giây", flush=True)

    steps, text_scale, audio_scale, shift_480, shift_720 = PRESETS[job["mode"]]
    size = f"infinitetalk-{job['size']}"
    options = SimpleNamespace(use_teacache=job["mode"] == "quality", teacache_thresh=0.2,
                              size=size, use_apg=False)
    for item in job["segments"]:
        started = time.time()
        torch.cuda.reset_peak_memory_stats()
        embedding = audio_embedding(item["wav"], extractor, encoder)
        embedding_path = Path(item["video"]).with_suffix(".pt")
        torch.save(embedding, embedding_path)

        def generate(offload):
            return pipeline.generate_infinitetalk(
                {"prompt": job["prompt"], "cond_video": job["photo"],
                 "cond_audio": {"person1": str(embedding_path)}},
                size_buckget=size, motion_frame=9, frame_num=CLIP_FRAMES,
                shift=shift_720 if job["size"] == "720" else shift_480,
                sampling_steps=steps, text_guide_scale=text_scale, audio_guide_scale=audio_scale,
                seed=job["seed"], offload_model=offload, max_frames_num=len(embedding) + CLIP_FRAMES,
                color_correction_strength=1.0, extra_args=options)

        try:
            video = generate(offload=share < 1)
        except torch.cuda.OutOfMemoryError:
            video = None
        if video is None:  # ngoài khối except để giải phóng được bộ nhớ của lần chạy lỗi
            print(f"{tag} thiếu VRAM, thử lại ở chế độ tiết kiệm", flush=True)
            keep_in_vram(pipeline, 0)
            share = 0
            torch.cuda.empty_cache()
            video = generate(offload=True)
        write_video(video[:, :len(embedding)], item["wav"], Path(item["video"]))
        embedding_path.unlink()
        print(f"{tag} xong đoạn {item['number']} ({len(embedding) / FPS:.1f} giây video, "
              f"tạo mất {(time.time() - started) / 60:.1f} phút, "
              f"VRAM cao nhất {torch.cuda.max_memory_allocated() / 2**30:.0f} GB)", flush=True)


if __name__ == "__main__":
    main()
