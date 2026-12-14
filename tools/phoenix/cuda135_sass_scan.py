#!/usr/bin/env python3
"""FOXFIRE CUDA 13.5: targeted static scan of `cuobjdump -sass` text (stdin), CPU only, no GPU, nothing executed. Streams one function at a time (the dumps are about 2.4 GB each).
Per kernel family it counts the memory-ordering and atomic instructions by their full mnemonic (the scope is in the mnemonic: .GPU, .SYS, .CTA, STRONG) and the loads that precede the first
ACQBULK (griddepcontrol.wait) by root parameter is left to pdl_scan_text.py; this file answers the atomic/fence scope question for the whole binary, not only dm_peer_kernel.
  cuda135_sass_scan.py OUT.json < sass.txt
Output: {"functions": N, "families": {family: {"functions": n, "mnemonics": {mnemonic: count}}}}"""
from __future__ import annotations
import json
import re
import sys
from collections import Counter
FAMILIES = ("gr_down_staged", "hc_fused_kernel", "dm_peer_kernel", "dm_gu_kernel", "dm_glue_gu_kernel", "dm_vram", "native_down_sub8_kernel", "native_down_multi_kernel", "q80p_rows_kernel",
            "gdn_commit", "block_topk", "kv_post_seg", "prefill", "mul_mat_q", "cub", "qsa", "doorbell")
ORDER = re.compile(r"^(ATOM|RED|MEMBAR|FENCE|ERRBAR|CCTL|ATOMS|ATOMG|REDG|LDG\.E\.\w*\.?(?:STRONG|SYS|GPU)|STG\.E\.\w*\.?(?:STRONG|SYS|GPU)|LD\.E\.STRONG|ST\.E\.STRONG)")
INSN = re.compile(r"\*/\s+(?:@!?U?P\w+\s+)?([A-Z][A-Z0-9_.]*)")
def family(name: str) -> str:
    return next((f for f in FAMILIES if f in name), "other")
def main(out: str) -> int:
    fams: dict[str, dict] = {}
    cur, n = None, 0
    def flush():
        nonlocal cur
        cur = None
    for line in sys.stdin:
        if "Function : " in line:
            n += 1
            name = line.split("Function : ")[1].strip()
            cur = family(name)
            f = fams.setdefault(cur, {"functions": 0, "mnemonics": Counter()})
            f["functions"] += 1
            continue
        if cur is None:
            continue
        m = INSN.search(line)
        if not m:
            continue
        mn = m.group(1)
        if ORDER.match(mn) and (mn.startswith(("ATOM", "RED", "MEMBAR", "FENCE", "ERRBAR", "CCTL")) or "STRONG" in mn or "SYS" in mn):
            fams[cur]["mnemonics"][mn] += 1
    doc = {"functions": n, "families": {k: {"functions": v["functions"], "mnemonics": dict(sorted(v["mnemonics"].items()))} for k, v in sorted(fams.items())}}
    json.dump(doc, open(out, "w"), indent=1, sort_keys=True)
    print(out, "functions", n, "families", len(fams))
    return 0
if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
