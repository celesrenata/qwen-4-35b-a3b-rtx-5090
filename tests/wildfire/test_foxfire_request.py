"""docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md is generated from results/wildfire/gridlock/frozen-plans.json: every plan id, SHA-256, window, admission and outage figure in the text
equals the manifest, and any mismatch fails. The text states the single-use rule, the GPU-only limitation, the restoration checks and that Campaign F window 2 stays held."""
import copy
import hashlib
import json
import pathlib
import re
import sys
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import gen_campaign_g as gg  # noqa: E402
MP = REPO / "results/wildfire/gridlock/frozen-plans.json"
M = json.loads(MP.read_text())
DOC = (REPO / "docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md").read_text()
MSHA = hashlib.sha256(MP.read_bytes()).hexdigest()
def rows(text):
    return {m.group(2): (m.group(1), int(m.group(3)), int(m.group(4).replace(",", "")), m.group(5))
            for m in re.finditer(r"^\| (\S+) \| `([^`]+)` \| (\d+) \| \d+ \| ([\d,]+) s \| `([0-9a-f]{64})` \|$", text, re.M)}
def mismatches(manifest, text, msha):
    errs = []
    got = rows(text)
    for p in manifest["plans"]:
        r = got.get(p["experiment_id"])
        if r is None:
            errs.append(f"{p['experiment_id']} missing from the text")
            continue
        if r != (p["gate"], p["window"], round(p["admission_total_s"]), p["spec_sha256"]):
            errs.append(f"{p['experiment_id']}: text {r} != manifest")
    if set(got) != {p["experiment_id"] for p in manifest["plans"]}:
        errs.append("the text lists plans the manifest does not have")
    if f"`{msha}`" not in text:
        errs.append("manifest SHA-256 differs")
    for w in manifest["windows"]:
        if f"{round(w['core_worst_case_admission_s']):,} s | {round(w['core_slack_s']):,} s | `{w['run_root']}`" not in text:
            errs.append(f"window {w['index']} budget differs")
    return errs
def test_the_text_equals_the_manifest_for_every_plan_window_and_budget():
    assert mismatches(M, DOC, MSHA) == []
def test_the_text_is_what_the_generator_renders_from_the_manifest():
    assert gg.render_request(M, MSHA) == DOC
def test_any_mismatch_fails():
    for mutate in (lambda m: m["plans"][0].__setitem__("spec_sha256", "0" * 64), lambda m: m["plans"][1].__setitem__("window", 9),
                   lambda m: m["plans"][2].__setitem__("admission_total_s", 1.0), lambda m: m["windows"][0].__setitem__("core_slack_s", 1.0), lambda m: m["plans"].pop()):
        bad = copy.deepcopy(M)
        mutate(bad)
        assert mismatches(bad, DOC, MSHA), "a drifted manifest was accepted"
    assert mismatches(M, DOC, "f" * 64)
def test_the_text_states_single_use_the_reserve_the_gpu_limit_the_restoration_checks_and_the_held_window():
    for s in ("single-use", "210 s restoration reserve", "2,700 s", "GPU-only contracts", "d1d79869788401f4", "`/v1/models` answers and a chat completion works", "stays held", "NOT AUTHORIZED"):
        assert s in DOC, s
    for w in M["windows"]:
        assert f"| {w['index']} |" in DOC
