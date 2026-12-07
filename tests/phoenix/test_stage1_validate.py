"""stage1_validate: per kind, valid evidence passes; missing, malformed, wrong-number, wrong-identity and other-cell evidence fail. Evidence comes from the real driver
(stage1_drive.py) running a fake engine that prints the engine's real output formats, and from hand-built server/bench files in the formats of the repository's parsers."""
import argparse
import hashlib
import json
import os
import pathlib
import shutil
import stat
import sys
import textwrap
import numpy as np
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import stage1_cells as sc  # noqa: E402
import stage1_drive as drive  # noqa: E402
import stage1_validate as sv  # noqa: E402
from server_regress import compare as sr_compare  # noqa: E402
PLAN = "phoenix-stage1-w1-v5"
FAKE = textwrap.dedent('''\
    import hashlib, json, pathlib, sys
    import numpy as np
    me = pathlib.Path(__file__)
    fault = json.loads(me.with_suffix(".fault").read_text()) if me.with_suffix(".fault").exists() else {}
    cnt = me.with_suffix(".count"); n = int(cnt.read_text()) + 1 if cnt.exists() else 1; cnt.write_text(str(n))
    a = sys.argv[1:]
    v = lambda f: a[a.index(f) + 1] if f in a else None
    ids = open(v("--tokens-file")).read().strip().split(",")
    mx = int(v("--max-new") or 8)
    h = int(hashlib.sha256(",".join(ids).encode()).hexdigest(), 16)
    out = [(h >> (i * 5)) % 1000 + 1 for i in range(mx)]
    if fault.get("flip_after") is not None and n > fault["flip_after"]:
        out[-1] += 1
    if fault.get("short"):
        out = out[:-2]
    print("prompt  : " + " ".join(ids[: len(ids) - (1 if fault.get("wrong_prompt") else 0)]))
    print("output  : " + " ".join(map(str, out)))
    if not fault.get("no_cut"):                                  # the real U7 generate path prints no cut= (W1 v3)
        print("cut=%s" % (fault.get("cut") or len(ids)))
    sys.stderr.write("basalt load: kv cuda0 1048576 64 1048576\\nbasalt generate: expert cache 10240 slots, 20.0 GiB of VRAM\\nevery expert is resident\\n")
    if v("--diag-logits"):
        rng = np.random.default_rng(h % 2**32)
        rows = rng.normal(size=(4, 248320)).astype(np.float32)
        for r, t in enumerate(out[:4]):
            rows[r, t] += 30.0
        if fault.get("flip_after") is not None and n > fault["flip_after"]:
            rows[1] += rng.normal(size=248320).astype(np.float32) * fault.get("noise", 5.0)
        rows.tofile(v("--diag-logits"))
''')
class Env:
    def __init__(self, tmp):
        self.tmp = pathlib.Path(tmp)
        self.root = self.tmp / "run"
        self.eng = self.tmp / "eng"
        (self.eng / "bin").mkdir(parents=True)
        (self.eng / "bin" / "basalt").write_bytes(b"stub-engine")
        self.script = self.tmp / "fake_engine.py"
        self.script.write_text(FAKE)
        self.sha = hashlib.sha256(b"stub-engine").hexdigest()
        self.args = argparse.Namespace(engine_root=str(self.eng), engine_sha256=self.sha)
    def fault(self, **kw):
        self.script.with_suffix(".fault").write_text(json.dumps(kw))
        if self.script.with_suffix(".count").exists():
            self.script.with_suffix(".count").unlink()
    def sub(self, s, cid):
        return (s.replace("${RUN}", f"{self.root}/{cid}").replace("${FOXFIRE_RUN_ROOT}", str(self.root)).replace("${FOXFIRE_PACK_DFLASH2}", "/p/qwen4-radixark-nvfp4-text-dflash2.basalt")
                 .replace("${FOXFIRE_PACK}", "/p/qwen4-radixark-nvfp4-text.basalt").replace("${FOXFIRE_PY}", sys.executable).replace("${FOXFIRE_ENGINE_BIN_U7}", sys.executable))
    def harness(self, cid, peak=20000.0, total=32607.0, first=900.0):
        d = self.root / PLAN
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{cid}.stdout").write_text("x")
        (d / f"{cid}.stderr").write_text("y")
        (d / f"{cid}.stdout.gpu.jsonl").write_text("".join(json.dumps({"t_s": i * 0.5, "used_mib": u, "total_mib": total}) + "\n" for i, u in enumerate([first, peak, first])))
    def generate(self, cid):
        c = sc.cell(cid)
        w = [self.sub(x, cid) for x in c["wrapper"]]
        assert w[2] == "guard" and w[w.index("--") + 3] == "generate"             # the tolerant guard wraps the driver
        w = w[w.index("--") + 1:]
        argv = [self.sub(x, cid) for x in c["argv"]]
        rc = drive.main(w[2:-1] + ["--", sys.executable, str(self.script)] + argv)
        self.harness(cid)
        return rc
    def validate(self, cid):
        return sv.validate_cell(str(self.root), PLAN, cid, self.args)
