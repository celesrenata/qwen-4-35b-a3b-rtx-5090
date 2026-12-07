"""The FLIGHTCHECK authorization request is bound to the host manifests, the staging record and the ledger audit: every hash, plan id, cap, ceiling, estimate and the D1-A conditional gate
it states comes from them, it says NOT AUTHORIZED, and it records and consumes nothing. Data only."""
import hashlib
import json
import pathlib
import re

import pytest
import yaml

import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "wildfire"))
import ledger_audit as la  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/FLIGHTCHECK_AUTHORIZATION_REQUEST.md"
TASK_COPY = ROOT.parents[1] / "tasks/foxfire-flightcheck/authorization-request.md"      # present in the workflow checkout only
FC = ROOT / "results/wildfire/wildfire2/flightcheck"
HOST = FC / "host"
GROUPS = ("a3", "c", "ea", "b1", "d1a")
ORDER = ["wf2-a3-repro-config-v2", "wf2-c-proposal-reconcile-v2", "wf2-e1a-prefill-32k-v2", "wf2-b1-gridlock-traces-h-config-v2", "wf2-d1-dflash2-bf16-v2"]


def text():
    return DOC.read_text()


def host(g):
    return json.loads((HOST / f"fc-{g}-host-frozen-plans.json").read_text())


def staging():
    return json.loads((HOST / "host-staging.json").read_text())


def audit():
    return json.loads((HOST / "host-ledger-audit.json").read_text())


def test_status_is_not_authorized_and_nothing_is_recorded_or_consumed():
    t, s = text(), staging()
    assert "**Status: NOT AUTHORIZED.**" in t and "records none" in t
    assert s["authorizations_recorded"] == 0 and s["authorizations_consumed"] == 0 and s["gpu_actions"] == 0 and s["ledger"]["written"] is False
    assert s["ledger"]["sha256_before_staging"] == s["ledger"]["sha256_after_staging"] == audit()["sha256"] and audit()["sha256"] in t
    assert s["production"]["unchanged"] and s["production"]["execstart_identity"] in t and s["production"]["armed_windows"] == 0
    for bad in ("auth_id\":", "approved_by"):
        assert bad not in t


def test_host_manifests_match_the_staging_record_and_the_cpu_manifests():
    s = staging()
    for g in GROUPS:
        raw = (HOST / f"fc-{g}-host-frozen-plans.json").read_bytes()
        assert hashlib.sha256(raw).hexdigest() == s["host_manifests"][g]["sha256"]
        assert hashlib.sha256((FC / "frozen" / f"{g}-frozen-plans.json").read_bytes()).hexdigest() == s["host_manifests"][g]["cpu_manifest_sha256"]
        h, c = host(g), json.loads((FC / "frozen" / f"{g}-frozen-plans.json").read_text())
        assert h["host_frozen"] is True and len(h["plans"]) == len(h["windows"]) == 1 and re.fullmatch(r"[0-9a-f]{64}", h["plans"][0]["plan_sha256"])
        assert h["plans"][0]["plan_sha256"] == s["host_manifests"][g]["plan_sha256"]
        assert h["plans"][0]["plan_sha256"] != h["plans"][0]["plan_sha256_precomputed"]       # the host freeze binds the host-hashed inputs
        h["plans"][0]["plan_sha256"] = None
        h["host_frozen"] = False
        assert h == c                                      # the host freeze changed nothing but host_frozen and plan_sha256
        assert s["freeze"]["rc"][g] == 0 and s["validate"]["rc"][g] == 1
    assert s["validate"]["only_failure"].startswith("no unconsumed authorization")


def test_every_manifest_hash_plan_hash_cap_ceiling_and_estimate_is_in_the_document():
    t, s = text(), staging()
    ident = json.loads((FC / "identities-v2.json").read_text())
    assert ident["order"] == ["A3", "C", "E-A", "B1", "D1-A"]
    rows = {}
    for line in t.splitlines():
        m = re.match(r"\| (\d) \| [^|]+ `([a-z0-9-]+)` \| [^|]+ \| (\d+) \| ([\d,]+) \| ([\d,]+) \| ([\d,]+) \| (\d+) \| ([\d,]+) \| `([0-9a-f]{64})` \| `([0-9a-f]{64})` \|", line)
        if m:
            rows[m.group(2)] = m.groups()
    assert list(rows) == ORDER
    num = lambda x: int(x.replace(",", ""))  # noqa: E731
    tot_e = tot_c = 0
    for g, pid in zip(GROUPS, ORDER):
        h = host(g)
        p, w = h["plans"][0], h["windows"][0]
        r, ip = rows[pid], ident["plans"][pid]
        assert f"| `fc-{g}-host-frozen-plans.json` | `{s['host_manifests'][g]['sha256']}` |" in t
        assert p["experiment_id"] == pid and p["window"] == w["index"] == 1 and h["flightcheck"]["auto_launch"] is False
        assert int(r[0]) == ORDER.index(pid) + 1 and int(r[2]) == ip["steps"] == len(p["steps"])
        assert num(r[3]) == ip["estimate_s"] and num(r[4]) == p["time_estimate"]["estimate_s"]
        assert num(r[5]) == round(p["admission_total_s"]) == round(ip["admission_total_s"])
        assert int(r[6]) == w["restoration_reserve_s"] == 210
        assert num(r[7]) == w["cap_s"] == w["max_outage_s"] == ip["absolute_outage_ceiling_s"] == ip["cap_s"] <= 7200
        assert w["cap_s"] >= p["admission_total_s"] + 210 + 30 and w["cap_s"] - (p["admission_total_s"] + 240) < 100      # admission + reserve + margin, rounded up to 100 s
        assert r[8] == p["spec_sha256"] == ip["spec_sha256"] and r[9] == p["plan_sha256"] == s["host_manifests"][g]["plan_sha256"]
        assert ip["plan_sha256_host_frozen"] in (None, p["plan_sha256"])
        assert w["run_root"] == s["host_manifests"][g]["run_root"] == p["run_root"] and w["run_root"] in t and "wf2fc-" in w["run_root"]
        tot_e += ip["estimate_s"]
        tot_c += w["cap_s"]
    assert f"estimates {tot_e:,} s, absolute outage ceilings {tot_c:,} s" in t and (tot_e, tot_c) == (3845, 17300)


