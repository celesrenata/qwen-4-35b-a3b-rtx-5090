"""The generated campaign: seven frozen specs in order, distinct identities, hashes that are reproducible, window partition from the plan estimates."""
import hashlib
import json
import pathlib
import sys

import pytest
import yaml

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import campaign as cp  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import partition as pt  # noqa: E402

M = json.loads((REPO / "results/wildfire/campaign/frozen-plans.json").read_text())
FAMILIES = ["wf-01-fl04-v2", "wf-02-mtp-speculation", "wf-03-baseline-unprofiled", "wf-04-fl03-v2-token-parity", "wf-05-nsys-stage1", "wf-06-cuda133-vs-135",
            "wf-07-fp4-dispatch-candidate"]


def test_order_and_families():
    fam = []
    for p in M["plans"]:
        f = p["split_from"] or p["experiment_id"]
        if f not in fam:
            fam.append(f)
    assert fam == FAMILIES
    assert [p["order"] for p in M["plans"]] == sorted(p["order"] for p in M["plans"])
    assert M["omitted"] == [] and "wf-07" in M["conditional"]


def test_identities_are_distinct_and_scoped():
    ids = [p["experiment_id"] for p in M["plans"]]
    assert len(set(ids)) == len(ids)
    assert len({p["plan_sha256_precomputed"] for p in M["plans"]}) == len(ids)
    assert len({p["run_dir"] for p in M["plans"]}) == len(ids)
    for p in M["plans"]:
        assert p["authorization_step"] == f"gpu:{p['experiment_id']}" and p["experiment_id"].startswith("wf-0")
        assert p["plan_sha256"] is None, "the host fills plan_sha256"
        assert len(p["plan_sha256_precomputed"]) == 64
    assert not any(i.startswith("fl-") for i in ids), "FIRST LIGHT identities are untouched"


def test_spec_files_match_their_hashes_and_the_precomputed_plan_reproduces():
    for p in M["plans"]:
        spec = yaml.safe_load((REPO / p["spec_path"]).read_text())
        assert cp.spec_canonical_sha256(spec) == p["spec_sha256"], p["experiment_id"]
        assert gcs.precompute(spec, p["engine_role"], p["run_root"]) == p["plan_sha256_precomputed"], p["experiment_id"]
        assert spec["run_dir"] == f"${{FOXFIRE_RUN_ROOT}}/executor-{spec['id']}"
        assert spec["backend"] == "gpu" and spec["authorization_step"] == p["authorization_step"]


def test_regeneration_is_byte_identical(tmp_path):
    m2 = gcs.build(M["cap"]["used_s"], out_dir=tmp_path / "campaign")
    for p, q in zip(M["plans"], m2["plans"]):
        assert p["spec_sha256"] == q["spec_sha256"] and p["plan_sha256_precomputed"] == q["plan_sha256_precomputed"]
        assert (REPO / p["spec_path"]).read_bytes() == (tmp_path / "campaign" / f"{p['experiment_id']}.yaml").read_bytes()
    gcs.build(M["cap"]["used_s"])         # leave the repository files as generated


def test_engine_roles_and_variables():
    roles = {p["experiment_id"]: p["engine_role"] for p in M["plans"]}
    assert roles["wf-04-fl03-v2-token-parity"] == "server" and roles["wf-07-fp4-dispatch-candidate"] == "fp4"
    assert all(r == "control" for k, r in roles.items() if k.startswith(("wf-01", "wf-02", "wf-03", "wf-05", "wf-06")))
    assert M["plans"][0]["engine"]["out"] == "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2"
    wf06 = yaml.safe_load((REPO / "recipes/foxfire/wildfire/campaign/wf-06-cuda133-vs-135.yaml").read_text())
    assert "FOXFIRE_ENGINE_BIN_135" in wf06["variables"]
    wf04 = yaml.safe_load((REPO / "recipes/foxfire/wildfire/campaign/wf-04-fl03-v2-token-parity.yaml").read_text())
    c = wf04["commands"][0]
    assert "serve_probe_v3.py" in c["argv"][1] and c["env"]["BASALT_QWEN4_ENCODER_DIR"] == "${FOXFIRE_ENCODER_DIR}"
    wf02 = yaml.safe_load((REPO / "recipes/foxfire/wildfire/campaign/wf-02-mtp-speculation.yaml").read_text())
    assert all("--draft-log" in x["argv"] for x in wf02["commands"] if x["id"].startswith("mtp_"))


