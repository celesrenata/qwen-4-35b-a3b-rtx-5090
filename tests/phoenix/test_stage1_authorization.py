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
import stage1_engine_grammar as eg  # noqa: E402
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
    return subprocess.run(["git", "-C", str(wt), "-c", "user.email=t@t", "-c", "user.name=t", *a], check=True, capture_output=True, text=True).stdout.strip()
def fake_repo(tmp_path, cert=None, tamper=False, runner=None):
    """A fake main repository with a committed fake harness; -> (repo, source identity pinned from the commit). tamper pins a different sha256 than the committed bytes."""
    repo = tmp_path / "main"
    h = repo / "tests/wildfire/flightcheck"
    h.mkdir(parents=True)
    (h / "plan_runner.py").write_text(runner or FAKE_RUNNER)
    (h / "stub_engine.py").write_text("# stub\n")
    for d in ("tools/wildfire", "pins", "results"):
        (repo / d).mkdir(parents=True, exist_ok=True)
        (repo / d / "x.txt").write_text("x\n")
    if cert is not None:
        c = repo / ad.CERT_RECORD
        c.parent.mkdir(parents=True)
        c.write_text(json.dumps(cert))
    git(tmp_path, "init", "-q", str(repo))
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "harness")
    commit = git(repo, "rev-parse", "HEAD")
    files = {}
    for rel in ("tests/wildfire/flightcheck/plan_runner.py", "tests/wildfire/flightcheck/stub_engine.py"):
        files[rel] = (git(repo, "rev-parse", f"{commit}:{rel}"), hashlib.sha256((repo / rel).read_bytes()).hexdigest())
    if tamper:
        rel = "tests/wildfire/flightcheck/stub_engine.py"
        files[rel] = (files[rel][0], "0" * 64)
    return repo, {"commit": commit, "files": files}
GOOD = {"all_ok": True, "negatives_all_caught": True}
CMDS = [{"id": "a", "kind": "engine", "argv": ["${FOXFIRE_ENGINE_BIN}", "--x"], "env": {"FOXFIRE_PACK": "p"}},
        {"id": "b", "kind": "engine", "argv": ["${FOXFIRE_ENGINE_BIN}", "--y"], "env": {}},
        {"id": "h", "kind": "host", "argv": ["tools/deploy/foxfire-restoration-verify.sh", "scan-experimental"]}]
def snapshot(d):
    return sorted((str(p.relative_to(d)), p.stat().st_mtime_ns) for p in d.rglob("*") if ".git" not in p.parts)
def test_missing_repo_exits_5_not_certified(tmp_path, capsys):
    cf = tmp_path / "c.json"
    cf.write_text(json.dumps(CMDS))
    assert ad.main(["--commands", str(cf), "--flightcheck-repo", str(tmp_path / "nowhere")]) == 5
    assert capsys.readouterr().out.startswith("NOT CERTIFIED")
    assert ad.main(["--commands", str(cf), "--flightcheck-repo", ""]) == 5
def test_pinned_identity_is_exact_and_matches_the_real_main_repo():
    assert ad.SOURCE_COMMIT == "5926c37be5819cb2a6ed99510f8f364300281430" and len(ad.SOURCE_FILES) == 13
    assert "tests/wildfire/flightcheck/stub_engine.py" in ad.SOURCE_FILES and "tools/wildfire/proc_scope.py" in ad.SOURCE_FILES
    repo = ad.default_repo()
    if not repo or subprocess.run(["git", "-C", repo, "cat-file", "-e", ad.SOURCE_COMMIT + "^{commit}"], capture_output=True).returncode != 0:
        pytest.skip("main repository with the pinned FLIGHTCHECK commit not on this machine")
    ok, why = ad.source_state(repo)
    assert ok, why
def test_wrong_pin_missing_commit_or_certification_is_not_certified(tmp_path):
    repo, src = fake_repo(tmp_path / "a", GOOD, tamper=True)
    ok, why = ad.source_state(repo, src)
    assert not ok and any("sha256 differs" in w for w in why)
    repo, src = fake_repo(tmp_path / "b", None)
    ok, why = ad.source_state(repo, src)
    assert not ok and any("not committed" in w for w in why)
    repo, src = fake_repo(tmp_path / "c", {"all_ok": False, "negatives_all_caught": True})
    ok, why = ad.source_state(repo, src)
    assert not ok and any("all_ok" in w for w in why)
    ok, why = ad.source_state(repo, {**src, "commit": "1" * 40})
    assert not ok and any("not in" in w for w in why)
def test_worktree_edits_do_not_matter_only_the_committed_identity(tmp_path):
    repo, src = fake_repo(tmp_path, GOOD)
    (repo / "tests/wildfire/flightcheck/plan_runner.py").write_text("# uncommitted edit\n")
    res = ad.certify(repo, CMDS, src)
    assert res["status"] == "CERTIFIED" and res["harness"]["commit"] == src["commit"]
def test_certified_fake_harness_runs_every_engine_command_read_only(tmp_path):
    repo, src = fake_repo(tmp_path, GOOD)
    before = snapshot(repo)
    res = ad.certify(repo, CMDS, src)
    assert res["status"] == "CERTIFIED" and res["all_passed"] and res["commands_total"] == 2 and res["supported_total"] == 2 and res["host_steps_not_run"] == ["h"]
    assert [r["returncode"] for r in res["results"]] == [0, 0]
    assert snapshot(repo) == before and not list(repo.rglob("__pycache__"))
