"""docs/FOXFIRE_CAMPAIGN_H_REVISED_EXECUTION_REQUEST.md is bound to the re-frozen host manifest: its hash, the eight plan rows (order, id, admission, full plan hash), the old-vs-new plan hashes,
the budget numbers against the 11,200 s ceiling, every step budget and the NOT AUTHORIZED marking must equal results/wildfire/campaign-h/host/ch-host-frozen-plans.json."""
import hashlib
import json
import pathlib
import re
REPO = pathlib.Path(__file__).resolve().parents[2]
MP = REPO / "results/wildfire/campaign-h/host/ch-host-frozen-plans.json"
M = json.loads(MP.read_text())
OLD = {p["experiment_id"]: p for p in json.loads((REPO / "results/wildfire/campaign-h/host-superseded-149abbd6/ch-host-frozen-plans.json").read_text())["plans"]}
DOC = (REPO / "docs/FOXFIRE_CAMPAIGN_H_REVISED_EXECUTION_REQUEST.md").read_text()
ROW = re.compile(r"^\| (\d) \| (H-\d\d) \| `([^`]+)` \| ([\d,]+) s \| `([0-9a-f]{64})` \|$", re.M)
CHG = re.compile(r"^\| (H-\d\d) \| `([0-9a-f]{64})` \| `([0-9a-f]{64})` \| ([\d,]+) s \| ([\d,]+) s \| (\w+) \|$", re.M)
def check(doc: str) -> list[str]:
    errs = []
    if doc.splitlines()[1:2] != ["**Status: NOT AUTHORIZED.**"] or "AUTHORIZED.**" in doc.replace("NOT AUTHORIZED.**", ""):
        errs.append("not marked NOT AUTHORIZED")
    if f"`{hashlib.sha256(MP.read_bytes()).hexdigest()}`" not in doc:
        errs.append("host manifest hash")
    if ROW.findall(doc) != [(str(i + 1), p["gate"], p["experiment_id"], f"{round(p['admission_total_s']):,}", p["plan_sha256"]) for i, p in enumerate(M["plans"])]:
        errs.append("plan rows")
    want = [(p["gate"], OLD[p["experiment_id"]]["plan_sha256"], p["plan_sha256"], f"{round(OLD[p['experiment_id']]['admission_total_s']):,}", f"{round(p['admission_total_s']):,}") for p in M["plans"]]
    if [(g, o, n, a, b) for g, o, n, a, b, _ in CHG.findall(doc)] != want:
        errs.append("old/new plan hashes")
    w = M["windows"][0]
    adm = sum(round(p["admission_total_s"]) for p in M["plans"])
    for s in (f"| Eight plan admissions (full budgets) | {adm:,} |", f"**{w['core_worst_case_admission_s']:,.0f}**", "| Ceiling (owner, absolute) | 11,200 |", f"**{w['expected_s'] + 210:,.0f} s**",
              "10,154 s", "4,304 s", "run_checks.sh", "## 9. Remaining evidence limitations"):
        if s not in doc:
            errs.append(f"missing {s}")
    for p in M["plans"]:
        for c in p["steps"]:
            if not c.startswith("version_") and f"`{c}` {p['step_timeouts_s'][c]} s" not in doc:
                errs.append(f"order/budget of {c}")
    return errs
def test_the_request_is_bound_to_the_frozen_host_manifest():
    assert check(DOC) == []
def test_the_manifest_is_the_refreeze_one_and_fits_the_ceiling():
    assert hashlib.sha256(MP.read_bytes()).hexdigest() == "1d31542c70fa8afcb95da33fbba4335198d772d13bdd1bc61a614507ffd6797a"
    w = M["windows"][0]
    assert M["host_frozen"] is True and w["cap_s"] == 11200 and w["core_worst_case_admission_s"] <= 11200 and w["restoration_reserve_s"] == 210
    assert all(p["plan_sha256"] != OLD[p["experiment_id"]]["plan_sha256"] for p in M["plans"])
def test_mutations_are_detected():
    mh = hashlib.sha256(MP.read_bytes()).hexdigest()
    assert check(DOC.replace(mh, "0" * 64)) != []
    assert check(DOC.replace(M["plans"][3]["plan_sha256"], "f" * 64)) != []
    assert check(DOC.replace("**Status: NOT AUTHORIZED.**", "**Status: AUTHORIZED.**")) != []
    assert check(DOC.replace("| Ceiling (owner, absolute) | 11,200 |", "| Ceiling (owner, absolute) | 12,000 |")) != []
