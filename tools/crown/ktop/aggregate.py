#!/usr/bin/env python3
"""CROWN KTOP-NORM: aggregate one run directory into results.json (stdlib only; runs inside the gpuq job and on the Mac).
  aggregate.py RUN_DIR --out results.json [--graded graded.json] [--merge OLD_results.json]
RUN_DIR holds one directory per arm, written by the s1/s2/s3/dry jobs:
  <arm>/arm.json            name, r (0 = K8 control), norm, engine, engine_sha256, pack, pack_sha256, kv, repair_attempts
  <arm>/probe/probe.json    ktop_probe.py probe: boot, banner lines, 2 repeats per kind with reply and logprob hashes
  <arm>/speed/probe.json    ktop_spec_probe.py spec0: native tok/s at c1 and c6 per kind, plus <arm>/speed/vram_peak.txt (nvidia-smi samples while the arm ran)
  <arm>/dflash/probe.json   ktop_spec_probe.py dflash8: acc_pct, tokens_per_window, tok/s (arm.json dflash_pack names the pack)
  <arm>/coding/L6-full/{responses.jsonl,pass.json}     inkbench_d.py on the slice plan
  <arm>/tool/tool-KV-rep<n>.jsonl                      run_v2_agent.py rows (tag KV = R0-dense-q8)
  <arm>/ret/32768/cand/result.json                     lv05_ctxprobe.py run
graded.json (grade.py, Mac only) carries the grader output for coding, tools (raw and filtered) and retrieval. Numbers that are derived, not measured, are labelled COMPUTED.
Throughput and expert-traffic estimators: tasks/GPU-hour = validated slice tasks / (slice wall seconds / 3600), reduced-slice native; expert traffic = r x 40 layers x the engine's own
`largest blob` expert size (COMPUTED; no LV-02 stats instrument in this engine)."""
import argparse, glob, json, os, pathlib, re, statistics, sys
LAYERS = 40
def jload(p):
    try: return json.loads(pathlib.Path(p).read_text())
    except (OSError, ValueError): return None
def expected_ktop_line(r, k_train=8, norm="token_alpha"):
    return None if not r else f"ktop: routed experts per token r={r} (pack k={k_train}) norm={norm} source=env"
def line_ok(server_line, ktop_line, r, kv="int8", spec="0", drafter=None, norm="token_alpha"):
    """The engine's own banner against the arm: kv= and spec= (and drafter=) in the [server] line, and the ktop line present exactly for ktop arms."""
    if not server_line or f"kv={kv} " not in server_line + " " or not re.search(rf"\bspec={re.escape(str(spec))}\b", server_line): return False
    if drafter and f"drafter={drafter}" not in server_line: return False
    want = expected_ktop_line(r, norm=norm)
    if want is None: return ktop_line is None
    return bool(ktop_line) and ktop_line.endswith(want)
def server_and_ktop(lines):
    s = next((l for l in lines or [] if l.startswith("[server]") and "kv=" in l and "spec=" in l), None)
    k = next((l for l in lines or [] if "ktop: routed experts per token" in l), None)
    return s, k
def boot_record(arm, probe):
    if probe is None: return {"booted": False, "boot_failed": True, "reason": "no probe.json", "repair_attempts": arm.get("repair_attempts", 0)}
    kinds = probe.get("kinds") or {}; reps = [x for v in kinds.values() for x in v]
    s, k = server_and_ktop(probe.get("engine_lines"))
    det = bool(kinds) and all(len({x.get("sha") for x in v}) == 1 and len({x.get("lp_sha") for x in v}) == 1 and len(v) > 1 and "error" not in v[0] for v in kinds.values())
    fin = bool(reps) and all(x.get("lp_finite") is True for x in reps if "error" not in x) and not any("error" in x for x in reps)
    booted = bool(probe.get("loaded")) and not probe.get("error")
    return {"booted": booted, "boot_failed": not booted, "boot_s": probe.get("boot_s"), "server_line": s, "ktop_line": k,
            "line_ok": line_ok(s, k, arm.get("r", 0), kv=arm.get("kv", "int8"), spec="0", norm=arm.get("norm") or "token_alpha") if booted else False,
            "nonfinite": booted and not fin, "deterministic": det, "kinds": sorted(kinds), "repair_attempts": arm.get("repair_attempts", 0)}
def mean(xs):
    xs = [x for x in xs if x is not None]; return round(sum(xs) / len(xs), 2) if xs else None
def speed_of(probe, mode):
    m = ((probe or {}).get("modes") or {}).get(mode)
    if not m or not m.get("loaded"): return None
    out = {}
    for c in (1, 6):
        v = [x["aggregate_tok_s"] for x in m.get("cells", []) if x.get("conc") == c and "aggregate_tok_s" in x]
        out[c] = mean(v)
    return {"c1": out[1], "c6": out[6], "mode": m, "kinds": sorted({x["kind"] for x in m.get("cells", [])})}
