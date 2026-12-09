#!/usr/bin/env python3
"""Build the FEAT-002 attribution variants (results/r0mkv/variants-plan.md) by section splicing with the upstream model_file.ModelWriter.
No new converter. R0 and R0M-KV are only read. Output packs go to --out-dir (never R0's directory).
  build_variants.py --r0 R0.basalt --kv R0MKV.basalt --out-dir DIR [--only V1,V2,V3,V4]
  build_variants.py --selftest        (tiny synthetic packs, checks section tables and byte equality)
Variants (one factor at a time from R0, all other sections byte-identical to R0, meta = R0's):
  V1 r0+dense_i8   add `dense_i8` from R0M-KV
  V2 r0+hc_fp8     replace `hc8` by `hc_fp8` from R0M-KV
  V3 r0+head_i8    add `head_i8` from R0M-KV
  V4 r0+ple_iq4nl  replace `gguf` (Q8_0 PLE + embedding) by R0M-KV's `gguf` (IQ4_NL PLE)
meta: R0's meta with the donor's description of the added representation (meta[dense_i8|hc_fp8|head_i8] from R0M-KV), without
which the engine ignores the section (first build, 15:21 session m2: V1 booted on Q6_K dense, V2 refused). V2 keeps `hc8` next to `hc_fp8` and unlists the HC tensors from dense.index (v2 refused: "hc_fp8: ... is in the dense pool too").
V4's gguf = R0's gguf up to the PLE tensor + R0M-KV's IQ4_NL PLE bytes, and meta.tensors / meta.conversions for that tensor from R0M-KV.
Writes OUT/<name>.sections.json (name, offset, bytes, sha256) next to each pack."""
import argparse, json, os, pathlib, sys, tempfile
sys.path.insert(0, "/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/tools")
from model_file import ModelFile, ModelWriter
SPECS = {
    "V1": dict(name="r0+dense_i8.v2", add={"dense_i8": "dense_i8"}, meta_keys=["dense_i8"]),
    "V2": dict(name="r0+hc_fp8.v3", add={"hc_fp8": "hc_fp8"}, meta_keys=["hc_fp8"], drop_index_for="hc_fp8"),
    "V3": dict(name="r0+head_i8.v2", add={"head_i8": "head_i8"}, meta_keys=["head_i8"]),
    "V4": dict(name="r0+ple_iq4nl.v2", ple=True),
    "V13": dict(name="r0+dense_i8+head_i8", add={"dense_i8": "dense_i8", "head_i8": "head_i8"}, meta_keys=["dense_i8", "head_i8"]),   # ASCEND-02 interaction pair: the two largest single effects
}
PLE = "per_layer_token_embd.weight"
def _chunks(parts, chunk=64 << 20):
    for path, off, size in parts:
        with open(path, "rb") as f:
            f.seek(off); left = size
            while left > 0:
                b = f.read(min(chunk, left))
                if not b: raise IOError(f"{path}: short read")
                left -= len(b); yield b
def build(r0, kv, out, spec):
    base, donor = ModelFile(r0), ModelFile(kv)
    meta, dmeta = json.loads(base.read("meta")), json.loads(donor.read("meta"))
    for k in spec.get("meta_keys", []): meta[k] = dmeta[k]
    gguf_parts = None
    if spec.get("ple"):
        t_r0, t_kv = meta["tensors"][PLE], dmeta["tensors"][PLE]
        goff, gsz = base.section("gguf"); assert t_r0["offset"] + t_r0["bytes"] == gsz, "PLE is not the last gguf tensor"
        koff, _ = donor.section("gguf")
        gguf_parts = [(r0, goff, t_r0["offset"]), (kv, koff + t_kv["offset"], t_kv["bytes"])]
        meta["tensors"][PLE] = dict(t_kv, offset=t_r0["offset"])
        conv = [c for c in dmeta["conversions"]["tensors"] if c.get("name") == PLE]
        meta["conversions"]["tensors"] = [c for c in meta["conversions"]["tensors"] if c.get("name") != PLE] + conv
    index = None
    if spec.get("drop_index_for"):   # the engine refuses a tensor held both in the dense pool and in hc_fp8: unlist it from dense.index (pool bytes unchanged)
        drop = set(dmeta[spec["drop_index_for"]]["tensors"])
        lines = base.read("dense.index").decode().splitlines(); body = [l for l in lines if not l.startswith("#") and l.split()[0] not in drop]
        head = [l if not l.startswith("# align") else " ".join(l.split()[:-1] + [str(len(body))]) for l in lines if l.startswith("#")]
        index = ("\n".join(head + body) + "\n").encode()
    w = ModelWriter(out, exclusive=True)
    try:
        for name in base.names():
            if name == "dense.index" and index is not None: w.add_bytes(name, index)
            elif name == "meta": w.add_bytes("meta", json.dumps(meta).encode())
            elif name == "gguf" and gguf_parts: w.add_chunks("gguf", _chunks(gguf_parts))
            else:
                off, size = base.section(name); w.add_file(name, r0, off, size)
        for new, src in spec.get("add", {}).items():
            off, size = donor.section(src); w.add_file(new, kv, off, size)
    except BaseException:
        w.f.close(); os.unlink(out); raise
    w.close()
    m = ModelFile(out)
    table = {n: dict(offset=m.section(n)[0], bytes=m.section(n)[1], sha256=m.sections[n][2].hex()) for n in m.names()}
    pathlib.Path(out + ".sections.json").write_text(json.dumps(table, indent=1))
    for n in base.names():
        if n in ("meta",) or (n == "gguf" and gguf_parts) or (n == "dense.index" and index is not None): continue
        assert m.sections[n][2] == base.sections[n][2] and m.section(n)[1] == base.section(n)[1], n
    return table