@pytest.fixture
def env(tmp_path):
    return Env(tmp_path)
def failed(doc, frag=""):
    return doc["verdict"] == "fail" and any(frag in p for p in doc["problems"])
def test_load_valid_and_negative(env):
    assert env.generate("S1-01") == 0
    d = env.validate("S1-01")
    assert d["verdict"] == "pass" and d["problems"] == [] and d["measured"]["gpu_peak_used_mib"] == 20000.0
    assert d["evidence_sha256"] and d["engine_sha256"] == env.sha
    cd = env.root / "S1-01"
    # missing evidence
    (env.root / PLAN / "S1-01.stdout.gpu.jsonl").unlink()
    assert failed(env.validate("S1-01"), "gpu")
    env.harness("S1-01")
    # malformed runs.json
    (cd / "runs.json").write_text("{not json")
    assert failed(env.validate("S1-01"), "malformed JSON")
    # wrong engine identity
    env.generate("S1-01")
    env.args.engine_sha256 = "0" * 64
    assert failed(env.validate("S1-01"), "engine sha256")
    env.args.engine_sha256 = env.sha
    # wrong number of completion ids
    env.fault(short=True)
    env.generate("S1-01")
    assert failed(env.validate("S1-01"), "completion ids")
    env.fault()
    # wrong prompt count
    env.fault(wrong_prompt=True)
    env.generate("S1-01")
    assert failed(env.validate("S1-01"), "prompt ids")
    env.fault()
    # memory limits
    env.generate("S1-01")
    env.harness("S1-01", peak=31700.0)
    assert failed(env.validate("S1-01"), "exceeds 31583")
    env.harness("S1-01", peak=31000.0, total=31900.0)
    assert failed(env.validate("S1-01"), "free VRAM")
    env.harness("S1-01", first=2000.0)
    assert failed(env.validate("S1-01"), "before load")
def test_evidence_of_another_cell_or_path_is_refused(env):
    env.generate("S1-01")
    env.generate("S1-03")
    doc = json.loads((env.root / "S1-03/runs.json").read_text())
    shutil.copy(env.root / "S1-03/runs.json", env.root / "S1-01/runs.json")
    assert failed(env.validate("S1-01"), "belongs to cell")
    doc = json.loads((env.root / "S1-01/runs.json").read_text())
    doc["cell"] = "S1-01"
    doc["runs"][0]["stdout"] = "../S1-03/" + doc["runs"][0]["stdout"]
    (env.root / "S1-01/runs.json").write_text(json.dumps(doc))
    assert failed(env.validate("S1-01"))
def test_resident_line_is_required_for_s1_03(env):
    env.generate("S1-03")
    assert env.validate("S1-03")["verdict"] == "pass"
    p = env.root / "S1-03"
    for f in p.glob("*.stderr"):
        f.write_text(f.read_text().replace("every expert is resident", ""))
    d = env.validate("S1-03")
    assert failed(d, "every expert is resident") or failed(d, "differs from its recorded sha256")
