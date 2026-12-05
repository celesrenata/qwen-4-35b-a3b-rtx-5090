"""Basalt NVFP4 expert blobs in float64 (CPU, NumPy). Format: docs/NVFP4_REFERENCE_FORMAT.md; the 64-value Basalt block is 4 UE4M3 scale bytes (one per 16 values)
then 32 code bytes where sub-block s keeps value j in the low nibble of byte 8 s + j and value j + 8 in the high nibble (tools/convert/checkpoint.py nvfp4_rows
of the upstream engine). An expert blob is gate rows, up rows, down rows, then FP32 {s_gate, s_up, s_down, 0}.
The reference path: g = s_gate (Wg x), u = s_up (Wu x), h = s_down silu(g) u, y = Wd h, all float64, no activation rounding."""
import pathlib
import struct
import sys
import numpy as np
ROOT = pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools" / "quantize"))
import nvfp4_ref as nf  # noqa: E402
N_EMBD, FF = 2048, 512
BLOCK_BYTES = 36
def row_bytes(cols):
    if cols % 64:
        raise ValueError(f"a Basalt NVFP4 row has a multiple of 64 values, not {cols}")
    return cols // 64 * BLOCK_BYTES
def blob_bytes(n_embd=N_EMBD, ff=FF):
    return (2 * ff) * row_bytes(n_embd) + n_embd * row_bytes(ff) + 16
def basalt_rows(codes, scales):
    """ModelOpt rows (codes [rows, cols/2], value 2i in the low nibble; scales [rows, cols/16] UE4M3 codes) -> Basalt block bytes [rows, cols/64 * 36]."""
    codes = np.ascontiguousarray(codes, np.uint8)
    rows, cols = codes.shape[0], codes.shape[1] * 2
    nb = cols // 64
    c32 = codes.view(np.uint32).reshape(rows, nb, 4, 2)
    lo, hi = c32[..., 0], c32[..., 1]
    ev = (lo & np.uint32(0x0F0F0F0F)) | ((hi & np.uint32(0x0F0F0F0F)) << np.uint32(4))
    od = ((lo >> np.uint32(4)) & np.uint32(0x0F0F0F0F)) | (hi & np.uint32(0xF0F0F0F0))
    out = np.empty((rows, nb, BLOCK_BYTES), np.uint8)
    out[..., :4] = np.asarray(scales, np.uint8).reshape(rows, nb, 4)
    q = out[..., 4:].reshape(rows, nb, 4, 4, 2)
    q[..., 0] = ev.view(np.uint8).reshape(rows, nb, 4, 4)
    q[..., 1] = od.view(np.uint8).reshape(rows, nb, 4, 4)
    return out.reshape(rows, nb * BLOCK_BYTES)
def decode_rows(raw, rows, cols):
    """Basalt block bytes -> float64 [rows, cols]: E2M1 value times the UE4M3 sub-block scale (the tensor scale of the blob's tail is NOT applied)."""
    a = np.frombuffer(raw, np.uint8) if not isinstance(raw, np.ndarray) else raw
    a = a.reshape(rows, cols // 64, BLOCK_BYTES)
    sc = nf.E4M3[a[..., :4] & 0x7F]   # the hardware ignores bit 7 of a scale byte
    if not np.isfinite(sc).all():
        raise ValueError("a block scale decodes to NaN")
    q = a[..., 4:].reshape(rows, cols // 64, 4, 8)
    vals = np.concatenate([nf.E2M1[q & 0x0F], nf.E2M1[q >> 4]], axis=-1)   # [rows, nb, 4, 16]: value j from the low nibble, j + 8 from the high
    return (vals * sc[..., None]).reshape(rows, cols)
def decode_blob(blob, n_embd=N_EMBD, ff=FF):
    """-> dict(gate [ff, n_embd], up [ff, n_embd], down [n_embd, ff], s_gate, s_up, s_down) float64."""
    if len(blob) != blob_bytes(n_embd, ff):
        raise ValueError(f"blob is {len(blob)} bytes, expected {blob_bytes(n_embd, ff)}")
    rb, rd = row_bytes(n_embd), row_bytes(ff)
    gu = decode_rows(blob[:2 * ff * rb], 2 * ff, n_embd)
    down = decode_rows(blob[2 * ff * rb:2 * ff * rb + n_embd * rd], n_embd, ff)
    sg, su, sd, pad = struct.unpack("<4f", blob[-16:])
    return {"gate": gu[:ff], "up": gu[ff:], "down": down, "s_gate": float(sg), "s_up": float(su), "s_down": float(sd), "tail_pad": float(pad)}
def encode_blob(gate, up, down, s2_gate_up=None, s2_down=None):
    """Synthetic blob from float matrices (gate/up share one tensor scale as in RadixArk). Returns (bytes, scales dict)."""
    gu = np.concatenate([gate, up], axis=0).astype(np.float32)
    s2 = nf.global_scale(np.abs(gu).max()) if s2_gate_up is None else np.float32(s2_gate_up)
    tg = nf.quantize(gu, scale2=float(s2))
    d = down.astype(np.float32)
    s2d = nf.global_scale(np.abs(d).max()) if s2_down is None else np.float32(s2_down)
    td = nf.quantize(d, scale2=float(s2d))
    raw = basalt_rows(tg.codes, tg.scales).tobytes() + basalt_rows(td.codes, td.scales).tobytes() + struct.pack("<4f", float(s2), float(s2), float(s2d), 0.0)
    return raw, {"s_gate": float(s2), "s_up": float(s2), "s_down": float(s2d)}
def expert_forward(x, dec):
    """float64 reference of one expert on one activation vector x [n_embd]."""
    x = np.asarray(x, np.float64)
    g = dec["s_gate"] * (dec["gate"] @ x)
    u = dec["s_up"] * (dec["up"] @ x)
    h = dec["s_down"] * (g / (1.0 + np.exp(-g))) * u
    return dec["down"] @ h