def test_the_d1a_conditional_gate_is_stated_and_bound_to_the_plan_and_the_window_script():
    t = text()
    assert "D1-A is held conditional" in t and "actual Plan C v2 PROCEED" in t and "BF16 numerical qualification" in t
    assert "never launched automatically" in t
    h = host("d1a")
    p = h["plans"][0]
    assert h["flightcheck"]["auto_launch"] is False and h["flightcheck"]["conditional"] is True and p["experiment_id"] == "wf2-d1-dflash2-bf16-v2"
    assert not any(host(g)["flightcheck"]["conditional"] for g in GROUPS if g != "d1a")
    assert any("wf2c-v2-verdict.json" in d and "wf2-c-proposal-reconcile-v2" in d for d in p["depends_on"])
    assert any("numerical-bf16.json" in d for d in p["depends_on"])
    assert "wf2c-v2-verdict.json" in t and "numerical-bf16.json" in t
    assert p["steps"][:2] == ["version_UPW2", "wf2d1-precondition"]            # the plan's own first step after the version check refuses without the gate
    spec = yaml.safe_load((ROOT / p["spec_path"]).read_text())
    pre = next(s for s in spec["commands"] if s["id"] == "wf2d1-precondition")["argv"]
    assert "precondition" in pre and "/var/lib/foxfire/stage/wf2c-v2-verdict.json" in pre and "results/wildfire/wildfire2/numerical-bf16.json" in pre and "bf16" in pre
    assert json.loads((ROOT / "results/wildfire/wildfire2/numerical-bf16.json").read_text())["verdict"] == "proceed"
    # the window script enforces the same gate before anything is stopped; the authorization script does not (so D1-A can ride in the batch)
    win = (FC / "stage/fc-window.sh").read_text()
    assert "wildfire2_gates.py" in win and "wf2c-v2-verdict.json" in win and "numerical-bf16.json" in win and "--c-plan wf2-c-proposal-reconcile-v2" in win
    assert win.index("D1-A conditional gate begin") < win.index("verifier arm gate begin") < win.index("exec bash tools/deploy/qwen4-campaign-v2.sh run")
    assert "wf2c-v2-verdict.json" not in (FC / "stage/fc-authorize.sh").read_text()
    # every other plan has no dependency on D1-A, and C is the plan whose verdict D1-A reads
    assert "wf2-c-proposal-reconcile-v2" in " ".join(p["depends_on"]) and host("c")["plans"][0]["experiment_id"] == "wf2-c-proposal-reconcile-v2"
    assert "D2-A stays blocked" in t and "B2" in t


FLIGHTCHECK_COMMIT = "58c8b84"
def _staged_blob(rel: str) -> bytes:
    import subprocess
    r = subprocess.run(["git", "-C", str(ROOT), "show", f"{FLIGHTCHECK_COMMIT}:{rel}"], capture_output=True)
    return r.stdout if r.returncode == 0 else (ROOT / rel).read_bytes()
