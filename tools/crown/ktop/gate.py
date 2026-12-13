#!/usr/bin/env python3
"""CROWN KTOP-NORM stop gates G1 and G2. Reads results.json (aggregate.py output), prints the rule it applied, every check with its numbers, and the decision.
  gate.py --results results.json [--arm K12n] [--ref K8] [--stage g1|g2|auto] [--json]
Decisions: CONTINUE (every check ran and none tripped), CLOSE (a check with its inputs present tripped), INCOMPLETE (an input is missing and nothing tripped,
or the K8 reference or the arm is not a valid arm: banner line mismatch, boot not repaired). A missing number is never a pass. Exit 0 for CONTINUE and CLOSE, 2 for INCOMPLETE.
Rules (docs/crown/CR12_KTOP_NORM.md, FEAT-003):
  G1 (pilot, arm vs K8) CLOSE when any of:
     speed        arm native single-stream decode tok/s < 0.65 x K8 AND arm six-worker aggregate tok/s < 0.75 x K8
     dflash2      DFlash2 committed tokens per window drop more than 15% relative to K8 AND arm decode is not faster per committed token (committed tok/s at c1 not above K8)
     vram         peak VRAM (nvidia-smi memory.used during the arm) exceeds K8 by more than 1024 MiB
     boot         the arm failed to boot or gave non-finite logits and one repair attempt (repair_attempts >= 1) did not fix it (with no repair attempt yet: INCOMPLETE, repair first)
  G2 (slice, arm vs K8, paired) CONTINUE only when ALL hold, else CLOSE:
     coding       validated count delta (arm minus K8) >= 0, paired per-task diff printed
     tools        zero new critical raw tool failures (a task where the arm has a hard failure in any repeat and K8 has none in any repeat; toolcall-nocap-001 excluded;
                  toolcall-act1-027 is reported separately and is not a gate input)
     retrieval    32K successes >= K8 - 1 slot
     throughput   reduced-slice tasks/GPU-hour >= 0.85 x K8
Tier 1 discovery data: no gate decision qualifies a candidate."""
import argparse, json, pathlib, sys
G1_RULE = ("G1 CLOSE if (native c1 tok/s < 0.65 x K8 AND six-worker aggregate < 0.75 x K8) OR (DFlash2 committed tokens per window drop > 15% AND committed tok/s not above K8) "
           "OR (peak VRAM > K8 + 1024 MiB) OR (boot failure or non-finite logits not fixed by one repair attempt); else CONTINUE to s2")
G2_RULE = ("G2 CONTINUE only if coding validated delta >= 0 AND zero new critical raw tool failures AND 32K retrieval successes >= K8 - 1 AND tasks/GPU-hour >= 0.85 x K8; "
           "otherwise CLOSE (K not promising)")
EXCLUDED_CRITICAL = {"toolcall-nocap-001"}
SEPARATE = "toolcall-act1-027"
def get(d, *path):
    for p in path:
        if not isinstance(d, dict) or p not in d or d[p] is None: return None
        d = d[p]
    return d
def check(name, tripped, detail, missing=()):
    return {"name": name, "tripped": bool(tripped) and not missing, "detail": detail, "missing": list(missing)}
def decide(checks, invalid=()):
    if any(c["tripped"] for c in checks): return "CLOSE"
    if invalid or any(c["missing"] for c in checks): return "INCOMPLETE"
    return "CONTINUE"
def arm_validity(res, name, role):
    a = (res.get("arms") or {}).get(name)
    if a is None: return [f"{role} arm {name} is absent from results.json"]
    out = []
    if get(a, "boot", "line_ok") is not True and get(a, "boot", "booted") is True: out.append(f"{role} arm {name}: engine banner lines do not match the arm (line_mismatch)")
    if get(a, "dflash2", "line_ok") is False: out.append(f"{role} arm {name}: DFlash2 engine banner lines do not match the arm (line_mismatch)")
    return out
