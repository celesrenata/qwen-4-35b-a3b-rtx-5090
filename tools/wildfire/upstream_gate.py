#!/usr/bin/env python3
"""Upstream correctness gate: defect table, CPU old-vs-fixed matrix, GPU qualification cells (plan only; nothing here uses a GPU).
  upstream_gate.py matrix [--clone DIR]   build each CPU test of the fixed revision against the old pin (53aa09a6) and the fixed
                                          revision (pins/upstream.lock head) in scratch git-archive extracts; print the matrix
  upstream_gate.py cells                  write results/wildfire/upstream/gate-cells.json
  upstream_gate.py table                  print the defect table as JSON
  upstream_gate.py phase2 [--clone DIR]   write results/wildfire/overdrive2/upstream-gate-phase2.json (D1-D7 status, ancestor check, D5 mask source reading)
`fix-located-api-differs` = fixing commit located and a CPU test for the fix fails to build (or fails) on the old pin and passes on the fixed revision; the defect itself is NOT reproduced (no behavioural failure of the old code). A defect would be verified only if a CPU test fails on the old pin (compile error because the fixed API is absent, or a runtime
failure) and passes on the fixed revision. `gpu-cell` = fixing commits located (or not) but no CPU reproduction; qualified only by a
GPU cell. `not-reproducible-cpu` = no fix located and no CPU test."""
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import upstream_delta as ud  # noqa: E402

MAIN_STUB = "int run_prompt_parts_test();\nint main(){return run_prompt_parts_test();}\n"
# CPU tests: test file taken from the FIXED tree, compiled against each tree's src/include (header-only, c++20)
CPU_TESTS = {
    "prompt_parts": {"test": "tests/program/prompt_parts_test.cpp", "stub": MAIN_STUB},
}
DEFECTS = [
    {"id": "D1-checkpoint-restore", "claim": "prefix/conversation-cache restoration error: a solo checkpoint survives a slot-0 park or kv_trim(0) and is restored onto empty KV",
     "commits": ["51303567"], "cpu_test": "prompt_parts", "status": "fix-located-api-differs",
     "note": "old pin lacks merge_prefix_checkpoints (compile error against the fixed test); the kv_valid_ guard in deepseek41 is not part of Qwen4"},
    {"id": "D2-shared-prefix-reuse", "claim": "cache reuse: a long shared system prompt is not reused across new chats (root checkpoint never taken)",
     "commits": ["c97d9d66"], "cpu_test": "prompt_parts", "status": "fix-located-api-differs",
     "note": "root_boundary signature differs on the old pin (compile error); a reuse/performance defect, not a corruption"},
    {"id": "D4-kv-differing-lengths", "claim": "KV corruption under consecutive requests of differing context length",
     "commits": ["5fddcd97", "b2381867", "ecbc548c", "1c15c2ce"], "cpu_test": None, "status": "gpu-cell",
     "note": "no single fixing commit is attributable to this report by message or diff; candidates are slot-reset (5fddcd97 PLE window, b2381867 M-RoPE range), elastic KV copy (ecbc548c, prompt-split only) and the adaptive-copies race (1c15c2ce)",
     "cells": ["seq-long-then-short", "seq-short-then-long", "six-sessions", "cancel-slot-reuse"]},
    {"id": "D5-windowed-causal-mask", "claim": "incorrect windowed-attention causal masking",
     "commits": [], "cpu_test": None, "status": "not-reproducible-cpu",
     "note": "no commit in 53aa09a6..head names or visibly fixes a window/causal mask change in qwen4exp attention; kernel-only, GPU cell compares against a per-token reference",
     "cells": ["long-retrieval", "seq-long-then-short"]},
    {"id": "D6-verify-rows-over-8", "claim": "fixed-size speculative verification array overrun / concurrent requests exceeding eight verification rows",
     "commits": ["8f2bb38d", "6fac3ccd", "82e932df", "fafc1e01", "9c51e137"], "cpu_test": None, "status": "gpu-cell",
     "note": "windows wider than one 8-token tile (hc8 read, bf16 GEMV windows) and solo/batch bit identity; no CPU reproduction of the original overrun",
     "cells": ["verify-rows-gt8", "spec-rejection", "six-sessions"]},
    {"id": "D7-indexer-contamination", "claim": "cross-sequence state or indexer contamination in batch windows",
     "commits": ["f16feaf7", "9c970028", "22d2323f", "9c51e137"], "cpu_test": None, "status": "gpu-cell",
     "note": "segment rotary positions of indexer appends (f16feaf7, bitwise qsa_seg_parity), commit rotation (9c970028), image offset applied once (22d2323f); parity tests need a GPU",
     "cells": ["six-sessions", "verify-rows-gt8", "long-retrieval"]},
]
CELLS = [
    {"id": "seq-long-then-short", "desc": "sequential requests, long context then short, same slot, greedy; compare each to a fresh-process run", "metric": "token-exact vs fresh-process reference"},
    {"id": "seq-short-then-long", "desc": "short then long, both orders of the same prompt pair, differing lengths", "metric": "token-exact vs fresh-process reference"},
    {"id": "six-sessions", "desc": "six simultaneous agent sessions with distinct prompts; each output compared to its solo run (greedy_identity --slots style)", "metric": "token-exact per session"},
    {"id": "verify-rows-gt8", "desc": "concurrent windows whose total verify rows exceed 8 (e.g. 4 sessions x width 4)", "metric": "no allocation/sanitizer failure; token-exact vs solo"},
    {"id": "spec-rejection", "desc": "speculative rejection forced (--spec-corrupt) and natural; state rollback", "metric": "output equals non-speculative greedy"},
    {"id": "cache-reuse", "desc": "prefix and conversation cache restore: same system prompt in a new chat, then a continuation turn", "metric": "token-exact vs uncached run; cached token count reported"},
    {"id": "cancel-slot-reuse", "desc": "cancel a long request mid-prefill/decode, then reuse the slot with a short request", "metric": "token-exact vs fresh-process reference"},
    {"id": "long-retrieval", "desc": "needle retrieval at 8K/32K context after other sessions ran", "metric": "needle recovered; token-exact vs solo"},
    {"id": "eos", "desc": "EOS inside a speculative window, and --max-new cut; committed vs delivered counters", "metric": "spec_counters reconciliation passes"},
]