def test_cut_ids_and_forced(env):
    assert env.generate("S1-04") == 0
    v = env.validate("S1-04")
    assert v["verdict"] == "recorded" and v["qualification"]["status"] == "blocked" and not v["problems"]   # cut_behaviour blocked: never claimed as pass
    env.fault(cut=7)
    env.generate("S1-04")
    assert failed(env.validate("S1-04"), "cut=")
    env.fault(no_cut=True)                                         # as on esnixi: no cut= at all; recorded, not pass, not fail
    env.generate("S1-04")
    assert env.validate("S1-04")["verdict"] == "recorded"
    env.fault(no_cut=True, wrong_prompt=True)                      # the prompt-id half still gates
    env.generate("S1-04")
    assert failed(env.validate("S1-04"))
    env.fault()
    assert env.generate("S1-05") == 0 and env.validate("S1-05")["verdict"] == "pass"
    env.fault(flip_after=7)                                           # the second run of every prompt differs from the first
    env.generate("S1-05")
    assert failed(env.validate("S1-05"), "token_identity")
    env.fault()
    assert env.generate("S1-06") == 0
    d = env.validate("S1-06")
    assert d["verdict"] == "recorded" and d["qualification"]["status"] == "blocked" and d["measured"]["base.r1~base.r2"]["max_abs_dnll"] == 0.0   # S1-06 gate blocked (engine defect)
    env.fault(flip_after=1)                                           # logits differ between the runs by more than the noise bound
    env.generate("S1-06")
    assert failed(env.validate("S1-06"))
    env.fault()
    env.generate("S1-06")
    lg = next((env.root / "S1-06").glob("*.r2.logits.bin"))
    lg.write_bytes(lg.read_bytes()[:-100])                            # truncated: not whole float32 rows
    assert failed(env.validate("S1-06"))
def test_overlap_records_a_divergence_and_fails_only_on_invalid_evidence(env):
    assert env.generate("S1-17-8K") == 0
    d = env.validate("S1-17-8K")
    assert d["verdict"] == "recorded" and d["measured"]["overlap_result"] == "identical"
    env.fault(flip_after=1)
    env.generate("S1-17-8K")
    d = env.validate("S1-17-8K")
    assert d["verdict"] == "recorded" and d["measured"]["overlap_result"] == "diverged" and d["measured"]["first_divergence_index"] is not None
    (env.root / "S1-17-8K/runs.json").unlink()
    assert failed(env.validate("S1-17-8K"), "missing evidence")
def test_grade_uses_the_real_grader_and_the_cell_task_set(env):
    env.harness("S1-14")
    cd = env.root / "S1-14"
    cd.mkdir(parents=True)
    good = {"st-person": '{"name": "Marta Kowalski", "age": 41, "city": "Gdansk", "married": true}'}
    import task_eval
    outs = {}
    for tid in sc.SPEC["S1-14"]["tasks"].split(","):
        t = task_eval.task_by_id(tid)
        fill = lambda ty: {"str": "x", "int": 0, "bool": False, "number": 1.5}[ty] if isinstance(ty, str) else ([fill(ty["items"])] if ty.get("type") == "list" else ty["enum"][0])      # noqa: E731
        outs[tid] = json.dumps({**{k: fill(ty) for k, ty in t["schema"].items()}, **t["expect"]})
    usage = {tid: {"status": 200, "usage": {"prompt_tokens": 100, "completion_tokens": 30}} for tid in outs}
    (cd / "outputs.json").write_text(json.dumps(outs))
    (cd / "report.json").write_text(json.dumps({"requests": usage}))
    d = env.validate("S1-14")
    assert d["verdict"] == "pass", d["problems"]
    bad = dict(outs, **{"st-person": "not json"})
    (cd / "outputs.json").write_text(json.dumps(bad))
    assert failed(env.validate("S1-14"), "st-person")
    (cd / "outputs.json").write_text(json.dumps({"co-fizz": "x"}))                      # another cell's task set
    assert failed(env.validate("S1-14"), "the cell requires")
    (cd / "outputs.json").write_text(json.dumps(outs))
    (cd / "report.json").write_text(json.dumps({"requests": {**usage, "st-ticket": {"status": 200, "usage": {"prompt_tokens": 0, "completion_tokens": 30}}}}))
    assert failed(env.validate("S1-14"), "no valid request record")
    (cd / "report.json").write_text("[")
    assert failed(env.validate("S1-14"), "malformed")
