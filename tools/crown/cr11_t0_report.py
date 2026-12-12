#!/usr/bin/env python3
"""CR11 Tier 0 grader (run by job_cr11_t0.sh on esnixi, and on the Mac for tests).
  cr11_t0_report.py --out RUNDIR --steps eq,acc,inert --engine E --rc RC --pack P --r0mkv M --v24 BIN
Reads the probe.json files spec_probe_crown.py wrote under RUNDIR/{eq/<kv>,acc/<name>,inert/<rc|rck8v5>}/ and the engine's own server banner and
draft-list lines (server.out, vocab_lines.txt) and writes RUNDIR/{eq,acc,inert}.verdict (exactly pass or fail), RUNDIR/t0_report.json and a text table.
Hashes of two requests count as equal only when both are complete (identity_guard) and no part is inferred from file names."""
import argparse, json, pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import identity_guard as guard

KINDS = ("text", "code", "reasoning", "json", "tool")


def load(p):
    try: return json.loads((pathlib.Path(p) / "probe.json").read_text())
    except Exception as ex: return {"_error": repr(ex)}


def read(p):
    try: return pathlib.Path(p).read_text(errors="replace")
    except Exception: return ""


def last_kv(cmd):
    return cmd[len(cmd) - cmd[::-1].index("--kv")] if "--kv" in cmd else None


def mode_checks(tag, run, probe, mode, engine, pack, kv, bad):
    """Common loading checks for one mode: engine, pack, last --kv, banner kv=, session line. Returns the mode record or None."""
    if "_error" in probe: bad.append(f"{tag} {mode}: no probe.json ({probe['_error'][:80]})"); return None
    m = probe.get("modes", {}).get(mode)
    if not m or not m.get("loaded"): bad.append(f"{tag} {mode} not loaded"); return None
    if probe.get("engine") != engine: bad.append(f"{tag} {mode} engine {probe.get('engine')} is not {engine}")
    if probe.get("pack") != pack: bad.append(f"{tag} {mode} pack {probe.get('pack')} is not {pack}")
    if not any(engine in c for c in m["cmd"]): bad.append(f"{tag} {mode} cmd does not run {engine}")
    if kv and last_kv(m["cmd"]) != kv: bad.append(f"{tag} {mode} last --kv is {last_kv(m['cmd'])}, not {kv}")
    banner = read(pathlib.Path(run) / mode / "server.out")
    if kv and not re.search(rf"\bkv={kv}\b", banner): bad.append(f"{tag} {mode} server banner lacks kv={kv}")
    if not any("session is up (engine 0.7.2)" in l for l in (m.get("engine_lines") or [])): bad.append(f"{tag} {mode} engine log lacks its session line")
    return m


def spec_checks(tag, m, bad):
    if not (m.get("windows") or 0) > 0 or m.get("acc_pct") is None: bad.append(f"{tag} dflash8 shows no speculative windows (acc= lines)")
    elif not (m.get("tokens_per_window") or 0) > 1: bad.append(f"{tag} dflash8 tokens per window {m.get('tokens_per_window')} is not above 1")


