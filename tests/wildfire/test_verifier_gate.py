"""Verifier arm gate in the staged Campaign H scripts, and the frozen-identity guarantees: the controller, the campaign wrapper and the window script are
byte-identical to their frozen versions (nothing is changed silently); the gate lives in NEW versioned scripts. Behavior of the gate itself is in
tests/deploy/test_campaign.sh (real verifier helper, stubbed wrapper)."""
import difflib
import hashlib
import pathlib
import re
import subprocess
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import preflight as pf  # noqa: E402
STAGE_G = ROOT / "results/wildfire/campaign-g/stage"
STAGE_H = ROOT / "results/wildfire/campaign-h/stage"
FROZEN = {"tools/wildfire/campaign.py": "d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
          "tools/deploy/qwen4-campaign.sh": "df6313e7f012c224ab421518cdb28b528bdefd38a64ab8d5e1f073a2a89cb791",
          "tools/deploy/qwen4-window.sh": "9fc19509043d3d7580607b664e5d799ee157971573800395f0d0b3626cba970d"}
def sha(p):
    return hashlib.sha256((ROOT / p).read_bytes()).hexdigest()
@pytest.mark.parametrize("path", sorted(FROZEN))
def test_frozen_controller_wrapper_and_window_script_are_unchanged(path):
    assert sha(path) == FROZEN[path]
def test_frozen_files_are_byte_identical_to_the_pre_stage_commit():
    r = subprocess.run(["git", "cat-file", "-e", "ffedbb9"], cwd=ROOT, capture_output=True)
    if r.returncode != 0:
        pytest.skip("commit ffedbb9 is not available")
    d = subprocess.run(["git", "diff", "--quiet", "ffedbb9", "--", *FROZEN, "results/wildfire/campaign-g/stage"], cwd=ROOT)
    assert d.returncode == 0
def norm(t):
    return t.replace("cg-", "ch-").replace("Campaign G", "Campaign H").replace('"cg: ', '"ch: ')
@pytest.mark.parametrize("g,h", [("cg-window.sh", "ch-window.sh"), ("cg-authorize.sh", "ch-authorize.sh")])
def test_campaign_h_scripts_differ_from_campaign_g_only_by_names_placeholders_and_the_gate(g, h):
    old = norm((STAGE_G / g).read_text()).splitlines()
    new = re.sub(r"# --- verifier arm gate begin.*?# --- verifier arm gate end\n", "", (STAGE_H / h).read_text(), flags=re.S).splitlines()
    removed = [l[2:] for l in difflib.ndiff(old, new) if l.startswith("- ")]
    added = [l[2:] for l in difflib.ndiff(old, new) if l.startswith("+ ")]
    guard_old = 'case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA" in'
    # Campaign H (stage E) changes, besides names: one window instead of six (usage, window case), the UPGL engine identity (line, loop, ID, campaign.env check), the derived outage cap in the exec
    h_removed = (guard_old, "W=${1:?usage", 'case "$W" in 1|2|3|4|5|6)', "for e in A UP UPDF UPDIAG;", 'ID="manifest=', "for v in FOXFIRE_ENGINE_BIN_UP FOXFIRE_ENGINE_BIN_UPDF",
                 'exec bash tools/deploy/qwen4-campaign.sh run "$M" "$W" 2700', "ON_FAIL=", "[ \"$(h $M)\"")
    assert all(l.startswith("#") or l.startswith(h_removed) for l in removed), removed        # only comments, the placeholder guard and the stage E lines changed
    allowed = ("VERIFIER_SHA=@VERIFIER_SHA@", "EVIDENCE_SHA=@EVIDENCE_SHA@", "ARM_RECORD=/var/lib/foxfire/stage/ch-arm-record-w${W}.json",
               'case "$MANIFEST_SHA$ARCHIVE_SHA$TREE_SHA$VERIFIER_SHA$EVIDENCE_SHA" in', "ENG_UPGL=/nix/store/", "W=${1:?usage", 'case "$W" in 1) ;;', "for e in A UP UPDF UPDIAG UPGL;",
               'ID="manifest=', "for v in FOXFIRE_ENGINE_BIN_UP FOXFIRE_ENGINE_BIN_UPDF FOXFIRE_ENGINE_BIN_UPDIAG FOXFIRE_ENGINE_BIN_UPGL", 'exec bash tools/deploy/qwen4-campaign.sh run "$M" "$W" 11200',
               "ON_FAIL=", "[ \"$(h $M)\"")
    assert all(l.startswith("#") or l.startswith(allowed) for l in added), added
@pytest.mark.parametrize("name", ["ch-window.sh", "ch-authorize.sh"])
def test_the_stage_templates_pass_the_arm_gate_check(name):
    assert pf.check_window_template_gate((STAGE_H / name).read_text()) == []
@pytest.mark.parametrize("name", ["cg-window.sh", "cg-authorize.sh"])
def test_campaign_g_templates_have_no_gate_and_are_not_the_next_campaign(name):
    assert pf.check_window_template_gate((STAGE_G / name).read_text()) == ["stage template has no verifier arm gate block"]
def test_gate_check_rejects_a_misplaced_or_missing_refusal():
    t = (STAGE_H / "ch-window.sh").read_text()
    assert any("fail on refusal" in e for e in pf.check_window_template_gate(t.replace('|| fail "independent verifier has not armed"', "|| true")))
    assert any("bind" in e for e in pf.check_window_template_gate(t.replace("EVIDENCE_SHA", "XX")))
    gate = t[t.index(pf.GATE_BEGIN):t.index(pf.GATE_END) + len(pf.GATE_END)]
    moved = t.replace(gate, "") + gate
    assert any("before the template's final exec" in e for e in pf.check_window_template_gate(moved))
    assert any("must not stop" in e for e in pf.check_window_template_gate(t.replace(pf.GATE_END, "systemctl stop inkling2-rtx.service\n" + pf.GATE_END)))
def test_the_gate_precedes_the_exec_and_every_identity_check():
    t = (STAGE_H / "ch-window.sh").read_text()
    assert t.index(pf.GATE_BEGIN) > t.index("grep -q \" 620.85.02 \"") and t.index(pf.GATE_END) < t.index("\nexec bash tools/deploy/qwen4-campaign.sh")
    assert "@VERIFIER_SHA@" in t and "@EVIDENCE_SHA@" in t       # unbound placeholders: an unbound template refuses before anything changes
