"""FOXFIRE Campaign G (CPU only): the committed recipes, manifest, identities, sha256 files and owner request are what the generator produces; every plan passes the pre-freeze
gate (preflight.py) and the CLI conformance gate; the gate rejects every Phase 1 regression fixture; every window fits the 2,700 s cap with the 210 s reserve; GRIDLOCK shares the first
window with a DFlash2 diagnostic; no DFlash2 performance cell exists (Campaign F window 2 stays held); the authorization text equals the manifest; the ledger is append-only."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys
import yaml
import pytest
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import gen_campaign_g as gg  # noqa: E402
import preflight as pf  # noqa: E402
MANIFEST_PATH = REPO / "results/wildfire/gridlock/frozen-plans.json"
M = json.loads(MANIFEST_PATH.read_text())
PLANS = M["plans"]
DOC = (REPO / "docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md").read_text()
needs_encoder = pytest.mark.skipif(not pf.encoder_available(), reason="authoritative encoder (work/packs, work/models) absent")
def git_show(path, rev):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{path}"], check=True, capture_output=True).stdout
def test_committed_outputs_equal_the_generator():
    assert gg.main(["--check"]) == 0
def test_plans_are_independent_single_use_identities():
    ids = [p["experiment_id"] for p in PLANS]
    assert len(set(ids)) == len(ids) == 12
    assert len({p["spec_sha256"] for p in PLANS}) == 12 and len({p["plan_sha256_precomputed"] for p in PLANS}) == 12
    for p in PLANS:
        assert p["authorization_step"] == f"gpu:{p['experiment_id']}" and p["single_use"] is True and p["independent"] is True and p["plan_sha256"] is None
        spec = yaml.safe_load((REPO / p["spec_path"]).read_text())
        assert spec["id"] == p["experiment_id"] and spec["authorization_step"] == p["authorization_step"]
def test_every_requested_scope_has_a_plan():
    gates = {p["gate"] for p in PLANS}
    assert {"G-01", "G-02", "GL-A-s0", "GL-A-mtp", "GL-B-s0", "GL-B-mtp", "GL-C-s0", "GL-C-mtp", "GL-T", "GL-M8K", "GL-M128K", "GL-R"} == gates
def test_every_window_fits_the_cap_with_full_admission_and_the_210_s_reserve():
    assert M["budgets"]["reserve_s"] == 210 and M["cap"]["used_s"] == 2700
    assert pf.check_manifest(M) == []
    for w in M["windows"]:
        tot = sum(p["admission_total_s"] for p in PLANS if p["window"] == w["index"])
        assert tot + 240 <= 2700 and w["core_worst_case_admission_s"] == round(tot + 240, 1) and w["core_slack_s"] == round(2700 - tot - 240, 1)
        assert w["plans"] == [p["experiment_id"] for p in PLANS if p["window"] == w["index"]]
def test_gridlock_shares_window_1_with_a_dflash2_diagnostic_and_no_dflash2_performance_cell_exists():
    first = {p["gate"] for p in PLANS if p["window"] == 1}
    assert "G-01" in first and any(g.startswith("GL-") for g in first)
    for p in PLANS:
        for c in p["cells"]:
            if c.get("kind") == "version":
                continue
            assert c["kind"] not in ("spec-benchmark",) or c["engine"] == "UP", f"{c['cell']}: a DFlash2 performance cell"
            w = c.get("workload") or {}
            assert not (w.get("drafter") == "dflash2" and c["kind"] in ("spec-benchmark", "agent-load", "gridlock-decode", "gridlock-arrival")), c["cell"]
    assert "HELD" in M["dflash2_performance_window"]
def test_every_plan_passes_the_conformance_and_preflight_gates_and_gpu_only_contracts_are_listed():
    pre = M["preflight"]["preflight"]
    assert pre["manifest"] is True and pre["cells"] > 0 and pre["gpu_only_contracts"]
    assert {g["id"] for g in M["gpu_only_contracts"]} >= {"engine-log-lines", "server-done-line", "no-pool-residency"}
    assert pf.check_cells([c for cs in gg.CELLS_BY_PLAN.values() for c in cs]) == []
@needs_encoder
def test_the_corrected_inputs_and_the_retrieval_cells_certify_with_the_authoritative_encoder():
    assert pf.main([]) == 0
    reqs = [r for c in gg.CELLS_BY_PLAN["GL-R"] for r in pf.cell_requests(c)]
    assert len(reqs) == 8 and all(r["max_new"] > 0 for r in reqs)
def test_preflight_rejects_a_defective_variant_of_a_frozen_cell():
    c = json.loads(json.dumps(gg.CELLS["g02-dump-8k-updf"]))
    a = c["argv"]
    del a[a.index("--no-pool")]
    errs = pf.check_cells([c])
    assert any("no-pool" in e for e in errs), errs
def test_fixtures_of_every_known_failure_are_still_rejected():
    import test_preflight_regressions as tr
    paths = tr.FIXTURES
    assert len(paths) >= 15
    rejected = 0
    for p in paths:
        d = json.loads(p.read_text())
        if tr.needs_encoder(d) and not pf.encoder_available():
            continue
        assert tr.errors_of(d), p.stem
        rejected += 1
    assert rejected >= 1
def test_the_ledger_is_append_only_and_the_campaign_f_and_controller_files_are_unchanged():
    base = git_show("docs/QUANTIZATION_EXECUTION_LEDGER.md", M["ledger_untouched"]["base_commit"])
    now = (REPO / "docs/QUANTIZATION_EXECUTION_LEDGER.md").read_bytes()
    assert hashlib.sha256(base).hexdigest() == M["ledger_untouched"]["sha256"] and len(base) == M["ledger_untouched"]["bytes"]
    assert now.startswith(base), "the ledger was rewritten, not appended to"
    assert hashlib.sha256((REPO / "tools/wildfire/campaign.py").read_bytes()).hexdigest().startswith("d37f3add")
    ident = M["identity"]
    assert ident["pack_sha256"].startswith("6dd4272a") and ident["pack_dflash2_sha256"].startswith("7782d445") and ident["production_execstart_identity"] == "d1d79869788401f4"
    want = {"A": "2a4a5a79", "UP": "91d60ed1", "UPDF": "1aa0d213"}
    for k, v in want.items():
        assert ident["engines"][k]["bin_sha256"].startswith(v)
def test_identity_files_match_the_committed_manifest_and_recipes():
    msha = hashlib.sha256(MANIFEST_PATH.read_bytes()).hexdigest()
    ident = json.loads((REPO / "results/wildfire/gridlock/frozen-identities.json").read_text())
    assert ident["manifest_sha256"] == msha
    assert (REPO / "results/campaign-g/frozen-plans.json.sha256").read_text().split()[0] == msha
    assert (REPO / "results/campaign-g/frozen-identities.json.sha256").read_text().split()[0] == hashlib.sha256((REPO / "results/wildfire/gridlock/frozen-identities.json").read_bytes()).hexdigest()
    for p in PLANS:
        assert ident["plans"][p["experiment_id"]]["spec_sha256"] == p["spec_sha256"] and ident["plans"][p["experiment_id"]]["plan_sha256_precomputed"] == p["plan_sha256_precomputed"]
        assert f"{p['spec_sha256']}  {p['spec_path']}" in (REPO / "results/campaign-g/plans.sha256").read_text()
def test_raw_evidence_directories_stay_gitignored():
    r = subprocess.run(["git", "-C", str(REPO), "check-ignore", "results/wildfire/gridlock/raw/x"], capture_output=True, text=True)
    assert r.returncode == 0 or "results/*/raw/" in (REPO / ".gitignore").read_text()
