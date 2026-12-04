"""docs/WILDFIRE_OWNER_AUTHORIZATION_REQUEST.md is generated from frozen-plans.json: they cannot disagree."""
import hashlib
import json
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import gen_owner_request as gor  # noqa: E402

MP = REPO / "results/wildfire/campaign/frozen-plans.json"
M = json.loads(MP.read_text())
DOC = (REPO / "docs/WILDFIRE_OWNER_AUTHORIZATION_REQUEST.md").read_text()


def test_document_is_exactly_what_the_manifest_produces():
    assert DOC == gor.render(M, hashlib.sha256(MP.read_bytes()).hexdigest())
    assert subprocess.run([sys.executable, str(REPO / "tools/wildfire/gen_owner_request.py"), "--check"]).returncode == 0


def test_every_plan_window_hash_and_limit_appears():
    for p in M["plans"]:
        assert f"`{p['experiment_id']}`" in DOC and p["plan_sha256_precomputed"][:16] in DOC
        assert f"{p['estimate_s']:,} s" in DOC
    for w in M["windows"]:
        assert f"{w['total_s']:,} s" in DOC and w["run_root"] in DOC
    assert "31744 MiB" in DOC and "host 48 GiB" in DOC
    assert "1,580 s" in DOC and "owner may change" in DOC.lower().replace("the owner may change it", "owner may change")
    assert "NOT AUTHORIZED, NOT RECORDED" in DOC


def test_states_what_is_not_authorized_and_the_conditional_items():
    for needle in ("wf-08-ncu-stage2", "128K and 256K", "wf-07 native FP4", "Any reusable GPU permission", "RmProfilingAdminOnly=1"):
        assert needle in DOC, needle


def test_owner_commands_read_the_host_hash_and_exist_once_per_plan():
    cmds = re.findall(r"ledger\.record_authorization\(", DOC)
    assert len(cmds) == len(M["plans"])
    for p in M["plans"]:
        assert f"x['experiment_id'] == '{p['experiment_id']}'" in DOC
    assert "plan_sha256=p['plan_sha256']" in DOC and "host-frozen-plans.json" in DOC
    assert "campaign.py freeze" in DOC and "qwen4-campaign.sh run" in DOC
