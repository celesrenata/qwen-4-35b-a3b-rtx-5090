#!/usr/bin/env python3
"""FIREBREAK decode-path logits comparison (CPU; reads files, runs nothing). Directive section 3: a limited, targeted check of the decode-only fused GDN mid-layer
`mkmid_a3b::k_mid` (and of any other pair of runs), judged on target-distribution fidelity and not on bitwise equality.
Input: two `--diag-logits` files from the generate adapter (adapter.cpp: float32 [rows][n_vocab], one row per decoded token, n_vocab 248320 for Qwen4). Rows are compared in
order up to the first row whose chosen token (the argmax of file A) differs from file B's; rows after a divergence follow different contexts and are not comparable.
Per row: NLL of the common token under each file, |dNLL|, KL(A||B) over the whole vocabulary, max |d logit|, and whether the top-1 agrees. The divergence row, when there is
one, reports each file's top-2 logit margin: a tiny margin is a near tie, a large one is a real change. Verdict from the lines of agreement_parse.py: max |dNLL| below
0.05 nats is numerical noise, below 1.0 SUSPECT, otherwise CORRUPTION. Exit: 0 compared, 1 unreadable or mismatched file, 3 verdict CORRUPTION.
  logits_compare.py compare A.bin B.bin [--n-vocab 248320] [--out FILE]
  logits_compare.py dispatch TRACE.sqlite [--name mkmid_a3b::k_mid]     launches of a kernel in an Nsight Systems export: the proof that a path ran (runtime dispatch)
Dispatch matters here: k_mid is documented as bitwise equal to the kernels it replaces, so identical logits with the path on and off prove nothing unless the trace shows
the kernel launched in the "on" run and not in the "off" run."""
from __future__ import annotations
import argparse
import json
import pathlib
import sqlite3
import sys
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import agreement_parse as ap  # noqa: E402
N_VOCAB = 248320
def open_rows(path, n_vocab: int = N_VOCAB) -> np.ndarray:
    p = pathlib.Path(path)
    size = p.stat().st_size
    row_bytes = 4 * n_vocab
    if size == 0 or size % row_bytes:
        raise ValueError(f"{p}: {size} bytes is not a whole number of float32 rows of {n_vocab}")
    return np.memmap(p, dtype=np.float32, mode="r", shape=(size // row_bytes, n_vocab))
def log_softmax(row: np.ndarray) -> np.ndarray:
    x = row.astype(np.float64)
    m = x.max()
    return x - (m + np.log(np.exp(x - m).sum()))
def margin(row: np.ndarray) -> float:
    top2 = np.partition(row, -2)[-2:]
    return float(top2[1] - top2[0])
def compare_arrays(a: np.ndarray, b: np.ndarray) -> dict:
    n = min(len(a), len(b))
    rows, divergence = [], None
    for i in range(n):
        ta, tb = int(np.argmax(a[i])), int(np.argmax(b[i]))
        if ta != tb:
            divergence = {"row": i, "token_a": ta, "token_b": tb, "margin_a": margin(a[i]), "margin_b": margin(b[i]),
                          "nll_a_of_b_token": float(-log_softmax(a[i])[tb]), "nll_b_of_a_token": float(-log_softmax(b[i])[ta])}
            break
        la, lb = log_softmax(a[i]), log_softmax(b[i])
        pa = np.exp(la)
        rows.append({"row": i, "token": ta, "nll_a": float(-la[ta]), "nll_b": float(-lb[ta]), "abs_dnll": float(abs(la[ta] - lb[ta])),
                     "kl_a_b": float((pa * (la - lb)).sum()), "max_abs_dlogit": float(np.abs(a[i].astype(np.float64) - b[i].astype(np.float64)).max())})
    dn = [r["abs_dnll"] for r in rows]
    out = {"rows_a": len(a), "rows_b": len(b), "rows_compared": len(rows), "rows_identical": sum(1 for r in rows if r["max_abs_dlogit"] == 0.0),
           "divergence": divergence,
           "max_abs_dnll": max(dn) if dn else None, "mean_abs_dnll": float(np.mean(dn)) if dn else None,
           "max_at_row": rows[int(np.argmax(dn))]["row"] if dn else None,
           "kl_mean": float(np.mean([r["kl_a_b"] for r in rows])) if rows else None, "kl_max": max((r["kl_a_b"] for r in rows), default=None),
           "max_abs_dlogit": max((r["max_abs_dlogit"] for r in rows), default=None),
           "noise_nats": ap.NOISE_NATS, "corruption_nats": ap.CORRUPTION_NATS, "per_row": rows}
    out["verdict"] = ap.verdict(out["max_abs_dnll"]) if dn else "NO COMMON ROW"
    if divergence is not None:
        m = min(divergence["margin_a"], divergence["margin_b"])
        out["divergence"]["near_tie"] = bool(m < ap.NOISE_NATS * 4)
        out["divergence"]["note"] = "rows after this one follow different contexts and are not compared"
    return out
def compare_files(path_a, path_b, n_vocab: int = N_VOCAB) -> dict:
    return compare_arrays(open_rows(path_a, n_vocab), open_rows(path_b, n_vocab))
def kernel_launches(db, name: str) -> dict:
    """Launches of kernels whose short or demangled name contains `name`, from an Nsight Systems sqlite export (opened read-only)."""
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        rows = con.execute("select s.value, d.value from CUPTI_ACTIVITY_KIND_KERNEL k join StringIds s on s.id=k.shortName join StringIds d on d.id=k.demangledName").fetchall()
    finally:
        con.close()
    hits = [r for r in rows if name in r[0] or name in r[1]]
    return {"name": name, "launches": len(hits), "kernels_total": len(rows), "distinct_names": sorted({r[1] for r in hits})[:8]}
def main(argv=None) -> int:
    ap_ = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap_.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("compare")
    c.add_argument("a")
    c.add_argument("b")
    c.add_argument("--n-vocab", type=int, default=N_VOCAB)
    c.add_argument("--out")
    d = sub.add_parser("dispatch")
    d.add_argument("sqlite")
    d.add_argument("--name", default="mkmid_a3b::k_mid")
    a = ap_.parse_args(argv)
    if a.cmd == "dispatch":
        try:
            r = kernel_launches(a.sqlite, a.name)
        except sqlite3.Error as e:
            print(f"logits_compare: {e}", file=sys.stderr)
            return 1
        print(json.dumps(r, sort_keys=True))
        return 0
    try:
        rep = compare_files(a.a, a.b, a.n_vocab)
    except (OSError, ValueError) as e:
        print(f"logits_compare: {e}", file=sys.stderr)
        return 1
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: v for k, v in rep.items() if k != "per_row"}, sort_keys=True))
    return 3 if rep["verdict"] == "CORRUPTION" else 0
if __name__ == "__main__":
    sys.exit(main())