def test_the_control_series_and_firstlight_specs_are_not_touched():
    import shutil, subprocess, pytest
    if not shutil.which("git") or subprocess.run(["git", "-C", str(REPO), "cat-file", "-e", "0afc51f^{commit}"], capture_output=True).returncode:
        pytest.skip("needs a git checkout containing baseline commit 0afc51f")
    out = subprocess.run(["git", "-C", str(REPO), "diff", "--stat", "0afc51f", "--", "patches/basalt/series", "recipes/foxfire/firstlight", "results/firstlight",
                          "tools/quantize/executor.py", "tools/quantize/ledger.py", "tools/deploy/qwen4-window.sh"],
                         capture_output=True, text=True, check=True).stdout
    assert out.strip() == "", out
    # the ledger is append-only: live window records are carried back, and the baseline's content must stay a byte-for-byte prefix
    base = subprocess.run(["git", "-C", str(REPO), "show", "0afc51f:docs/QUANTIZATION_EXECUTION_LEDGER.md"], capture_output=True, check=True).stdout
    assert (REPO / "docs/QUANTIZATION_EXECUTION_LEDGER.md").read_bytes().startswith(base), "the ledger was edited, not appended to"


def test_windows_follow_the_partition_of_the_plan_estimates():
    est = [(p["experiment_id"], p["estimate_s"]) for p in M["plans"]]
    wins = pt.partition(est, M["cap"]["used_s"])
    assert [w.plans for w in wins] == [w["plans"] for w in M["windows"]]
    for p in M["plans"]:
        sums = sum(p["step_timeouts_s"].values())
        assert p["estimate_s"] == sums + pt.FREEZE_S + pt.PLAN_RELEASE_S
        w = next(x for x in M["windows"] if p["experiment_id"] in x["plans"])
        assert p["window"] == w["index"] and p["run_root"] == w["run_root"]
    assert M["cap"]["default_s"] == 1580 and M["cap"]["owner_may_change"] is True
    assert all(w["total_s"] <= pt.MAX_WINDOW_S for w in M["windows"]), "qwen4-window.sh refuses windows over MAX_WINDOW"
    for w in M["windows"]:
        assert w["exceeds_cap"] == (w["total_s"] > M["cap"]["used_s"]) and w["max_outage_s"] == w["total_s"]
    assert M["alternative_caps"]["7200"]["exceeding_cap"] == 0


def test_forced_splits_keep_guarded_steps_with_their_calibration_step():
    parts = [p for p in M["plans"] if p["split_from"] == "wf-03-baseline-unprofiled"]
    assert len(parts) >= 2
    for p in parts:
        spec = yaml.safe_load((REPO / p["spec_path"]).read_text())
        ids = [c["id"] for c in spec["commands"]]
        if "fixed_coding_128K" in ids or "fixed_coding_256K" in ids:
            assert "fixed_coding_32K" in ids and ids.index("fixed_coding_32K") < ids.index("fixed_coding_128K")
    all_steps = [s for p in parts for s in p["steps"] if s != "version"]
    full = gcs.g03.build()
    assert sorted(all_steps) == sorted(c["id"] for c in full["commands"] if c["id"] != "version"), "no step lost or duplicated by the split"


def test_memory_limits_and_required_evidence_are_present():
    for p in M["plans"]:
        assert p["memory"] == {"host_mib_max": 48 * 1024, "gpu_mib_max": 31 * 1024}
        spec = yaml.safe_load((REPO / p["spec_path"]).read_text())
        assert p["required_evidence"] == cp.required_evidence(spec) and p["required_evidence"], p["experiment_id"]
    wf04 = next(p for p in M["plans"] if p["experiment_id"].startswith("wf-04"))
    assert {r["measure"] for r in wf04["required_evidence"]} >= {"mtp_on_encoder_load", "injection", "tokenize", "shutdown"}
    assert [p["ports"] for p in M["plans"] if p["experiment_id"] in ("wf-02-mtp-speculation", "wf-04-fl03-v2-token-parity")] == [[18190], [18191]]


def test_wf08_is_a_template_and_never_frozen():
    t = M["templates"][0]
    assert t["experiment_id"] == "wf-08-ncu-stage2" and t["frozen"] is False
    assert all(p["experiment_id"] != "wf-08-ncu-stage2" for p in M["plans"])
    assert not (REPO / "recipes/foxfire/wildfire/campaign/wf-08-ncu-stage2.yaml").exists()


def test_mock_engine_server_rehearsal_covers_the_required_evidence_and_passes_nothing():
    r = json.loads((REPO / "results/wildfire/campaign/server_rehearsal.json").read_text())
    assert r["plumbing_ok"] and r["shutdown_clean"] and r["quality_fields_passed"] is False and r["cuda_visible_devices"] == "" and r["nice"] == 19
    for plan, key in (("wf-02-mtp-speculation", "wf02_steps_present"), ("wf-04-fl03-v2-token-parity", "wf04_steps_present")):
        need = {e["measure"] for p in M["plans"] if p["experiment_id"] == plan for e in p["required_evidence"]}
        assert need <= set(r[key]) | {"shutdown"}, (plan, need - set(r[key]))
    assert r["wf04_injection_all_ok"] is True and r["wf04_tokenize_all_equal"] is False, "the byte-level mock tokenizer must not look like parity"