def compare(tag, a, b, bad, na="a", nb="b"):
    """Equal greedy hashes of two mode records, per kind: single request and the conc-6 batch. Returns the number of compared items."""
    n = 0
    for kind in KINDS:
        ea, eb = (a.get("equivalence") or {}).get(kind), (b.get("equivalence") or {}).get(kind)
        wa, wb = guard.why(ea), guard.why(eb)
        if wa or wb or not ea.get("sha") or not eb.get("sha"): bad.append(f"{tag} {kind} incomplete: {na} {wa}, {nb} {wb}")
        elif ea["sha"] != eb["sha"] or ea["completion_tokens"] != eb["completion_tokens"]: bad.append(f"{tag} {kind} differs ({na} {ea['sha'][:12]}/{ea['completion_tokens']} vs {nb} {eb['sha'][:12]}/{eb['completion_tokens']})")
        else: n += 1
        key = f"{kind}_c6"
        ca, cb = (a.get("equivalence_conc") or {}).get(key), (b.get("equivalence_conc") or {}).get(key)
        if not isinstance(ca, list) or not isinstance(cb, list) or len(ca) != 6 or len(cb) != 6: bad.append(f"{tag} {key} missing or error: {na} {ca if not isinstance(ca, list) else 'ok'}, {nb} {cb if not isinstance(cb, list) else 'ok'}"); continue
        ma, mb = (a.get("equivalence_conc_meta") or {}).get(key), (b.get("equivalence_conc_meta") or {}).get(key)
        for i in range(6):
            ra = {"finish_reason": (ma or [{}] * 6)[i].get("finish_reason"), "completion_tokens": (ma or [{}] * 6)[i].get("completion_tokens")}
            rb = {"finish_reason": (mb or [{}] * 6)[i].get("finish_reason"), "completion_tokens": (mb or [{}] * 6)[i].get("completion_tokens")}
            if guard.why(ra) or guard.why(rb): bad.append(f"{tag} {key}[{i}] incomplete: {na} {guard.why(ra)}, {nb} {guard.why(rb)}")
            elif ca[i] != cb[i] or ra["completion_tokens"] != rb["completion_tokens"]: bad.append(f"{tag} {key}[{i}] differs")
            else: n += 1
    return n


def summary(m):
    cells = {}
    for c in m.get("cells") or []:
        if "aggregate_tok_s" in c: cells.setdefault(f"c{c['conc']}", []).append(c["aggregate_tok_s"])
    return {"acc_pct": m.get("acc_pct"), "tokens_per_window": m.get("tokens_per_window"), "windows": m.get("windows"),
            "agg_tok_s_mean": {k: round(sum(v) / len(v), 1) for k, v in cells.items()}, "drafter_lines": m.get("drafter_lines"), "boot_s": m.get("boot_s")}


def list_lines(run, mode):
    return read(pathlib.Path(run) / mode / "vocab_lines.txt")


def grade_eq(out, a, res):
    bad = []; rep = {}
    for kv in ("int8", "k8v5", "nvfp4"):
        run = pathlib.Path(out) / "eq" / kv; p = load(run); tag = f"eq {kv}"
        s0 = mode_checks(tag, run, p, "spec0", a.engine, a.pack, kv, bad); d8 = mode_checks(tag, run, p, "dflash8", a.engine, a.pack, kv, bad)
        if not (s0 and d8): continue
        spec_checks(tag, d8, bad)
        if "drafter=dflash2" not in read(run / "dflash8" / "server.out"): bad.append(f"{tag} dflash8 banner lacks drafter=dflash2")
        n = compare(tag, s0, d8, bad, "spec0", "dflash8")
        rep[kv] = {"compared_items": n, "spec0": summary(s0), "dflash8_default_list": summary(d8), "default_list_lines": list_lines(run, "dflash8").splitlines()}
    res["eq"] = rep; return bad