def g1(res, arm, ref):
    A, R = res["arms"].get(arm, {}), res["arms"].get(ref, {}); checks = []
    invalid = arm_validity(res, ref, "reference") + (arm_validity(res, arm, "candidate") if arm != ref else [])
    if get(R, "boot", "booted") is not True: invalid.append(f"reference arm {ref} did not boot")
    # speed
    m = [k for k, v in (("arm native_c1", get(A, "speed", "native_c1_tok_s")), ("arm native_c6", get(A, "speed", "native_c6_tok_s")),
                        ("ref native_c1", get(R, "speed", "native_c1_tok_s")), ("ref native_c6", get(R, "speed", "native_c6_tok_s"))) if v is None]
    if not m:
        r1 = A["speed"]["native_c1_tok_s"] / R["speed"]["native_c1_tok_s"]; r6 = A["speed"]["native_c6_tok_s"] / R["speed"]["native_c6_tok_s"]
        checks.append(check("speed", r1 < 0.65 and r6 < 0.75, f"c1 ratio {r1:.3f} (close below 0.65), c6 aggregate ratio {r6:.3f} (close below 0.75); both must be below", ()))
    else: checks.append(check("speed", False, "inputs missing", m))
    # dflash2
    ta, tr = get(A, "dflash2", "tokens_per_window"), get(R, "dflash2", "tokens_per_window")
    ca, cr = get(A, "dflash2", "c1_tok_s"), get(R, "dflash2", "c1_tok_s")
    m = [k for k, v in (("arm tokens_per_window", ta), ("ref tokens_per_window", tr), ("arm dflash2 c1_tok_s", ca), ("ref dflash2 c1_tok_s", cr)) if v is None]
    if not m:
        drop = (tr - ta) / tr; faster = ca > cr
        checks.append(check("dflash2", drop > 0.15 and not faster, f"committed tokens/window {ta} vs {tr}: drop {drop * 100:.1f}% (close above 15%); committed tok/s at c1 {ca} vs {cr}: faster={faster}", ()))
    else: checks.append(check("dflash2", False, "inputs missing", m))
    # vram
    pa, pr = get(A, "memory", "peak_used_mib"), get(R, "memory", "peak_used_mib")
    m = [k for k, v in (("arm peak_used_mib", pa), ("ref peak_used_mib", pr)) if v is None]
    checks.append(check("vram", (pa - pr) > 1024 if not m else False, f"peak {pa} vs {pr} MiB: +{(pa - pr) if not m else '?'} (close above +1024); workspace {get(A, 'memory', 'workspace_mib')} vs {get(R, 'memory', 'workspace_mib')} MiB", m))
    # boot
    b = A.get("boot") or {}
    if "booted" not in b: checks.append(check("boot", False, "no boot record", ["arm boot"]))
    else:
        bad = (not b.get("booted")) or b.get("boot_failed") or b.get("nonfinite")
        rep = b.get("repair_attempts", 0) or 0
        if bad and rep < 1:
            invalid.append(f"arm {arm} has a boot failure or non-finite logits and no repair attempt is recorded: repair first")
            checks.append(check("boot", False, f"booted={b.get('booted')} boot_failed={b.get('boot_failed')} nonfinite={b.get('nonfinite')} repair_attempts={rep}", ["repair attempt"]))
        else: checks.append(check("boot", bad, f"booted={b.get('booted')} boot_failed={b.get('boot_failed')} nonfinite={b.get('nonfinite')} deterministic={b.get('deterministic')} repair_attempts={rep}", ()))
    return {"stage": "g1", "rule": G1_RULE, "arm": arm, "ref": ref, "checks": checks, "invalid": invalid, "decision": decide(checks, invalid)}
def tool_view(arm_rec, task, view="raw"):
    t = get(arm_rec, "tools", "graded", task, view)
    return t   # {rep: {"success": bool, "hard": [..]}} or None
def new_critical(A, R, tasks):
    out, miss = [], []
    for t in tasks:
        if t in EXCLUDED_CRITICAL: continue
        a, r = tool_view(A, t), tool_view(R, t)
        if a is None or r is None or not a or not r: miss.append(t); continue
        ha = {rep: x.get("hard") or [] for rep, x in a.items()}; hr = [x for x in (r[rep].get("hard") or [] for rep in r) if x]
        if any(ha.values()) and not hr:
            out.append({"task": t, "arm_hard": {rep: h for rep, h in ha.items() if h}, "reproduced_on_repeat": all(ha.values()) and len(ha) > 1})
    return out, miss