# ---- OVERDRIVE phase 2 (FEAT-001 step 6): D1-D7 resolution. DEFECTS above stays as the phase 1 record; this table adds the phase 2 verdict. ----
# resolved      = fixing commit(s) in bd262913 AND a CPU test passes on bd262913 for the part that can run on a CPU (never "defect fixed on the GPU")
# fix-located   = fixing commit(s) located in bd262913; no CPU test reproduces the failure or covers the fix
# gpu-cell      = qualified only by a GPU cell (cells are FEAT-002 server cells and the FEAT-001 correctness cells)
# Every status is an evidence label, not a claim that the defect is absent on the GPU.
PHASE2 = {
    "D1-checkpoint-restore": {"status": "resolved-cpu", "evidence_class": "compiled + CPU-tested", "cells": ["cache-reuse", "seq-long-then-short"],
                              "note": "fixing commit 51303567 is an ancestor of bd262913; prompt_parts_test (fixed API) passes on bd262913 (phase 1 matrix) and runs in basalt-upstream-cpu-tests; the GPU restore path is covered by cache-reuse. Label scope: resolved-cpu means ancestor check plus CPU unit test only, with no GPU restore-path evidence, and no Q plan schedules the cells"},
    "D2-shared-prefix-reuse": {"status": "resolved-cpu", "evidence_class": "compiled + CPU-tested", "cells": ["cache-reuse"],
                               "note": "fixing commit c97d9d66 is an ancestor of bd262913; same CPU test; a reuse/latency defect, not corruption. Label scope: resolved-cpu means ancestor check plus CPU unit test only, with no GPU restore-path evidence, and no Q plan schedules the cells"},
    "D4-kv-differing-lengths": {"status": "gpu-cell", "evidence_class": "source-derived", "cells": ["seq-long-then-short", "seq-short-then-long", "six-sessions", "cancel-slot-reuse", "reused-slot-ple-1349"],
                                "note": "all four candidate commits are ancestors of bd262913; 5fddcd97 is PR 1349 (PLE window cleared in zero_slot before solo_leave), whose scenario (solo decode then batched prefill on a reused slot, PLE state token-exact against a fresh slot) is added as cell reused-slot-ple-1349 for FEAT-002"},
    "D5-windowed-causal-mask": {"status": "fix-located", "evidence_class": "source-derived", "cells": ["long-retrieval", "seq-long-then-short"],
                                "note": "phase 1 found nothing by message. Reading gqa_attn.cu: the kernels' row_lo/row_hi are unchanged since 53aa09a6 and implement [max(min_pos, pos0+t-window+1), pos0+t+1) for causal rows; the host gqa_window_attn_segs changed from causal = 0 to causal = g.causal (and block = g.block && !g.causal) in b2c8e9e5/b26f3a34, which only the DFlash 2 drafter sets (src/models/qwen4exp/decode/dflash2.cpp). A numpy reference (mask_reference.py) shows what causal = 0 does to a window of T>1 rows. The MTP path used in every FOXFIRE cell does not call it"},
    "D6-verify-rows-over-8": {"status": "gpu-cell", "evidence_class": "source-derived", "cells": ["verify-rows-gt8", "spec-rejection", "six-sessions"],
                              "note": "fixing/related commits all in bd262913; PR 1293 raises the device-planned batch window to 16 rows (dm_rows), but the device-planned tail is off when all experts are resident (engine log), so it needs a not-all-resident cell too"},
    "D7-indexer-contamination": {"status": "gpu-cell", "evidence_class": "source-derived", "cells": ["six-sessions", "verify-rows-gt8", "long-retrieval"],
                                 "note": "f16feaf7, 9c970028, 22d2323f, 9c51e137 all in bd262913; qsa_seg_parity and dec_commit_parity are GPU tests (basalt-upstream-cpu-tests only builds them)"},
}


