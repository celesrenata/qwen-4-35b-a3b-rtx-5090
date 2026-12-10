#!/usr/bin/env python3
"""LV-04: FlashInfer CAKE NVFP4 sparse GQA decode (SM120) at the Qwen4 geometry, standalone.
Inputs are synthetic (Gaussian K/V/q, selection of 512 blocks x 4 tokens + 3 tail tokens), not captured from the engine.
Reports (a) CAKE vs exact FP32 attention on the original K/V, (b) CAKE vs FP32 attention on the dequantized cache bytes (kernel error alone),
(c) the same attention over K/V quantized the way our pool does (per-16 E4M3 scale, no global scale, nearest E2M1), (d) the contract mismatch of
rotated pools (Hadamard 256) with the gate applied to the rotated output, (e) time per call at 1,2,4,8 rows."""
import argparse, json, math, torch
import flashinfer
from flashinfer.page import nvfp4_quantize_append_paged_kv_cache_with_slot_mapping as qappend
from flashinfer.sparse import qsa_sparse_paged_attention
ap = argparse.ArgumentParser(); ap.add_argument("--out", required=True); ap.add_argument("--ctx", type=int, default=32768); ap.add_argument("--seed", type=int, default=1)
a = ap.parse_args()
torch.manual_seed(a.seed); dev = "cuda"
HQ, HKV, D, PG = 16, 2, 256, 64
NB = a.ctx // PG; W = 2051
E2M1 = torch.tensor([0, .5, 1, 1.5, 2, 3, 4, 6], device=dev)
def hadamard(n):
    h = torch.ones(1, 1, device=dev)
    while h.shape[0] < n: h = torch.cat([torch.cat([h, h], 1), torch.cat([h, -h], 1)], 0)
    return h / math.sqrt(n)
H = hadamard(D)
def deq_cache(data, sf, gs, order):
    lo, hi = (data & 15), (data >> 4)
    if order == "hi_first": lo, hi = hi, lo
    def dec(c): return torch.where((c & 8) > 0, -1.0, 1.0) * E2M1[(c & 7).long()]
    v = torch.stack([dec(lo), dec(hi)], -1).flatten(-2)             # [..., 256]
    s = sf.view(torch.float8_e4m3fn).float().repeat_interleave(16, -1)
    return v * s * gs