def bench(env, cid, arm=None, valid=True, text="hello", item="novel_code-8K-0", where=None):
    d = (env.root / cid) if where is None else where
    d.mkdir(parents=True, exist_ok=True)
    rec = {"id": item, "counts_valid": valid, "prompt_tokens": 7668 if valid else None, "completion_tokens": 100 if valid else None, "completion_text": text, "ttft_s": 0.5,
           "decode_tok_s": 90.0, "finish_reason": "length", "error": None}
    (d / "bench.json").write_text(json.dumps({"arm": arm or cid.lower(), "requests": [rec], "done_gate": {"result": "pass"}}))
def test_perf_valid_and_negative(env):
    env.harness("P-01")
    bench(env, "P-01")
    (env.root / "P-01/bench.server.stdout").write_text("[server] s0 done pp=7668/0c\n")
    d = env.validate("P-01")
    assert d["verdict"] == "recorded" and d["measured"]["requests"][0]["id"] == "novel_code-8K-0"
    bench(env, "P-01", valid=False)
    assert failed(env.validate("P-01"), "counts invalid")
    bench(env, "P-01", arm="p-02")                                                    # another cell's arm
    assert failed(env.validate("P-01"), "arm")
    bench(env, "P-01", item="novel_code-32K-0")
    assert failed(env.validate("P-01"), "differ from the cell's items")
    (env.root / "P-01/bench.json").unlink()
    assert failed(env.validate("P-01"), "missing evidence")
