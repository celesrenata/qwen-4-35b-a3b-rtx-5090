#!/usr/bin/env python3
"""Full inspection of a native Basalt pack against its source checkpoint. Read-only; writes only --out-json.

    inspect_pack.py PACK.basalt --tools DIR --source DIR [--deep] [--experts] [--ple-rows N] --out-json FILE

Checks (each is recorded as a named check with status passed/failed/skipped and its evidence):
  container   header, section table, alignment, contiguity, file_bytes, stored section SHA-256 vs bytes (--deep)
  meta        converter, sources, conversions, MTP and checkpoint records; sources vs the local source directory
  tensors     dense.index + meta.tensors + hc8 + mtp/dense.index inventories, per-category bytes, duplicates
  experts     (--experts) every routed expert's E2M1 codes, UE4M3 scales and weight_scale_2 vs the source, bit for bit
  hc8         every int8 copy equals hc8.quantize of the pack's own BF16 matrix
  ple         (--ple-rows N) sampled PLE rows equal an independent FP8 x scale -> Q8_0 recomputation
  mtp         the pack's drafter tensors cover every `mtp.*` source tensor
Independent decoders here are written from the documented layout, not imported from the converter, except hc8
(its documented quantizer is imported and compared) and the container reader.
"""
from __future__ import annotations
import argparse, collections, hashlib, json, math, os, pathlib, re, struct, sys
import numpy as np

ALIGN_SECTION, ALIGN_TENSOR = 2 << 20, 4096
BLOCK_BYTES = {"Q8_0": (32, 34), "Q6_K": (256, 210), "BF16": (1, 2), "F32": (1, 4), "F16": (1, 2)}
KIND = {"2": "F32", "4": "BF16", "5": "F16"}


def sha256_file(p, chunk=16 << 20):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(chunk), b""):
            h.update(b)
    return h.hexdigest()


class Checks(dict):
    def add(self, name, status, **ev):
        self[name] = {"status": status, **ev}


def st_index(src: pathlib.Path):
    """name -> (file, dtype, shape, abs_offset, nbytes) over every *.safetensors shard in src."""
    out = {}
    for p in sorted(src.glob("*.safetensors")):
        with open(p, "rb") as f:
            (n,) = struct.unpack("<Q", f.read(8))
            h = json.loads(f.read(n))
        for k, v in h.items():
            if k != "__metadata__":
                a, b = v["data_offsets"]
                out[k] = (p, v["dtype"], v["shape"], 8 + n + a, b - a)
    return out


def read_st(t, mm_cache={}):
    p, dt, shape, off, nb = t
    mm = mm_cache.get(p)
    if mm is None:
        mm = mm_cache[p] = np.memmap(p, dtype=np.uint8, mode="r")
    return mm[off:off + nb], dt, shape


def nvfp4_row_bytes(n):
    return n // 64 * 36


def decode_pack_expert(blob: np.ndarray, h, ff):
    """Documented layout (checkpoint.py nvfp4_rows docstring): a 64-value block is 4 scale bytes then 32 code bytes; in
    sub-block s value j sits in the low nibble of byte 8s+j and value j+8 in the high nibble. Returns, per role,
    (codes[rows, cols/2] in Model Optimizer byte order, scales[rows, cols/16]); then the FP32 tail."""
    roles, pos = [], 0
    for rows, cols in ((ff, h), (ff, h), (h, ff)):
        nb = cols // 64
        a = blob[pos:pos + rows * nb * 36].reshape(rows, nb, 36)
        pos += rows * nb * 36
        scales = a[..., :4].reshape(rows, nb * 4)
        q = a[..., 4:].reshape(rows, nb, 4, 8)               # [sub-block s][byte j]
        val = np.empty((rows, nb, 4, 16), np.uint8)
        val[..., :8] = q & 0x0F
        val[..., 8:] = q >> 4
        val = val.reshape(rows, cols)
        codes = val[:, 0::2] | (val[:, 1::2] << 4)
        roles.append((codes, scales))
    tail = np.frombuffer(blob[pos:pos + 16].tobytes(), "<f4")
    assert pos + 16 == blob.size, (pos, blob.size)
    return roles, tail