def in_pin(clone, commits, rev=None):
    """{commit: bool} whether each commit is an ancestor of the pin."""
    rev = rev or ud.parse_lock((ROOT / "pins" / "upstream.lock").read_text())["head"]
    return {c: subprocess.run(["git", "-C", str(clone), "merge-base", "--is-ancestor", c, rev], capture_output=True).returncode == 0 for c in commits}


def mask_source_facts(clone, rev):
    """The D5 index math as written at `rev` (source reading): row_hi/row_lo bodies and the host causal/block assignments."""
    import re
    text = subprocess.run(["git", "-C", str(clone), "show", f"{rev}:src/kernels/cuda/gqa_attn.cu"], capture_output=True, text=True, check=True).stdout
    hi = re.search(r"int64_t row_hi\(const Range& r, int t\) \{\s*return (.*?);", text, re.S).group(1)
    lo = re.search(r"int64_t row_lo\(const Range& r, int t\) \{\s*return (.*?);", text, re.S).group(1)
    return {"row_hi": " ".join(hi.split()), "row_lo": " ".join(lo.split()),
            "host_causal": re.findall(r"r\.causal = (.*?);", text), "host_block": re.findall(r"r\.block = (.*?);", text)}


def phase2_table(clone):
    pin = ud.parse_lock((ROOT / "pins" / "upstream.lock").read_text())["head"]
    rows = []
    for d in DEFECTS:
        p2 = PHASE2[d["id"]]
        rows.append({"id": d["id"], "phase1_status": d["status"], "commits": d["commits"], "in_bd262913": in_pin(clone, d["commits"], pin),
                     **p2})
    return {"pin": pin, "evidence": "git merge-base --is-ancestor in the upstream clone; statuses defined at PHASE2", "defects": rows,
            "d5_source": {"control_53aa09a6": mask_source_facts(clone, "53aa09a6"), "pin_bd262913": mask_source_facts(clone, pin)}}


