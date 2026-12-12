#!/usr/bin/env python3
"""CR11: verify a DFlash2-grafted pack against its base (R0-dense-q8) and its drafter source (R0M-KV). Prints a JSON report, exits 1 unless ok.

  cr11_verify_pack.py --pack NEW --base R0-dense-q8.basalt --drafter-pack R0M-KV.basalt --tools basalt/tools [--out report.json]
Checks: a input sha256; b every section but meta/dflash2 equal (offset, size, table hash, and a streamed content hash) and every meta.tensors
entry equal with a per-tensor sha256 over both files; c dflash2 section and meta.dflash2 equal the drafter pack's, architecture fields;
d tokenizer and width fields equal across the three; e ModelFile.verify for every section; f the base's mtp sections still present and equal.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cr11_dflash2_graft import BASE_SHA256, DRAFTER_PACK_SHA256, load_tools, sha256_file  # noqa: E402

CHUNK = 16 << 20
ARCH = {"layers": 5, "block": 8, "heads": 16, "kv_heads": 2, "head_dim": 128, "ff": 6144, "rank": 256, "top_k": 16, "window": 2048,
        "causal": True, "mask_token_id": 248077, "target_layers": [19, 23, 27, 31, 35]}
DFLASH2_BYTES = 549472768
DFLASH2_TENSORS = 81
KV_EQ = ("qwen4exp.embedding_length", "qwen4exp.block_count", "tokenizer.ggml.tokens", "tokenizer.ggml.merges", "tokenizer.ggml.token_type",
         "tokenizer.ggml.eos_token_id", "tokenizer.ggml.padding_token_id", "tokenizer.ggml.bos_token_id", "tokenizer.ggml.add_bos_token",
         "tokenizer.ggml.model", "tokenizer.ggml.pre", "tokenizer.chat_protocol", "qwen4exp.ple.eos_token_id", "qwen4exp.ple.image_token_id")


def range_hash(path: str, off: int, size: int) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        f.seek(off)
        left = size
        while left:
            b = f.read(min(CHUNK, left))
            if not b:
                raise ValueError(f"{path}: short read at {off}+{size}")
            h.update(b)
            left -= len(b)
    return h.hexdigest()


def verify(pack: str, base: str, drafter_pack: str, tools: str, *, base_sha256: str = BASE_SHA256, drafter_sha256: str = DRAFTER_PACK_SHA256,
           dflash2_bytes: int = DFLASH2_BYTES, dflash2_tensors: int = DFLASH2_TENSORS, arch: dict | None = None, tensor_pass: bool = True,
           pack_sha256: str | None = None) -> dict:
    mf = load_tools(tools)
    arch = ARCH if arch is None else arch
    checks: dict[str, dict] = {}

    def rec(name, ok, **detail):
        checks[name] = {"ok": bool(ok), **detail}

    # a: inputs unchanged
    gb, gd = sha256_file(base), sha256_file(drafter_pack)
    rec("a_inputs_sha256", gb == base_sha256 and gd == drafter_sha256, base=gb, base_expected=base_sha256, drafter_pack=gd, drafter_expected=drafter_sha256)

    N, B, D = mf.ModelFile(pack), mf.ModelFile(base), mf.ModelFile(drafter_pack)
    nm, bm, dm = (json.loads(x.read("meta")) for x in (N, B, D))

    # b: target sections and tensors byte-identical
    skip = {"meta", "dflash2"}
    secs = {}
    for k, v in B.sections.items():
        if k in skip:
            continue
        secs[k] = {"base": [v[0], v[1], v[2].hex()], "new": ([*N.sections[k][:2], N.sections[k][2].hex()] if k in N.sections else None)}
    sec_ok = all(s["new"] == s["base"] for s in secs.values()) and set(N.names()) == set(B.names()) | {"dflash2"}
    rec("b_sections_table", sec_ok, names_new=N.names(), names_base=B.names(),
        mismatched=[k for k, s in secs.items() if s["new"] != s["base"]])
    sec_content = {}
    if tensor_pass:
        for k, v in B.sections.items():
            if k in skip:
                continue
            sec_content[k] = range_hash(pack, *N.sections[k][:2]) == v[2].hex() if k in N.sections else False
        rec("b_sections_content", all(sec_content.values()), bad=[k for k, ok in sec_content.items() if not ok], n=len(sec_content))
    tens_eq = nm.get("tensors") == bm.get("tensors")
    n_bad = []
    if tensor_pass and tens_eq and "gguf" in N.sections and "gguf" in B.sections:
        goff_n, goff_b = N.section("gguf")[0], B.section("gguf")[0]
        gsize = B.section("gguf")[1]
        for name, t in bm["tensors"].items():
            if t["offset"] + t["bytes"] > gsize:
                n_bad.append(f"{name}: outside gguf section")
                continue
            if range_hash(pack, goff_n + t["offset"], t["bytes"]) != range_hash(base, goff_b + t["offset"], t["bytes"]):
                n_bad.append(name)
    rec("b_tensors", tens_eq and not n_bad, n_tensors=len(bm.get("tensors", {})), meta_tensors_equal=tens_eq, per_tensor_pass=bool(tensor_pass), bad=n_bad[:20])
    other_eq = {k for k in set(nm) | set(bm) if k not in ("dflash2", "sources") and nm.get(k) != bm.get(k)}
    rec("b_meta_other_keys_equal", not other_eq and nm.get("sources", [])[:len(bm.get("sources", []))] == bm.get("sources", []), differing=sorted(other_eq))

    # c: the drafter
    nd, dd = nm.get("dflash2"), dm.get("dflash2")
    sec_eq = "dflash2" in N.sections and N.sections["dflash2"][1:] == D.sections["dflash2"][1:] and N.section("dflash2")[1] == dflash2_bytes   # offsets differ between packs
    if tensor_pass and "dflash2" in N.sections:
        sec_eq = sec_eq and range_hash(pack, *N.section("dflash2")) == D.sections["dflash2"][2].hex()
    rec("c_dflash2_section", sec_eq, sha256=N.sections["dflash2"][2].hex() if "dflash2" in N.sections else None, bytes=N.section("dflash2")[1] if "dflash2" in N.sections else None)
    arch_bad = {k: (nd or {}).get(k) for k, v in arch.items() if (nd or {}).get(k) != v}
    n_t = len((nd or {}).get("tensors", {}))
    vocab = len(nm["gguf_kv"]["tokenizer.ggml.tokens"])
    book_bad = [k for k, t in (nd or {}).get("tensors", {}).items() if k.startswith("candidate_selector.") and "codebook" in k and t["shape"][0] != vocab]
    rec("c_meta_dflash2", nd is not None and nd == dd and not arch_bad and n_t == dflash2_tensors and not book_bad,
        equals_drafter_pack=nd == dd, arch_mismatch=arch_bad, n_tensors=n_t, codebook_vocab_mismatch=book_bad, bytes=(nd or {}).get("bytes"))

    # d: tokenizer, widths
    kn, kb, kd = nm["gguf_kv"], bm["gguf_kv"], dm["gguf_kv"]
    kv_bad = [k for k in KV_EQ if not (kn.get(k) == kb.get(k) == kd.get(k))]
    toks = [len(x["gguf_kv"]["tokenizer.ggml.tokens"]) for x in (nm, bm, dm)]
    tok_secs = [k for k in B.names() if k.startswith("tokenizer/")]
    tok_sec_bad = [k for k in tok_secs if N.sections.get(k) != B.sections[k] or (k in D.sections and D.sections[k] != B.sections[k])]
    rec("d_vocab_tokenizer", not kv_bad and len(set(toks)) == 1 and not tok_sec_bad, differing_kv=kv_bad, vocab_sizes=toks, tokenizer_sections_differing=tok_sec_bad)

    # e: every section verifies
    ver = {k: N.verify(k) for k in N.names()}
    rec("e_modelfile_verify", all(ver.values()), sections=len(ver), bad=[k for k, ok in ver.items() if not ok])

    # f: mtp unchanged
    mtp = [k for k in B.names() if k == "mtp" or k.startswith("mtp/")]
    rec("f_mtp", bool(mtp) and all(N.sections.get(k) == B.sections[k] for k in mtp) and nm.get("mtp") == bm.get("mtp"), sections=mtp)

    out = {"tool": "cr11_verify_pack", "pack": os.path.abspath(pack), "pack_sha256": pack_sha256, "base": os.path.abspath(base),
           "drafter_pack": os.path.abspath(drafter_pack), "pack_size": os.path.getsize(pack), "checks": checks,
           "ok": all(c["ok"] for c in checks.values())}
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pack", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--drafter-pack", required=True)
    ap.add_argument("--tools", required=True)
    ap.add_argument("--out")
    ap.add_argument("--pack-sha256", help="record the new pack's sha256 (not computed here)")
    ap.add_argument("--base-sha256", default=BASE_SHA256)
    ap.add_argument("--drafter-sha256", default=DRAFTER_PACK_SHA256)
    ap.add_argument("--no-tensor-pass", action="store_true", help="skip the content hash passes (header comparisons only)")
    a = ap.parse_args(argv)
    r = verify(a.pack, a.base, a.drafter_pack, a.tools, base_sha256=a.base_sha256, drafter_sha256=a.drafter_sha256,
               tensor_pass=not a.no_tensor_pass, pack_sha256=a.pack_sha256)
    s = json.dumps(r, indent=1)
    print(s)
    for k, c in r["checks"].items():
        print(f"{k}: ok {str(c['ok']).lower()}", file=sys.stderr)
    print(f"ok {str(r['ok']).lower()}", file=sys.stderr)
    if a.out:
        with open(a.out, "w") as f:
            f.write(s + "\n")
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