def regress_tree(env, cid="S1-10", status="pass"):
    d = env.root / cid
    for sub in ("ref", "run"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    (d / "ref/reference.json").write_text(json.dumps({"records": {"k1": {"key": "k1"}}}))
    (d / "run/ple-reused-slot.json").write_text(json.dumps({"scenario": "ple-reused-slot", "status": status, "requests": 1, "mismatches": [], "failed_assertions": [], "records": [{"key": "k1"}], "compared": "text"}))
    (d / "run/run.json").write_text(json.dumps({"scenarios": {"ple-reused-slot": status}}))
    for sub in ("ref", "run"):
        sr_compare.write_manifest(d / sub)
    (d / "runs.json").write_text(json.dumps({"schema": "phoenix-stage1-runs-v1", "mode": "serve-regress", "cell": cid, "commands": {"reference": {"returncode": 0}, "run": {"returncode": 0}}}))
    env.harness(cid)
def test_regress(env):
    regress_tree(env)
    assert env.validate("S1-10")["verdict"] == "pass"
    regress_tree(env, status="fail")
    assert failed(env.validate("S1-10"), "scenario ple-reused-slot")
    regress_tree(env)
    (env.root / "S1-10/run/ple-reused-slot.json").write_text(json.dumps({"status": "pass", "requests": 1, "mismatches": [], "records": []}))        # tampered after the manifest
    assert failed(env.validate("S1-10"), "MANIFEST")
    regress_tree(env)
    (env.root / "S1-10/runs.json").write_text(json.dumps({"schema": "phoenix-stage1-runs-v1", "mode": "serve-regress", "cell": "S1-07", "commands": {}}))
    assert failed(env.validate("S1-10"), "S1-07")
LOADED = ("basalt generate: dflash2: weights requested=stored loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0 section_bytes=790326352 device_weight_bytes=790900000\n"
          "basalt generate: dflash2: dispatch big=bf16 small=bf16 selector=bf16\n")
def proposals(n=4):
    return "".join(json.dumps({"window": i, "T": 3, "source": "dflash2", "corrupted": False, "proposals": [5, 6], "target_rows": [5, 6, 7], "sampled": [5, 9, 7], "accepted": 1, "committed": [5, 9]}) + "\n" for i in range(n))
def dflash_cell(env, cid, props=None, log=True):
    d = env.root / cid
    logp = d / "home/.cache/basalt/abc/engine.log"
    logp.parent.mkdir(parents=True, exist_ok=True)
    if log:
        logp.write_text(LOADED)
    (d / "bench.server.stdout").write_text(f"[server] engine log: {logp}\n[server] s0 done pp=7668/0c\n")
    (d / "proposals.jsonl").write_text(proposals() if props is None else props)
    env.harness(cid)
def test_s1_02_serve_load_with_dflash2_proof(env):
    dflash_cell(env, "S1-02")
    bench(env, "S1-02")
    v = env.validate("S1-02")
    assert v["verdict"] == "pass" and v["qualification"]["status"] == "representation_only"
    assert v["qualification"]["proposal_evidence"]["status"] == "blocked" and v["measured"]["repr"]["proposal_evidence"]["status"] == "blocked"
    # proposal-log half blocked (patch 0021 does not log batched serve rounds): the window count is recorded, not gated; the draft log is diagnostic only
    dflash_cell(env, "S1-02", props="")
    (env.root / "S1-02/S1-02.draft.log").write_text("R temp=0 S=4\n" + "W 4 3 0 0.000 4.6 1.2 1.0 1.0 1.0\n" * 5 + "W 1 0 0 0.000 3.1 1.2\n")
    v = env.validate("S1-02")
    assert v["verdict"] == "pass" and v["measured"]["repr"]["proposals"]["dflash2_windows"] == 0
    diag = v["measured"]["repr"]["draft_log_diagnostic"]
    assert diag["qualifies"] is False and diag["windows"] == 6 and diag["drafter"]["drafts_accepted"] == 15
    dflash_cell(env, "S1-02", props="{not json\n")                                   # malformed proposal lines still fail
    assert failed(env.validate("S1-02"), "malformed")
    dflash_cell(env, "S1-02")                                                         # the representation half stays a hard gate
    (next((env.root / "S1-02/home").rglob("engine.log"))).write_text(LOADED.replace("loaded=bf16", "loaded=nvfp4").replace("dispatch big=bf16", "dispatch big=nvfp4"))
    assert failed(env.validate("S1-02"), "serve-check")
    dflash_cell(env, "S1-02", log=False)
    next((env.root / "S1-02/home").rglob("engine.log")).unlink()
    assert failed(env.validate("S1-02"))
    dflash_cell(env, "S1-02")
    bench(env, "S1-02", valid=False)
    assert failed(env.validate("S1-02"), "counts invalid")
def test_s1_16_drafter_on_equals_drafter_off(env):
    dflash_cell(env, "S1-16")
    bench(env, "S1-16", text="same")
    bench(env, "S1-16", arm="s1-16-off", text="same", where=env.root / "S1-16/off")
    (env.root / "S1-16/runs.json").write_text(json.dumps({"schema": "phoenix-stage1-runs-v1", "mode": "serve-bench", "cell": "S1-16", "commands": {"base": {"returncode": 0}, "off": {"returncode": 0}}}))
    v = env.validate("S1-16")
    assert v["verdict"] == "recorded" and v["qualification"]["status"] == "blocked" and not v["problems"]   # serve equivalence of mtp_exact not shown: no qualification is claimed
    bench(env, "S1-16", arm="s1-16-off", text="different", where=env.root / "S1-16/off")
    assert failed(env.validate("S1-16"), "mtp_exact")
    bench(env, "S1-16", arm="s1-16", text="same", where=env.root / "S1-16/off")      # the off arm presented with the base arm's name
    assert failed(env.validate("S1-16"), "arm")
def test_observe_rows_read_their_producer(env):
    env.generate("S1-01")
    # the M row's verdict comes from S1-01's samples
    a = argparse.Namespace(engine_root=str(env.eng), engine_sha256=env.sha)
    d = sv.validate_cell(str(env.root), PLAN, "M-01", a)
    assert d["verdict"] == "recorded" and d["measured"]["S1-01"]["min_free_mib"] > 1024
    shutil.rmtree(env.root / PLAN)
    assert failed(sv.validate_cell(str(env.root), PLAN, "M-01", a), "missing evidence")
def fake_smi(env, total):
    p = env.tmp / "smi"
    p.write_text(f"#!/bin/sh\necho {total}\n")
    p.chmod(p.stat().st_mode | stat.S_IXUSR)
    return str(p)
def pre(env, monkeypatch, total, prior=None, need=""):
    monkeypatch.setenv("FL_NVIDIA_SMI", fake_smi(env, total))
    a = argparse.Namespace(run_root=str(env.root / "w2"), plan_id="phoenix-stage1-w2-v4", window=2, prior_run_root=[str(env.root)] if prior is not False else [], require_cells=need,
                           gpu_mib_max=31583, min_free_mib=1024)
    return sv.precondition(a)
def test_precondition_capacity_and_prior_verdicts(env, monkeypatch):
    assert pre(env, monkeypatch, 32607)[0] == 0
    assert pre(env, monkeypatch, 32606)[0] == 5                                         # one MiB less than the reported card: 32,606 - 1,024 < 31,583
    assert pre(env, monkeypatch, 32000)[0] == 5                                         # 32,000 - 1,024 < 31,583: fail closed
    monkeypatch.setenv("FL_NVIDIA_SMI", "/nonexistent")
    assert sv.gpu_total_mib() is None
    assert pre(env, monkeypatch, 32607, need="S1-01")[0] == 5                          # no verdict of the earlier window
    env.generate("S1-01")
    sv.write_verdict(str(env.root), env.validate("S1-01"))
    assert pre(env, monkeypatch, 32607, need="S1-01")[0] == 0
    v = json.loads((env.root / "gates/S1-01.verdict.json").read_text())
    v["verdict"], v["problems"] = "fail", ["x"]
    (env.root / "gates/S1-01.verdict.json").write_text(json.dumps(v))
    assert pre(env, monkeypatch, 32607, need="S1-01")[0] == 5
    v.update(verdict="pass", problems=[], run_root="/elsewhere")                        # a verdict of another run root
    (env.root / "gates/S1-01.verdict.json").write_text(json.dumps(v))
    assert pre(env, monkeypatch, 32607, need="S1-01")[0] == 5
def test_gate_cli_writes_verdicts_and_exits_nonzero_on_fail(env, capsys):
    env.generate("S1-01")
    argv = ["gate", "--run-root", str(env.root), "--plan-id", PLAN, "--layer", "L0", "--cells", "S1-01", "--engine-root", str(env.eng), "--engine-sha256", env.sha]
    assert sv.main(argv) == 0 and (env.root / "gates/S1-01.verdict.json").exists()
    argv[-1] = "1" * 64
    assert sv.main(argv) == 1
    assert json.loads((env.root / "gates/S1-01.verdict.json").read_text())["verdict"] == "fail"

def test_s1_06_no_logits_file_is_recorded_not_pass(env):
    """The esnixi engine defect: --diag-logits accepted, no file written. Blocked gate: recorded, never pass; the other evidence still gates."""
    env.generate("S1-06")
    for f in (env.root / "S1-06").glob("*.logits.bin"):
        f.unlink()
    d = env.validate("S1-06")
    assert d["verdict"] == "recorded" and not d["problems"] and d["measured"]["base.r1~base.r2"] == {"diag_logits_written": False}
def write_tsv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(f"{p}\t{t}\t{-lps[0][1]:.4f}\t0.0\t" + "\t".join(f"{i}:{lp}" for i, lp in lps) + "\n" for p, t, lps in rows))
def test_s1_09_diagnostic_reads_the_margin_at_the_divergence(env):
    pos = sc.DX_SCORE_FROM + sc.DX_DIVERGE_AT
    base = [(p, 7, [(7, -0.1), (8, -2.5)]) for p in range(sc.DX_SCORE_FROM, pos)]
    write_tsv(env.root / "S1-09-DX-c1024/score.tsv", base + [(pos, 1149, [(1149, -0.70), (1, -0.72)])])
    write_tsv(env.root / "S1-09-DX-c256/score.tsv", base + [(pos, 1149, [(1, -0.70), (1149, -0.73)])])
    d = sv.validate_cell(str(env.root), PLAN, "S1-09-DX-c1024", env.args)
    assert d["verdict"] == "recorded" and d["qualification"]["status"] == "diagnostic_only" and d["measured"]["at_divergence"]["top1_top2_margin_nats"] == 0.02
    d = sv.validate_cell(str(env.root), PLAN, "S1-09-DX-c256", env.args)
    assert d["verdict"] == "recorded" and d["measured"]["reading"].startswith("near-tie flip")
    write_tsv(env.root / "S1-09-DX-c256/score.tsv", base + [(pos, 1149, [(1, -0.1), (1149, -3.0)])])
    assert sv.validate_cell(str(env.root), PLAN, "S1-09-DX-c256", env.args)["measured"]["reading"].startswith("top-1 differs at the divergence with a margin at or above")
    (env.root / "S1-09-DX-c256/score.tsv").unlink()
    assert failed(sv.validate_cell(str(env.root), PLAN, "S1-09-DX-c256", env.args), "missing evidence")