def main_clone():
    common = subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    return (pathlib.Path(common) if pathlib.Path(common).is_absolute() else ROOT / common).resolve().parent / "work" / "upstream" / "basalt"


def extract(clone, rev, dest, paths):
    p = subprocess.Popen(["git", "-C", str(clone), "archive", rev, *paths], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", str(dest)], stdin=p.stdout, check=True)
    p.wait()


def build_and_run(test, src_root, test_file, workdir):
    spec = CPU_TESTS[test]
    exe = pathlib.Path(workdir) / f"{test}.exe"
    srcs = [str(test_file)]
    if spec["stub"]:
        stub = pathlib.Path(workdir) / f"{test}_main.cpp"
        stub.write_text(spec["stub"])
        srcs.append(str(stub))
    cc = subprocess.run(["c++", "-std=c++20", f"-I{src_root}/src", f"-I{src_root}/include", *srcs, "-o", str(exe)], capture_output=True, text=True)
    if cc.returncode != 0:
        return "compile-fail"
    run = subprocess.run([str(exe)], capture_output=True, text=True, timeout=120)
    return "pass" if run.returncode == 0 and "FAIL" not in run.stdout else "fail"


def matrix(clone):
    rows = ud.parse_lock((ROOT / "pins" / "upstream.lock").read_text())
    out = {}
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        trees = {}
        for name, rev in (("old", rows["old_pin"]), ("fixed", rows["head"])):
            trees[name] = td / name
            trees[name].mkdir()
            extract(clone, rev, trees[name], ["src", "include", "tests/program"])
        for t, spec in CPU_TESTS.items():
            out[t] = {"old": build_and_run(t, trees["old"], trees["fixed"] / spec["test"], td),
                      "fixed": build_and_run(t, trees["fixed"], trees["fixed"] / spec["test"], td)}
    return out


def cells_json():
    return {"schema": 1, "run": "never run by this tool; each cell is an independently authorized GPU experiment, correctness before concurrency",
            "pin": ud.parse_lock((ROOT / "pins" / "upstream.lock").read_text())["head"],
            "order": ["seq-long-then-short", "seq-short-then-long", "spec-rejection", "eos", "cache-reuse", "cancel-slot-reuse", "long-retrieval",
                      "six-sessions", "verify-rows-gt8"],
            "cells": CELLS,
            "defects": [{k: d[k] for k in ("id", "status", "commits")} | {"cells": d.get("cells", [])} for d in DEFECTS]}


def main(argv):
    cmd = argv[1] if len(argv) > 1 else ""
    if cmd == "table":
        print(json.dumps(DEFECTS, indent=1))
        return 0
    if cmd == "cells":
        p = ROOT / "results" / "wildfire" / "upstream" / "gate-cells.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(cells_json(), indent=1) + "\n")
        print(p)
        return 0
    if cmd == "phase2":
        clone = pathlib.Path(argv[argv.index("--clone") + 1]) if "--clone" in argv else main_clone()
        t = phase2_table(clone)
        out = ROOT / "results" / "wildfire" / "overdrive2" / "upstream-gate-phase2.json"
        out.write_text(json.dumps(t, indent=1) + "\n")
        for r in t["defects"]:
            print(f"{r['id']:<28}{r['status']:<14}{'all in pin' if all(r['in_bd262913'].values()) else 'NOT all in pin'}  cells: {', '.join(r['cells'])}")
        return 0
    if cmd == "matrix":
        clone = pathlib.Path(argv[argv.index("--clone") + 1]) if "--clone" in argv else main_clone()
        m = matrix(clone)
        print(f"{'cpu test':<14}{'old pin 53aa09a6':<20}{'fixed head':<12}")
        for t, r in m.items():
            print(f"{t:<14}{r['old']:<20}{r['fixed']:<12}")
        bad = [t for t, r in m.items() if r["old"] == "pass" or r["fixed"] != "pass"]
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv))
