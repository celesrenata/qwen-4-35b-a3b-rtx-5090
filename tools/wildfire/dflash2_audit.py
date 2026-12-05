#!/usr/bin/env python3
"""Tensor-by-tensor audit of a pack's `dflash2` section against the pinned RadixArk checkpoint (CPU only, read-only).
  dflash2_audit.py audit --pack PACK --checkpoint DIR [--target-dir DIR] [--out JSON] [--no-quant] [--no-target-deps]
Checks, per tensor (every name the converter reads, 81 for the pinned drafter):
  mapping        the name is in meta.dflash2.tensors and in the checkpoint header, and nothing else is
  dtype          BF16 in the checkpoint (the converter refuses anything else)
  shape          equal in meta, in the checkpoint, and to the EXPECTED table below, which is written from the SpecForge reference
                 modules (nn.Linear weight = [out, in]; GroupedCausalConv base_kernel [2, taps, hidden], kernel_projection
                 [2 * taps * groups, hidden]; CandidateSelector codebooks [vocab, rank]; see docs/DFLASH2_FEATURE_PATH_AUDIT.md)
  orientation    the (rows, K) the engine's loader passes for the tensor (dflash2.cpp `load`, ENGINE_CONSUMPTION) equals [out, in]
                 of the reference shape; a square matrix cannot be told from its transpose by shape, which is why the next check
                 is byte equality and why the engine's call is checked against the reference's [out, in]
  offset         meta offset = section-relative start of the tensor's data in the checkpoint file (header length + 8 + data_offsets)
  alignment      offsets are 2-byte aligned (BF16) and the section starts on the pack's 2 MiB boundary
  ordering       the order of the tensors by offset in the pack equals their order in the checkpoint
  bytes          sha256 of the pack's bytes of the tensor equals sha256 of the checkpoint's bytes (exact equality: the conversion
                 is lossless, so nothing was rounded when the pack was written)
Then: the section as a whole equals the checkpoint file; meta settings equal the reference config; target dependencies (the
embedding and head the drafter binds to are the target's Q8_0 tables, the checkpoint's are BF16: error measured); and for the
load-time rounding of `--dflash2-weights nvfp4` the BF16 -> Q8_0 -> NVFP4 reconstruction error per projection, against direct
BF16 -> NVFP4, replicating loader.cpp quantize_bf16_q8_0 and nvfp4_planes.cu round_planes in numpy.
Exit 0 when every check passes, 1 with named findings."""
import argparse
import hashlib
import json
import os
import pathlib
import struct
import sys

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import pack_equiv as pe  # noqa: E402

CHUNK = 64 << 20
SECTION_ALIGN = 2 << 20
LAYER_TENSORS = ("input_layernorm.weight", "post_attention_layernorm.weight", "self_attn.q_proj.weight", "self_attn.k_proj.weight",
                 "self_attn.v_proj.weight", "self_attn.o_proj.weight", "self_attn.q_norm.weight", "self_attn.k_norm.weight",
                 "mlp.gate_proj.weight", "mlp.up_proj.weight", "mlp.down_proj.weight", "attention_conv.base_kernel",
                 "attention_conv.kernel_projection.weight", "mlp_conv.base_kernel", "mlp_conv.kernel_projection.weight")
BIG = ("self_attn.q_proj.weight", "self_attn.k_proj.weight", "self_attn.v_proj.weight", "self_attn.o_proj.weight",
       "mlp.gate_proj.weight", "mlp.up_proj.weight", "mlp.down_proj.weight")   # NVFP4 under --dflash2-weights nvfp4
SMALL = ("attention_conv.kernel_projection.weight", "mlp_conv.kernel_projection.weight")   # Q8 (with fc)