def test_guard_skips_on_a_failed_dependency_and_tolerates_failure_and_hangs(env):
    root = str(env.root)
    (env.root / "gates").mkdir(parents=True, exist_ok=True)
    (env.root / "gates/S1-10.verdict.json").write_text(json.dumps({"cell": "S1-10", "run_root": root, "verdict": "fail", "problems": ["x"]}))
    assert sv.main(["guard", "--run-root", root, "--cell", "S1-11", "--requires", "S1-10", "--timeout", "5", "--", sys.executable, "-c", f"open({str(env.root / 'ran')!r},'w')"]) == 0
    assert (env.root / "S1-11/dependency_failed.json").is_file() and not (env.root / "ran").exists()
    assert sv.validate_cell(root, PLAN, "S1-11", env.args)["verdict"] == "dependency_failed"
    assert sv.main(["guard", "--run-root", root, "--cell", "S1-18", "--timeout", "5", "--", sys.executable, "-c", "raise SystemExit(3)"]) == 0
    assert json.loads((env.root / "S1-18/guard.json").read_text())["returncode"] == 3
    assert failed(sv.validate_cell(root, PLAN, "S1-18", env.args), "exited 3")
    assert sv.main(["guard", "--run-root", root, "--cell", "S1-19", "--timeout", "1", "--", sys.executable, "-c", "import time; time.sleep(30)"]) == 0
    assert json.loads((env.root / "S1-19/guard.json").read_text())["timed_out"] is True
    (env.root / "gates/S1-10.verdict.json").write_text(json.dumps({"cell": "S1-10", "run_root": root, "verdict": "pass", "problems": []}))
    assert sv.main(["guard", "--run-root", root, "--cell", "S1-11", "--requires", "S1-10", "--timeout", "5", "--", sys.executable, "-c", "pass"]) == 0
def test_record_only_gate_exits_0_and_summary_exits_1_on_a_fail(env):
    argv = ["gate", "--run-root", str(env.root), "--plan-id", PLAN, "--layer", "L0", "--cells", "S1-01", "--engine-root", str(env.eng), "--engine-sha256", env.sha]
    assert sv.main(argv) == 1 and sv.main(argv[:1] + ["--record-only"] + argv[1:]) == 0          # nothing ran: S1-01 fails, the record-only gate still exits 0
    assert sv.main(["summary", "--run-root", str(env.root), "--plan-id", PLAN, "--cells", "S1-01"]) == 1
    assert json.loads((env.root / "gates/summary.json").read_text())["failed"] == ["S1-01"]
