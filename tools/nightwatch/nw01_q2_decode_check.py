#!/usr/bin/env python3
"""NW-01: independent decode of Q2_0 MTP expert blobs against the updated BF16 source.

Independent of the converter: safetensors headers are parsed here, the blob layout is taken from the engine's
documented geometry (q2_blob_bytes = 3*h*ff*18/64; gate/up rows interleaved, codes plane then down codes plane,
then fp16 scale planes), and the 2-bit decode is the engine's dequantize_row_q2_0 rule (code 0..3 -> -1,0,+1,+2, times
fp16 d, four codes per byte from the low bits). No converter code is imported.

Per sampled expert and matrix: relative RMS error of the decode against BF16, the same for a plain ggml-style
reference quantizer (d = max|w|, symbols -1..+1) as a floor, the fraction of blocks where the stored scale is within
the converter's documented search range [amax/2, amax], and a misindexing control (decode vs the next expert's source).
Also checks that every section byte of the sampled blobs is accounted for by the layout.
"""
import argparse, json, struct, sys
import numpy as np


def st_index(path):
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        h = json.loads(f.read(n))
    return h, 8 + n


def find_tensor(shards, name):
    for p in shards:
        h, base = st_index(p)
        if name in h:
            t = h[name]
            return p, base + t["data_offsets"][0], t["dtype"], t["shape"]
    raise KeyError(name)


def bf16(path, off, count):
    u = np.fromfile(path, "<u2", count=count, offset=off)
    return (u.astype(np.uint32) << 16).view(np.float32)


def decode_blocks(codes, scales):
    """codes uint8 [nb,16], scales fp16 [nb] -> float32 [nb,64] by the ggml rule."""
    shifts = np.array([0, 2, 4, 6], np.uint8)
    q = (codes[:, :, None] >> shifts[None, None, :]) & 3          # [nb,16,4]: value j = byte j//4, slot j%4
    return (q.reshape(-1, 64).astype(np.int8) - 1).astype(np.float32) * scales.astype(np.float32)[:, None], q.reshape(-1, 64)


def rel_rms(a, b):
    return float(np.sqrt(np.mean((a - b) ** 2)) / (np.sqrt(np.mean(b ** 2)) + 1e-30))