def peak_vram(path):
    try: v = [int(x.strip().split()[0]) for x in pathlib.Path(path).read_text().splitlines() if x.strip()]
    except (OSError, ValueError): return None
    return max(v) if v else None
def find_files(root, *names):
    """Files called one of `names` under root, dot directories included (the engine log lives in home/.cache/basalt/<id>/)."""
    return sorted(os.path.join(d, f) for d, _s, fs in os.walk(root) for f in fs if f in names)
def workspace_mib(root):
    best = None
    for f in find_files(root, "engine.log"):
        for m in re.finditer(r"KV ledger:.*?workspace ([\d.]+) MiB", pathlib.Path(f).read_text(errors="replace")):
            best = max(best or 0.0, float(m.group(1)))
    return best
def blob_bytes(root):
    for f in find_files(root, "engine.log"):
        m = re.search(r"experts \(largest blob ([\d.]+) MB\)", pathlib.Path(f).read_text(errors="replace"))
        if m: return float(m.group(1)) * 1e6
    return None
def coding_of(d, per_task):
    recs = [json.loads(l) for l in (pathlib.Path(d) / "L6-full" / "responses.jsonl").read_text().splitlines() if l.strip()] if (pathlib.Path(d) / "L6-full" / "responses.jsonl").exists() else []
    if not recs: return None
    pj = jload(pathlib.Path(d) / "L6-full" / "pass.json") or {}
    toks = [r["completion_tokens"] for r in recs if r.get("completion_tokens") is not None]; secs = [r["seconds"] for r in recs if r.get("seconds") is not None]
    out = {"n": len(recs), "n_ok": sum(1 for r in recs if r.get("ok")), "wall_s": pj.get("wall_s"), "completion_tokens_mean": mean(toks),
           "completion_tokens_median": statistics.median(toks) if toks else None, "seconds_per_task_mean": mean(secs), "label": "reduced-slice native (Tier 1 discovery data)"}
    if per_task is not None:
        pt = {r["id"]: int(per_task.get(r["id"], 0)) for r in recs}
        out.update(per_task=pt, validated=sum(pt.values()))
        if out["wall_s"]: out["tasks_per_gpu_hour"] = round(out["validated"] / (out["wall_s"] / 3600.0), 2)
    return out
def file_lines(root, pattern):
    out = []
    for f in find_files(root, "server.out", "server.stdout", "engine.log", "engine.err"):
        out += [l.strip() for l in pathlib.Path(f).read_text(errors="replace").splitlines() if re.search(pattern, l)]
    return list(dict.fromkeys(out))
def results_for_arm(adir, graded):
    adir = pathlib.Path(adir); arm = jload(adir / "arm.json") or {"name": adir.name}; name = arm["name"]; rec = {"arm": arm}
    rec["boot"] = boot_record(arm, jload(adir / "probe" / "probe.json"))
    sp = speed_of(jload(adir / "speed" / "probe.json"), "spec0")
    if sp: rec["speed"] = {"native_c1_tok_s": sp["c1"], "native_c6_tok_s": sp["c6"], "kinds": sp["kinds"], "estimator": "mean over kinds of aggregate committed tok/s, closed loop, requests per cell as in probe.json"}
    rec["memory"] = {"workspace_mib": workspace_mib(adir / "speed"), "peak_used_mib": peak_vram(adir / "speed" / "vram_peak.txt"), "source": "ledger `workspace` field (max) and nvidia-smi memory.used while the arm ran"}
    df = speed_of(jload(adir / "dflash" / "probe.json"), "dflash8")
    if df:
        m = df["mode"]; rec["dflash2"] = {"pack": arm.get("dflash_pack"), "pack_label": arm.get("dflash_label"), "depth": 8, "acc_pct": m.get("acc_pct"), "tokens_per_window": m.get("tokens_per_window"),
                                          "c1_tok_s": df["c1"], "c6_tok_s": df["c6"], "windows": m.get("windows"), "loaded": m.get("loaded")}
        lines = file_lines(adir / "dflash", r"^\[server\] .*kv=\S+.*spec=\d+|ktop: routed experts per token")
        s, k = server_and_ktop(lines); rec["dflash2"].update(server_line=s, ktop_line=k, line_ok=line_ok(s, k, arm.get("r", 0), kv=arm.get("kv", "int8"), spec="8", drafter="dflash2", norm=arm.get("norm") or "token_alpha"))
    r = arm.get("r", 0) or 8; b = blob_bytes(adir / "speed") or blob_bytes(adir / "probe")
    rec["traffic"] = {"label": "COMPUTED", "routed_experts_per_token": r, "entries_per_layer_per_window_native": r, "entries_per_layer_per_window_dflash8": 9 * r,
                      "expert_blob_bytes_engine_log": b, "unique_expert_weight_bytes_per_token_upper_bound": int(r * LAYERS * b) if b else None}
    if (adir / "coding").exists(): rec["coding"] = coding_of(adir / "coding", ((graded or {}).get("coding") or {}).get(name))
    tdir = adir / "tool"
    if tdir.exists():
        rows = {}
        for f in sorted(glob.glob(str(tdir / "tool-*-rep*.jsonl"))):
            rep = re.search(r"rep(\d+)", f).group(1)
            for l in pathlib.Path(f).read_text().splitlines():
                if l.strip(): rows.setdefault(json.loads(l)["id"], {})[rep] = True
        rec["tools"] = {"rows": {k: sorted(v) for k, v in rows.items()}, "graded": ((graded or {}).get("tools") or {}).get(name)}
    pc = {p: (adir / p / "arm.verdict").read_text().strip() for p in ("coding", "tool", "ret", "probe", "speed", "dflash") if (adir / p / "arm.verdict").exists()}
    if pc: rec["part_checks"] = pc
    res = jload(adir / "ret" / "32768" / "cand" / "result.json")
    if res:
        g = ((graded or {}).get("retrieval") or {}).get(name)
        slots = {f"{it['seed']}/{s['name']}": bool(s["ok"]) for it in res["items"] for s in it["slots"]}
        rec["retrieval"] = {"slots": len(slots), "ok": sum(slots.values()), "prompts": len(res["items"]), "per_slot": slots, "banner": res.get("banner"), "grader": "lv05_ctxprobe.py result.json slot ok flags", "graded_check": g}
    return rec
