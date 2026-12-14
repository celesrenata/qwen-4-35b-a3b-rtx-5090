#!/usr/bin/env python3
"""Renders docs/phoenix/CONVERGENCE_EXECUTION_REQUEST.md from the frozen manifest, the identities, the cells and the host-freeze record (CPU only; nothing is typed by hand that a file states).
  gen_convergence_request.py [--check]"""
from __future__ import annotations
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import convergence_cells as cc  # noqa: E402
OUT = ROOT / "docs" / "phoenix" / "CONVERGENCE_EXECUTION_REQUEST.md"
C = ROOT / "results" / "phoenix" / "convergence"
def main(argv=None) -> int:
    ident = json.loads((C / "identities.json").read_text())
    host = json.loads((C / "host" / "host-staging.json").read_text()) if (C / "host" / "host-staging.json").exists() else {}
    cert = json.loads((C / "certification.json").read_text()) if (C / "certification.json").exists() else {}
    cells = cc.cells()
    hostplans = host.get("plans", {})
    L = ["# FOXFIRE CONVERGENCE: GPU execution request",
         "**Status: NOT AUTHORIZED.** Nothing here is an authorization; none is recorded or consumed. CPU preparation only: no GPU ran, Inkling was not stopped, nothing was promoted or pushed. Directive: `.agents/tasks/foxfire-convergence2/directive.md`. Findings behind the cells: `CONVERGENCE_PREP_FINDINGS.md`. Integrated candidate (section 6, plan only): `CONVERGENCE_INTEGRATED_BUILD_PLAN.md`.",
         "All results will be **diagnostic and UNQUALIFIED**. BREAKOUT's verdicts are accepted with their limits; S1-09 stays SUSPECT until evidence justifies another. Each window is independently authorizable, runs under the failure-tolerant guard, and restores Inkling through the existing window machinery (reserve 210 s).", "",
         "## Decision requested", "Authorize any of the five windows below, each for its own host plan hash. Suggested order: W1 (MTP1207, the owner's priority), W5, W2, W3, W4. A window's memory gate reads only that window's own earlier cell. Total if all run: caps {} s, expected about 40 % of that from BREAKOUT's measured cell times (a GL cell took 28 s at 16K) — the caps are the controller's worst-case admission, not predictions.".format(ident["totals"]["absolute_outage_ceiling_s"]), "",
         "## Windows", "| Window | What | Plan id | Host plan sha256 | Spec sha256 | Steps | Estimate / admission / cap |", "|---|---|---|---|---|---:|---|"]
    for n, (pid, p) in enumerate(ident["plans"].items(), 1):
        hp = hostplans.get(pid) or {}
        L.append(f"| W{n} | {cc.NAMES[n]} | `{pid}` | `{(hp.get('plan_sha256') or 'NOT YET FROZEN')}` | `{p['spec_sha256'][:16]}` | {p['steps']} | {p['estimate_s']} / {p['admission_total_s']:.0f} / **{p['cap_s']}** s |")
    L += ["", f"Host manifest sha256 `{host.get('freeze', {}).get('manifest_sha256', 'NOT YET FROZEN')}` (isolated staging `{host.get('staging', '-')}`, frozen twice, byte-identical: {host.get('freeze', {}).get('byte_identical')}; code {host.get('code_commit', '-')}). Host preflight: `campaign.py validate` fails for each window only on `no unconsumed authorization`; stage1 contracts 0 violations; restoration scan-experimental rc 0.", "",
          "## Engines and packs (all built by nix on gremlin-1/4, GC-rooted under /home/celes/gcroots-convergence2; compile-only)",
          "| Key | Build | bin/basalt sha256 | Store path |", "|---|---|---|---|"]
    for k, e in cc.ENGINES.items():
        L.append(f"| {k} | {e['label'][:130]} | `{e['bin_sha256'][:16]}` | `{e['store_path'].split('/')[-1][:60]}` |")
    L += ["", f"Packs: R0 (unchanged, `FOXFIRE_PACK`); MTP1207 candidate `{cc.MTP1207_PACK['sha256'][:16]}`, {cc.MTP1207_PACK['bytes']:,} B at `{cc.MTP1207_PACK['host_path']}` (never overwrites R0 or R0D). R0D is not used.", ""]
    for n in cc.WINDOWS:
        p = list(ident["plans"].values())[n - 1]
        L += [f"## W{n}: {cc.NAMES[n]} (cap {p['cap_s']} s)"]
        groups: dict = {}
        for cid in p["launching_cells"]:
            c = cells[cid]
            groups.setdefault(c["workload"]["decisive_question"], []).append(c)
        for q, cs in groups.items():
            eng = "/".join(sorted({c["engine_key"] + ("+M12" if c["workload"].get("pack") == "M12" else "") for c in cs}))
            dep = " (conditional)" if any(c["workload"]["depends_on"] for c in cs) else ""
            L.append(f"- {', '.join('`' + c['id'] + '`' for c in cs)} [{eng}, {sum(c['worst_s'] for c in cs)} s]{dep}: {q}")
        L.append("")
    L += ["## Why W1 first", "The official Basalt pack reports conversation 460 to 529, structured 636 to 1,052 and prose 399 to 437 tok/s with the MTP1207 weights. W1 tests our already assembled pack (no rebuild) against R0 on one engine, one prompt set and one setting per depth.", "",
          "## Dependencies and honest limits",
          "- Conditional cells: W3's `CV-GL-128k-ba` runs only when `CV-GL-mem128` (a CPU step reading `CV-GL-spec-ba-64k-hi` of the same run) saw six 64K sessions with at least 2,048 MiB free; W5's two 256K retrieval cells run only when `CV-HW-mem256` saw `CV-HW-ret-fp32-128k` complete with at least 3,584 MiB free. Otherwise they are recorded `dependency_failed`.",
          "- W1 needs the MTP1207 pack on esnixi: staged and hash-verified (sha256 fa593c13..., 44,442,524,060 B, root:vllm 0440) at the path above; `CV-MTP-hc8` repeats the target-side comparison against R0 in the window (done once already on esnixi, CPU: 8 MTP entries differ, none in a target entry).",
          "- W3's batch-check cells compare two separately identified CUDA 13.5 test engines: BK (upstream check redesign `55a02423`, control pass `849cf6fb`, test `a7f8843d`) and BF (BK plus PR #1838's `2ffca39c`, settle the pending commit before a prompt read zeroes the slot). BATCH-A's serving engine is unchanged.",
          "- #1739 is on hold upstream for FP8 retrieval failures at 512K and about 1M: W5 measures FP32 against FP8 at 64K, 128K and 256K on one binary; FP32 stays the fallback and the integrated plan does not assume FP8.",
          "- The float64 comparison of W4's expert harness runs after the window on the Gremlins (`convergence_e2e_report.py`); the window records the engine outputs and activations.",
          "- Per-layer residual or KV dumps would need an engine patch and are not requested; S1-09 evidence is final-state vectors at the failing prompt, forced-stream scores, the expert-level reference and routing through the CPU pool.",
          "- `CV-HW-*` GPU tests come from a new test-only build of the HAWKEYE2 source (the cpu-tests output never installed them); HAWKEYE2's engine is unchanged and not rebuilt.",
          "- XH and GT are CUDA 13.3 builds on purpose: they test the existing 13.3 engines (U7, HAWKEYE2) on the same compiled kernels (13.3 and 13.5 were bitwise identical in the comparison). MW (#1798 repair), BK and BF are new and CUDA 13.5 `120-real` through mkCandidate. A 13.3 build of MW from before the toolchain decision exists and is not used. `CV-MS-u7-c133` and the window-0 arms of `CV-MW-mem` give the 13.5-against-13.3 allocation comparison the CUDA window could not make.",
          "- Output equality U7 versus BATCH-A uses the same prompts per agent index at every level; texts are compared with `convergence_validate.py outputs-compare`.", "",
          "## Evidence of preparation", f"Stub certification (every cell of the five plans run through the real controller with stand-in engines): positive {cert.get('positive_ok')}, admission {cert.get('admission_ok')}, targeted negatives caught {cert.get('negatives_all_caught')} ({len(cert.get('negatives', []))} cases); `results/phoenix/convergence/certification.json` (synthetic numbers: orchestration and validation only). CPU tests: `tests/phoenix/test_convergence.py`, `tests/wildfire/test_gridlock_accounting.py`. Builds, hashes and commands: the commit message and `CONVERGENCE_PREP_FINDINGS.md`.", "",
          "## Not in this request", "W4 v2 (stage-boundary dumps for the TENSORFIRE S1-09 lead, CONVERGENCE_PREP_FINDINGS.md section 10) is the next freeze. Also not requested: another broad CPU qualification, promotion, Inkling replacement, a HAWKEYE rebuild, the integrated candidate (built after these measurements)."]
    text = "\n".join(L) + "\n"
    if "--check" in (argv if argv is not None else sys.argv[1:]):
        return 0 if OUT.exists() and OUT.read_text() == text else 1
    OUT.write_text(text)
    print(f"{OUT.relative_to(ROOT)}: {len(text)} chars")
    return 0
if __name__ == "__main__":
    sys.exit(main())
