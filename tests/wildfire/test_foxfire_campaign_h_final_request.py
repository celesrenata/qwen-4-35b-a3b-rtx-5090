"""docs/FOXFIRE_CAMPAIGN_H_FINAL_EXECUTION_REQUEST.md is bound to the frozen host manifest: its host manifest hash, its eight plan rows
(gate, id, admission, full plan hash, order) and its NOT AUTHORIZED marking must equal results/wildfire/campaign-h/host-superseded-149abbd6/ch-host-frozen-plans.json."""
import hashlib
import json
import pathlib
import re
REPO = pathlib.Path(__file__).resolve().parents[2]
MP = REPO / "results/wildfire/campaign-h/host-superseded-149abbd6/ch-host-frozen-plans.json"      # the first freeze, superseded by docs/FOXFIRE_CAMPAIGN_H_REVISED_EXECUTION_REQUEST.md
M = json.loads(MP.read_text())
DOC = (REPO / "docs/FOXFIRE_CAMPAIGN_H_FINAL_EXECUTION_REQUEST.md").read_text()
ROW = re.compile(r"^\| (\d) \| (H-\d\d) \| `([^`]+)` \| ([\d,]+) s \| `([0-9a-f]{64})` \|$", re.M)
def check(doc: str) -> list[str]:
    errs = []
    if doc.splitlines()[1:2] != ["**Status: NOT AUTHORIZED.**"] or "AUTHORIZED.**" in doc.replace("NOT AUTHORIZED.**", ""):
        errs.append("not marked NOT AUTHORIZED")
    mh = hashlib.sha256(MP.read_bytes()).hexdigest()
    if f"`{mh}`" not in doc:
        errs.append("host manifest hash")
    want = [(str(i + 1), p["gate"], p["experiment_id"], f"{round(p['admission_total_s']):,}", p["plan_sha256"]) for i, p in enumerate(M["plans"])]
    if ROW.findall(doc) != want:
        errs.append("plan rows")
    w = M["windows"][0]
    for s in (f"{w['cap_s']:,} s", "10,154", "9,914", "explicit owner approval"):
        if s not in doc:
            errs.append(f"missing {s}")
    return errs
def test_the_request_is_bound_to_the_frozen_host_manifest():
    assert check(DOC) == []
def test_the_manifest_hash_is_the_recorded_host_one():
    assert hashlib.sha256(MP.read_bytes()).hexdigest() == "149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135"
def test_mutations_are_detected():
    mh = hashlib.sha256(MP.read_bytes()).hexdigest()
    assert check(DOC.replace(mh, "0" * 64)) != []
    assert check(DOC.replace(M["plans"][4]["plan_sha256"], "f" * 64)) != []
    assert check(DOC.replace("**Status: NOT AUTHORIZED.**", "**Status: AUTHORIZED.**")) != []
    assert check(DOC.replace("**Status: NOT AUTHORIZED.**", "")) != []
