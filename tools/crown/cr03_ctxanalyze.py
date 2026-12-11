#!/usr/bin/env python3
"""CROWN CR-03 Stage 1: analyze lv05_ctxprobe.py run trees with N indexer arms.
  cr03_ctxanalyze.py analyze DIR [DIR ...] [--out analysis.json] [--fp32-layers L,L,L]
  cr03_ctxanalyze.py selftest
DIR holds one directory a context (32768, 131072, 262144), each with one directory an arm (fp32, e4m3, e4m3r, ..., selective) whose result.json
is lv05_ctxprobe.py run's.  Several run directories of the same contexts pool their (disjoint) seeds, as lv05_ctxprobe.py analyze does.
Per arm and context, then pooled: slots ok with the Wilson interval, the paired slot table against the fp32 arm AND against the e4m3 arm (both-ok,
only-the-reference-ok, only-this-arm-ok, neither), the exact McNemar p on the discordant slots, the prompt-level (all three slots) table and its p.
Evidence (`harness_ok`): a measurement only when every arm's own startup line shows exactly the indexer tokens that arm's flags print (fp32: none;
e4m3: indexer-fp8; NAME: indexer-repr=NAME; selective: indexer-repr=e4m3 and indexer-fp32-layers=...), the recorded server command carries the same
flags, the fp32 arm is present, every arm answered the same seeds and every slot was graded.  A missing banner line, another arm's name in a
banner, a missing flag or an ungraded slot makes harness_ok false (exit 1); the counts never decide it."""
import argparse, json, pathlib, sys, tempfile
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
for cand in (HERE, HERE.parent / "leviathan"):
    if (cand / "lv05_ctxprobe.py").exists():
        sys.path.insert(0, str(cand))
        break
import cr03_arms as arms
from lv05_ctxprobe import wilson, mcnemar   # the one estimator of LV-05
def load(dirs):
    """{context: {arm: merged result}} - disjoint seeds of several run directories pooled"""
    by_ctx = {}
    for root in (pathlib.Path(x) for x in dirs):
        for cdir in sorted(p for p in root.iterdir() if p.is_dir()):
            for ad in sorted(p for p in cdir.iterdir() if p.is_dir() and (p / "result.json").exists()):
                r = json.load(open(ad / "result.json"))
                m = by_ctx.setdefault(cdir.name, {}).get(ad.name)
                if m is None:
                    by_ctx[cdir.name][ad.name] = r
                else:
                    seen = {it["seed"] for it in m["items"]}
                    m["items"] += [it for it in r["items"] if it["seed"] not in seen]
                    m["banner"] = m.get("banner") or r.get("banner")
    return by_ctx
def evidence(name, rec, fp32_layers):
    want = arms.expected_tokens(name, fp32_layers) if name in arms.ROW_BYTES or name == "selective" else None
    banner = rec.get("banner", [])
    got, cmd = arms.banner_tokens(banner), arms.cmd_tokens(rec.get("cmd", []))
    ok = want is not None and bool(banner) and got == want and cmd == want
    return {"expected": sorted(want) if want is not None else None, "banner_tokens": sorted(got), "cmd_tokens": sorted(cmd), "banner": banner[:3], "ok": ok}
def pair(ref, arm, seeds):
    """paired slot and prompt tables of `arm` against `ref` over the shared seeds"""
    both = ref_only = arm_only = neither = 0
    p_ref_only = p_arm_only = p_ref = p_arm = 0
    kinds = {}
    for s in seeds:
        for k in range(3):
            x, y = ref[s]["slots"][k], arm[s]["slots"][k]
            both += x["ok"] and y["ok"]; ref_only += x["ok"] and not y["ok"]; arm_only += y["ok"] and not x["ok"]; neither += not x["ok"] and not y["ok"]
            kinds[y["kind"]] = kinds.get(y["kind"], 0) + 1
        ox, oy = all(g["ok"] for g in ref[s]["slots"]), all(g["ok"] for g in arm[s]["slots"])
        p_ref += ox; p_arm += oy; p_ref_only += ox and not oy; p_arm_only += oy and not ox
    return {"both_ok": both, "ref_only_ok": ref_only, "arm_only_ok": arm_only, "neither_ok": neither, "mcnemar_exact_p": round(mcnemar(ref_only, arm_only), 4),
            "prompt_ref_only_all_ok": p_ref_only, "prompt_arm_only_all_ok": p_arm_only, "prompt_mcnemar_exact_p": round(mcnemar(p_ref_only, p_arm_only), 4),
            "arm_miss_kinds": kinds}