def q8_0_row(x: np.ndarray) -> bytes:
    """ggml reference Q8_0 of one float32 row: d = amax/127 (stored f16), q = roundf(x / d) with d the fp32 value."""
    x = x.astype(np.float32).reshape(-1, 32)
    amax = np.abs(x).max(axis=1)
    d = amax / np.float32(127.0)
    with np.errstate(divide="ignore"):
        idv = np.where(d != 0, np.float32(1.0) / d, np.float32(0.0)).astype(np.float32)
    v = x * idv[:, None]
    q = np.where(v >= 0, np.floor(v + np.float32(0.5)), np.ceil(v - np.float32(0.5))).astype(np.int8)  # round half away
    out = np.empty((x.shape[0], 34), np.uint8)
    out[:, :2] = d.astype(np.float16).view(np.uint8).reshape(-1, 2)
    out[:, 2:] = q.view(np.uint8)
    return out.tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    ap.add_argument("--tools", required=True, help="pinned Basalt tools/ directory (model_file.py) and tools/convert (hc8.py)")
    ap.add_argument("--source")
    ap.add_argument("--deep", action="store_true")
    ap.add_argument("--experts", action="store_true")
    ap.add_argument("--ple-rows", type=int, default=0)
    ap.add_argument("--out-json", required=True)
    a = ap.parse_args()
    tools = pathlib.Path(a.tools)
    sys.path[:0] = [str(tools), str(tools / "convert")]
    from model_file import ModelFile, MAGIC, VERSION  # noqa
    import hc8 as H  # noqa

    pack = pathlib.Path(a.pack)
    size = pack.stat().st_size
    C = Checks()
    rep: dict = {"pack": {"filename": pack.name, "bytes": size}, "checks": C}
    m = ModelFile(str(pack))
    meta = json.loads(m.read("meta"))
    with open(pack, "rb") as f:
        hdr = f.read(64)
    magic, ver, nsec, fbytes = struct.unpack("<8sIIQ", hdr[:24])
    rep["header"] = {"magic": magic.decode(), "version": ver, "n_sections": nsec, "file_bytes": fbytes}
    # ---- container
    secs = sorted(((o, n, s, h) for n, (o, s, h) in m.sections.items()))
    bad = []
    if fbytes != size:
        bad.append(f"header file_bytes {fbytes} != size {size}")
    prev_end = 64 * 1024
    for o, n, s, h in secs:
        if o % ALIGN_SECTION:
            bad.append(f"{n}: offset {o} not 2 MiB aligned")
        if o < prev_end:
            bad.append(f"{n}: overlaps previous section")
        prev_end = o + s
    if prev_end > size:
        bad.append("sections extend past EOF")
    rep["sections"] = [{"name": n, "offset": o, "bytes": s, "sha256_stored": h.hex(), "sha256_verified": None} for o, n, s, h in secs]
    if a.deep:
        for e in rep["sections"]:
            ok = m.verify(e["name"])
            e["sha256_verified"] = bool(ok)
            if not ok:
                bad.append(f"{e['name']}: stored SHA-256 does not match bytes")
    C.add("container", "failed" if bad else "passed", problems=bad, deep_sha_recomputed=a.deep)
    # ---- meta + sources
    rep["meta"] = {k: meta.get(k) for k in ("format", "version", "name", "converter", "mtp", "checkpoint", "conversions", "license")
                   if k != "license"}
    rep["meta"]["license_name"] = (meta.get("license") or {}).get("name")
    rep["meta"]["gguf_kv"] = {k: v for k, v in meta["gguf_kv"].items() if not k.startswith("tokenizer.ggml.") and len(json.dumps(v)) < 400}
    rep["sources"] = meta.get("sources")
    if a.source:
        src = pathlib.Path(a.source)
        bad = []
        for s in meta["sources"]:
            p = src / s["path"]
            if not p.exists():
                bad.append(f"{s['path']} missing")
            elif p.stat().st_size != s["size"]:
                bad.append(f"{s['path']} size differs")
        cfg = src / "config.json"
        if hashlib.sha256(cfg.read_bytes()).hexdigest() != meta["checkpoint"]["config_sha256"]:
            bad.append("config.json sha256 differs from the pack's record")
        C.add("source_files_match_meta", "failed" if bad else "passed", problems=bad,
              note="sizes + config hash; the meta fingerprint covers only first/last 64 MiB, so content identity of the shards is established separately by SHA-256 against the Hugging Face LFS manifest")
    # ---- tensors
    tens = meta["tensors"]
    dense_rows = [l.split() for l in m.read("dense.index").decode().splitlines()[2:] if l.strip()]
    pool, native = {}, {}
    for r in dense_rows:
        (native if r[9] == "8" else pool)[r[0]] = r
    has_mtp = "mtp/dense.index" in m.sections
    mt_rows = [l.split() for l in m.read("mtp/dense.index").decode().splitlines() if l.strip() and not l.startswith("#")] if has_mtp else []
    cat = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0]))

    def category(n):
        for pat, c in ((r"^per_layer_token_embd", "ple.ngram_table"), (r"^token_embd", "token_embedding"), (r"^output\.weight", "output_head"),
                       (r"\.ple_", "ple.projections"), (r"hc_|^output_hc", "hyper_connections"), (r"\.indexer\.", "qsa_indexer"),
                       (r"\.attn_(q|k|v|output)\.", "qsa_attention"), (r"\.(attn_qkv|attn_gate|ssm_)", "gdn"),
                       (r"shexp|ffn_gate_inp", "shared_expert_and_router"), (r"norm", "norms")):
            if re.search(pat, n):
                return c
        return "other"
    for n, v in tens.items():
        c = cat[category(n)][v["type"]]
        c[0] += 1
        c[1] += v["bytes"]
    rep["tensor_categories"] = {c: {t: {"count": x[0], "bytes": x[1]} for t, x in d.items()} for c, d in cat.items()}
    rep["tensor_count"] = {"meta.tensors": len(tens), "dense.index": len(dense_rows), "dense_pool": len(pool),
                           "served_from_gguf_section": len(native), "mtp/dense.index": len(mt_rows)}
    rep["tensors"] = {n: {"type": v["type"], "shape": v["shape"], "bytes": v["bytes"], "where": "dense" if n in pool else "gguf" if n in native else "gguf(meta only)"}
                      for n, v in tens.items()}
    # duplicates: meta.tensors places EVERY non-expert tensor in `gguf`; the float tensors are also copied into `dense`
    dup = sorted(set(pool) & set(native))
    offs = sorted((v["offset"], v["bytes"], n) for n, v in tens.items())
    ovl = [offs[i][2] for i in range(1, len(offs)) if offs[i][0] < offs[i - 1][0] + offs[i - 1][1]]
    gg_bytes = sum((v["bytes"] + ALIGN_TENSOR - 1) // ALIGN_TENSOR * ALIGN_TENSOR for v in tens.values())
    gsec = m.sections["gguf"][1]
    gmm = np.memmap(pack, dtype=np.uint8, mode="r", offset=m.sections["gguf"][0], shape=(gsec,))
    dmm = np.memmap(pack, dtype=np.uint8, mode="r", offset=m.sections["dense"][0], shape=(m.sections["dense"][1],))
    differ, dup_bytes = [], 0
    for n, r in pool.items():
        v = tens[n]
        at, ln = int(r[5]), int(r[6])
        dup_bytes += ln
        if ln != v["bytes"] or not np.array_equal(dmm[at:at + ln], gmm[v["offset"]:v["offset"] + ln]):
            differ.append(n)
    pool_sz = int(open_pool_size(m))
    pbytes = sum((int(r[6]) + 63) // 64 * 64 for r in pool.values())
    C.add("duplicate_tensor_representations",
          "passed" if not dup and not ovl and gg_bytes == gsec and not differ and pbytes == pool_sz else "failed",
          gguf_section_holds_all_meta_tensors=gg_bytes == gsec, gguf_aligned_bytes=gg_bytes, gguf_section_bytes=gsec,
          tensors_in_both_dense_pool_and_gguf=len(pool), duplicated_payload_bytes=dup_bytes, copies_not_byte_identical=differ[:20],
          names_listed_as_pool_and_native=dup, overlapping_gguf_tensors=ovl, dense_pool_bytes_declared=pool_sz, dense_pool_bytes_computed=pbytes,
          intentional_derived_copies={"dense_vs_gguf": "BF16/F32/F16 tensors exist twice, byte-identical: in `gguf` (meta.tensors) and in the `dense` pool (engine layout)",
                                      "hc8": "INT8 copies of the BF16 hyper-connection matrices; decode reads hc8"})
    # ---- geometry from the source config (production: h 2048, ff 512, 256 experts)
    H_, FF_, NE = 2048, 512, 256
    if a.source:
        tc = json.loads((pathlib.Path(a.source) / "config.json").read_text())["text_config"]
        H_, FF_, NE = tc["hidden_size"], tc["moe_intermediate_size"], tc["num_experts"]
    # ---- experts layout
    lay = [tuple(map(int, l.split())) for l in m.read("experts.layout").decode().splitlines()[1:] if l.strip()]
    rep["experts"] = {"layers": len(lay), "gu_type": sorted({x[1] for x in lay}), "d_type": sorted({x[2] for x in lay}),
                      "blob_bytes": sorted({x[4] for x in lay}), "format": "NVFP4_PLANES (type 40): 64-value blocks = 4 UE4M3 scale bytes + 32 code bytes; per expert gate,up,down then FP32 {s_gate,s_up,s_down,0}",
                      "routed_expert_total_bytes": m.sections["experts"][1], "n_expert": NE,
                      "shared_expert": sorted({(v["type"]) for n, v in tens.items() if "shexp" in n}),
                      "router": sorted({(v["type"]) for n, v in tens.items() if "ffn_gate_inp" in n and "shexp" not in n})}
    # ---- hc8
    blob = m.read("hc8")
    t8 = H.read_table(blob)
    rep["hc8"] = {"entries": len(t8), "bytes": len(blob), "sample": sorted(t8)[:4]}
    dpool = np.memmap(pack, dtype=np.uint8, mode="r", offset=m.sections["dense"][0], shape=(m.sections["dense"][1],))
    mdpool = None
    mrows = {r[0]: r for r in mt_rows}
    mism, checked, missing = [], 0, []
    mdense = np.memmap(pack, dtype=np.uint8, mode="r", offset=m.sections["mtp/dense"][0], shape=(m.sections["mtp/dense"][1],)) if has_mtp else None
    for name, (rows, cols, srow, copy) in t8.items():
        r, buf = pool.get(name), dpool
        if r is not None:
            ok_kind, at, ln = r[2] == "4", int(r[5]), int(r[6])
        else:
            r, buf = mrows.get(name) or mrows.get(name.removeprefix("mtp.")) or mrows.get(name.removeprefix("mtp.layers.0.")), mdense
            if r is not None:
                ok_kind, at, ln = r[1] == "bf16", int(r[4]), int(r[5])
        if r is None or not ok_kind:
            missing.append(name)
            continue
        w = np.frombuffer(buf[at:at + ln].tobytes(), "<u2").reshape(rows, cols)
        checked += 1
        if H.quantize(w) != copy:
            mism.append(name)
    C.add("hc8_matches_own_bf16", "failed" if mism or missing else "passed", entries=len(t8), checked=checked,
          mismatches=mism[:20], unresolved_names=missing[:20],
          note="verifies hc8 == documented quantizer(BF16 matrix in the same pack); engine hc8_quant_kernel equality is GPU-side and unverified")
    rep["hc8"]["names_kinds"] = collections.Counter(re.sub(r"\d+", "N", n) for n in t8)
    # ---- source dependent checks
    if a.source:
        T = st_index(pathlib.Path(a.source))
        mtp_src = sorted(k for k in T if k.startswith("mtp."))
        fused = {"mtp.layers.0.mlp.experts.gate_up_proj", "mtp.layers.0.mlp.experts.down_proj"}
        norm = lambda k: k.removeprefix("mtp.").removeprefix("layers.0.")
        pack_names = {r[0] for r in mt_rows}
        miss = [k for k in mtp_src if k not in fused and norm(k) not in pack_names]
        rep["mtp"] = {"source_tensors": len(mtp_src), "pack_dense_rows": len(mt_rows), "pack_expert_bytes": m.sections["mtp/experts"][1] if has_mtp else 0,
                      "source_dtypes": sorted({T[k][1] for k in mtp_src}), "expert_format_recorded": (meta.get("mtp") or {}).get("expert_format"),
                      "expert_bits_per_weight": m.sections["mtp/experts"][1] * 8 / (NE * 3 * H_ * FF_) if has_mtp else None,
                      "pack_dense_formats": sorted({r[1] for r in mt_rows}), "unmatched_source_tensors": miss}
        C.add("mtp_complete", "skipped" if not mtp_src and not has_mtp else "failed" if miss or len(mt_rows) + len(fused) != len(mtp_src) else "passed",
              source=len(mtp_src), dense_rows=len(mt_rows), fused_expert_tensors=len(fused), unmatched=miss,
              note="MTP routed experts are re-quantized from BF16 to the engine's 2-bit Q2_0 (lossy; drafter only, the target model verifies)")
        # PLE mapping
        ple = [k for k in T if "ngram_embedding.shard_" in k]
        sc = [k for k in T if k.endswith("ngram_embedding.weight_scale")]
        fp8_ple = bool(ple and sc and all(T[k][1] == "F8_E4M3" for k in ple))
        rows_per = {T[k][2][0] for k in ple} or {0}
        if not fp8_ple:
            C.add("ple_mapping", "skipped", reason="source has no FP8 PLE shards with a scale")
            C.add("ple_rows_independent_recompute", "skipped", reason="source has no FP8 PLE shards")
        else:
            hv = meta["gguf_kv"]["qwen4exp.ple.head_vocab_sizes"]
            ho = meta["gguf_kv"]["qwen4exp.ple.head_offsets"]
            cfg = json.loads((pathlib.Path(a.source) / "config.json").read_text())["text_config"]
            pt = tens["per_layer_token_embd.weight"]
            evid = {"shards": len(ple), "rows_per_shard": sorted(rows_per), "rows_total": len(ple) * next(iter(rows_per)),
                    "sum_head_vocab_sizes": sum(hv), "head_offsets_cumulative": ho == [sum(hv[:i]) for i in range(len(hv))],
                    "pack_shape": pt["shape"], "config_ple_layer_ids_1_based": cfg["ple_layer_ids"],
                    "pack_ple_layers_0_based": meta["gguf_kv"]["qwen4exp.ple.layers"],
                    "source_tensor_layer_index": sorted({re.search(r"layers\.(\d+)\.ple", k).group(1) for k in ple}),
                    "scale_dtype": T[sc[0]][1], "scale_value": float(np.frombuffer(read_st(T[sc[0]])[0].tobytes(), "<f4")[0]),
                    "scale_recorded_in_pack": meta["conversions"]["tensors"][0]["scale"],
                    "source_head_arrays_match_gguf_kv": None}
            evid["pad_rows_beyond_last_head"] = evid["rows_total"] - sum(hv)
            ok = (evid["rows_total"] == pt["shape"][1] and 0 <= evid["pad_rows_beyond_last_head"] < cfg["make_ngram_vocab_size_divisible_by"]
                  and evid["head_offsets_cumulative"]
                  and [x - 1 for x in cfg["ple_layer_ids"]] == evid["pack_ple_layers_0_based"]
                  and [int(x) for x in evid["source_tensor_layer_index"]] == evid["pack_ple_layers_0_based"]
                  and evid["scale_value"] == evid["scale_recorded_in_pack"])
            hk = [k for k in T if k.endswith("ngram_heads_offsets") or k.endswith("ngram_heads_vocab_sizes")]
            for k in hk:
                arr = np.frombuffer(read_st(T[k])[0].tobytes(), "<i8").tolist()
                evid.setdefault("source_head_arrays", {})[k.rsplit(".", 1)[-1]] = arr == (ho if "offsets" in k else hv)
            ok = ok and all(evid.get("source_head_arrays", {}).values())
            C.add("ple_mapping", "passed" if ok else "failed", **evid)
            if a.ple_rows:
                import ml_dtypes
                rng = np.random.default_rng(20261204)
                nrow = sum(hv)
                idx = np.sort(rng.choice(nrow, size=a.ple_rows, replace=False))
                idx[:2] = [0, nrow - 1]
                shard_rows = next(iter(rows_per))
                gsec_off = m.sections["gguf"][0]
                base = gsec_off + pt["offset"]
                scale = np.float32(evid["scale_value"])
                row_b = pt["shape"][0] // 32 * 34
                f = open(pack, "rb")
                bad = []
                for r in idx:
                    s, rr = divmod(int(r), shard_rows)
                    t = T[[k for k in ple if k.endswith(f"shard_{s}.weight")][0]]
                    raw = read_st(t)[0]
                    x = np.asarray(raw[rr * pt["shape"][0]:(rr + 1) * pt["shape"][0]]).view(ml_dtypes.float8_e4m3fn).astype(np.float32) * scale
                    f.seek(base + int(r) * row_b)
                    if f.read(row_b) != q8_0_row(x):
                        bad.append(int(r))
                C.add("ple_rows_independent_recompute", "failed" if bad else "passed", sampled=len(idx), mismatching_rows=bad[:20],
                      row_order="rows are shard_0..shard_127 concatenated; head h starts at head_offsets[h]")
            else:
                C.add("ple_rows_independent_recompute", "skipped", reason="--ple-rows not given")
        # experts preservation
        if a.experts:
            ebase = m.sections["experts"][0]
            em = np.memmap(pack, dtype=np.uint8, mode="r", offset=ebase, shape=(m.sections["experts"][1],))
            nl, ne = len(lay), NE
            blob_b = lay[0][4]
            n_bad, n_ok = [], 0
            roles = ("gate_proj", "up_proj", "down_proj")
            for l, _, _, off, bb in lay:
                for e in range(ne):
                    blob = em[off + e * bb: off + (e + 1) * bb]
                    rl, tail = decode_pack_expert(blob, H_, FF_)
                    p = f"model.language_model.layers.{l}.mlp.experts.{e}."
                    for ri, role in enumerate(roles):
                        wc, _, wshape = read_st(T[p + role + ".weight"])
                        ws, _, _ = read_st(T[p + role + ".weight_scale"])
                        s2 = np.frombuffer(read_st(T[p + role + ".weight_scale_2"])[0].tobytes(), "<f4")[0]
                        codes, scales = rl[ri]
                        if not (np.array_equal(np.asarray(wc).reshape(codes.shape), codes)
                                and np.array_equal(np.asarray(ws).reshape(scales.shape), scales)
                                and tail[ri].tobytes() == s2.tobytes()):
                            n_bad.append((l, e, role))
                        else:
                            n_ok += 1
                    if tail[3] != 0:
                        n_bad.append((l, e, "tail_pad"))
            C.add("routed_experts_preserved_bit_exact", "failed" if n_bad else "passed", expert_matrices_compared=n_ok + len(n_bad),
                  identical=n_ok, mismatches=n_bad[:20],
                  compared="E2M1 code nibbles (after inverting the 64-value block layout), UE4M3 block-scale bytes, FP32 weight_scale_2; all 40 layers x 256 experts x 3 roles",
                  rtn_requantization="none: nothing is recomputed from dequantized values")
        else:
            C.add("routed_experts_preserved_bit_exact", "skipped", reason="--experts not given")
    rep["section_summary_gib"] = {n: round(s / 2**30, 4) for n, (o, s, h) in m.sections.items()}
    json.dump(rep, open(a.out_json, "w"), indent=1, default=lambda o: dict(o) if isinstance(o, collections.Counter) else str(o))
    for k, v in C.items():
        print(f"{v['status']:8} {k}")
    return 1 if any(v["status"] == "failed" for v in C.values()) else 0


def open_pool_size(m):
    for l in m.read("dense.index").decode().splitlines()[:2]:
        mm = re.search(r"pool (\d+)", l)
        if mm:
            return mm.group(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
