"""docs/FOXFIRE_CAMPAIGN_H_HOST_FROZEN_AUTHORIZATION_REQUEST.md states the host-verified identities: every hash, plan id, window and budget in the text equals
results/wildfire/campaign-h/host/host-staging.json and the host manifest copy ch-host-frozen-plans.json (whose SHA-256 equals the recorded host manifest hash)."""
import hashlib
import json
import pathlib
import re
import pytest
REPO = pathlib.Path(__file__).resolve().parents[2]
HOST = REPO / "results/wildfire/campaign-h/host-superseded-149abbd6"      # the first freeze (superseded by the targeted re-freeze; kept as the record this document states)
S = json.loads((HOST / "host-staging.json").read_text())
MP = HOST / "ch-host-frozen-plans.json"
M = json.loads(MP.read_text())
CPU = json.loads((REPO / "results/wildfire/gridlock-h/superseded-a73534fb/frozen-plans.json").read_text())
DOC_PATH = REPO / "docs/FOXFIRE_CAMPAIGN_H_HOST_FROZEN_AUTHORIZATION_REQUEST.md"
DOC = DOC_PATH.read_text()
GATES = ["H-01", "H-02", "H-03", "H-04", "H-05", "H-06", "H-07", "H-08"]
PLAN_ROW = re.compile(r"^\| W(\d) \| (\S+) \| `([^`]+)` \| ([\d,]+) s \| `([0-9a-f]{64})` \| `([0-9a-f]{64})` \|$", re.M)
BUDGET_ROW = re.compile(r"^\| W(\d) \| ([\d,]+) s \| ([\d,]+) s \| ([\d,]+) s \| ([\d,]+) s \|$", re.M)
def n(s):
    return int(s.replace(",", ""))
def check(doc: str) -> list[str]:
    """Every problem of a request text against the host records (empty when it is exact)."""
    errs = []
    if "**Status: NOT AUTHORIZED.**" not in doc:
        errs.append("status is not NOT AUTHORIZED")
    want = [S["host_manifest"]["sha256"], S["archive"]["sha256_host"], S["repo_install"]["tree_sha256_host"], S["source_commit"],
            S["stage_scripts"]["ch_authorize"]["template_sha256"], S["stage_scripts"]["ch_authorize"]["bound_sha256"],
            S["stage_scripts"]["ch_window"]["template_sha256"], S["stage_scripts"]["ch_window"]["bound_sha256"], S["stage_scripts"]["campaign_env"]["sha256"],
            *S["stage_scripts"]["campaign_g_untouched"].values(), S["ledger_divergence"]["host_live"]["sha256"]]
    want += [a["host"] for a in S["artifacts"]] + [e["host"] for e in S["engines"]] + [e["store_path"] for e in S["engines"]] + [f"{p['host_bytes']:,}" for p in S["packs"]]
    errs += [f"missing {w}" for w in want if w not in doc]
    rows = PLAN_ROW.findall(doc)
    staged = {p["plan_id"]: p for p in S["plans"]}
    manifest = {p["experiment_id"]: p for p in M["plans"]}
    if len(rows) != len(manifest):
        errs.append(f"{len(rows)} plan rows, {len(manifest)} plans")
    seen = []
    for w, gate, eid, adm, spec, plan in rows:
        s, m = staged.get(eid), manifest.get(eid)
        if not s or not m:
            errs.append(f"unknown plan {eid}")
            continue
        if (int(w), gate) != (s["window"], s["gate"]) or (int(w), gate) != (m["window"], m["gate"]):
            errs.append(f"{eid}: window or gate")
        if not (plan == s["host_frozen_plan_sha256"] == m["plan_sha256"]) or plan == s["plan_sha256_precomputed"]:
            errs.append(f"{eid}: plan hash")
        if not (spec == s["manifest_spec_canonical_sha256"] == m["spec_sha256"]):
            errs.append(f"{eid}: spec hash")
        if n(adm) != round(m["admission_total_s"]):
            errs.append(f"{eid}: admission")
        seen.append(gate)
    if seen != GATES:
        errs.append(f"gate order {seen}")
    w = M["windows"][0]
    adm = sum(round(p["admission_total_s"]) for p in M["plans"])
    worst = adm + w["restoration_reserve_s"] + w["start_margin_s"]
    budgets = BUDGET_ROW.findall(doc)
    if len(budgets) != 1 or tuple(n(x) for x in budgets[0][1:]) != (round(w["expected_s"]) + w["restoration_reserve_s"], worst, w["cap_s"], round(w["core_slack_s"])):
        errs.append(f"budget row {budgets}")
    if f"- W1: {', '.join(GATES)}" not in doc:
        errs.append("window assignment")
    for s in ("210 s restoration reserve", "30 s start margin", f"{w['cap_s']:,} s outage ceiling", "ch-arm-record-w1.json", "independent verifier has not armed",
              "Campaign F window 2 (DFlash2 performance gates F-03/F-04) remains HELD", "**Chat completion: not run.**", "d1d79869788401f4"):
        if s not in doc:
            errs.append(f"missing text: {s}")
    return errs