def selftest():
    d = pathlib.Path(tempfile.mkdtemp())
    def mk(p, secs):
        w = ModelWriter(str(p))
        for k, v in secs.items(): w.add_bytes(k, v)
        w.close()
    m0 = {"tensors": {"a": {"offset": 0, "bytes": 8, "type": "Q6_K"}, PLE: {"offset": 8, "bytes": 16, "type": "Q8_0"}}, "conversions": {"tensors": [{"name": PLE, "dst_type": "Q8_0"}]}}
    m1 = {"tensors": {PLE: {"offset": 4, "bytes": 6, "type": "IQ4_NL"}}, "conversions": {"tensors": [{"name": PLE, "dst_type": "IQ4_NL"}]},
          "dense_i8": {"x": 1}, "hc_fp8": {"y": 2, "tensors": {"hcA": {}}}, "head_i8": {"z": 3}}
    mk(d / "r0", {"dense": b"D0", "dense.index": b"# dense index v3\n# align 64 pool 2 tensors 2\nhcA 0\nb 1\n", "hc8": b"H8", "gguf": b"AAAAAAAA" + b"Q" * 16, "meta": json.dumps(m0).encode()})
    mk(d / "kv", {"dense_i8": b"I8", "hc_fp8": b"HF", "head_i8": b"HD", "gguf": b"EEEE" + b"N" * 6, "meta": json.dumps(m1).encode()})
    for k, spec in SPECS.items():
        build(str(d / "r0"), str(d / "kv"), str(d / f"{k}.basalt"), spec)
        m = ModelFile(str(d / f"{k}.basalt")); assert all(m.verify(n) for n in m.names()), k
    v4 = ModelFile(str(d / "V4.basalt")); mt = json.loads(v4.read("meta"))
    assert v4.read("gguf") == b"AAAAAAAA" + b"N" * 6 and mt["tensors"][PLE] == {"offset": 8, "bytes": 6, "type": "IQ4_NL"}
    assert mt["conversions"]["tensors"][-1]["dst_type"] == "IQ4_NL" and mt["tensors"]["a"]["type"] == "Q6_K"
    v2 = ModelFile(str(d / "V2.basalt")); assert "hc8" in v2.names() and v2.read("hc_fp8") == b"HF" and json.loads(v2.read("meta"))["hc_fp8"]["y"] == 2
    assert v2.read("dense.index") == b"# dense index v3\n# align 64 pool 2 tensors 1\nb 1\n", v2.read("dense.index")
    assert json.loads(ModelFile(str(d / "V1.basalt")).read("meta"))["dense_i8"] == {"x": 1}
    print("selftest ok", d)
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--r0"); ap.add_argument("--kv"); ap.add_argument("--out-dir"); ap.add_argument("--only"); ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest: selftest(); sys.exit(0)
    os.makedirs(a.out_dir, exist_ok=True)
    assert os.path.realpath(a.out_dir) != os.path.realpath(os.path.dirname(a.r0)), "never write next to R0"
    for k in (a.only.split(",") if a.only else SPECS):
        out = os.path.join(a.out_dir, SPECS[k]["name"] + ".basalt")
        if os.path.exists(out): print(k, "exists, skipped"); continue
        t = build(a.r0, a.kv, out, SPECS[k]); print(k, out, os.path.getsize(out), "bytes", len(t), "sections")