def check_dir(d, r, kv="int8", spec="0", drafter=None, norm="token_alpha", banner=True):
    """`ok` or `line_mismatch: why`, from the engine's own lines under d (server.out/server.stdout, engine.log, engine.err; dot directories included). banner=False (the stdin
    protocol engine of the tool harness prints no [server] line) checks only the ktop line, which must be present exactly for ktop arms."""
    lines = file_lines(d, r"^\[server\] .*kv=\S+.*spec=\d+|ktop: routed experts per token")
    s, k = server_and_ktop(lines)
    kl = [l for l in lines if "ktop: routed experts per token" in l]
    if len(set(x.split("basalt generate: ")[-1] for x in kl)) > 1: return f"line_mismatch: more than one distinct ktop line {kl[:3]}"
    if banner and not line_ok(s, k, r, kv=kv, spec=spec, drafter=drafter, norm=norm): return f"line_mismatch: server line {s!r} ktop line {k!r} for r={r}"
    if not banner:
        want = expected_ktop_line(r, norm=norm)
        if (want is None) != (k is None) or (want and not k.endswith(want)): return f"line_mismatch: ktop line {k!r} for r={r}"
    return "ok"
def control_equality(run, a="K8", b="K8ctl"):
    """Per-task equality of the greedy replies of the new engine (KTOP unset) and the control engine on the slice (content, reasoning and tool calls)."""
    def rows(n):
        f = pathlib.Path(run) / n / "coding" / "L6-full" / "responses.jsonl"
        return {r["id"]: r for r in (json.loads(l) for l in f.read_text().splitlines() if l.strip())} if f.exists() else None
    x, y = rows(a), rows(b)
    if x is None or y is None: return None
    key = lambda r: json.dumps([r.get("content"), r.get("reasoning"), r.get("tool_calls")], sort_keys=True)
    ids = sorted(set(x) & set(y)); diff = [i for i in ids if key(x[i]) != key(y[i])]
    return {"arm": a, "control": b, "tasks": len(ids), "equal": len(ids) - len(diff), "differing": diff, "note": "six concurrent workers: batch composition may differ between runs; the count is the measurement"}
def merge_arms(new, old):
    """Arms of `old` fill in what `new` lacks: new arm keys win, missing arms and missing keys are copied."""
    for name, rec in (old.get("arms") or {}).items():
        if name not in new["arms"]: new["arms"][name] = rec; continue
        for k, v in rec.items(): new["arms"][name].setdefault(k, v)
    for k, v in old.items():
        if k not in new: new[k] = v
    return new