# ---- the expected shapes, from the reference ----------------------------------------------------------------------------------
def expected_shapes(cfg):
    """{name: shape} from a DFlash2 config.json, written from SpecForge's modules, not from Basalt's loader."""
    H, L = cfg["hidden_size"], cfg["num_hidden_layers"]
    nh, nkv, hd, ff = cfg["num_attention_heads"], cfg["num_key_value_heads"], cfg["head_dim"], cfg["intermediate_size"]
    dc = cfg["dflash_config"]
    taps, k, g = len(dc["target_layer_ids"]), dc["conv_kernel_size"], H // dc["conv_group_size"]
    r, V = dc["selector_rank"], cfg["vocab_size"]
    s = {"fc.weight": [H, H * taps], "hidden_norm.weight": [H], "norm.weight": [H],
         "candidate_selector.hidden_projection.weight": [r, H], "candidate_selector.predecessor_codebook": [V, r],
         "candidate_selector.successor_codebook": [V, r]}
    for i in range(L):
        p = f"layers.{i}."
        s.update({p + "input_layernorm.weight": [H], p + "post_attention_layernorm.weight": [H],
                  p + "self_attn.q_proj.weight": [nh * hd, H], p + "self_attn.k_proj.weight": [nkv * hd, H],
                  p + "self_attn.v_proj.weight": [nkv * hd, H], p + "self_attn.o_proj.weight": [H, nh * hd],
                  p + "self_attn.q_norm.weight": [hd], p + "self_attn.k_norm.weight": [hd],
                  p + "mlp.gate_proj.weight": [ff, H], p + "mlp.up_proj.weight": [ff, H], p + "mlp.down_proj.weight": [H, ff],
                  p + "attention_conv.base_kernel": [2, k, H], p + "attention_conv.kernel_projection.weight": [2 * k * g, H],
                  p + "mlp_conv.base_kernel": [2, k, H], p + "mlp_conv.kernel_projection.weight": [2 * k * g, H]})
    return s


def engine_consumption(cfg):
    """{name: (rows, K)} as `Dflash2Drafter::load` (decode/dflash2.cpp, bd262913) passes them to mat(): rows = output width,
    K = input width, row-major as stored. 4 * groups = 2 sides x 2 taps x groups. Source-derived."""
    H, L = cfg["hidden_size"], cfg["num_hidden_layers"]
    AQ, KV = cfg["num_attention_heads"] * cfg["head_dim"], cfg["num_key_value_heads"] * cfg["head_dim"]
    dc = cfg["dflash_config"]
    groups = H // dc["conv_group_size"]
    e = {"fc.weight": (H, H * len(dc["target_layer_ids"])),
         "candidate_selector.hidden_projection.weight": (dc["selector_rank"], H)}
    for i in range(L):
        p = f"layers.{i}."
        e.update({p + "self_attn.q_proj.weight": (AQ, H), p + "self_attn.k_proj.weight": (KV, H),
                  p + "self_attn.v_proj.weight": (KV, H), p + "self_attn.o_proj.weight": (H, AQ),
                  p + "mlp.gate_proj.weight": (cfg["intermediate_size"], H), p + "mlp.up_proj.weight": (cfg["intermediate_size"], H),
                  p + "mlp.down_proj.weight": (H, cfg["intermediate_size"]),
                  p + "attention_conv.kernel_projection.weight": (4 * groups, H),
                  p + "mlp_conv.kernel_projection.weight": (4 * groups, H)})
    return e


def wanted(cfg):
    return set(expected_shapes(cfg))


# ---- reading ----------------------------------------------------------------------------------------------------------------
def st_header(path):
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        head = json.loads(f.read(n))
    head.pop("__metadata__", None)
    return head, 8 + n


def stat_key(path):
    s = os.stat(path)
    return {"inode": s.st_ino, "size": s.st_size, "mtime_ns": s.st_mtime_ns}


def sha256_range(path, offset, nbytes):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(offset)
        left = nbytes
        while left:
            b = f.read(min(CHUNK, left))
            if not b:
                raise ValueError(f"{path}: range ends early")
            h.update(b)
            left -= len(b)
    return h.hexdigest()