def test_identities_in_the_document_are_the_host_rehash():
    t, s = text(), staging()
    assert s["archive"]["sha256"] in t and s["tree_sha256"]["host"] == s["tree_sha256"]["cpu"] and s["tree_sha256"]["host"] in t
    for name in ("fc-window.sh", "fc-authorize.sh"):
        st = s["stage_scripts"][name]
        assert st["template_sha256"] in t and st["bound_sha256"] in t
        assert hashlib.sha256((FC / "stage" / name).read_bytes()).hexdigest() == st["template_sha256"]
    for rel in ("tools/wildfire/campaign.py", "tools/deploy/qwen4-campaign.sh", "tools/deploy/qwen4-campaign-v2.sh", "tools/deploy/qwen4-window.sh",
                "tools/deploy/foxfire-restoration-verify.sh", "tools/deploy/foxfire_experimental_procs.py", "tools/wildfire/window_evidence.py", "tools/wildfire/wildfire2_gates.py"):
        hv = s["host_rehash"][rel]
        assert hv in t
        assert hashlib.sha256(_staged_blob(rel)).hexdigest() == hv      # the staged file is the FLIGHTCHECK checkout's file (ASCENSION E1 changed wildfire2_gates.py after it)
    assert s["host_rehash"]["tools/wildfire/campaign.py"].startswith("d37f3add")
    for k, v in s["engines_verified"].items():
        if k != "method":
            assert v in t
    for k in ("R0", "R0D"):
        assert s["packs_verified"][k]["sha256"] in t and f"{s['packs_verified'][k]['bytes']:,}" in t
    assert s["packs_verified"]["R0"]["sha256"].startswith("6dd4272a") and s["packs_verified"]["R0D"]["sha256"].startswith("7782d445")
    for k, v in s["wildfire2_restoration_verdicts"].items():
        assert v["verdict"] == "VERIFIED" and v["sha256"][:8] in t


def test_ledger_audit_record_is_clean_and_the_request_cites_it():
    t, a = text(), audit()
    assert a["problems"] == [] and a["entries"] == 189 and a["consumptions"] == 57 and a["scoped_authorizations"] == 61
    assert all(v["ledger_extends_it_byte_for_byte"] for v in a["extends"].values())
    assert len(a["campaign_h"]) == 8 and all(r["consumed_at"] for r in a["campaign_h"])
    assert [r["step"] for r in a["wildfire2"]] == ["gpu:wf2-a1-repro-c1-c2-v1", "gpu:wf2-c-proposal-reconcile-v1", "gpu:wf2-e1a-prefill-32k-v1", "gpu:wf2-b1-gridlock-traces-h-config-v1"]
    assert all(r["consumed_at"] for r in a["wildfire2"]) and all(a["wildfire2_plan_hash_matches_host_manifest"].values())
    assert a["wildfire2_unconsumed_steps"] == []
    # no authorization of this ledger names any FLIGHTCHECK plan: nothing is recorded or consumed for the five plans
    assert not [u for u in a["unconsumed"] if u["step"].endswith("-v2")]
    assert {u["step"] for u in a["unconsumed"]} == {"gpu:q-03-longctx-speculation-8k", "gpu:q-04-multisequence-state-cache", "gpu:f-03-dflash2-bf16-v1", "gpu:f-04-dflash2-nvfp4-v1"}
    for r in a["campaign_h"] + a["wildfire2"]:
        assert r["auth_id"][:8] in t and r["plan_sha256"][:10] in t
    lo = a["local_ledger"]
    assert lo["sha256"] in t and lo["entries"] == 123
    assert lo["sha256"] != a["sha256"]                                           # separate ledger, not merged into or replaced by the host ledger
    assert lo["local_audit_problems"] == []


def test_ledger_audit_catches_a_double_consumption_a_missing_authorization_and_a_time_reversal():
    def block(ts, kind, body):
        return f"\n## Entry {ts} ({kind})\n\n```json\n{json.dumps({'timestamp': ts, 'kind': kind, **body}, indent=2, sort_keys=True)}\n```\n"
    auth = {"step": "gpu:x", "experiment_id": "x", "plan_sha256": "ab" * 32, "single_use": True, "auth_id": "id1", "approved_by": "o"}
    cons = {"authorization_timestamp": "2026-01-01T00:00:01Z", "authorization_id": "id1", "step": "gpu:x", "experiment_id": "x", "plan_sha256": "ab" * 32}
    ok = block("2026-01-01T00:00:01Z", "authorization", auth) + block("2026-01-01T00:00:02Z", "consumption", cons)
    assert la.audit(la.parse(ok.encode()))["problems"] == []
    twice = ok + block("2026-01-01T00:00:03Z", "consumption", cons)
    assert any("consumed twice" in p for p in la.audit(la.parse(twice.encode()))["problems"])
    none = block("2026-01-01T00:00:02Z", "consumption", cons)
    assert any("no earlier authorization" in p for p in la.audit(la.parse(none.encode()))["problems"])
    back = block("2026-01-01T00:00:05Z", "authorization", auth) + block("2026-01-01T00:00:02Z", "consumption", cons)
    assert any("before the previous" in p for p in la.audit(la.parse(back.encode()))["problems"])
    wrong = block("2026-01-01T00:00:01Z", "authorization", auth) + block("2026-01-01T00:00:02Z", "consumption", {**cons, "plan_sha256": "cd" * 32})
    assert la.audit(la.parse(wrong.encode()))["problems"]


@pytest.mark.skipif(not TASK_COPY.exists(), reason="the task copy exists in the workflow checkout only")
def test_the_task_copy_is_identical_when_present():
    assert TASK_COPY.read_text() == text()
