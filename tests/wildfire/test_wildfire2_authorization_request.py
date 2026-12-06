"""The WILDFIRE II authorization request is bound to the host manifests and the staging record: every hash, plan id, window, cap and budget it states comes from them,
it says NOT AUTHORIZED, and it records and consumes nothing. Data only."""
import hashlib
import json
import pathlib
import re
ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/WILDFIRE2_AUTHORIZATION_REQUEST.md"
TASK_COPY = ROOT.parents[1] / "tasks/foxfire-wildfire2/authorization-request.md"      # present in the workflow checkout only
HOST = ROOT / "results/wildfire/wildfire2/host"
FROZEN = ROOT / "results/wildfire/wildfire2/frozen"
GROUPS = ("a", "b", "c", "d1", "d2", "e")
def text():
    return DOC.read_text()
def host(g):
    return json.loads((HOST / f"wf2-{g}-host-frozen-plans.json").read_text())
def staging():
    return json.loads((HOST / "host-staging.json").read_text())
def test_status_is_not_authorized_and_nothing_is_recorded_or_consumed():
    t = text()
    assert "**Status: NOT AUTHORIZED.**" in t and "records none" in t
    s = staging()
    assert s["authorizations_recorded"] == 0 and s["authorizations_consumed"] == 0 and s["gpu_actions"] == 0 and s["ledger"]["written"] is False
    assert s["ledger"]["sha256"] == "75eaf7e04919bb4bcdb0c9430265486f465b0dcce5b200f7fed75b34785c5282" and s["ledger"]["sha256"] in t
    assert s["production"]["unchanged"] and s["production"]["execstart_identity"] in t
    for bad in ("f-03-dflash2-bf16-v1", "f-04-dflash2-nvfp4-v1", "auth_id"):
        assert bad not in t
def test_host_manifests_match_the_staging_record_and_the_cpu_manifests():
    s = staging()
    for g in GROUPS:
        raw = (HOST / f"wf2-{g}-host-frozen-plans.json").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == s["host_manifests"][g]["sha256"]
        assert hashlib.sha256((FROZEN / f"{g}-frozen-plans.json").read_bytes()).hexdigest() == s["host_manifests"][g]["cpu_manifest_sha256"]
        h, c = host(g), json.loads((FROZEN / f"{g}-frozen-plans.json").read_text())
        assert h["host_frozen"] is True and all(re.fullmatch(r"[0-9a-f]{64}", p["plan_sha256"]) for p in h["plans"])
        for p in h["plans"]:
            p["plan_sha256"] = None
        h["host_frozen"] = False
        assert h == c                                      # the host freeze changed nothing but host_frozen and plan_sha256
        assert s["freeze"]["rc"][g] == 0
def test_every_manifest_hash_plan_hash_window_cap_and_budget_is_in_the_document():
    t, s = text(), staging()
    rows = {}
    for line in t.splitlines():
        m = re.match(r"\| (A|B|C|D1|D2|E) \| (\d) \| [^|]+ \| `([a-z0-9-]+)` \| [^|]+ \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| `([0-9a-f]{64})` \|", line)
        if m:
            rows[m.group(3)] = m.groups()
    n = 0
    for g in GROUPS:
        assert f"| {g.upper()} | `{s['host_manifests'][g]['sha256']}` |" in t
        h = host(g)
        for p, w in zip(h["plans"], h["windows"]):
            n += 1
            r = rows[p["experiment_id"]]
            num = lambda x: float(x.replace(",", ""))  # noqa: E731
            te = p["time_estimate"]
            assert r[0] == g.upper() and int(r[1]) == p["window"] == w["index"] and r[8] == p["plan_sha256"] == s["host_manifests"][g]["plans"][p["experiment_id"]]
            assert num(r[3]) == te["estimate_s"] and round(num(r[4])) == round(te["cell_est_sum_s"]) and round(num(r[5])) == round(te["expected_s_manifest_rule"])
            assert num(r[6]) == p["admission_total_s"] and num(r[7]) == w["cap_s"] <= 7200
    assert n == len(rows) == 15
def test_identities_in_the_document_are_the_host_rehash():
    t, s = text(), staging()
    for k in ("archive",):
        assert s[k]["sha256"] in t
    assert s["tree_sha256"]["host"] == s["tree_sha256"]["cpu"] and s["tree_sha256"]["host"] in t
    for name in ("wf2-window.sh", "wf2-authorize.sh"):
        st = s["stage_scripts"][name]
        assert st["template_sha256"] in t and st["bound_sha256"] in t
        assert hashlib.sha256((ROOT / "results/wildfire/wildfire2/stage" / name).read_bytes()).hexdigest() == st["template_sha256"]
    for rel in ("tools/wildfire/campaign.py", "tools/deploy/qwen4-campaign.sh", "tools/deploy/qwen4-campaign-v2.sh", "tools/deploy/qwen4-window.sh",
                "tools/deploy/foxfire-restoration-verify.sh", "tools/deploy/foxfire_experimental_procs.py", "tools/wildfire/window_evidence.py"):
        hv = s["host_rehash"][rel]
        assert hv in t
        assert hashlib.sha256((ROOT / rel).read_bytes()).hexdigest() == hv      # the staged file is this checkout's file
    for k, v in s["engines_verified"].items():
        if k != "method":
            assert v in t
    for k in ("R0", "R0D"):
        assert s["packs_verified"][k]["sha256"] in t and f"{s['packs_verified'][k]['bytes']:,}" in t
    assert s["packs_verified"]["R0"]["sha256"].startswith("6dd4272a") and s["packs_verified"]["R0D"]["sha256"].startswith("7782d445")
def test_the_task_copy_is_identical_when_present():
    if TASK_COPY.exists():
        assert TASK_COPY.read_text() == text()