# ---- the lossless audit -----------------------------------------------------------------------------------------------------
def audit_tensors(pack, ckpt_dir, cfg=None):
    """Returns (report, findings). Reads the 64 KiB header and the meta of the pack and the section's byte range only."""
    ckpt_dir = pathlib.Path(ckpt_dir)
    cfg = cfg or json.loads((ckpt_dir / "config.json").read_text())
    st = ckpt_dir / "model.safetensors"
    findings = []

    def bad(kind, name, msg):
        findings.append({"check": kind, "tensor": name, "finding": msg})

    table = pe.read_table(pack)
    if "dflash2" not in table or "meta" not in table:
        raise ValueError(f"{pack}: no dflash2 or meta section")
    sec = table["dflash2"]
    meta = json.loads(pe.read_section(pack, table["meta"]))
    d2 = meta["dflash2"]
    head, base = st_header(st)
    exp, eng = expected_shapes(cfg), engine_consumption(cfg)
    mt = d2["tensors"]
    if sec["offset"] % SECTION_ALIGN:
        bad("alignment", "(section)", f"section offset {sec['offset']} is not on a {SECTION_ALIGN}-byte boundary")
    if set(mt) != set(exp):
        bad("mapping", "(meta)", f"meta names differ from the reference's: missing {sorted(set(exp) - set(mt))[:4]}, extra {sorted(set(mt) - set(exp))[:4]}")
    if set(head) != set(exp):
        bad("mapping", "(checkpoint)", f"checkpoint names differ from the reference's: missing {sorted(set(exp) - set(head))[:4]}, extra {sorted(set(head) - set(exp))[:4]}")
    rows, order_pack, order_ckpt = [], [], []
    for name in sorted(set(exp) & set(mt) & set(head)):
        h, m = head[name], mt[name]
        lo, hi = h["data_offsets"]
        row = {"name": name, "dtype": h["dtype"], "shape": h["shape"], "bytes": hi - lo, "meta_offset": m["offset"]}
        if h["dtype"] != "BF16":
            bad("dtype", name, f"checkpoint dtype {h['dtype']}, expected BF16")
        for label, got in (("meta", m["shape"]), ("checkpoint", h["shape"])):
            if got != exp[name]:
                bad("shape", name, f"{label} shape {got} != reference {exp[name]}")
        if name in eng and len(exp[name]) == 2 and tuple(exp[name]) != tuple(eng[name]):
            bad("orientation", name, f"engine loads (rows, K) = {eng[name]}, reference [out, in] = {exp[name]}")
        n_elems = int(np.prod(exp[name]))
        if m["bytes"] != n_elems * 2 or hi - lo != n_elems * 2:
            bad("bytes", name, f"byte counts meta {m['bytes']} / checkpoint {hi - lo} != BF16 {n_elems * 2}")
        if m["offset"] != base + lo:
            bad("offset", name, f"meta offset {m['offset']} != checkpoint data start {base + lo}")
        if m["offset"] % 2:
            bad("alignment", name, f"offset {m['offset']} is not 2-byte aligned")
        if m["offset"] + m["bytes"] > sec["bytes"]:
            bad("offset", name, "tensor ends past the section")
        a = sha256_range(pack, sec["offset"] + m["offset"], m["bytes"])
        b = sha256_range(st, base + lo, hi - lo)
        row["sha256_pack"], row["sha256_checkpoint"], row["equal"] = a, b, a == b
        if a != b:
            bad("bytes", name, "bytes differ from the checkpoint (not a lossless copy)")
        rows.append(row)
        order_pack.append((m["offset"], name))
        order_ckpt.append((lo, name))
    if [n for _, n in sorted(order_pack)] != [n for _, n in sorted(order_ckpt)]:
        bad("ordering", "(all)", "tensor order by offset differs between the pack and the checkpoint")
    # the section as a whole, and the meta settings the engine runs by
    whole_pack = sha256_range(pack, sec["offset"], sec["bytes"])
    whole_ckpt = sha256_range(st, 0, st.stat().st_size)
    if sec["bytes"] != st.stat().st_size or whole_pack != whole_ckpt:
        bad("bytes", "(section)", "the section is not the checkpoint file byte for byte")
    if sec["sha256"] != whole_pack:
        bad("bytes", "(section)", "the pack's stored table hash does not match the section's bytes")
    dc = cfg["dflash_config"]
    want_meta = {"layers": cfg["num_hidden_layers"], "block": dc["block_size"], "mask_token_id": dc["mask_token_id"],
                 "target_layers": dc["target_layer_ids"], "window": cfg["sliding_window"], "causal": cfg["is_causal"],
                 "heads": cfg["num_attention_heads"], "kv_heads": cfg["num_key_value_heads"], "head_dim": cfg["head_dim"],
                 "ff": cfg["intermediate_size"], "rope_theta": float(cfg["rope_theta"]), "eps": cfg["rms_norm_eps"],
                 "conv_group": dc["conv_group_size"], "rank": dc["selector_rank"], "top_k": dc["selector_top_k"],
                 "bytes": st.stat().st_size, "tensors": len(exp)}
    meta_rows = {}
    for k, v in want_meta.items():
        meta_rows[k] = {"meta": d2.get(k) if k != "tensors" else len(mt), "reference": v}
        if meta_rows[k]["meta"] != v:
            bad("meta", k, f"meta.dflash2.{k} = {meta_rows[k]['meta']!r}, reference {v!r}")
    report = {"tensors": rows, "tensor_count": len(rows), "equal_count": sum(1 for r in rows if r["equal"]),
              "section": {"offset": sec["offset"], "bytes": sec["bytes"], "sha256_pack": whole_pack, "sha256_checkpoint": whole_ckpt},
              "meta": meta_rows, "engine_consumption": {k: list(v) for k, v in eng.items()},
              "expected_shapes": exp}
    return report, findings


