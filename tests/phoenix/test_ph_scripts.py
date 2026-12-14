"""ph-authorize.sh and ph-window.sh are the certified fc- templates with only the PHOENIX substitutions (tools/phoenix/render_ph_scripts.py), bound to the host staging record."""
import difflib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import render_ph_scripts as rp  # noqa: E402

ALLOWED_NEW = [r"^fail\(\) \{ echo \"ph: ", r"^G=\$\{1:\?usage: ph-(authorize|window)\.sh <group s1>", r"^  s1\) MANIFEST_SHA=[0-9a-f]{64}; NW=3;;$", r"^M=/var/lib/foxfire/stage/ph-host-frozen-plans\.json$",
               r"^R=/var/lib/foxfire/phoenix/reforge-v6/tree$", r"^LEDGER=/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER\.md ", r"^(ARCHIVE|TREE|VERIFIER|EVIDENCE|WRAPPER_V2|GATES|PROCS)_SHA=[0-9a-f]{64}",
               r"^ARM_RECORD=/var/lib/foxfire/stage/ph-\$G-arm-record-w\$\{W\}\.json", r"^ENG_U7=/nix/store/fhkrmwkxf1kj0zshy147xvfixynvvmg5-basalt-qwen4-up07-r0d-0\.7\.0; ENG_U7_SHA=8ca94396",
               r"^for e in U7; do ", r"^ID=\"group=\$G window=\$W .* engines=8ca94396\"$", r"^for v in FOXFIRE_ENGINE_BIN_U7 .*ph-campaign\.env",
               r"^export CAMPAIGN_ENV_FILE=/var/lib/foxfire/stage/ph-campaign\.env REPO_ROOT=\$R LEDGER$", r"ledger_path=sys\.argv\[5\]\)$", r"\"\$W\" \"\$M\" \"\$LEDGER\"$"]


def changed(kind):
    a = (rp.TEMPLATES / f"fc-{kind}.sh").read_text().splitlines()
    b = (rp.OUT / f"ph-{kind}.sh").read_text().splitlines()
    sm = difflib.SequenceMatcher(a=a, b=b, autojunk=False)
    return [ln for tag, _i1, _i2, j1, j2 in sm.get_opcodes() if tag != "equal" for ln in b[j1:j2]], len(a), len(b)


def test_rendered_scripts_are_current_and_parse():
    assert rp.main(["--check"]) == 0
    for k in ("authorize", "window"):
        assert subprocess.run(["bash", "-n", str(rp.OUT / f"ph-{k}.sh")]).returncode == 0
        assert not re.search(r"@[A-Z0-9_]+@", (rp.OUT / f"ph-{k}.sh").read_text())


def test_only_the_substituted_lines_differ_from_the_templates():
    for k in ("authorize", "window"):
        new, _, _ = changed(k)
        assert new, k
        bad = [ln for ln in new if not any(re.search(p, ln) for p in ALLOWED_NEW)]
        assert not bad, (k, bad)


def test_bound_to_the_host_staging_record_and_the_authoritative_ledger():
    st = json.loads(rp.STAGING.read_text())
    for k in ("authorize", "window"):
        t = (rp.OUT / f"ph-{k}.sh").read_text()
        assert f"MANIFEST_SHA={st['freeze']['sha256']}" in t and f"ARCHIVE_SHA={st['archive']['sha256']}" in t and f"TREE_SHA={st['tree']['tree_sha256']}" in t
        assert "LEDGER=/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md" in t and "/var/lib/foxfire/repo/tools" not in t
        assert "CONTROLLER_SHA=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5" in t and "check-armed" in t
    w = (rp.OUT / "ph-window.sh").read_text()
    assert 'exec bash tools/deploy/qwen4-campaign-v2.sh run "$M" "$W" "$CAP" --max-window "$CAP"' in w and "unset MAX_WINDOW" in w
    m = json.loads((ROOT / "results/phoenix/reforge/host/phoenix-host-frozen-plans.json").read_text())
    assert [(w["index"], w["cap_s"]) for w in m["windows"]] == [(3, 4200)] and all(len(w["plans"]) == 1 for w in m["windows"]) and m["host_frozen"] is True
    import hashlib
    assert hashlib.sha256((ROOT / "results/phoenix/reforge/host/phoenix-host-frozen-plans.json").read_bytes()).hexdigest() == st["freeze"]["sha256"]
    assert {p["experiment_id"]: p["plan_sha256"] for p in m["plans"]} == st["freeze"]["plans"]
    assert st["authorizations_recorded"] == 0 and st["authorizations_consumed"] == 0 and st["ledger_before"] == st["ledger_after"]
