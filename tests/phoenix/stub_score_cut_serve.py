#!/usr/bin/env python3
"""FOXFIRE BREAKOUT copy of stub_score_serve.py (which stays as certified for Stage 1) that also answers a free-running GEN (BO-04-cut). CPU stand-in for the engine's `--serve` stdin protocol in score mode (PHOENIX certification substitution for the S1-09 diagnostic cells only; the FLIGHTCHECK stub has no
`--serve` protocol). READY, then for `GEN 1 ... score=N score_top=K <ids>` it writes one `pos<TAB>target<TAB>nll<TAB>lse<TAB>id:logprob...` row per position N..len-2 (the format
of tools/wildfire/agreement_parse.parse_score_tsv) to --ppl-out and answers `DONE`; QUIT ends it. The rows are synthetic: the target is top-1 with a margin derived from --prefill,
so the diagnostic's parser, cross-chunk comparison and verdict run on real files. It is never used on the host."""
import re
import sys
def main(argv):
    out = argv[argv.index("--ppl-out") + 1] if "--ppl-out" in argv else None
    chunk = int(argv[argv.index("--prefill") + 1]) if "--prefill" in argv else 256
    print("READY", flush=True)
    for line in sys.stdin:
        line = line.strip()
        if line == "QUIT":
            return 0
        if not line.startswith("GEN"):
            continue
        ids = [int(x) for x in line.split()[-1].split(",")]
        if "score=" not in line:                       # BREAKOUT BO-04-cut: a free-running GEN: T lines, the DONE line, and the `cut=` line unless `--no-cut` is among the engine arguments
            import os
            n_new = int(line.split()[1])
            if "--no-cut" not in argv:
                print(f"basalt serve: prompt cut={len(ids)}", file=sys.stderr, flush=True)
            for j in range(n_new):
                print(f"T {1000 + j}", flush=True)
            print(f"DONE {n_new} {len(ids)} 0 0 length", flush=True)
            continue
        n = int(re.search(r"score=(\d+)", line).group(1))
        k = int(re.search(r"score_top=(\d+)", line).group(1))
        with open(out, "w") as fh:
            for pos in range(n, len(ids) - 1):
                tgt = ids[pos + 1]
                lp1 = -0.1 - (chunk % 7) * 0.001
                alts = [(tgt, lp1)] + [(1000 + j, lp1 - 1.0 - j) for j in range(k - 1)]
                fh.write(f"{pos}\t{tgt}\t{-lp1:.4f}\t0.0\t" + "\t".join(f"{i}:{v:.4f}" for i, v in alts) + "\n")
        print(f"DONE 1 {len(ids)} 0 0 stop", flush=True)
    return 0
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