# ---- load-time rounding, replicated ----------------------------------------------------------------------------------------
def bf16_to_f32(u16):
    return (u16.astype(np.uint32) << 16).view(np.float32)


def q8_0_roundtrip(x):
    """loader.cpp quantize_bf16_q8_0 then the dequantization the NVFP4 rounding reads: blocks of 32, d = amax / 127 (f32),
    q = round-half-away(x * (1 / d)) in f32, stored scale fp16(d); value = fp16(d) * q. x: float32, size % 32 == 0."""
    b = x.reshape(-1, 32).astype(np.float32)
    amax = np.abs(b).max(axis=1, keepdims=True)
    d = amax / np.float32(127.0)
    with np.errstate(divide="ignore"):
        idv = np.where(d != 0, np.float32(1.0) / d, np.float32(0.0)).astype(np.float32)
    v = b * idv
    q = (np.sign(v) * np.floor(np.abs(v) + np.float32(0.5))).astype(np.float32)
    dh = d.astype(np.float16).astype(np.float32)
    return (dh * q).reshape(x.shape)


_E2M1 = np.array([0, 0.5, 1, 1.5, 2, 3, 4, 6], dtype=np.float32)


def e2m1_code(a):
    """nvfp4_planes.cu's e2m1 lambda on |x|: thresholds with ties to the even code."""
    return np.select([a <= 0.25, a < 0.75, a <= 1.25, a < 1.75, a <= 2.5, a < 3.5, a <= 5.0], [0, 1, 2, 3, 4, 5, 6], 7)


