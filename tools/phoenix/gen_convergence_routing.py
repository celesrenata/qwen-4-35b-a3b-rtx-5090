#!/usr/bin/env python3
"""CONVERGENCE S1-09: the routing file of the expert reference harness (CPU only). Two ASSUMED occupancy sources (uniform, Zipf s=1: not data) at M = 64, 256, 1024, 4096 tokens, K = 8 of 256 experts, seed 1,
written through expert_e2e.routing's own writer; the occupancy of a real prompt is the job of the routing cell of the same window, so no conclusion about real routing is drawn from this file.
  gen_convergence_routing.py [--check]"""
from __future__ import annotations
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
from expert_e2e import routing  # noqa: E402
OUT = ROOT / "results" / "phoenix" / "convergence" / "s109-routing.txt"
MS = (64, 256, 1024, 4096)
def text() -> str:
    E, K = 256, 8
    src = {"uniform": (routing.probs_uniform(E), "control: uniform, an assumption"), "zipf": (routing.probs_zipf(E, 1.0, 1), "assumed Zipf skew s=1.0, not data")}
    cases = routing.generate_cases(src, E, K, 1, ms=MS)
    tmp = OUT.with_suffix(".tmp")
    routing.write_routing(str(tmp), E, K, cases)
    t = tmp.read_text()
    tmp.unlink()
    return t
def main(argv=None) -> int:
    t = text()
    if "--check" in (argv if argv is not None else sys.argv[1:]):
        ok = OUT.exists() and OUT.read_text() == t
        print("s109 routing is current" if ok else "s109 routing differs")
        return 0 if ok else 1
    OUT.write_text(t)
    print(f"{OUT.relative_to(ROOT)}: {len(t)} bytes")
    return 0
if __name__ == "__main__":
    sys.exit(main())