def test_host_manifest_copy_is_the_host_frozen_manifest():
    assert hashlib.sha256(MP.read_bytes()).hexdigest() == S["host_manifest"]["sha256"]
    assert M["host_frozen"] is True and M["campaign_id"] == S["campaign_id"] == CPU["campaign_id"]
    assert {p["experiment_id"]: p["plan_sha256"] for p in M["plans"]} == {p["plan_id"]: p["host_frozen_plan_sha256"] for p in S["plans"]}
    assert all(len(p["plan_sha256"]) == 64 for p in M["plans"])
def test_host_plan_hashes_differ_from_the_cpu_precomputed_ones_and_the_manifests_differ_only_in_the_freeze_fields():
    cpu = {p["experiment_id"]: p for p in CPU["plans"]}
    for p in M["plans"]:
        assert p["plan_sha256"] != cpu[p["experiment_id"]]["plan_sha256_precomputed"]
        assert p["spec_sha256"] == cpu[p["experiment_id"]]["spec_sha256"] and p["admission_total_s"] == cpu[p["experiment_id"]]["admission_total_s"]
    strip = lambda m: {**{k: v for k, v in m.items() if k not in ("host_frozen", "plans")}, "plans": [{k: v for k, v in p.items() if k != "plan_sha256"} for p in m["plans"]]}
    assert strip(M) == strip(CPU) and CPU["host_frozen"] is False and all(p["plan_sha256"] is None for p in CPU["plans"])
def test_every_staged_artifact_matches_and_production_was_untouched():
    for a in S["artifacts"] + S["engines"] + S["packs"]:
        assert a["match"] is True, a["name"]
    assert all(e["nix_verify_path_rc"] == 0 for e in S["engines"]) and S["gpu_actions"] == 0
    assert S["production"]["exec_identity"] == "d1d79869788401f4" and S["production"]["main_pid"] == S["production"]["main_pid_before"]
    assert S["repo_install"]["tree_sha256_host"] == S["repo_install"]["tree_sha256_cpu"] and S["archive"]["sha256_host"] == S["archive"]["sha256_cpu"]
    assert S["host_manifest"]["freeze_rc"] == 0
def test_the_controller_is_the_frozen_one():
    ctl = next(a for a in S["artifacts"] if a["name"].startswith("controller"))
    assert ctl["host"] == ctl["cpu"] == ctl["expected_prior"] == "d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5"
def test_the_request_equals_the_host_records():
    assert check(DOC) == []
def test_status_is_not_authorized_the_dflash2_performance_window_is_held_and_no_plan_has_a_performance_cell():
    assert DOC.splitlines()[1].startswith("**Status: NOT AUTHORIZED.**")
    assert "HELD" in M["dflash2_performance_window"]
    for p in M["plans"]:
        for c in p["cells"]:
            w = c.get("workload") or {}
            assert not (w.get("drafter") == "dflash2" and c.get("kind") in ("spec-benchmark", "agent-load", "gridlock-concurrency", "gridlock-trace")), c.get("cell")
def test_the_document_names_the_verifier_arming_requirement_and_the_stage_scripts_enforce_it():
    assert "before** production is stopped" in DOC and "`check-armed`" in DOC
    for name in ("ch-window.sh", "ch-authorize.sh"):
        t = (REPO / "results/wildfire/campaign-h/stage" / name).read_text()
        assert "check-armed" in t and 'fail "independent verifier has not armed"' in t
def test_the_window_cap_in_the_request_is_the_manifest_cap_and_the_stage_script_passes_it():
    cap = M["windows"][0]["cap_s"]
    assert cap == CPU["windows"][0]["cap_s"] == S["host_manifest"]["cap_s"]
    assert f'run "$M" "$W" {cap}' in (REPO / "results/wildfire/campaign-h/stage/ch-window.sh").read_text()
def test_mutation_check_the_checker_fails_when_a_hash_or_the_status_is_changed():
    plan = M["plans"][0]["plan_sha256"]
    assert check(DOC.replace(plan, "0" * 64, 1)) != []
    assert check(DOC.replace(S["host_manifest"]["sha256"], "f" * 64)) != []
    assert check(DOC.replace("**Status: NOT AUTHORIZED.**", "**Status: AUTHORIZED.**")) != []
    row = PLAN_ROW.findall(DOC)[3]
    assert check(DOC.replace(f"| {row[3]} s |", "| 1 s |", 1)) != []
    assert check(DOC.replace(f"{M['windows'][0]['cap_s']:,} s outage ceiling", "2,700 s outage ceiling")) != []