def ggml_ref(x):
    """ggml-style reference: d = max|w|, symbols rint(w/d) clipped to -1..+1."""
    b = x.reshape(-1, 64)
    d = np.abs(b).max(axis=1, keepdims=True)
    inv = np.where(d > 0, 1 / np.where(d > 0, d, 1), 0)
    return (np.clip(np.rint(b * inv), -1, 1) * d).reshape(x.shape)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--experts", type=int, default=24)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tools", required=True, help="basalt tools dir (ModelFile reader only)")
    a = ap.parse_args()
    sys.path.insert(0, a.tools)
    from model_file import ModelFile            # section directory only; no converter logic
    import glob
    shards = sorted(glob.glob(f"{a.checkpoint}/model-*.safetensors"))
    mf = ModelFile(a.pack)
    off, size = mf.section("mtp/experts")
    meta = json.loads(mf.read("meta"))
    cfg = json.load(open(f"{a.checkpoint}/config.json"))
    cfg = cfg.get("text_config", cfg)
    h, ff, ne = int(cfg["hidden_size"]), int(cfg["moe_intermediate_size"]), int(cfg["num_experts"])
    blob = 3 * (h * ff * 18 // 64)
    assert size == ne * blob, (size, ne * blob)
    pg, og, dg, sg = find_tensor(shards, "mtp.layers.0.mlp.experts.gate_up_proj")
    pd, od, dd, sd = find_tensor(shards, "mtp.layers.0.mlp.experts.down_proj")
    assert dg == dd == "BF16" and sg == [ne, 2 * ff, h] and sd == [ne, h, ff], (sg, sd)
    rng = np.random.default_rng(20261209)
    ids = sorted({0, 1, ne - 1, ne // 2} | set(rng.choice(ne, a.experts - 4, replace=False).tolist()))
    gu_codes = 2 * ff * (h // 64) * 16
    dn_codes = h * (ff // 64) * 16
    gu_sc = 2 * ff * (h // 64) * 2
    f = open(a.pack, "rb")
    res, ok = [], True
    for e in ids:
        f.seek(off + e * blob)
        b = np.frombuffer(f.read(blob), np.uint8)
        p = 0
        c_gu = b[p:p + gu_codes].reshape(2 * ff * (h // 64), 16); p += gu_codes
        c_dn = b[p:p + dn_codes].reshape(h * (ff // 64), 16); p += dn_codes
        s_gu = b[p:p + gu_sc].view("<f2"); p += gu_sc
        s_dn = b[p:].view("<f2")
        assert len(s_dn) == h * (ff // 64) and p + len(s_dn) * 2 == blob
        src_gu = bf16(pg, og + e * 2 * ff * h * 2, 2 * ff * h).reshape(2 * ff, h)
        src_dn = bf16(pd, od + e * h * ff * 2, h * ff).reshape(h, ff)
        dec_gu, q_gu = decode_blocks(c_gu, s_gu)
        dec_dn, q_dn = decode_blocks(c_dn, s_dn)
        dec_gu = dec_gu.reshape(2 * ff, h)                       # interleaved: row 2r = gate r, 2r+1 = up r
        gate, up = dec_gu[0::2], dec_gu[1::2]
        dec_gu_src_order = np.concatenate([gate, up], axis=0)
        row = {"expert": e}
        for nm, dec, src, qq, sc in (("gate_up", dec_gu_src_order, src_gu, q_gu, s_gu), ("down", dec_dn.reshape(h, ff), src_dn, q_dn, s_dn)):
            r = rel_rms(dec, src)
            ref = rel_rms(ggml_ref(src), src)
            nxt = np.concatenate([src_gu, src_dn]) if False else None
            row[nm] = {"rel_rms": r, "ggml_ref_rel_rms": ref, "beats_ggml_ref": r <= ref * 1.0001,
                       "symbols_seen": sorted(set(np.unique(qq).tolist())), "zero_scale_blocks": int(np.count_nonzero(sc == 0))}
            if nm == "gate_up":
                blk = np.abs(src).reshape(-1, 64).max(axis=1)
                # decode order here is the interleaved rows; recompute scale ratio in that order
                srcs_i = np.empty_like(src); srcs_i[0::2] = src[:ff]; srcs_i[1::2] = src[ff:]
                amax = np.abs(srcs_i).reshape(-1, 64).max(axis=1)
            else:
                amax = np.abs(src).reshape(-1, 64).max(axis=1)
            ratio = sc.astype(np.float32) / np.where(amax > 0, amax, 1)
            nz = amax > 0
            row[nm]["scale_in_amax_half_to_1_frac"] = float(np.mean((ratio[nz] >= 0.4999) & (ratio[nz] <= 1.0005)))
        # control: decode against another expert's source must be far worse
        e2 = (e + 1) % ne
        other = bf16(pd, od + e2 * h * ff * 2, h * ff).reshape(h, ff)
        row["control_down_vs_other_expert_rel_rms"] = rel_rms(dec_dn.reshape(h, ff), other)
        row["pass"] = bool(row["gate_up"]["beats_ggml_ref"] and row["down"]["beats_ggml_ref"]
                           and row["gate_up"]["rel_rms"] < 0.6 and row["down"]["rel_rms"] < 0.6
                           and row["control_down_vs_other_expert_rel_rms"] > 0.9
                           and row["gate_up"]["scale_in_amax_half_to_1_frac"] > 0.999 and row["down"]["scale_in_amax_half_to_1_frac"] > 0.999)
        ok &= row["pass"]
        res.append(row)
        print(e, "gu %.4f (ref %.4f)  dn %.4f (ref %.4f)  ctrl %.3f  %s" % (row["gate_up"]["rel_rms"], row["gate_up"]["ggml_ref_rel_rms"],
              row["down"]["rel_rms"], row["down"]["ggml_ref_rel_rms"], row["control_down_vs_other_expert_rel_rms"], "PASS" if row["pass"] else "FAIL"), flush=True)
    out = {"pack": a.pack, "checkpoint": a.checkpoint, "mtp_experts_section_bytes": size, "blob_bytes": blob, "experts_checked": ids,
           "rows": res, "overall_pass": bool(ok)}
    json.dump(out, open(a.out, "w"), indent=1)
    print("OVERALL", "PASS" if ok else "FAIL")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
