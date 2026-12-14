#!/usr/bin/env python3
"""PHOENIX tranche II P0: selective QSA restoration pack writer.

BASE (R0M-KV, every dense projection only as dense_i8 int8 rows) -> OUT with the named QSA attention projections
(attn_q/k/v/output of the QSA layers) as native Q8_0 blocks rounded once from the original BF16 checkpoint, appended
to the gguf section after its existing bytes (which keep their offsets), and removed from meta.dense_i8.tensors so the
engine reads the Q8_0 blocks. The dense_i8 section's bytes stay as they are (the engine loads only the listed tensors);
every other section is copied byte for byte and checked by SHA-256. meta.restored records what was done.

Runs on esnixi with the basalt-tools-acc converter on sys.path:
  python3 qsa_restore_pack.py --base PACK --checkpoint R0-HF --out OUT [--layers 3,7,...] [--workers 8]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import sys
import time
from pathlib import Path

CONV = "/var/lib/foxfire/crown/basalt-tools-acc/tools/convert"
sys.path.insert(0, CONV)
import checkpoint as C  # noqa: E402
import model_sections as S  # noqa: E402
from convert import Job, die  # noqa: E402
from model_file import TENSOR_ALIGN, ModelFile, Stream  # noqa: E402

PROJ = ("attn_q.weight", "attn_k.weight", "attn_v.weight", "attn_output.weight")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--layers", default="", help="comma list of QSA layers (default: every layer with attn_q in dense_i8)")
    ap.add_argument("--workers", type=int, default=8)
    a = ap.parse_args()
    src, out = Path(a.base), Path(a.out)
    if out.exists():
        die(f"{out} exists")
    base = ModelFile(str(src))
    meta = json.loads(base.read("meta"))
    if (meta.get("gguf_kv") or {}).get("general.architecture") != "qwen4exp":
        die(f"{src} is no qwen4exp pack")
    di8 = meta.get("dense_i8") or {}
    i8t = di8.get("tensors") or {}
    if not i8t:
        die(f"{src} has no dense_i8 tensors")
    tens = meta["tensors"]
    if a.layers:
        layers = [int(x) for x in a.layers.split(",")]
    else:
        layers = sorted(int(n.split(".")[1]) for n in i8t if n.startswith("blk.") and n.endswith(".attn_q.weight"))
    names = [f"blk.{l}.{p}" for l in layers for p in PROJ]
    for n in names:
        if n not in i8t:
            die(f"{n} is not in {src}'s dense_i8 table")
        if n in tens:
            die(f"{n} already has GGUF blocks in {src}")
    idx = base.read("dense.index").decode("utf-8")
    idx_rows = {l.split()[0]: l.split() for l in idx.splitlines() if l and not l.startswith("#")}
    ck = C.Checkpoint(a.checkpoint)
    dense_src = C.CheckpointDense(ck, q6k=True)
    record = {}
    for n in names:
        t = dense_src.tensors.get(n)
        if t is None:
            die(f"{n}: {a.checkpoint} has no such tensor")
        if dense_src.sources[n] != "bf16":
            die(f"{n}: the checkpoint stores it as {dense_src.sources[n]}; only a BF16 source is restored")
        rec = i8t[n]
        if list(t.ne) != [rec["in"], rec["out"]]:
            die(f"{n}: dense_i8 has [{rec['in']}, {rec['out']}], the checkpoint {list(t.ne)}")
        row = idx_rows.get(n)
        if row is None or row[9] != "8":
            die(f"{n}: the dense index does not list it as a Q8_0 projection ({row})")
        if t.ne[0] % 32:
            die(f"{n}: rows of {t.ne[0]} values cannot be Q8_0")
        t.type_name, t.type_id = "Q8_0", C.TYPE_ID["Q8_0"]
        record[n] = {"repr": "q8_0", "source": "bf16", "from": t.src, "from_type": "dense_i8 int8 rows"}
    g_off, g_size = base.section("gguf")
    if any(t["offset"] + t["bytes"] > g_size for t in tens.values()):
        die(f"{src}: meta.tensors runs past the gguf section")
    partial, w = S.stage_pack(out)
    job = Job(w)
    ok = False
    try:
        with multiprocessing.Pool(a.workers) as pool:
            print("writing sections:", flush=True)
            offs = None
            for sec in base.names():
                if sec == "meta":
                    continue
                off, size = base.section(sec)
                if sec != "gguf":
                    job.file(sec, src, off, size)
                    if w.entries[-1][3] != base.sections[sec][2]:
                        die(f"section {sec}: the copy's SHA-256 differs from {src}'s")
                    continue
                t0 = time.time()
                parts = [(str(src), g_off, g_size)]
                for n in names:
                    t = dense_src.tensors[n]
                    parts.append(Stream(t.expected_bytes(), dense_src.chunks(n, pool)))
                offs = w.add_parts("gguf", parts, TENSOR_ALIGN)
                job._report("gguf", w.entries[-1][2], time.time() - t0)
            if offs is None or offs[0] != 0:
                die("the gguf section was not rewritten from offset 0")
        for n, o in zip(names, offs[1:]):
            t = dense_src.tensors[n]
            tens[n] = {"bytes": t.expected_bytes(), "offset": o, "shape": list(t.ne), "type": "Q8_0", "type_id": t.type_id}
        meta["dense_i8"]["tensors"] = {k: v for k, v in i8t.items() if k not in set(names)}
        meta["restored"] = {"spec": "phoenix2-qsa-q8_0", "checkpoint": Path(a.checkpoint).name,
                            "base": src.name, "layers": layers, "tensors": record,
                            "note": "dense_i8 section bytes unchanged; these names left meta.dense_i8.tensors"}
        job.bytes("meta", json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
        w.close()
        ok = True
    except S.ConvertError as e:
        die(str(e))
    finally:
        if not ok:
            try:
                w.f.close()
            except OSError:
                pass
            partial.unlink(missing_ok=True)
    S.publish_pack(partial, out, False)
    print(f"done: {len(names)} tensors restored, {out.stat().st_size / (1 << 30):.3f} GiB -> {out}")


if __name__ == "__main__":
    main()