def test_a_failing_supported_command_is_stub_failed_exit_5(tmp_path, capsys, monkeypatch):
    repo, src = fake_repo(tmp_path, GOOD)
    monkeypatch.setattr(ad, "SOURCE", src)
    cf = tmp_path / "c.json"
    cf.write_text(json.dumps(CMDS[:1] + [{"id": "bad", "kind": "engine", "argv": ["${FOXFIRE_ENGINE_BIN}", "--fail-me"], "env": {}}]))
    assert ad.main(["--commands", str(cf), "--flightcheck-repo", str(repo)]) == 5
    assert capsys.readouterr().out.startswith("STUB FAILED")
    assert ad.certify(repo, json.loads(cf.read_text()), src)["reasons"] == ["bad"]
def test_unsupported_generate_mode_is_classified_not_passed(tmp_path):
    repo, src = fake_repo(tmp_path, GOOD)
    # the real stub's refusal is exit 2 plus its marker text; emulate it with the fake engine via a command that prints the marker
    cmds = [{"id": "g", "kind": "engine", "argv": ["/bin/sh", "-c", "echo 'error: the stub engine implements only serve (generate mode is a GPU-only contract)' >&2; exit 2"], "env": {}}]
    res = ad.certify(repo, cmds, src, grammar=None)  # no independent engine grammar: the old classification (the stub's refusal = unsupported)
    assert res["status"] == "NO SUPPORTED COMMANDS" and res["unsupported"] == ["g"] and res["supported_total"] == 0 and not res["all_passed"]
    assert res["results"][0]["supported"] is False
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
    assert m["status"] == "NOT FROZEN" and "FLIGHTCHECK_REPO is not set" in m["blocker"]
    assert m["open_fields"]["maintenance_ceiling_s"].startswith("OPEN") and m["open_fields"]["authorization_signature"].startswith("OPEN")
    assert m["upstream"]["primary"] == "a8c99e072946458da9744423202cb2d3795cefa9" and m["upstream"]["fallback"] == "7e84cb3512cb79fd0ea613a5f9fc2bedef914dae"
    body = {k: v for k, v in m.items() if k != "manifest_sha256"}
    assert hashlib.sha256(ga.canonical(body)).hexdigest() == m["manifest_sha256"]
    assert ga.ledger_identity(ROOT)["authorizations_recorded_or_consumed_by_this_package"] == 0
    again = ga.build_package(ROOT, None, head="0" * 40)["manifest"]
    assert again["manifest_sha256"] == m["manifest_sha256"]


def test_frozen_only_when_every_supported_command_passes_the_stub(tmp_path, monkeypatch):
    repo, src = fake_repo(tmp_path, GOOD)
    monkeypatch.setattr(ad, "SOURCE", src)
    m = ga.build_package(ROOT, str(repo), head="0" * 40)["manifest"]
    assert m["status"] == "FROZEN" and m["blocker"] is None
    assert m["certification"]["commands_total"] == len(m["commands"]) == len(m["certification"]["results"])
    out, doc = tmp_path / "out", tmp_path / "doc.md"
    ga.write_package(ROOT, ga.build_package(ROOT, str(repo), head="0" * 40), out, doc)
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

def _real_grammar():
    g, texts, why = eg.load()
    if g is None:
        pytest.skip("pinned upstream source not on this machine: " + "; ".join(why))
    return g, texts
def test_every_generated_command_is_accepted_by_the_pinned_engine_grammar():
    g, texts = _real_grammar()
    assert eg.UPSTREAM_COMMIT == "a8c99e072946458da9744423202cb2d3795cefa9"
    cmds = ga.build_commands(ga.load_plan(ROOT))
    assert len(cmds) == 31
    bad = {c["id"]: p for c in cmds if (p := eg.validate(eg.bind_inputs(c["argv"][1:]), g, texts))}
    assert not bad
def test_engine_grammar_rejects_unknown_flags_missing_and_bad_values():
    g, texts = _real_grammar()
    assert g["--greedy"]["value"] is False and g["--max-new"]["value"] and g["--drafter"]["value"] and g["--spec"]["value"]
    assert eg.validate(["--bogus"], g, texts) == ["unknown flag --bogus"]
    assert any("needs a value" in w for w in eg.validate(["--max-new"], g, texts))
    assert any("integer" in w for w in eg.validate(["--spec", "x"], g, texts))
    assert any("refused" in w for w in eg.validate(["--drafter", "foo"], g, texts))
    assert any("needs a value, got flag" in w for w in eg.validate(["--gpu", "--greedy"], g, texts))
def test_real_certified_stub_runs_good_commands_and_fails_a_bad_flag():
    _real_grammar()
    repo = ad.default_repo()
    if not repo or not ad.source_state(repo)[0]:
        pytest.skip("main repository with the pinned FLIGHTCHECK commit not on this machine")
    good = [c for c in ga.build_commands(ga.load_plan(ROOT)) if c["id"] in ("S1-01", "S1-02")]
    bad = {**good[0], "id": "bad", "argv": good[0]["argv"] + ["--bogus"]}
    res = ad.certify(repo, good + [bad])
    by = {r["id"]: r for r in res["results"]}
    assert by["S1-01"]["ok"] and by["S1-02"]["ok"] and by["S1-01"]["direct_returncode"] == 2 and by["S1-01"]["serve_projection"]["healthy"]
    assert not by["bad"]["ok"] and by["bad"]["supported"] and by["bad"]["grammar_problems"] == ["unknown flag --bogus"]
    assert res["status"] == "STUB FAILED" and res["reasons"] == ["bad"] and "--greedy" in by["S1-01"]["generate_only_flags"]