def stage_verdict(res, stage, expect=None):
    """(verdict, reasons) from measured fields only. s1: boot, banner, determinism, finite logits, speed, VRAM, DFlash2 numbers; s2/s3/dry: also the slice parts."""
    why, soft = [], []; arms = res.get("arms") or {}
    for n in expect or sorted(arms):
        a = arms.get(n)
        if a is None: why.append(f"{n}: arm missing"); continue
        b = a.get("boot") or {}
        if stage != "dry":
            if not b.get("booted"): why.append(f"{n}: did not boot")
            elif not b.get("line_ok"): why.append(f"{n}: banner lines do not match the arm (line_mismatch)")
            elif b.get("nonfinite"): why.append(f"{n}: non-finite logprobs")
            elif stage != "dry" and not b.get("deterministic"): why.append(f"{n}: repeat requests differ (not deterministic)")
        for part, v in (a.get("part_checks") or {}).items():
            if v != "ok": why.append(f"{n}: {part} {v}")
        if stage in ("s1", "s3"):
            for k in ("native_c1_tok_s", "native_c6_tok_s"):
                if (a.get("speed") or {}).get(k) is None: why.append(f"{n}: speed {k} missing")
            if (a.get("memory") or {}).get("peak_used_mib") is None: why.append(f"{n}: peak VRAM missing")
            d = a.get("dflash2")
            if not d or d.get("tokens_per_window") is None or d.get("c1_tok_s") is None: soft.append(f"{n}: DFlash2 acceptance numbers missing")
            elif d.get("line_ok") is False: soft.append(f"{n}: DFlash2 banner lines do not match the arm")
        if stage != "s1":
            want = (res.get("slice") or {}).get("coding_n") if stage != "dry" else 1
            c = a.get("coding"); t = a.get("tools") or {}; r = a.get("retrieval")
            if not c or c.get("n") != want: why.append(f"{n}: coding responses {c and c.get('n')} of {want}")
            elif c.get("n_ok") != c.get("n"): why.append(f"{n}: coding requests failed {c.get('n') - c.get('n_ok')}")
            need = (res.get("slice") or {}).get("critical_tool_ids", []) + ["toolcall-act1-027"] if stage != "dry" else ["toolcall-ask-011"]
            reps = ["1", "2"] if stage != "dry" else ["1"]
            miss = [f"{x}/rep{p}" for x in need for p in reps if p not in (t.get("rows") or {}).get(x, [])]
            if miss: why.append(f"{n}: tool rows missing {miss}")
            wantp = 80 if stage != "dry" else 1
            if not r or r.get("prompts") != wantp: why.append(f"{n}: retrieval prompts {r and r.get('prompts')} of {wantp}")
    return ("fail" if why else "partial" if soft else "pass"), why + soft
def build(run_dir, graded=None, slice_path=None):
    run = pathlib.Path(run_dir); arms = {}
    for adir in sorted(p for p in run.iterdir() if (p / "arm.json").exists()):
        rec = results_for_arm(adir, graded); arms[rec["arm"]["name"]] = rec
    sl = jload(slice_path) if slice_path else None
    out = {"schema": 1, "run_dir": str(run), "arms": arms, "tier": "Tier 1 discovery data; behavior-changing opt-in experiment; waives no CROWN protocol v1 criterion"}
    ce = control_equality(run)
    if ce: out["control_equality"] = ce
    if sl: out["slice"] = {"seed": sl["seed"], "coding_n": sl["coding"]["n"], "critical_tool_ids": sl["tools"]["critical_ids"]}
    return out
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "armcheck":      # armcheck DIR R [--kv int8] [--spec 0] [--drafter X] [--no-banner]: prints ok | line_mismatch: ...; exit 0 only for ok
        ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("dir"); ap.add_argument("r", type=int); ap.add_argument("--kv", default="int8"); ap.add_argument("--spec", default="0")
        ap.add_argument("--drafter"); ap.add_argument("--no-banner", action="store_true"); a = ap.parse_args(argv)
        v = check_dir(a.dir, a.r, a.kv, a.spec, a.drafter, banner=not a.no_banner); print(v); return 0 if v == "ok" else 1
    if argv and argv[0] == "verdict":       # verdict RESULTS --stage s1|s2|s3|dry [--arms A,B]: prints the verdict, then the reasons
        ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("results"); ap.add_argument("--stage", required=True); ap.add_argument("--arms"); a = ap.parse_args(argv)
        v, why = stage_verdict(jload(a.results) or {}, a.stage, a.arms.split(",") if a.arms else None); print(v); [print("why:", w) for w in why]; return 0
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0]); ap.add_argument("run"); ap.add_argument("--out", required=True); ap.add_argument("--graded"); ap.add_argument("--merge")
    ap.add_argument("--slice", default=str(pathlib.Path(__file__).resolve().parent / "slice.json")); a = ap.parse_args(argv)
    res = build(a.run, jload(a.graded) if a.graded else None, a.slice)
    if a.merge and pathlib.Path(a.merge).exists(): res = merge_arms(res, jload(a.merge) or {})
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1) + "\n"); print(f"wrote {a.out}: arms {sorted(res['arms'])}"); return 0
if __name__ == "__main__":
    sys.exit(main())