def analyze(a):
    fp32_layers = [int(x) for x in a.fp32_layers.split(",")] if a.fp32_layers else []
    by_ctx = load(a.dir)
    res = {"contexts": {}, "evidence": {}, "pooled": {}, "problems": []}
    pool = {}   # arm -> [ok, slots]; (arm, ref) -> [ref_only, arm_only, p_ref_only, p_arm_only]
    names_seen = []
    for cname in sorted(by_ctx):
        arm_recs = by_ctx[cname]
        ev = {nm: evidence(nm, r, fp32_layers) for nm, r in arm_recs.items()}
        res["evidence"][cname] = ev
        for nm, e in ev.items():
            if not e["ok"]:
                res["problems"].append(f"{cname}/{nm}: expected indexer tokens {e['expected']}, banner shows {e['banner_tokens']}, command shows {e['cmd_tokens']}")
        if "fp32" not in arm_recs:
            res["problems"].append(f"{cname}: no fp32 arm")
            continue
        m = {nm: {it["seed"]: it for it in r["items"]} for nm, r in arm_recs.items()}
        seeds = sorted(set.intersection(*(set(v) for v in m.values())))
        broken = set()   # arms whose slots cannot be paired (reported, not crashed on)
        for nm, v in m.items():
            if set(v) != set(seeds):
                res["problems"].append(f"{cname}/{nm}: answered seeds {len(v)} differ from the arms' common {len(seeds)}")
            for s in seeds:
                if len(v[s]["slots"]) != 3 or any("ok" not in g or "kind" not in g for g in v[s]["slots"]):
                    res["problems"].append(f"{cname}/{nm}/seed {s}: slots not graded")
                    broken.add(nm)
        n = len(seeds) * 3
        ctx = {"prompts": len(seeds), "slots": n, "arms": {}}
        for nm in sorted(arm_recs, key=lambda x: (x != "fp32", x != "e4m3", x)):
            if nm in broken:
                continue
            k = sum(g["ok"] for s in seeds for g in m[nm][s]["slots"])
            row = {"ok": k, "ci95": wilson(k, n), "prompts_all_ok": sum(all(g["ok"] for g in m[nm][s]["slots"]) for s in seeds),
                   "bytes_per_cell": arms.arm_bytes_per_cell(nm, fp32_layers) if nm in arms.ROW_BYTES or nm == "selective" else None}
            for refname in ("fp32", "e4m3"):
                if nm != refname and refname in m and refname not in broken:
                    row["vs_" + refname] = pair(m[refname], m[nm], seeds)
                    d = pool.setdefault((nm, refname), [0, 0, 0, 0])
                    t = row["vs_" + refname]
                    d[0] += t["ref_only_ok"]; d[1] += t["arm_only_ok"]; d[2] += t["prompt_ref_only_all_ok"]; d[3] += t["prompt_arm_only_all_ok"]
            ctx["arms"][nm] = row
            p = pool.setdefault(nm, [0, 0, 0]); p[0] += k; p[1] += n; p[2] += len(seeds)
            if nm not in names_seen:
                names_seen.append(nm)
        res["contexts"][cname] = ctx
    for nm in names_seen:
        ok, n, prompts = pool[nm]
        row = {"ok": ok, "slots": n, "ci95": wilson(ok, n), "prompts": prompts,
               "bytes_per_cell": arms.arm_bytes_per_cell(nm, fp32_layers) if nm in arms.ROW_BYTES or nm == "selective" else None}
        for refname in ("fp32", "e4m3"):
            d = pool.get((nm, refname))
            if d:
                row["vs_" + refname] = {"ref_only_ok": d[0], "arm_only_ok": d[1], "discordant_margin": d[0] - d[1], "mcnemar_exact_p": round(mcnemar(d[0], d[1]), 4),
                                        "prompt_ref_only_all_ok": d[2], "prompt_arm_only_all_ok": d[3], "prompt_mcnemar_exact_p": round(mcnemar(d[2], d[3]), 4)}
        res["pooled"][nm] = row
    res["harness_ok"] = bool(res["contexts"]) and not res["problems"] and all(c["slots"] > 0 for c in res["contexts"].values())
    txt = json.dumps(res, indent=1)
    if a.out:
        pathlib.Path(a.out).write_text(txt)
    print(txt)
    return 0 if res["harness_ok"] else 1