def grade_acc(out, a, res):
    bad = []; rep = {}
    for kv in ("int8", "k8v5", "nvfp4"):
        run = pathlib.Path(out) / "acc" / f"new-{kv}-24k"; p = load(run); tag = f"acc new {kv} 24k"
        d8 = mode_checks(tag, run, p, "dflash8", a.engine, a.pack, kv, bad)
        if not d8: continue
        spec_checks(tag, d8, bad)
        lines = list_lines(run, "dflash8")
        if not re.search(r"draft vocabulary: 24000 tokens from", lines): bad.append(f"{tag} engine log lacks 'draft vocabulary: 24000 tokens from'")
        if not re.search(r"draft head over 24000 listed tokens", lines): bad.append(f"{tag} engine log lacks 'draft head over 24000 listed tokens'")
        if a.v24 not in " ".join(d8["cmd"]): bad.append(f"{tag} cmd lacks --draft-vocab {a.v24}")
        ref = load(pathlib.Path(out) / "eq" / kv); s0 = (ref.get("modes") or {}).get("spec0")
        n = 0
        if s0: n = compare(f"{tag} vs spec0", s0, d8, bad, "spec0", "dflash8-24k")
        else: bad.append(f"{tag}: no spec0 record from the eq part to compare with")
        full = ((res.get("eq") or {}).get(kv) or {}).get("dflash8_default_list")
        rep[kv] = {"compared_items_vs_spec0": n, "dflash8_24k": summary(d8), "dflash8_default_list": full, "list_lines": lines.splitlines()}
    ref = {}
    for name, extra24 in (("default", False), ("24k", True)):
        run = pathlib.Path(out) / "acc" / f"r0mkv-nvfp4-{name}"; p = load(run); tag = f"acc R0M-KV {name}"
        d8 = mode_checks(tag, run, p, "dflash8", a.engine, a.r0mkv, "nvfp4", bad)
        if not d8: continue
        spec_checks(tag, d8, bad)
        if extra24 and not re.search(r"draft vocabulary: 24000 tokens from", list_lines(run, "dflash8")): bad.append(f"{tag} engine log lacks 'draft vocabulary: 24000 tokens from'")
        ref[name] = summary(d8)
    rep["r0mkv_reference_nvfp4"] = ref
    res["acc"] = rep; return bad


def grade_inert(out, a, res):
    bad = []; rep = {}
    runs = {n: pathlib.Path(out) / "inert" / n for n in ("rc", "rck8v5")}
    p = {n: load(r) for n, r in runs.items()}; items = 0
    for mode in ("spec0", "dflash8"):
        m = {}
        for n, eng in (("rc", a.rc), ("rck8v5", a.engine)):
            m[n] = mode_checks(f"inert {n}", runs[n], p[n], mode, eng, a.r0mkv, "nvfp4", bad)
            if m[n] and mode == "dflash8": spec_checks(f"inert {n}", m[n], bad)
        if m["rc"] and m["rck8v5"]:
            items += compare(f"inert {mode}", m["rc"], m["rck8v5"], bad, "rc", "rc-k8v5")
            rep[mode] = {n: summary(m[n]) for n in m}
    rep["compared_items"] = items
    res["inert"] = rep; return bad


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True); ap.add_argument("--steps", default="eq,acc,inert")
    ap.add_argument("--engine", required=True); ap.add_argument("--rc", required=True); ap.add_argument("--pack", required=True)
    ap.add_argument("--r0mkv", required=True); ap.add_argument("--v24", required=True)
    a = ap.parse_args(argv); out = pathlib.Path(a.out); steps = a.steps.split(","); res = {}; verdicts = {}
    for name, fn in (("eq", grade_eq), ("acc", grade_acc), ("inert", grade_inert)):
        if name not in steps: continue
        try: bad = fn(out, a, res)
        except Exception as ex: bad = [f"grader error: {ex!r}"]
        verdicts[name] = {"verdict": "fail" if bad else "pass", "problems": bad}
        (out / f"{name}.verdict").write_text(verdicts[name]["verdict"] + "\n")
        for b in bad: print(f"grader {name}: {b}", file=sys.stderr)
    res["verdicts"] = verdicts
    (out / "t0_report.json").write_text(json.dumps(res, indent=1))
    for kv, r in (res.get("eq") or {}).items():
        d = r["dflash8_default_list"]; print(f"eq {kv}: {r['compared_items']} equal items; dflash8 default list acc {d['acc_pct']}% tokens/window {d['tokens_per_window']} windows {d['windows']}")
    for kv, r in (res.get("acc") or {}).items():
        if kv.startswith("r0mkv"): print("R0M-KV reference nvfp4:", {k: (v["acc_pct"], v["tokens_per_window"]) for k, v in r.items()}); continue
        d = r["dflash8_24k"]; print(f"acc {kv} 24K: acc {d['acc_pct']}% tokens/window {d['tokens_per_window']} windows {d['windows']}; {r['compared_items_vs_spec0']} items equal to spec0")
    if "inert" in res: print("inert:", res["inert"].get("compared_items"), "items compared")
    for n, v in verdicts.items(): print(f"{n} verdict: {v['verdict']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
