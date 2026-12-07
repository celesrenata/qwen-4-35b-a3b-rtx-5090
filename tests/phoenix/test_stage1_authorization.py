"""Stage 1 certification adapter and authorization generator: NOT CERTIFIED without a certified harness, read-only use of a fake harness, FROZEN only when every command passed."""
import hashlib
import json
import os
import pathlib
import subprocess
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import gen_stage1_authorization as ga  # noqa: E402
import stage1_certify_adapter as ad  # noqa: E402
FAKE_RUNNER = '''
import pathlib, stat
class Sandbox:
    def __init__(self, tmp):
        tmp = pathlib.Path(tmp)
        eng = tmp / "engine"
        eng.write_text("#!/bin/sh\\nfor a in \\"$@\\"; do [ \\"$a\\" = --fail-me ] && exit 3; done\\nexit 0\\n")
        eng.chmod(eng.stat().st_mode | stat.S_IXUSR)
        pack = tmp / "pack.basalt"
        pack.write_bytes(b"stub")
        self.env = {"FOXFIRE_ENGINE_BIN": str(eng), "FOXFIRE_PACK": str(pack)}
    def cleanup(self):
        return []
'''


def git(wt, *a):
    subprocess.run(["git", "-C", str(wt), "-c", "user.email=t@t", "-c", "user.name=t", *a], check=True, capture_output=True)


def fake_harness(tmp_path, cert=None, commit_cert=True, dirty=False):
    wt = tmp_path / "fc"
    h = wt / "tests/wildfire/flightcheck"
    h.mkdir(parents=True)
    (h / "plan_runner.py").write_text(FAKE_RUNNER)
    (h / "stub_engine.py").write_text("# stub\n")
    (wt / "tools/wildfire").mkdir(parents=True)
    (wt / "tools/wildfire/x.py").write_text("x = 1\n")
    if cert is not None and commit_cert:
        c = wt / ad.CERT_RECORD
        c.parent.mkdir(parents=True)
        c.write_text(json.dumps(cert))
    git(wt.parent, "init", "-q", str(wt))
    git(wt, "add", "-A")
    git(wt, "commit", "-qm", "harness")
    if dirty:
        (h / "plan_runner.py").write_text(FAKE_RUNNER + "# wip\n")
    return wt


GOOD = {"all_ok": True, "negatives_all_caught": True}
CMDS = [{"id": "a", "kind": "engine", "argv": ["${FOXFIRE_ENGINE_BIN}", "--x"], "env": {"FOXFIRE_PACK": "p"}},
        {"id": "b", "kind": "engine", "argv": ["${FOXFIRE_ENGINE_BIN}", "--y"], "env": {}},
        {"id": "h", "kind": "host", "argv": ["tools/deploy/foxfire-restoration-verify.sh", "scan-experimental"]}]


def snapshot(d):
    return sorted((str(p.relative_to(d)), p.stat().st_mtime_ns) for p in d.rglob("*") if ".git" not in p.parts)


def test_missing_harness_exits_5_not_certified(tmp_path, capsys):
    cf = tmp_path / "c.json"
    cf.write_text(json.dumps(CMDS))
    assert ad.main(["--commands", str(cf), "--flightcheck-wt", str(tmp_path / "nowhere")]) == 5
    assert capsys.readouterr().out.startswith("NOT CERTIFIED")
    assert ad.main(["--commands", str(cf), "--flightcheck-wt", ""]) == 5


def test_real_flightcheck_state_is_reported_not_run(capsys):
    wt = pathlib.Path(os.environ.get("FLIGHTCHECK_WT", ROOT.parents[1] / ".agents/scratch/flightcheck-wt"))
    if not wt.is_dir():
        pytest.skip("no FLIGHTCHECK worktree on this machine")
    ok, why = ad.harness_state(wt)
    assert ok or why  # either certified, or a named reason; never silently passes


def test_dirty_or_uncommitted_certification_is_not_certified(tmp_path):
    ok, why = ad.harness_state(fake_harness(tmp_path / "a", GOOD, dirty=True))
    assert not ok and any("uncommitted" in w for w in why)
    ok, why = ad.harness_state(fake_harness(tmp_path / "b", None))
    assert not ok and any("not committed" in w for w in why)
    ok, why = ad.harness_state(fake_harness(tmp_path / "c", {"all_ok": False, "negatives_all_caught": True}))
    assert not ok and any("all_ok" in w for w in why)


def test_certified_fake_harness_runs_every_engine_command_read_only(tmp_path):
    wt = fake_harness(tmp_path, GOOD)
    before = snapshot(wt)
    res = ad.certify(wt, CMDS)
    assert res["status"] == "CERTIFIED" and res["all_passed"] and res["commands_total"] == 2 and res["host_steps_not_run"] == ["h"]
    assert [r["returncode"] for r in res["results"]] == [0, 0]
    assert snapshot(wt) == before and not list(wt.rglob("__pycache__"))