# ---- selftest: a synthetic tree; the estimator, the pairing and every way harness_ok must fail ----
def _slots(oks):
    return [{"name": f"p{i}", "want": "X", "got": "X" if o else "Y", "ok": bool(o), "kind": "ok" if o else "decoy"} for i, o in enumerate(oks)]
def _write(root, ctx, name, oks_by_seed, banner_tokens, cmd_extra, layers=None):
    d = root / ctx / name
    d.mkdir(parents=True)
    line = "[server] qwen4-35b-a3b-nvfp4  ctx=32768 kv=nvfp4 greedy " + " ".join(banner_tokens) + " max-running=1 spec=0 temp=1.0"
    rec = {"cmd": ["basalt", "serve", "--kv", "nvfp4"] + cmd_extra, "env": {}, "banner": [line.replace("  ", " ")],
           "items": [{"seed": s, "prompt_tokens": 25000, "reply": "", "slots": _slots(o), "s": 1.0} for s, o in oks_by_seed.items()]}
    (d / "result.json").write_text(json.dumps(rec))
def selftest():
    import subprocess, shutil
    lv = HERE.parent / "leviathan" / "lv05_ctxprobe.py"
    if lv.exists():   # the grader of the probe itself must still accept and reject what it should
        subprocess.run([sys.executable, str(lv), "selftest"], check=True, capture_output=True)
    assert abs(wilson(50, 100)[0] - 0.4038) < 1e-3 and abs(mcnemar(18, 3) - 0.0015) < 5e-4, "estimators differ from LV-05's (18 vs 3 -> p 0.0015)"
    seeds = range(10)
    good_fp32 = {s: [1, 1, 1] for s in seeds}
    arm_e4m3 = {s: ([1, 1, 1] if s > 2 else [1, 0, 1]) for s in seeds}   # 3 slots lost against fp32
    arm_g4 = {s: [1, 1, 1] for s in seeds}
    def tree(mut=None):
        t = pathlib.Path(tempfile.mkdtemp(prefix="cr03_self_"))
        spec = {"fp32": (good_fp32, [], []), "e4m3": (arm_e4m3, ["indexer-fp8"], ["--indexer-fp8"]), "e4m3g4": (arm_g4, ["indexer-repr=e4m3g4"], ["--indexer-repr", "e4m3g4"])}
        if mut:
            mut(spec)
        for nm, (o, bt, cx) in spec.items():
            _write(t, "32768", nm, o, bt, cx)
        return t
    def run(t):
        out = t / "analysis.json"
        ns = argparse.Namespace(dir=[str(t)], out=str(out), fp32_layers="")
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            rc = analyze(ns)
        return rc, json.load(open(out))
    t = tree()
    rc, r = run(t)
    assert rc == 0 and r["harness_ok"], r["problems"]
    p = r["pooled"]
    assert p["fp32"]["ok"] == 30 and p["e4m3"]["ok"] == 27 and p["e4m3g4"]["ok"] == 30, p
    v = p["e4m3"]["vs_fp32"]
    assert (v["ref_only_ok"], v["arm_only_ok"], v["discordant_margin"]) == (3, 0, 3) and v["mcnemar_exact_p"] == 0.25, v
    assert p["e4m3g4"]["vs_e4m3"]["arm_only_ok"] == 3 and "vs_fp32" in p["e4m3g4"], p["e4m3g4"]
    assert p["e4m3g4"]["bytes_per_cell"] == 370 and p["fp32"]["bytes_per_cell"] == 1290 and p["e4m3"]["bytes_per_cell"] == 330
    shutil.rmtree(t)
    # an arm's own banner line missing: harness_ok must fail
    t = tree(lambda sp: sp.__setitem__("e4m3g4", (arm_g4, [], ["--indexer-repr", "e4m3g4"])))
    rc, r = run(t)
    assert rc == 1 and not r["harness_ok"] and any("e4m3g4" in x for x in r["problems"]), "a missing banner line did not fail the harness"
    shutil.rmtree(t)
    # another arm's name in a banner
    t = tree(lambda sp: sp.__setitem__("e4m3g4", (arm_g4, ["indexer-repr=e4m3g8"], ["--indexer-repr", "e4m3g4"])))
    rc, r = run(t)
    assert rc == 1 and not r["harness_ok"], "a wrong name in a banner did not fail the harness"
    shutil.rmtree(t)
    # the flag missing from the recorded command
    t = tree(lambda sp: sp.__setitem__("e4m3g4", (arm_g4, ["indexer-repr=e4m3g4"], [])))
    rc, r = run(t)
    assert rc == 1 and not r["harness_ok"], "a missing command flag did not fail the harness"
    shutil.rmtree(t)
    # the fp32 arm carrying an indexer token
    t = tree(lambda sp: sp.__setitem__("fp32", (good_fp32, ["indexer-fp8"], [])))
    rc, r = run(t)
    assert rc == 1 and not r["harness_ok"], "an fp32 banner with indexer-fp8 did not fail the harness"
    shutil.rmtree(t)
    # an ungraded slot and a missing seed
    t = tree(lambda sp: sp.__setitem__("e4m3g4", ({**arm_g4, 3: [1, 1]}, ["indexer-repr=e4m3g4"], ["--indexer-repr", "e4m3g4"])))
    rc, r = run(t)
    assert rc == 1 and not r["harness_ok"], "an ungraded slot did not fail the harness"
    shutil.rmtree(t)
    t = tree(lambda sp: sp.__setitem__("e4m3g4", ({s: v for s, v in arm_g4.items() if s != 4}, ["indexer-repr=e4m3g4"], ["--indexer-repr", "e4m3g4"])))
    rc, r = run(t)
    assert rc == 1 and not r["harness_ok"], "an arm that skipped a seed did not fail the harness"
    shutil.rmtree(t)
    # no banner at all in any arm
    t = tree()
    for f in t.rglob("result.json"):
        j = json.load(open(f)); j["banner"] = []; f.write_text(json.dumps(j))
    rc, r = run(t)
    assert rc == 1 and not r["harness_ok"], "empty banners did not fail the harness"
    shutil.rmtree(t)
    print("selftest ok: pairing, McNemar and Wilson as LV-05's; harness_ok fails on a missing banner line, a wrong arm name, a missing flag, an fp32 arm with an indexer "
          "token, an ungraded slot, a skipped seed and empty banners")
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    sub.add_parser("selftest")
    z = sub.add_parser("analyze"); z.add_argument("dir", nargs="+"); z.add_argument("--out"); z.add_argument("--fp32-layers", default="")
    a = ap.parse_args()
    if a.c == "selftest":
        selftest()
    else:
        sys.exit(analyze(a))
