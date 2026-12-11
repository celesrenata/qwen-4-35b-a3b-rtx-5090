#!/usr/bin/env python3
"""CROWN CR-03: the indexer's B/cell per representation from the row-bytes formula (qsa_key_format.hpp's qsa_key_row_bytes and
B/cell = layers * row_bytes / 4 + 10), cross-checked against tools/leviathan/data_gpu_model.json (fp32 1290, e4m3 330) and against the
engine's own startup line `indexer-repr NAME: pooled key row N B (FP32 512 B)` when run directories are given.
  cr03_memory.py [--row-bytes-header PATH] [--measured DIR ...] [--out FILE]
Exit 1 when the formula disagrees with the model file, with the header's row sizes, or with a measured engine line."""
import argparse, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr03_arms as arms
HERE = pathlib.Path(__file__).resolve().parent
MODEL = HERE.parent / "leviathan" / "data_gpu_model.json"
HEADER = pathlib.Path("/tmp/wt-crown-idx/include/basalt/models/qwen4exp/kernels/qsa_key_format.hpp")
def header_rows(path):
    """the static_assert'ed row sizes of the header: `qsa_key_row_bytes(QsaKeyFmt::NAME, 128) == N`"""
    got = {}
    for name, n in re.findall(r"qsa_key_row_bytes\(QsaKeyFmt::(\w+), 128\) == (\d+)", pathlib.Path(path).read_text()):
        got[{"f32": "fp32"}.get(name.lower(), name.lower())] = int(n)
    return got
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--row-bytes-header", default=str(HEADER)); ap.add_argument("--measured", nargs="*", default=[]); ap.add_argument("--out")
    a = ap.parse_args()
    bad = []
    model = json.load(open(MODEL))["indexer_bytes_per_cell"]
    table = {}
    for n in arms.ROW_BYTES:
        table[n] = {"row_bytes": arms.ROW_BYTES[n], "bytes_per_cell": arms.bytes_per_cell(n), "vs_fp32": round(arms.bytes_per_cell(n) / arms.bytes_per_cell("fp32"), 4)}
    if table["fp32"]["bytes_per_cell"] != model["fp32"] or table["e4m3"]["bytes_per_cell"] != model["fp8"]:
        bad.append(f"formula fp32 {table['fp32']['bytes_per_cell']} / e4m3 {table['e4m3']['bytes_per_cell']} != data_gpu_model.json {model}")
    if pathlib.Path(a.row_bytes_header).exists():
        h = header_rows(a.row_bytes_header)
        for n, rb in arms.ROW_BYTES.items():
            if h.get(n) != rb:
                bad.append(f"{n}: header row bytes {h.get(n)} != table {rb}")
    measured = {}
    for d in a.measured:
        for f in pathlib.Path(d).rglob("server.out"):
            for l in open(f, errors="replace"):
                m = re.search(r"indexer-repr (\w+): pooled key row (\d+) B \(FP32 (\d+) B\), (\d+) scale", l)
                if m:
                    name, rb = m.group(1), int(m.group(2))
                    measured.setdefault(name, set()).add(rb)
                    if arms.ROW_BYTES.get(name) != rb:
                        bad.append(f"{f}: engine says {name} row {rb} B, formula {arms.ROW_BYTES.get(name)}")
    res = {"layers": arms.LAYERS, "table": table, "model_file": model, "measured_row_bytes": {k: sorted(v) for k, v in measured.items()}, "problems": bad}
    print(f"{'repr':8} {'row B':>6} {'B/cell':>7} {'vs fp32':>8}")
    for n, t in table.items():
        print(f"{n:8} {t['row_bytes']:6d} {t['bytes_per_cell']:7d} {t['vs_fp32']:8.3f}")
    print("model file: fp32 %d e4m3 %d; formula agrees: %s" % (model["fp32"], model["fp8"], not bad))
    for b in bad:
        print("PROBLEM:", b, file=sys.stderr)
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, indent=1))
    return 1 if bad else 0
if __name__ == "__main__":
    sys.exit(main())