def our_quant(x):  # per-16 E4M3 scale = amax/6, nearest E2M1, no global scale
    g = x.float().view(*x.shape[:-1], D // 16, 16); amax = g.abs().amax(-1, keepdim=True).clamp_min(1e-12)
    sc = (amax / 6).to(torch.float8_e4m3fn).float(); y = g / sc
    idx = (y.abs().unsqueeze(-1) - E2M1).abs().argmin(-1)
    return (torch.sign(y) * E2M1[idx] * sc).view_as(x)
def ref_attn(q, k, v, sel, gate):  # q [R,HQ,D] float, k/v [ctx,HKV,D] float, sel [R,W] logical tokens
    out = torch.empty_like(q)
    for r in range(q.shape[0]):
        kk, vv = k[sel[r]], v[sel[r]]                                   # [W,HKV,D]
        for h in range(HQ):
            g = h // (HQ // HKV); s = (kk[:, g] @ q[r, h]) / math.sqrt(D)
            out[r, h] = torch.softmax(s, 0) @ vv[:, g]
    return out
res = {"ctx": a.ctx, "geometry": {"hq": HQ, "hkv": HKV, "d": D, "selection": W}, "device": torch.cuda.get_device_name(0), "capability": torch.cuda.get_device_capability(0), "flashinfer": flashinfer.__version__, "rows": {}}
K = torch.randn(a.ctx, HKV, D, device=dev).bfloat16(); V = torch.randn(a.ctx, HKV, D, device=dev).bfloat16()
kscale = float(K.abs().max()) / (448 * 6); vscale = float(V.abs().max()) / (448 * 6)
kd = torch.zeros(NB, PG, HKV, D // 2, dtype=torch.uint8, device=dev); vd = torch.zeros_like(kd)
ks = torch.zeros(NB, PG, HKV, D // 16, dtype=torch.float8_e4m3fn, device=dev); vs = torch.zeros_like(ks)
qappend(K, V, torch.arange(a.ctx, dtype=torch.int32, device=dev), (kd, vd), (ks, vs), kscale, vscale)
best = None
for order in ("lo_first", "hi_first"):
    kdq = deq_cache(kd, ks, kscale, order).view(a.ctx, HKV, D)
    e = float((kdq - K.float()).abs().mean())
    if best is None or e < best[0]: best = (e, order, kdq)
res["nibble_order"] = best[1]; res["k_dequant_mean_abs_err_vs_bf16"] = best[0]
Kdq = best[2]; Vdq = deq_cache(vd, vs, vscale, best[1]).view(a.ctx, HKV, D)
Kour, Vour = our_quant(K), our_quant(V)
bt = torch.arange(NB, dtype=torch.int32, device=dev).unsqueeze(0)
for R in (1, 2, 4, 8):
    pos = a.ctx - 1 - torch.arange(R, device=dev)
    sel = torch.zeros(R, W + 1, dtype=torch.int32, device=dev)
    for r in range(R):
        blocks = torch.randperm(int(pos[r]) // 4, device=dev)[:512].sort().values
        toks = (blocks.unsqueeze(1) * 4 + torch.arange(4, device=dev)).flatten()
        tail = torch.arange(int(pos[r]) // 4 * 4, int(pos[r]) + 1, device=dev)[:3]
        t = torch.cat([toks, tail]); sel[r, :t.numel()] = t.int(); sel[r, t.numel():W] = -1; sel[r, W] = t.numel()
    q = torch.randn(R, HQ, D, device=dev).bfloat16(); gate = torch.randn(R, HQ, D, device=dev).bfloat16(); t2r = torch.zeros(R, dtype=torch.int32, device=dev)
    out = torch.empty_like(q)
    call = lambda: qsa_sparse_paged_attention(q, kd, vd, sel, bt, t2r, False, out, kscale, vscale, output_gate=gate, k_sf=ks, v_sf=vs, backend="cake")
    call(); torch.cuda.synchronize()
    cnt = [int(sel[r, W]) for r in range(R)]; sl = [sel[r, :cnt[r]].long() for r in range(R)]
    def reff(Kx, Vx, qx, rot=None):
        o = torch.stack([ref_attn(qx[r:r + 1].float(), Kx, Vx, sl[r].unsqueeze(0), None)[0] for r in range(R)])
        return o
    sg = torch.sigmoid(gate.float())
    exact = reff(K.float(), V.float(), q) ; exact_g = exact.bfloat16().float() * sg
    deqr = reff(Kdq, Vdq, q); deqr_g = deqr.bfloat16().float() * sg
    ourq = reff(Kour, Vour, q); ourq_g = ourq.bfloat16().float() * sg
    c = out.float()
    # rotated-pool contract: the cache holds H.K and H.V, q is rotated too (scores equal), output is H.o and CAKE gates it in that domain
    rot_out = (deqr @ H) * 0 + (exact @ H)                                # what a kernel over exactly rotated K/V returns before the gate
    wrong_gate = (rot_out.bfloat16().float() * sg)                        # CAKE's gate on the rotated output
    right_gate = ((rot_out @ H).bfloat16().float() * sg)                  # our order: un-rotate, then gate
    ms = []
    for _ in range(3):
        e0, e1 = torch.cuda.Event(True), torch.cuda.Event(True); e0.record()
        for _ in range(100): call()
        e1.record(); torch.cuda.synchronize(); ms.append(e0.elapsed_time(e1) / 100 * 1000)
    err = lambda x, y: {"max_abs": float((x - y).abs().max()), "max_rel_of_max": float((x - y).abs().max() / y.abs().max()), "mean_abs": float((x - y).abs().mean())}
    res["rows"][R] = {"us_per_call_min_of3": round(min(ms), 2), "us_runs": [round(m, 2) for m in ms],
        "cake_vs_exact_bf16_kv": err(c, exact_g), "cake_vs_dequantized_cache_fp32": err(c, deqr_g), "our_style_quant_vs_exact": err(ourq_g, exact_g),
        "cake_vs_our_style_quant": err(c, ourq_g), "gate_on_rotated_vs_unrotated_then_gate": err(wrong_gate, right_gate)}
    print(R, json.dumps(res["rows"][R])[:400], flush=True)
json.dump(res, open(a.out, "w"), indent=1)