def test_a_failing_command_is_stub_failed_exit_5(tmp_path, capsys):
    wt = fake_harness(tmp_path, GOOD)
    cf = tmp_path / "c.json"
    cf.write_text(json.dumps(CMDS[:1] + [{"id": "bad", "kind": "engine", "argv": ["${FOXFIRE_ENGINE_BIN}", "--fail-me"], "env": {}}]))
    assert ad.main(["--commands", str(cf), "--flightcheck-wt", str(wt)]) == 5
    assert capsys.readouterr().out.startswith("STUB FAILED")


def test_generated_commands_follow_the_plan():
    plan = ga.load_plan(ROOT)
    cmds = ga.build_commands(plan)
    planned = [c for c in plan["cells"] if c["status"] == "planned" and c["flags"]]
    assert [c["id"] for c in cmds] == [c["id"] for c in planned]
    assert all(c["argv"][0] == "${FOXFIRE_ENGINE_BIN}" and "--vram-reserve-mib" in c["argv"] and c["argv"][c["argv"].index("--vram-reserve-mib") + 1] == "1024" for c in cmds)
    assert "S1-20" not in {c["id"] for c in cmds}
    wins = ga.split_windows(cmds)
    assert [c for w in wins for c in w["commands"]] == [c["id"] for c in cmds]
    assert all(w["ceiling_s"] <= ga.MAX_WINDOW_S and w["ceiling_s"] >= w["admission_s"] + ga.RESERVE_S for w in wins)


def test_host_steps_preserve_verifier_and_deadman_scripts():
    hs = {h["id"]: h for h in ga.host_steps(ROOT)}
    v, w = ROOT / "tools/deploy/foxfire-restoration-verify.sh", ROOT / "tools/deploy/qwen4-window.sh"
    assert hs["host-arm-verifier"]["script_sha256"] == hashlib.sha256(v.read_bytes()).hexdigest()
    assert hs["host-window-run-deadman"]["script_sha256"] == hashlib.sha256(w.read_bytes()).hexdigest()
    assert {"arm", "check-armed", "verify", "scan-experimental"} <= {h["argv"][1] for h in hs.values() if h["argv"][0] == str(v.relative_to(ROOT))}


def test_not_frozen_without_certified_harness_and_open_fields_stay_open(tmp_path):
    pkg = ga.build_package(ROOT, None, head="0" * 40)
    m = pkg["manifest"]
    assert m["status"] == "NOT FROZEN" and "FLIGHTCHECK_WT is not set" in m["blocker"]
    assert m["open_fields"]["maintenance_ceiling_s"].startswith("OPEN") and m["open_fields"]["authorization_signature"].startswith("OPEN")
    assert m["upstream"]["primary"] == "a8c99e072946458da9744423202cb2d3795cefa9" and m["upstream"]["fallback"] == "7e84cb3512cb79fd0ea613a5f9fc2bedef914dae"
    body = {k: v for k, v in m.items() if k != "manifest_sha256"}
    assert hashlib.sha256(ga.canonical(body)).hexdigest() == m["manifest_sha256"]
    assert ga.ledger_identity(ROOT)["authorizations_recorded_or_consumed_by_this_package"] == 0
    again = ga.build_package(ROOT, None, head="0" * 40)["manifest"]
    assert again["manifest_sha256"] == m["manifest_sha256"]


def test_frozen_only_when_every_command_passes_the_stub(tmp_path):
    wt = fake_harness(tmp_path, GOOD)
    m = ga.build_package(ROOT, str(wt), head="0" * 40)["manifest"]
    assert m["status"] == "FROZEN" and m["blocker"] is None
    assert m["certification"]["commands_total"] == len(m["commands"]) == len(m["certification"]["results"])
    out, doc = tmp_path / "out", tmp_path / "doc.md"
    ga.write_package(ROOT, ga.build_package(ROOT, str(wt), head="0" * 40), out, doc)
    assert doc.read_text().startswith("# IGNITION Stage 1 authorization request (FROZEN)")
    assert sorted(p.name for p in out.iterdir()) == ["stage1-authorization-manifest.json", "stage1-certification.json", "stage1-frozen-plan.json", "stage1-spec.json"]


def test_committed_package_matches_its_document():
    mp = ROOT / "results/phoenix/ignition/stage1-authorization-manifest.json"
    if not mp.is_file():
        pytest.skip("package not generated")
    m = json.loads(mp.read_text())
    assert (ROOT / ga.DOC).read_text() == ga.render_doc(m)
    body = {k: v for k, v in m.items() if k != "manifest_sha256"}
    assert hashlib.sha256(ga.canonical(body)).hexdigest() == m["manifest_sha256"]
    assert m["status"] in ("FROZEN", "NOT FROZEN") and (m["status"] == "FROZEN") == (m["blocker"] is None)
    assert m["certification"]["certified"] or m["status"] == "NOT FROZEN"
