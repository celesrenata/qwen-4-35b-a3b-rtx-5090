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
Writes OUT/<name>.sections.json (name, offset, bytes, sha256) next to each pack."""
import argparse, json, os, pathlib, sys, tempfile
sys.path.insert(0, "/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/tools")
from model_file import ModelFile, ModelWriter
SPECS = {
    "V1": dict(name="r0+dense_i8", add={"dense_i8": "dense_i8"}),
    "V2": dict(name="r0+hc_fp8", replace={"hc8": "hc_fp8"}),
    "V3": dict(name="r0+head_i8", add={"head_i8": "head_i8"}),
    "V4": dict(name="r0+ple_iq4nl", replace={"gguf": "gguf"}),
}
def build(r0, kv, out, spec):
    base, donor = ModelFile(r0), ModelFile(kv)
    w = ModelWriter(out, exclusive=True)
    try:
        for name in base.names():
            if name in spec.get("replace", {}):
                src = spec["replace"][name]; off, size = donor.section(src); w.add_file(src, kv, off, size)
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
    # equality of every section that came from the base against the base table
    for n in base.names():
        if n in spec.get("replace", {}): continue
        assert m.sections[n][2] == base.sections[n][2] and m.section(n)[1] == base.section(n)[1], n
    return table
def selftest():
    d = pathlib.Path(tempfile.mkdtemp())
    def mk(p, secs):
        w = ModelWriter(str(p))
        for k, v in secs.items(): w.add_bytes(k, v)
        w.close()
    mk(d / "r0", {"dense": b"D0" * 100, "hc8": b"H8" * 50, "gguf": b"G0" * 300, "meta": b"{}"})
    mk(d / "kv", {"dense": b"D1", "dense_i8": b"I8" * 70, "hc_fp8": b"HF" * 40, "head_i8": b"HD" * 30, "gguf": b"G1" * 100, "meta": b"{x}"})
    for k, spec in SPECS.items():
        t = build(str(d / "r0"), str(d / "kv"), str(d / f"{k}.basalt"), spec)
        m = ModelFile(str(d / f"{k}.basalt"))
        assert all(m.verify(n) for n in m.names()), k
        for n in spec.get("add", {}): assert m.read(n) == ModelFile(str(d / "kv")).read(spec["add"][n])
        for n, s in spec.get("replace", {}).items(): assert m.read(s) == ModelFile(str(d / "kv")).read(s) and n not in m.names() or n == s
    assert ModelFile(str(d / "V4.basalt")).read("gguf") == b"G1" * 100 and ModelFile(str(d / "V1.basalt")).read("dense") == b"D0" * 100
    assert "hc8" not in ModelFile(str(d / "V2.basalt")).names() and "hc_fp8" in ModelFile(str(d / "V2.basalt")).names()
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