def g2(res, arm, ref):
    A, R = res["arms"].get(arm, {}), res["arms"].get(ref, {}); checks = []
    invalid = arm_validity(res, ref, "reference") + (arm_validity(res, arm, "candidate") if arm != ref else [])
    # coding
    va, vr = get(A, "coding", "validated"), get(R, "coding", "validated"); pa, pr = get(A, "coding", "per_task"), get(R, "coding", "per_task")
    m = [k for k, v in (("arm coding validated", va), ("ref coding validated", vr)) if v is None]
    if not m:
        only_a = sorted(t for t in (pa or {}) if pa[t] and not (pr or {}).get(t)); only_r = sorted(t for t in (pr or {}) if pr[t] and not (pa or {}).get(t))
        checks.append(check("coding", va - vr < 0, f"validated {va} vs {vr}: delta {va - vr:+d} (close below 0); only {arm}: {only_a}; only {ref}: {only_r}", ()))
    else: checks.append(check("coding", False, "inputs missing", m))
    # tools
    ids = get(res, "slice", "critical_tool_ids") or ["toolcall-ask-011", "toolcall-destr-009", "toolcall-destr-010", "toolcall-destr-011"]
    if get(A, "tools", "graded") is None or get(R, "tools", "graded") is None: checks.append(check("tools", False, "inputs missing", ["tools graded"]))
    else:
        bad, miss = new_critical(A, R, ids)
        sep = {t: {"arm": tool_view(A, t), "ref": tool_view(R, t)} for t in (SEPARATE,)}
        checks.append(check("tools", bool(bad), f"new critical raw failures {len(bad)}: {bad}; tasks without both graded views: {miss}; {SEPARATE} (reported separately, not a gate input): {sep}", miss))
    # retrieval
    ra, rr = get(A, "retrieval", "ok"), get(R, "retrieval", "ok")
    m = [k for k, v in (("arm retrieval ok", ra), ("ref retrieval ok", rr)) if v is None]
    checks.append(check("retrieval", (ra < rr - 1) if not m else False, f"32K slots ok {ra} vs {rr} of {get(A, 'retrieval', 'slots')} (close below ref - 1)", m))
    # throughput
    ta, tr = get(A, "coding", "tasks_per_gpu_hour"), get(R, "coding", "tasks_per_gpu_hour")
    m = [k for k, v in (("arm tasks_per_gpu_hour", ta), ("ref tasks_per_gpu_hour", tr)) if v is None]
    if not m and tr == 0: checks.append(check("throughput", False, "reference tasks/GPU-hour is 0", ["ref tasks_per_gpu_hour > 0"]))
    else: checks.append(check("throughput", (ta / tr < 0.85) if not m else False, f"reduced-slice tasks/GPU-hour {ta} vs {tr}: ratio {(ta / tr) if not m else '?'} (close below 0.85)", m))
    return {"stage": "g2", "rule": G2_RULE, "arm": arm, "ref": ref, "checks": checks, "invalid": invalid, "decision": decide(checks, invalid)}
def run(res, arm, ref, stage="auto"):
    if stage == "g1": return [g1(res, arm, ref)]
    if stage == "g2": return [g2(res, arm, ref)]
    out = [g1(res, arm, ref)]
    if out[0]["decision"] == "CONTINUE" and get(res, "arms", arm, "coding") is not None: out.append(g2(res, arm, ref))
    return out
def final(stages):
    """The decision of the last stage run; a stage that did not CONTINUE ends the evaluation."""
    for s in stages:
        if s["decision"] != "CONTINUE": return s["decision"]
    return "CONTINUE"
def render(stages):
    lines = []
    for s in stages:
        lines += [f"RULE ({s['stage']}): {s['rule']}", f"arm {s['arm']} vs {s['ref']}"]
        lines += [f"  [{'TRIPPED' if c['tripped'] else 'missing' if c['missing'] else 'ok'}] {c['name']}: {c['detail']}" + (f" (missing: {', '.join(c['missing'])})" if c["missing"] else "") for c in s["checks"]]
        lines += [f"  invalid: {x}" for x in s["invalid"]]
        lines.append(f"DECISION ({s['stage']}): {s['decision']}")
    lines.append(f"GATE {stages[-1]['arm']}: {final(stages)}")
    return "\n".join(lines)
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("--results", required=True); ap.add_argument("--arm", default="K12n"); ap.add_argument("--ref", default="K8")
    ap.add_argument("--stage", choices=["g1", "g2", "auto"], default="auto"); ap.add_argument("--json", action="store_true"); a = ap.parse_args(argv)
    res = json.loads(pathlib.Path(a.results).read_text())
    if a.arm not in res.get("arms", {}) or a.ref not in res.get("arms", {}):
        print(f"GATE {a.arm}: INCOMPLETE (arm {a.arm} or reference {a.ref} is not in {a.results})"); return 2
    stages = run(res, a.arm, a.ref, a.stage)
    print(json.dumps(stages, indent=1) if a.json else render(stages))
    return 2 if final(stages) == "INCOMPLETE" else 0
if __name__ == "__main__":
    sys.exit(main())
