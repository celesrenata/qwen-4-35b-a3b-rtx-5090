#!/usr/bin/env python3
"""PHOENIX Stage 1 v6 CPU certification: W3 (P cells, UNQUALIFIED by owner exception; window slot 3) through the REAL certified machinery, as tests/phoenix/stage1_certify.py does for the
full stage (campaign.Controller.run with admission, authorization, memory monitor, release check, evidence classification; the quantize executor; baseline_harness; the plan's own
guard, gate and summary steps; the real client tools). Substitutions: stage1_certify's (stub engine, packs, nvidia-smi, port, run roots, temporary ledger) plus
  - prior evidence: W1 v4's real verdicts from esnixi (results/phoenix/reforge/host/w1-v4-gates/, pulled from /var/lib/foxfire/runs/phoenix-s1-w1-r4/gates) copied into the
    sandbox's window-1 run root with their run_root field rewritten to it (the run-root substitution, applied to evidence instead of argv);
  - the S1-09 diagnostic cells' engine: tests/phoenix/stub_score_serve.py (the FLIGHTCHECK stub has no `--serve` stdin protocol); serve_stdin, the guard and the validator are real.
Positive: every step runs, exit 0, verdicts pass/recorded, summary pass. Negatives (the v5 mechanisms): a missing prior verdict refuses the plan at pre-w2 before any cell; a
failed cell (S1-10) skips only its dependent (S1-11) and every other step still runs, gate-final exits 1; a hanging cell (S1-18) is killed by its guard and skips only S1-19;
admission at window start keeps the 210 s reserve and 30 s margin. v6 negatives: a missing prior verdict refuses at pre-w3; a hanging P-03 (the #1734 signature) is killed by
its guard, recorded as the suspected engine defect, and every other step still runs; every P verdict carries qualification UNQUALIFIED and is never `pass`.
  stage1_certify_v6.py [--out results/phoenix/reforge/certification-v6.json]"""
from __future__ import annotations
import copy
import json
import pathlib
import shutil
import sys
import tempfile
import time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stage1_certify as c  # noqa: E402
import stage1_cells as sc  # noqa: E402
import yaml  # noqa: E402
ROOT = c.ROOT
OUT = ROOT / "results" / "phoenix" / "reforge" / "certification-v6.json"
PRIORS = {1: ROOT / "results" / "phoenix" / "reforge" / "host" / "w1-v4-gates", 2: ROOT / "results" / "phoenix" / "reforge" / "host" / "w2-v5-gates"}
SHIM = HERE / "stub_score_serve.py"
W = 3
def spec_of(mutate=None) -> dict:
    rec = next(p for p in c.load_frozen()["plans"] if p["window"] == W)
    spec = yaml.safe_load((ROOT / rec["spec_path"]).read_text())
    for cmd in spec["commands"]:
        a = cmd["argv"]
        if cmd["id"] in sc.DX_CELLS:
            i = a.index("--serve")
            a[i - 1:i + 1] = [sys.executable, str(SHIM)]
    if mutate:
        mutate(spec)
    return spec
def stage_prior(pkg, drop=()) -> None:
    for w, src in PRIORS.items():
        dst = c.window_run_root(pkg.sb, w) / "gates"
        dst.mkdir(parents=True, exist_ok=True)
        for f in src.glob("*.verdict.json"):
            d = json.loads(f.read_text())
            if d.get("cell") in drop:
                continue
            d["run_root"] = str(c.window_run_root(pkg.sb, w))
            (dst / f.name).write_text(json.dumps(d))
def package(tmp, mutate=None, drop=()) -> c.Package:
    pkg = c.Package(tmp, windows=())
    pkg.prepare(W, spec_of(mutate))
    pkg.manifest["plans"] = [pkg.recs[W]]
    stage_prior(pkg, drop)
    return pkg
def verdicts(res) -> dict:
    g = res["run_root"] / "gates"
    return {p.name.removesuffix(".verdict.json"): json.loads(p.read_text()).get("verdict") for p in g.glob("*.verdict.json")} if g.is_dir() else {}
def inner(spec, cid, argv):
    cmd = next(x for x in spec["commands"] if x["id"] == cid)
    a = cmd["argv"]
    g = a.index("guard")
    k = a.index("--", g)
    cmd["argv"] = a[:k + 1] + argv
