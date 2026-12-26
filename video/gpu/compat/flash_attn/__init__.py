"""Thay thế tối giản cho gói flash_attn, dùng attention có sẵn của PyTorch.

InfiniteTalk chỉ gọi đúng hàm flash_attn_varlen_func. Gói gốc phải biên dịch bằng
nvcc và rất hay lỗi khi cài, trong khi PyTorch đã kèm sẵn FlashAttention cho CUDA.
Nếu máy đã cài flash_attn thật thì bản thật được ưu tiên (xem worker.py).
"""
import torch
import torch.nn.functional as F


def flash_attn_varlen_func(q, k, v, cu_seqlens_q, cu_seqlens_k, max_seqlen_q=None,
                           max_seqlen_k=None, dropout_p=0.0, softmax_scale=None,
                           causal=False, window_size=(-1, -1), deterministic=False, **_):
    """q, k, v: [tổng số token, số head, số chiều]; cu_seqlens: vị trí cắt từng chuỗi."""
    if tuple(window_size) != (-1, -1):
        raise NotImplementedError("Bản thay thế không hỗ trợ sliding window attention")
    q_cuts, k_cuts = cu_seqlens_q.tolist(), cu_seqlens_k.tolist()
    out = []
    for i in range(len(q_cuts) - 1):
        qi, ki, vi = (t.transpose(0, 1).unsqueeze(0) for t in (
            q[q_cuts[i]:q_cuts[i + 1]], k[k_cuts[i]:k_cuts[i + 1]], v[k_cuts[i]:k_cuts[i + 1]]))
        o = F.scaled_dot_product_attention(qi, ki, vi, dropout_p=dropout_p,
                                           is_causal=causal, scale=softmax_scale)
        out.append(o.squeeze(0).transpose(0, 1))
    return torch.cat(out, dim=0)