def nvfp4_roundtrip(w):
    """nvfp4_planes.cu round_planes on a [rows, K] float32 matrix: gs = amax / (6 * 448); per 16 values the UE4M3 scale of
    max|v| / (6 gs) (nearest even, saturating); codes of v / (scale * gs); returns the dequantized matrix."""
    import ml_dtypes
    rows, K = w.shape
    amax = np.float32(np.abs(w).max())
    gs = np.float32(amax / np.float32(6.0 * 448.0)) if amax > 0 else np.float32(1.0)
    g = w.reshape(rows, K // 16, 16).astype(np.float32)
    m = np.abs(g).max(axis=2, keepdims=True)
    sb = np.minimum(m / (np.float32(6.0) * gs), np.float32(448.0)).astype(ml_dtypes.float8_e4m3fn)
    sd = sb.astype(np.float32)
    with np.errstate(divide="ignore"):
        inv = np.where(sd > 0, np.float32(1.0) / (sd * gs), np.float32(0.0)).astype(np.float32)
    s = g * inv
    code = e2m1_code(np.abs(s))
    val = _E2M1[code] * np.where((s < 0) & (code > 0), -1.0, 1.0).astype(np.float32)
    return (val * sd * gs).reshape(rows, K)


def err_stats(ref, got):
    ref64, got64 = ref.astype(np.float64), got.astype(np.float64)
    den = float(np.linalg.norm(ref64))
    return {"rel_frobenius": float(np.linalg.norm(got64 - ref64) / den) if den else 0.0,
            "max_abs": float(np.abs(got64 - ref64).max()), "max_abs_ref": float(np.abs(ref64).max())}


def quant_reconstruction(st_path, cfg):
    """Per projection: BF16 -> Q8_0 (fc, convolutions: what Q8 planes hold), BF16 -> Q8_0 -> NVFP4 (the seven big projections),
    and direct BF16 -> NVFP4, errors against the BF16 values."""
    head, base = st_header(st_path)
    eng = engine_consumption(cfg)
    out = []
    with open(st_path, "rb") as f:
        for name in sorted(eng):
            if name.startswith("candidate_selector"):
                continue
            lo, hi = head[name]["data_offsets"]
            f.seek(base + lo)
            w = bf16_to_f32(np.frombuffer(f.read(hi - lo), dtype=np.uint16)).reshape(eng[name])
            q8 = q8_0_roundtrip(w.reshape(-1)).reshape(w.shape)
            row = {"name": name, "rows": eng[name][0], "K": eng[name][1], "q8_0": err_stats(w, q8)}
            if any(name.endswith(t) for t in BIG):
                row["role"] = "nvfp4"
                if eng[name][1] % 64 or eng[name][0] % 128:
                    row["nvfp4"] = "cannot round (rows % 128 or K % 64): the loader refuses with 'use bf16'"
                else:
                    dbl, direct = nvfp4_roundtrip(q8), nvfp4_roundtrip(w)
                    row["nvfp4_double_rounding"] = err_stats(w, dbl)
                    row["nvfp4_direct"] = err_stats(w, direct)
                    row["double_vs_direct_rel_frobenius"] = err_stats(direct, dbl)["rel_frobenius"]
            else:
                row["role"] = "q8"
            out.append(row)
    return out


# ---- target dependencies ----------------------------------------------------------------------------------------------------
def q8_0_rows(buf, rows, K):
    """Dequantize ggml Q8_0 blocks [rows][K/32] (34 bytes) to float32 [rows, K]."""
    a = np.frombuffer(buf, dtype=np.uint8).reshape(rows, K // 32, 34)
    d = a[:, :, :2].copy().view(np.float16).astype(np.float32)
    q = a[:, :, 2:].copy().view(np.int8).astype(np.float32)
    return (d * q).reshape(rows, K)


def target_dependencies(pack, target_dir, n_probe=8, seed=7, chunk_rows=8192):
    """The drafter embeds with and scores by the target's own tables: the pack's Q8_0 token_embd and output against the
    checkpoint's BF16 embed_tokens and lm_head. Reports error and the effect on head logits for random hidden vectors."""
    table = pe.read_table(pack)
    meta = json.loads(pe.read_section(pack, table["meta"]))
    tdir = pathlib.Path(target_dir)
    wm = json.loads((tdir / "model.safetensors.index.json").read_text())["weight_map"]
    names = {"embed": "model.language_model.embed_tokens.weight", "head": "lm_head.weight"}
    pk = {"embed": "token_embd.weight", "head": "output.weight"}
    rng = np.random.default_rng(seed)
    result = {}
    probes = None
    for key in ("embed", "head"):
        t = meta["tensors"][pk[key]]
        cols, rows = t["shape"]                      # ggml order: [ne0 = K, ne1 = rows]
        shard = tdir / wm[names[key]]
        head, base = st_header(shard)
        h = head[names[key]]
        if h["dtype"] != "BF16" or h["shape"] != [rows, cols]:
            result[key] = {"finding": f"checkpoint {names[key]} is {h['dtype']} {h['shape']}, pack {pk[key]} is {t['shape']}"}
            continue
        if probes is None:
            probes = rng.standard_normal((n_probe, cols)).astype(np.float32)
        sq_err = sq_ref = 0.0
        max_abs = 0.0
        top1 = top16 = 0
        best = {"bf16": [None] * n_probe, "q8": [None] * n_probe}
        lg_bf = np.zeros((n_probe, rows), dtype=np.float32)
        lg_q8 = np.zeros((n_probe, rows), dtype=np.float32)
        with open(shard, "rb") as fs, open(pack, "rb") as fp:
            for r0 in range(0, rows, chunk_rows):
                n = min(chunk_rows, rows - r0)
                fs.seek(base + h["data_offsets"][0] + r0 * cols * 2)
                ref = bf16_to_f32(np.frombuffer(fs.read(n * cols * 2), dtype=np.uint16)).reshape(n, cols)
                fp.seek(table["gguf"]["offset"] + t["offset"] + r0 * (cols // 32) * 34)
                got = q8_0_rows(fp.read(n * (cols // 32) * 34), n, cols)
                dif = got.astype(np.float64) - ref.astype(np.float64)
                sq_err += float((dif ** 2).sum())
                sq_ref += float((ref.astype(np.float64) ** 2).sum())
                max_abs = max(max_abs, float(np.abs(dif).max()))
                lg_bf[:, r0:r0 + n] = probes @ ref.T
                lg_q8[:, r0:r0 + n] = probes @ got.T
        for i in range(n_probe):
            top1 += int(lg_bf[i].argmax() == lg_q8[i].argmax())
            a, b = set(np.argpartition(-lg_bf[i], 16)[:16].tolist()), set(np.argpartition(-lg_q8[i], 16)[:16].tolist())
            top16 += len(a & b)
        result[key] = {"checkpoint_tensor": names[key], "pack_tensor": pk[key], "pack_type": t["type"], "rows": rows, "K": cols,
                       "rel_frobenius": (sq_err / sq_ref) ** 0.5 if sq_ref else 0.0, "max_abs": max_abs,
                       "probe_top1_agree": f"{top1}/{n_probe}", "probe_top16_overlap_mean": top16 / n_probe,
                       "probe_max_abs_logit_diff": float(np.abs(lg_bf - lg_q8).max()),
                       "probe_logit_rms": float(np.sqrt((lg_bf ** 2).mean()))}
    return result


# ---- CLI --------------------------------------------------------------------------------------------------------------------
def run_audit(pack, ckpt_dir, target_dir=None, quant=True, out=None, extra_ro=()):
    pack, ckpt_dir = pathlib.Path(pack), pathlib.Path(ckpt_dir)
    before = {str(p): stat_key(p) for p in (pack, *map(pathlib.Path, extra_ro))}
    cfg = json.loads((ckpt_dir / "config.json").read_text())
    report, findings = audit_tensors(pack, ckpt_dir, cfg)
    if quant:
        report["quantized_reconstruction"] = quant_reconstruction(ckpt_dir / "model.safetensors", cfg)
    if target_dir:
        report["target_dependencies"] = target_dependencies(pack, target_dir)
        for k, v in report["target_dependencies"].items():
            if "finding" in v:
                findings.append({"check": "target-dependency", "tensor": k, "finding": v["finding"]})
    after = {k: stat_key(k) for k in before}
    report["read_only"] = {"before": before, "after": after, "unchanged": before == after}
    if before != after:
        findings.append({"check": "read-only", "tensor": "(pack)", "finding": "a pack's inode, size or mtime changed during the audit"})
    report["findings"] = findings
    report["verdict"] = "PASS" if not findings else "FAIL"
    if out:
        pathlib.Path(out).parent.mkdir(parents=True, exist_ok=True)
        pathlib.Path(out).write_text(json.dumps(report, indent=1, sort_keys=True) + "\n")
    return report


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    a_ = sub.add_parser("audit")
    a_.add_argument("--pack", required=True)
    a_.add_argument("--checkpoint", required=True)
    a_.add_argument("--target-dir")
    a_.add_argument("--also-read-only", action="append", default=[], help="another pack whose stat must not change (R0)")
    a_.add_argument("--out")
    a_.add_argument("--no-quant", action="store_true")
    a_.add_argument("--no-target-deps", action="store_true")
    a = ap.parse_args(argv)
    tdir = None if a.no_target_deps else a.target_dir
    rep = run_audit(a.pack, a.checkpoint, tdir, not a.no_quant, a.out, a.also_read_only)
    print(f"dflash2_audit: {rep['equal_count']} of {rep['tensor_count']} tensors byte-equal; section equal: "
          f"{rep['section']['sha256_pack'] == rep['section']['sha256_checkpoint']}; read-only unchanged: {rep['read_only']['unchanged']}")
    for f in rep["findings"]:
        print(f"FINDING [{f['check']}] {f['tensor']}: {f['finding']}")
    print("dflash2_audit:", rep["verdict"])
    return 0 if rep["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