def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    frozen = c.load_frozen()
    static = c.contracts(frozen)
    rows, negs = {}, []
    t0 = time.time()
    with tempfile.TemporaryDirectory(prefix="ph-cert5-") as t:
        pkg = package(pathlib.Path(t) / "pos")
        res = pkg.run_window(W)
        v = verdicts(res)
        steps = [x["id"] for x in pkg.specs[W]["commands"]]
        summ = json.loads((res["run_root"] / "gates" / "summary.json").read_text())
        launching = frozen["phoenix"]["windows"][0]["launching_cells"]
        measured = [cid for cid in launching if any(m.get("step") == cid for m in res["commands"].get(cid, {}).get("measurements", []))]
        rows = {"status": res["plan"].get("status"), "outcome": (res["result"] or {}).get("outcome"), "release_ok": (res["plan"].get("release") or {}).get("ok"),
                "steps_run": len(res["commands"]), "steps_planned": len(steps), "all_rc0": all(x.get("returncode") == 0 for x in res["commands"].values()),
                "verdicts": v, "summary": summ, "launching": launching, "measured": measured, "admitted_with_s": res["plan"].get("admitted_with_s"), "production_calls": pkg.sb.prod_calls()}
        quals = {k: json.loads((res["run_root"] / "gates" / f"{k}.verdict.json").read_text()).get("qualification", {}).get("status") for k in sc.UNQUALIFIED_RUN + ("P-07",)}
        rows["qualification"] = quals
        pos_ok = (rows["all_rc0"] and rows["steps_run"] == rows["steps_planned"] and rows["outcome"] == "completed" and rows["release_ok"] and summ["verdict"] == "pass"
                  and sorted(measured) == sorted(launching) and all(x in ("pass", "recorded") for x in v.values())
                  and all(q == "UNQUALIFIED" for q in quals.values()) and not any(v.get(k) == "pass" for k in sc.UNQUALIFIED_RUN))
        adm = c.admission_table(pkg)
        pkg.sb.cleanup()
        pkg = package(pathlib.Path(t) / "n1", drop=("S1-05",))
        r = pkg.run_window(W)
        ran = [x for x in r["commands"] if not x.startswith("version_")]
        negs.append(c.neg("W1 v4 verdict of S1-05 missing", "pre-w3 exits 5; no cell runs", {"ran": ran, "pre_rc": r["commands"].get("pre-w3", {}).get("returncode")},
                          ran == ["pre-w3"] and r["commands"]["pre-w3"]["returncode"] not in (0, None)))
        pkg.sb.cleanup()
        pkg = package(pathlib.Path(t) / "n1b", drop=("S1-18",))
        r = pkg.run_window(W)
        ran = [x for x in r["commands"] if not x.startswith("version_")]
        negs.append(c.neg("W2 v5 verdict of S1-18 missing", "pre-w3 exits 5; no cell runs", {"ran": ran}, ran == ["pre-w3"]))
        pkg.sb.cleanup()
        def hang(s):
            inner(s, "P-03", [sys.executable, "-c", "import time; time.sleep(600)"])
            cmd = next(x for x in s["commands"] if x["id"] == "P-03")
            cmd["argv"][cmd["argv"].index("--timeout", cmd["argv"].index("guard")) + 1] = "3"
        pkg = package(pathlib.Path(t) / "n3", mutate=hang)
        r = pkg.run_window(W)
        v = verdicts(r)
        d03 = json.loads((r["run_root"] / "gates" / "P-03.verdict.json").read_text())
        others = [x for x in ("P-01", "P-02", "P-04", "P-05", "P-06") if v.get(x) != "recorded"]
        negs.append(c.neg("P-03 hangs (the #1734 signature)", "guard kills it, P-03 fail with dflash2_1734_signature suspected, the other P cells recorded, all steps ran",
                          {"P-03": v.get("P-03"), "sig": d03["measured"].get("dflash2_1734_signature"), "others_not_recorded": others, "steps_run": len(r["commands"])},
                          v.get("P-03") == "fail" and (d03["measured"].get("dflash2_1734_signature") or {}).get("suspected") and not others
                          and len(r["commands"]) == len(pkg.specs[W]["commands"])))
        pkg.sb.cleanup()
    adm_ok = all(x["admitted"] and x["slack_s"] >= 30 for x in adm)
    neg_ok = all(x["ok"] for x in negs)
    for x in negs:
        print(f"{'ok  ' if x['ok'] else 'FAIL'} {x['case']}: {json.dumps(x['observed'])[:300]}")
    print(json.dumps({k: rows[k] for k in ("status", "outcome", "release_ok", "steps_run", "steps_planned", "all_rc0", "admitted_with_s")}))
    doc = {"schema": "phoenix-stage1-certification-v6", "manifest": str(c.FROZEN.relative_to(ROOT)), "manifest_sha256": c.pr.sha256_file(c.FROZEN), "static_contracts": static,
           "positive": rows, "positive_ok": pos_ok, "admission_at_start": adm, "admission_ok": adm_ok, "negatives": negs, "negatives_all_caught": neg_ok,
           "substitutions": c.pr.SUBSTITUTIONS + c.PHOENIX_SUBSTITUTIONS + [{"id": "prior-evidence", "real": "/var/lib/foxfire/runs/phoenix-s1-w1-r4/gates and phoenix-s1-w2-r5/gates", "stub": "the same files, run_root rewritten"},
                                                                       {"id": "dx-engine", "real": "U7 basalt --serve score= mode", "stub": "tests/phoenix/stub_score_serve.py"}],
           "unchanged_since_v4_certification": "controller, launcher, memory monitor, authorization, over-budget and restoration negatives: results/phoenix/reforge/certification.json (v4, all_ok)",
           "wall_s": round(time.time() - t0, 1), "all_ok": bool(pos_ok and adm_ok and neg_ok and not static),
           "note": "CPU stub certification of orchestration and of the validation path; not a model qualification."}
    pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n")
    print(f"positive {pos_ok}; admission {adm_ok}; negatives {neg_ok}; static {len(static)}")
    return 0 if doc["all_ok"] else 1
if __name__ == "__main__":
    sys.exit(main())
