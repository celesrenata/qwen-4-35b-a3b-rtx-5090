"""docs/FOXFIRE_CAMPAIGN_G_HOST_FROZEN_AUTHORIZATION_REQUEST.md states the host-verified identities: every hash, plan id, window and budget in the text equals
results/wildfire/campaign-g/host/host-staging.json and the host manifest copy cg-host-frozen-plans.json (whose SHA-256 equals the recorded host manifest hash)."""
import hashlib
import json
import pathlib
import re

REPO = pathlib.Path(__file__).resolve().parents[2]
HOST = REPO / "results/wildfire/campaign-g/host"
S = json.loads((HOST / "host-staging.json").read_text())
MP = HOST / "cg-host-frozen-plans.json"
M = json.loads(MP.read_text())
DOC = (REPO / "docs/FOXFIRE_CAMPAIGN_G_HOST_FROZEN_AUTHORIZATION_REQUEST.md").read_text()
ORDER = {1: ["G-01", "GL-A-s0", "GL-R"], 2: ["G-02", "GL-A-mtp"], 3: ["GL-B-s0", "GL-B-mtp"], 4: ["GL-C-s0", "GL-C-mtp"], 5: ["GL-T", "GL-M8K"], 6: ["GL-M128K"]}
PLAN_ROW = re.compile(r"^\| W(\d) \| (\S+) \| `([^`]+)` \| ([\d,]+) s \| `([0-9a-f]{64})` \| `([0-9a-f]{64})` \|$", re.M)
BUDGET_ROW = re.compile(r"^\| W(\d) \| ([\d,]+) s \| ([\d,]+) s \| ([\d,]+) s \| ([\d,]+) s \|$", re.M)


def n(s):
    return int(s.replace(",", ""))


def test_host_manifest_copy_is_the_host_frozen_manifest():
    assert hashlib.sha256(MP.read_bytes()).hexdigest() == S["host_manifest"]["sha256"]
    assert M["host_frozen"] is True and M["campaign_id"] == S["campaign_id"]
    assert {p["experiment_id"]: p["plan_sha256"] for p in M["plans"]} == {p["plan_id"]: p["host_frozen_plan_sha256"] for p in S["plans"]}


def test_status_is_not_authorized_and_campaign_f_window_2_is_held():
    assert "**Status: NOT AUTHORIZED.**" in DOC
    assert "Campaign F window 2 (DFlash2 performance gates F-03/F-04) remains HELD" in DOC
    assert "HELD" in M["dflash2_performance_window"]


def test_every_host_identity_is_in_the_text():
    want = [S["host_manifest"]["sha256"], S["archive"]["sha256_host"], S["repo_install"]["tree_sha256_host"], S["source_commit"],
            S["stage_scripts"]["cg_authorize"]["template_sha256"], S["stage_scripts"]["cg_authorize"]["bound_sha256"],
            S["stage_scripts"]["cg_window"]["template_sha256"], S["stage_scripts"]["cg_window"]["bound_sha256"],
            S["stage_scripts"]["campaign_env"]["sha256"], *S["stage_scripts"]["campaign_f_untouched"].values()]
    want += [a["host"] for a in S["artifacts"]]
    want += [e["host"] for e in S["engines"]] + [e["store_path"] for e in S["engines"]]
    want += [p["host"] for p in S["packs"]] + [f"{p['bytes_host']:,}" for p in S["packs"]]
    for a in S["artifacts"] + S["engines"] + S["packs"]:
        assert a["match"] is True, a["name"]
    missing = [w for w in want if w not in DOC]
    assert not missing, missing
    assert S["production"]["exec_identity"] == "d1d79869788401f4" and "d1d79869788401f4" in DOC


def test_the_plan_table_equals_the_host_manifest_and_the_staging_record():
    rows = PLAN_ROW.findall(DOC)
    assert len(rows) == 12
    staged = {p["plan_id"]: p for p in S["plans"]}
    manifest = {p["experiment_id"]: p for p in M["plans"]}
    got = {}
    for w, gate, eid, adm, spec, plan in rows:
        s, m = staged[eid], manifest[eid]
        assert (int(w), gate) == (s["window"], s["gate"]) == (m["window"], m["gate"]), eid
        assert plan == s["host_frozen_plan_sha256"] == m["plan_sha256"], eid
        assert plan != s["plan_sha256_precomputed"], eid
        assert spec == s["manifest_spec_canonical_sha256"] == m["spec_sha256"], eid
        assert n(adm) == round(m["admission_total_s"]), eid
        got.setdefault(int(w), []).append(gate)
    assert got == ORDER


def test_the_six_window_assignment_and_budgets_equal_the_host_manifest():
    for w in M["windows"]:
        assert w["gates"] == ORDER[w["index"]]
        assert f"- W{w['index']}: {', '.join(ORDER[w['index']])}" in DOC
        assert w["max_outage_s"] == w["total_s"] == 2700 and w["restoration_reserve_s"] == 210 and w["start_margin_s"] == 30
    budgets = {int(r[0]): tuple(n(x) for x in r[1:]) for r in BUDGET_ROW.findall(DOC)}
    assert set(budgets) == set(ORDER)
    for w in M["windows"]:
        adm = sum(round(p["admission_total_s"]) for p in M["plans"] if p["window"] == w["index"])
        worst = adm + w["restoration_reserve_s"] + w["start_margin_s"]
        assert worst == w["core_worst_case_admission_s"]
        assert budgets[w["index"]] == (round(w["expected_s"]) + w["restoration_reserve_s"], worst, w["total_s"], round(w["core_slack_s"]))
    assert "absolute 2,700 s outage ceiling" in DOC and "210 s restoration reserve" in DOC and "30 s start margin" in DOC


def test_the_preflight_section_records_the_read_only_checks_and_no_chat():
    for s in ("inkling2-rtx.service", "5090.lock", "nvidia-smi --query-compute-apps", "/v1/models", "**Chat completion: not run.**"):
        assert s in DOC, s
