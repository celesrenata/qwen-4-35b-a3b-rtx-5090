#!/usr/bin/env python3
"""FOXFIRE CONVERGENCE CPU stub certification (no GPU, no production access, temporary ledger only), the method of tests/phoenix/breakout_certify.py: the four frozen CONVERGENCE plans run through the REAL
certified machinery (campaign.Controller.run with admission, authorization lookup, memory monitor, release check, evidence classification; baseline_harness; the plans' own guard, gate and summary steps;
convergence_validate.py; the real client tools: agent_load through occ_load.py, breakout_drive, convergence_drive, server_regress_breakout, gridlock_accounting, hc8_verify). Substituted: the engine binaries
(stub_convergence.py behind tests/phoenix/stub_breakout.py behind the FLIGHTCHECK stub engine), the expert harness and the GPU test programs (stub programs next to bin/basalt), the packs (R0 and the MTP1207
candidate are SMALL VALID .basalt files, so hc8_verify parses real headers and a real hc8 entry table), nvidia-smi, nsys (the FLIGHTCHECK shim), the `--serve` scorer, ports, run roots, the production stop and the ledger.
The stub never writes a verdict or a validator input.
NOT vacuous: a positive run counts a cell only when it ran (return code 0 and its FOXFIRE_MEASURE line) AND its verdict is `recorded` (never `pass`, never missing); the targeted negatives prove that the NEW parts
can fail: a hung cell is killed, its dependents (the 128K cells through the memory gate) are skipped, deleted evidence fails the cell, a wrong engine hash fails it, a prompt that is configured but not occupied
fails, sessions that never decode together fail the active-count assertion, a batch check without the controls fails, and a candidate pack that differs in a target hc8 entry is recorded as NOT drafter-only.
  convergence_certify.py [--out results/phoenix/convergence/certification.json]"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import re
import struct
import subprocess
import sys
import tempfile
import time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stage1_certify as c  # noqa: E402
import yaml  # noqa: E402
ROOT = c.ROOT
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
sys.path.insert(0, str(ROOT / "tools" / "mtp1207"))
import convergence_cells as cc  # noqa: E402
OUT = ROOT / "results" / "phoenix" / "convergence" / "certification.json"
c.FROZEN = ROOT / "results" / "phoenix" / "convergence" / "frozen" / "convergence-frozen-plans.json"
SHIM_SCORE = HERE / "stub_score_cut_serve.py"
STUB = HERE / "stub_convergence.py"
VALIDATOR = ROOT / "tools" / "phoenix" / "convergence_validate.py"
SCORE_CELLS = ("CV-S109-dx-c8192-a", "CV-S109-dx-c8192-b")
_STAGE1_SANDBOX = c.stage1_sandbox
_STAGE1_SUBSTITUTE = c.substitute
WINDOWS = (1, 2, 3, 4, 5)
SECTIONS = ("tokenizer/merges.txt", "tokenizer/token_type.json", "tokenizer/tokenizer.json", "tokenizer/vocab.json", "dense", "dense.index", "experts", "experts.layout", "gguf", "mtp/dense", "mtp/dense.index",
            "mtp/experts", "hc8", "meta")
def hc8_blob(target: bytes, mtp: bytes) -> bytes:
    ent = struct.Struct("<128sIIIIQQ")
    names = ["layers.0.attn_hyper_connection.weight", "mtp.attn_hyper_connection.input_mix_weight_up.weight"]
    off = 512
    ents, data = [], b""
    for n, d in zip(names, (target, mtp)):
        ents.append(ent.pack(n.encode(), 1, len(d), 0, 0, off + len(data), len(d)))
        data += d
    head = struct.pack("<8sII", b"BASALTH8", 1, len(ents)) + b"".join(ents)
    return head + b"\0" * (off - len(head)) + data
def make_pack(path: pathlib.Path, *, mtp_tag: bytes, hc8_target: bytes = b"T" * 64, hc8_mtp: bytes | None = None) -> None:
    """A SMALL VALID version-2 .basalt file: a 64 KiB header (section table with real SHA-256 digests) and one tiny payload per section; hc8 holds a real BASALTH8 entry table with one target and one MTP matrix."""
    pay = {n: (n.encode() * 4) for n in SECTIONS}
    for n in ("mtp/dense", "mtp/experts", "meta"):
        pay[n] = mtp_tag + n.encode()
    pay["hc8"] = hc8_blob(hc8_target, hc8_mtp if hc8_mtp is not None else b"M" * 64 + mtp_tag)
    head = bytearray(64 << 10)
    off = 1 << 16
    ent = struct.Struct("<64sQQ32s16s")
    body = b""
    for i, n in enumerate(SECTIONS):
        d = pay[n]
        ent.pack_into(head, struct.calcsize("<8sIIQ40s") + i * ent.size, n.encode(), off + len(body), len(d), hashlib.sha256(d).digest(), b"")
        body += d + b"\0" * ((-len(d)) % 256)
    struct.pack_into("<8sIIQ40s", head, 0, b"BASALTMF", 2, len(SECTIONS), off + len(body), b"")
    path.write_bytes(bytes(head) + body)
def sandbox(tmp: pathlib.Path, per_engine: dict | None = None, mtp_pack_kw: dict | None = None, **cfg):
    sb = _STAGE1_SANDBOX(tmp, **cfg)
    for key in cc.ENGINES:
        if key != "U7":
            sb._engine(key)
    base = json.loads((sb.engines["U7"] / "stub-config.json").read_text())
    base.update(tok_s=50.0)       # a decode slow enough that sessions started one prefill apart still decode together (the stub's default 20,000 tok/s ends a canned answer before the next session starts)
    for key in cc.ENGINES:
        d = dict(base, **((per_engine or {}).get(key) or {}))
        (sb.engines[key] / "stub-config.json").write_text(json.dumps(d))
        exe = sb.engines[key] / "bin" / "basalt"
        exe.write_text(f"#!{sys.executable}\n# stub engine {key} (CONVERGENCE)\nimport sys; sys.path.insert(0, {str(HERE)!r}); import stub_convergence; sys.exit(stub_convergence.main(sys.argv))\n")
        exe.chmod(0o755)
    for key, progs in (("XH", ("qwen4exp_expert_e2e_bench",)), ("GT", ("conversation_snapshot_test", "qsa_scores_parity"))):
        for pname in progs:
            f = sb.engines[key] / "bin" / pname
            f.write_text(f"#!{sys.executable}\nimport sys; sys.path.insert(0, {str(HERE)!r}); import stub_convergence; sys.exit(stub_convergence.main(sys.argv))\n")
            f.chmod(0o755)
    r0 = pathlib.Path(sb.env["FOXFIRE_PACK"])
    make_pack(r0, mtp_tag=b"r0")
    cand = sb.tmp / "packs" / "qwen4-radixark-nvfp4-text.r0-mtp1207.basalt"
    make_pack(cand, mtp_tag=b"12", **(mtp_pack_kw or {}))
    sb.env["FOXFIRE_PACK_MTP1207"] = str(cand)
    return sb
def substitute(sb, spec: dict, n: int, engine_sha: str, shas: dict) -> dict:
    spec = _STAGE1_SUBSTITUTE(sb, spec, n, engine_sha)
    real = {k: e["bin_sha256"] for k, e in cc.ENGINES.items()}
    def fix(a):
        if not isinstance(a, str):
            return a
        for k in real:
            a = a.replace(real[k], shas[k])
        return re.sub(re.escape(c.HOST_RUN) + r"/convergence-w(\d)-r\d+", lambda m: str(c.window_run_root(sb, int(m.group(1)))), a)
    for cmd in spec["commands"]:
        cmd["argv"] = [fix(a) for a in cmd["argv"]]
        for k, v in list(cmd.items()):
            if isinstance(v, str):
                cmd[k] = fix(v)
        if cmd["id"] in SCORE_CELLS:
            a = cmd["argv"]
            i = a.index("--serve")
            a[i - 1:i + 1] = [sys.executable, str(SHIM_SCORE)]
    return spec
class Package(c.Package):
    def __init__(self, tmp, windows=WINDOWS, mutate: dict | None = None, per_engine: dict | None = None, mtp_pack_kw: dict | None = None, **cfg):
        self.mutate = mutate or {}
        def mk(t, **kw):
            return sandbox(pathlib.Path(t), per_engine=per_engine, mtp_pack_kw=mtp_pack_kw, **cfg)
        c.stage1_sandbox = mk
        self._shas = None
        def sub(sb_, spec, n, engine_sha):
            if self._shas is None:
                self._shas = {k: c.pr.sha256_file(sb_.engines[k] / "bin" / "basalt") for k in sb_.engines if k in cc.ENGINES}
            return substitute(sb_, spec, n, engine_sha, self._shas)
        c.substitute = sub
        try:
            super().__init__(tmp, windows=windows)
        finally:
            c.stage1_sandbox, c.substitute = _STAGE1_SANDBOX, _STAGE1_SUBSTITUTE
        self.shas = self._shas
    def prepare(self, n: int, spec_override: dict | None = None) -> dict:
        rec = next(p for p in self.frozen["plans"] if p["window"] == n)
        spec = yaml.safe_load((ROOT / rec["spec_path"]).read_text())
        spec = self._pre_mutate(spec, n)
        return super().prepare(n, spec)
    def _pre_mutate(self, spec, n):
        for fn in self.mutate.get(n, []):
            fn(spec)
        return spec
def verdicts(res) -> dict:
    g = res["run_root"] / "gates"
    return {p.name.removesuffix(".verdict.json"): json.loads(p.read_text()).get("verdict") for p in g.glob("*.verdict.json")} if g.is_dir() else {}
def vdoc(res_or_root, cell):
    root = res_or_root["run_root"] if isinstance(res_or_root, dict) else res_or_root
    return json.loads((pathlib.Path(root) / "gates" / f"{cell}.verdict.json").read_text())
def census(pkg: Package, n: int, res: dict) -> dict:
    want = pkg.frozen["convergence"]["windows"][n - 1]["launching_cells"]
    v = verdicts(res)
    ran, measured = [], []
    for cid in want:
        cmd = res["commands"].get(cid)
        if cmd is not None and cmd.get("returncode") == 0:
            ran.append(cid)
            if any(m.get("step") == cid for m in cmd.get("measurements", [])):
                measured.append(cid)
    return {"window": n, "plan_id": res["plan_id"], "status": res["plan"].get("status"), "outcome": (res["result"] or {}).get("outcome"), "release_ok": (res["plan"].get("release") or {}).get("ok"),
            "steps_planned": len(pkg.specs[n]["commands"]), "steps_run": len(res["commands"]), "all_rc0": all(x.get("returncode") == 0 for x in res["commands"].values()), "launching": want, "executed_rc0": ran,
            "measured": measured, "verdicts": v}
def neg(name, expect, observed, ok, **more):
    return c.neg(name, expect, observed, ok, **more)
def inner(spec, cid, argv):
    cmd = next(x for x in spec["commands"] if x["id"] == cid)
    a = cmd["argv"]
    g = a.index("guard")
    k = a.index("--", g)
    cmd["argv"] = a[:k + 1] + argv
def set_flag(spec, cid, flag, value):
    cmd = next(x for x in spec["commands"] if x["id"] == cid)
    a = cmd["argv"]
    a[a.index(flag) + 1] = value
def gate_cli(pkg, n, layer, cells, wrong_sha=None):
    eng = []
    for k in sorted({cc.cells()[x]["engine_key"] for x in cells}):
        eng += ["--engine", f"{k}={pkg.sb.engines[k]}={wrong_sha or pkg.shas[k]}"]
    r = subprocess.run([sys.executable, str(VALIDATOR), "gate", "--record-only", "--run-root", str(c.window_run_root(pkg.sb, n)), "--plan-id", pkg.recs[n]["experiment_id"], "--layer", layer, "--cells", ",".join(cells), *eng],
                       cwd=str(ROOT), capture_output=True, text=True, env={**os.environ, **pkg.sb.env, "PYTHONDONTWRITEBYTECODE": "1"})
    return r.returncode, r.stdout + r.stderr
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    t0 = time.time()
    rows, negs = [], []
    with tempfile.TemporaryDirectory(prefix="cv-cert-") as t:
        T = pathlib.Path(t)
        pkg = Package(T / "pos")
        for n in WINDOWS:
            res = pkg.run_window(n)
            rows.append(census(pkg, n, res))
            summ = json.loads((res["run_root"] / "gates" / "summary.json").read_text())
            rows[-1]["summary"] = summ["verdict"]
            rows[-1]["qualification"] = {k: vdoc(res, k).get("qualification", {}).get("status") for k in rows[-1]["launching"] if k in rows[-1]["verdicts"]}
        adm = c.admission_table(pkg)
        roots = {n: c.window_run_root(pkg.sb, n) for n in WINDOWS}
        pos_ok = all(r["all_rc0"] and r["steps_run"] == r["steps_planned"] and r["outcome"] == "completed" and r["release_ok"] and r["summary"] == "pass" and sorted(r["measured"]) == sorted(r["launching"])
                     and all(v in ("recorded", "pass") for v in r["verdicts"].values()) and not any(v == "pass" for k, v in r["verdicts"].items() if k.startswith("CV-") and not k.endswith(("-mem128", "-mem256")))
                     and all(q == "UNQUALIFIED" for q in r["qualification"].values()) for r in rows)
        # ---- evidence read back from the stub's files (the new validators ran on real parsers; the stub never wrote a verdict)
        g1, g3, g4 = vdoc(roots[2], "CV-GL-ba-16k"), vdoc(roots[1], "CV-MTP-new"), vdoc(roots[5], "CV-HW-pool-fp8")
        reading = {"CV-GL-ba-16k_levels": sorted(g1["measured"]["levels"]), "CV-GL-ba-16k_aggregate_6": g1["measured"]["levels"]["6"]["aggregate_decode_tok_s"], "CV-GL-ba-16k_occupied": g1["measured"]["levels"]["6"]["occupied_prompt_tokens"],
                   "CV-GL-ba-16k_active_bursts_6": g1["measured"]["levels"]["6"]["bursts_with_common_interval"], "mem128": vdoc(roots[3], "CV-GL-mem128")["verdict"], "mem256": vdoc(roots[5], "CV-HW-mem256")["verdict"],
                   "128k_ran": [k for k in ("CV-GL-128k-ba",) if rows[2]["verdicts"].get(k) == "recorded"], "256k_ran": [k for k in ("CV-HW-ret-fp32-256k", "CV-HW-ret-fp8-256k") if rows[4]["verdicts"].get(k) == "recorded"],
                   "nsys_packed": vdoc(roots[3], "CV-GL-nsys-ba-n2")["measured"].get("packed_kernel_reading"), "check_summary": vdoc(roots[3], "CV-GL-chk-bk-nvfp4-n2")["measured"].get("summary"),
                   "check_reading": vdoc(roots[3], "CV-GL-chk-bf-nvfp4-n2")["measured"].get("check_reading"), "e2e_cases": len(vdoc(roots[4], "CV-S109-e2e-L20")["measured"]["cases"]),
                   "mtp_arms": sorted(g3["measured"]["arms"]), "mtp_new_metrics": {k: g3["measured"]["arms"]["s2"].get(k) for k in ("windows", "natural_acceptance", "committed_per_window", "drafter_ms_mean", "committed_tokens_per_window_ms")},
                   "hc8": vdoc(roots[1], "CV-MTP-hc8")["measured"].get("claim_drafter_only"), "pool_slots": [p["max_running"] for p in g4["measured"]["points"]],
                   "retrieval": {k: vdoc(roots[5], k)["measured"]["retrieved_count"] for k in ("CV-HW-ret-fp32-64k", "CV-HW-ret-fp8-64k", "CV-HW-ret-fp32-128k", "CV-HW-ret-fp8-128k")},
                   "gputests": {k: vdoc(roots[5], k)["measured"]["result"] for k in ("CV-HW-conversation-snapshot-test", "CV-HW-qsa-scores-parity")},
                   "mw_arms": sorted(vdoc(roots[5], "CV-MW-accept")["measured"]["arms"]), "mw_text_identical": vdoc(roots[5], "CV-MW-accept")["measured"].get("text_identical_to_base")}
        reading_ok = (reading["CV-GL-ba-16k_levels"] == ["1", "2", "4", "6"] and reading["CV-GL-ba-16k_aggregate_6"] and reading["CV-GL-ba-16k_active_bursts_6"][0] >= 1 and reading["mem128"] == "pass" and reading["mem256"] == "pass"
                      and len(reading["128k_ran"]) == 1 and len(reading["256k_ran"]) == 2 and reading["check_summary"] and reading["e2e_cases"] == 8 and reading["mtp_arms"] == ["s2", "s4", "s8"]
                      and (reading["mtp_new_metrics"]["windows"] or 0) > 0 and reading["hc8"] is True and reading["pool_slots"] == [1, 2, 4, 6] and all(v == "PASSED" for v in reading["gputests"].values())
                      and reading["mw_arms"] == ["mw0", "mw2048", "mw4096", "mw8192"] and set(reading["retrieval"]) and all(isinstance(v, int) for v in reading["retrieval"].values()))
        pos_ok = bool(pos_ok and reading_ok)
        pkg.sb.cleanup()
        # ---- negative 1: the 64K 6-session cell hangs: killed by its guard, the memory gate reads not_promising, the 128K cells are dependency_failed, every other step runs
        def hang(spec):
            inner(spec, "CV-GL-spec-ba-64k-hi", [sys.executable, "-c", "import time; time.sleep(600)"])
            cmd = next(x for x in spec["commands"] if x["id"] == "CV-GL-spec-ba-64k-hi")
            cmd["argv"][cmd["argv"].index("--timeout", cmd["argv"].index("guard")) + 1] = "3"
        pkg = Package(T / "n1", windows=(3,), mutate={3: [hang]})
        r = pkg.run_window(3)
        v = verdicts(r)
        negs.append(neg("CV-GL-spec-ba-64k-hi hangs", "its guard kills it (fail), CV-GL-mem128 reads not_promising, the 128K cell is dependency_failed, every other launching cell is recorded",
                        {"hi": v.get("CV-GL-spec-ba-64k-hi"), "mem": v.get("CV-GL-mem128"), "128k": [v.get("CV-GL-128k-ba")], "steps_run": len(r["commands"]), "others": {x: v.get(x) for x in ("CV-GL-spec-ba-16k", "CV-GL-nsys-ba-n2", "CV-GL-chk-bk-nvfp4-n2")}},
                        v.get("CV-GL-spec-ba-64k-hi") == "fail" and v.get("CV-GL-mem128") == "not_promising" and v.get("CV-GL-128k-ba") == "dependency_failed"
                        and len(r["commands"]) == len(pkg.specs[3]["commands"]) and all(v.get(x) == "recorded" for x in ("CV-GL-spec-ba-16k", "CV-GL-nsys-ba-n2", "CV-GL-chk-bk-nvfp4-n2"))))
        pkg.sb.cleanup()
        # ---- negatives 2 and 3: declared evidence deleted after the run; a wrong engine hash
        pkg = Package(T / "n2", windows=(2,))
        r = pkg.run_window(2)
        rr = r["run_root"]
        (rr / "CV-GL-ba-16k" / "outputs.json").unlink()
        gate_cli(pkg, 2, "G1", ["CV-GL-ba-16k"])
        d = vdoc(rr, "CV-GL-ba-16k")
        negs.append(neg("outputs.json of CV-GL-ba-16k deleted after the run", "the validator FAILS the cell (missing evidence is never a recorded measurement)", {"verdict": d["verdict"], "problems": d["problems"][:2]},
                        d["verdict"] == "fail" and any("outputs.json" in p for p in d["problems"])))
        gate_cli(pkg, 2, "G1", ["CV-GL-u7-16k"], wrong_sha="0" * 64)
        d2 = vdoc(rr, "CV-GL-u7-16k")
        negs.append(neg("CV-GL-u7-16k gated with a wrong engine sha256", "the validator FAILS the cell on the engine identity", {"verdict": d2["verdict"], "problems": d2["problems"][:1]},
                        d2["verdict"] == "fail" and any("sha256" in p for p in d2["problems"])))
        pkg.sb.cleanup()
        # ---- negative 4: configured is not occupied: the client is asked for a 4K context while the cell declares 16K
        def small(spec):
            set_flag(spec, "CV-GL-u7-16k", "--target-context", "4096")
        pkg = Package(T / "n3", windows=(2,), mutate={2: [small]})
        r = pkg.run_window(2)
        d3 = vdoc(r, "CV-GL-u7-16k")
        negs.append(neg("the 16K cell runs prompts of a 4K target", "the validator FAILS the cell: the context is configured, not occupied", {"verdict": d3["verdict"], "problems": [p for p in d3["problems"] if "occupied" in p][:1]},
                        d3["verdict"] == "fail" and any("configured, not occupied" in p for p in d3["problems"])))
        pkg.sb.cleanup()
        # ---- negative 5: one slot configured, six sessions asked: the active-session assertion fails
        def one_slot(spec):
            set_flag(spec, "CV-GL-ba-16k", "--max-running", "1")
        pkg = Package(T / "n4", windows=(2,), mutate={2: [one_slot]})
        r = pkg.run_window(2)
        d4 = vdoc(r, "CV-GL-ba-16k")
        negs.append(neg("CV-GL-ba-16k with --max-running 1", "the validator FAILS the cell: the requested simultaneous session count is not demonstrated", {"verdict": d4["verdict"], "problems": [p for p in d4["problems"] if "same time" in p][:2]},
                        d4["verdict"] == "fail" and any("at the same time" in p for p in d4["problems"])))
        pkg.sb.cleanup()
        # ---- negative 6: the engine prints no controls line (an engine without patch 0052): the batch-check cell fails, never a bare DIFFERS reading
        pkg = Package(T / "n5", windows=(3,), per_engine={"BK": {"cv_no_summary": True}})
        r = pkg.run_window(3)
        d5 = vdoc(r, "CV-GL-chk-bk-nvfp4-n2")
        negs.append(neg("the batch check prints no upstream summary", "the validator FAILS the cell (an engine without the control pass cannot be read as a discriminating check)", {"verdict": d5["verdict"], "problems": [p for p in d5["problems"] if "summary" in p][:1]},
                        d5["verdict"] == "fail" and any("summary" in p for p in d5["problems"])))
        pkg.sb.cleanup()
        # ---- negative 7: a stub candidate pack that differs in a TARGET hc8 entry: recorded, with the reading that the drafter-only claim is not established; and a batch check whose batch repeats differ
        pkg = Package(T / "n6", windows=(1, 3), mtp_pack_kw={"hc8_target": b"X" * 64}, per_engine={"BK": {"cv_check": {"unstable": 3, "differ": 5}}})
        r1, r3 = pkg.run_window(1), pkg.run_window(3)
        d6 = vdoc(r1, "CV-MTP-hc8")
        d7 = vdoc(r3, "CV-GL-chk-bk-nvfp4-n2")
        negs.append(neg("the candidate pack differs in a target hc8 entry", "CV-MTP-hc8 is recorded with claim_drafter_only false and names the target entry", {"verdict": d6["verdict"], "claim": d6["measured"].get("claim_drafter_only"), "reading": d6["measured"].get("reading", "")[:80],
                        "target_entries": d6["measured"].get("hc8", {}).get("target_entries_that_differ")},
                        d6["verdict"] == "recorded" and d6["measured"].get("claim_drafter_only") is False and bool(d6["measured"].get("hc8", {}).get("target_entries_that_differ"))))
        negs.append(neg("a window is not repeatable alone", "the check is read as non-discriminating", {"verdict": d7["verdict"], "reading": d7["measured"].get("check_reading", "")[:90]},
                        d7["verdict"] == "recorded" and "cannot discriminate" in d7["measured"].get("check_reading", "")))
        pkg.sb.cleanup()
    neg_ok = all(x["ok"] for x in negs)
    adm_ok = all(x["admitted"] and x["slack_s"] >= 0 for x in adm)
    for x in negs:
        print(f"{'ok  ' if x['ok'] else 'FAIL'} {x['case']}: {json.dumps(x['observed'])[:300]}")
    for r in rows:
        print(json.dumps({k: r[k] for k in ("window", "status", "outcome", "release_ok", "steps_run", "steps_planned", "all_rc0", "summary")}))
    doc = {"schema": "foxfire-convergence-certification-v1", "manifest": str(c.FROZEN.relative_to(ROOT)), "manifest_sha256": c.pr.sha256_file(c.FROZEN),
           "positive": rows, "positive_ok": bool(pos_ok), "readback": reading, "admission_at_start": adm, "admission_ok": adm_ok, "negatives": negs, "negatives_all_caught": neg_ok,
           "substitutions": c.pr.SUBSTITUTIONS + c.PHOENIX_SUBSTITUTIONS + [
               {"id": "engines", "real": "U7, BA, HW (HAWKEYE2), MW (#1798 repair), XH (expert harness), BAC (batch-check controls), GT (HAWKEYE2 GPU tests)", "stub": "stub_convergence.py behind stub_breakout.py, one wrapper per engine key"},
               {"id": "programs", "real": "qwen4exp_expert_e2e_bench, conversation_snapshot_test, qsa_scores_parity", "stub": "stub programs in the sandbox engine trees (schema-valid JSON; exit code from stub-config)"},
               {"id": "packs", "real": "R0 and the MTP1207 candidate (44 GB each)", "stub": "small valid .basalt files with a real section table and a real BASALTH8 hc8 entry table"}],
           "wall_s": round(time.time() - t0, 1), "all_ok": bool(pos_ok and adm_ok and neg_ok),
           "note": "CPU stub certification of orchestration and of the validation path; every number in it is synthetic. Not a model qualification and not evidence about the engines."}
    pathlib.Path(a.out).write_text(json.dumps(doc, indent=1, sort_keys=True, default=str) + "\n")
    print(f"positive {pos_ok}; admission {adm_ok}; negatives {neg_ok}")
    return 0 if doc["all_ok"] else 1
if __name__ == "__main__":
    sys.exit(main())
