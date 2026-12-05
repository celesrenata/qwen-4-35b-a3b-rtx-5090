"""o2_cells: schema validator, PR 1337 controls rule, spec off/on pairing, loader, identities, and the committed phase 2 cell files."""
import copy
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import o2_cells as oc  # noqa: E402

CONTROLS = {"expert_placement": "all 10240 experts resident", "cache_residency": "cold pack, same cache",
            "prefill_chunking": "c256", "conversation_restore": "fresh process, no restore"}


def cell(**kw):
    c = {"id": "x-1", "feat": "FEAT-001", "engine_key": "UP", "mode": "generate", "argv": ["--spec", "0"], "inputs": ["ids"],
         "est_s": 60, "worst_s": 120, "evidence_class": "measured numerical correctness", "assertions": ["exit 0"], "acceptance": ["same ids"]}
    c.update(kw)
    return c


def correctness(**kw):
    c = cell(kind="correctness", comparison=True, controls=CONTROLS, teacher_forced_input="ids/ctrl_128.txt", metric="max |dNLL|",
             thresholds={"noise_nats": 0.05, "corruption_nats": 1.0}, group="g1", spec="off")
    c.update(kw)
    return c


def test_valid_cell_has_no_errors():
    assert oc.validate_cell(cell(), {"UP"}) == []


@pytest.mark.parametrize("key", ["evidence_class", "assertions", "id", "feat", "engine_key", "mode", "inputs", "est_s", "worst_s", "acceptance"])
def test_missing_required_field_is_rejected(key):
    c = cell()
    del c[key]
    assert any("missing" in e for e in oc.validate_cell(c))


def test_missing_args_and_argv_rejected():
    c = cell()
    del c["argv"]
    assert any("argv/args" in e for e in oc.validate_cell(c))
    assert oc.validate_cell(dict(c, args=["a"])) == []


def test_bad_evidence_class_mode_times_and_engine():
    assert oc.validate_cell(cell(evidence_class="vibes"))
    assert oc.validate_cell(cell(mode="train"))
    assert oc.validate_cell(cell(est_s=10, worst_s=5))
    assert oc.validate_cell(cell(est_s=0))
    assert oc.validate_cell(cell(est_s=True))
    assert oc.validate_cell(cell(engine_key="ZZ"), {"UP"})
    assert oc.validate_cell(cell(assertions=[]))
    assert oc.validate_cell(cell(assertions=[""]))
    assert oc.validate_cell("nope") == ["<not an object>: cell is not an object"]


def test_comparison_cell_must_declare_all_pr1337_controls():
    assert oc.validate_cell(cell(comparison=True))
    for k in oc.CONTROL_KEYS:
        controls = dict(CONTROLS)
        del controls[k]
        assert any(k in e for e in oc.validate_cell(cell(comparison=True, controls=controls)))
        assert any(k in e for e in oc.validate_cell(cell(comparison=True, controls=dict(CONTROLS, **{k: " "}))))
    assert oc.validate_cell(cell(comparison=True, controls=CONTROLS)) == []
    assert oc.validate_cell(cell(comparison=False)) == []


def test_correctness_cell_needs_teacher_forced_input_metric_thresholds():
    assert oc.validate_cell(correctness()) == []
    for k in oc.CORRECTNESS_REQUIRED:
        c = correctness()
        del c[k]
        assert any(k in e for e in oc.validate_cell(c)), k
    assert oc.validate_cell(correctness(thresholds={}))
    assert oc.validate_cell(correctness(comparison=False))
    assert oc.validate_cell(correctness(spec="maybe"))


def test_spec_pairs_required_within_each_engine():
    off, on = correctness(id="a", spec="off"), correctness(id="b", spec="on")
    assert oc.validate_pairs([off, on]) == []
    assert oc.validate_pairs([off])
    assert oc.validate_pairs([on, correctness(id="c", spec="off", engine_key="A")])
    assert oc.validate_all([off, on]) == []


def test_duplicate_ids_rejected():
    assert any("duplicate" in e for e in oc.validate_all([cell(), cell()]))


def test_load_all_rejects_cells_without_evidence_class_or_assertions(tmp_path):
    (tmp_path / "identities.json").write_text(json.dumps({"engines": {"UP": {}}}))
    good = cell()
    bad = copy.deepcopy(good)
    bad["id"] = "bad"
    del bad["evidence_class"]
    bad2 = dict(good, id="bad2")
    del bad2["assertions"]
    (tmp_path / "a-cells.json").write_text(json.dumps({"cells": [good]}))
    assert [c["id"] for c in oc.load_all(tmp_path)] == ["x-1"]
    (tmp_path / "b-cells.json").write_text(json.dumps({"cells": [bad, bad2]}))
    with pytest.raises(ValueError) as e:
        oc.load_all(tmp_path)
    assert "bad: missing evidence_class" in str(e.value) and "bad2: missing assertions" in str(e.value)
    assert len(oc.load_all(tmp_path, strict=False)) == 3


def test_load_all_unknown_engine_key_rejected(tmp_path):
    (tmp_path / "identities.json").write_text(json.dumps({"engines": {"A": {}}}))
    (tmp_path / "a-cells.json").write_text(json.dumps({"cells": [cell()]}))
    with pytest.raises(ValueError):
        oc.load_all(tmp_path)


def test_identities_seed_matches_known_prefixes():
    ident = json.loads((oc.OVERDRIVE2 / "identities.json").read_text())
    eng = ident["engines"]
    assert {k: v["bin_sha256"][:8] for k, v in eng.items()} == {"A": "2a4a5a79", "B": "86a4db34", "GW": "717facad", "UP": "91d60ed1", "UP135": "e631ccfc", "UPDIAG": "3c730a72", "UPCPU": "05c08c48", "NCUREPLAY": "b2cbeebd", "UPKVREPORT": "7124ced2", "UPF6": "48634215", "UPKV": "506e2bb1", "OCC": "38e9dd56", "E2E": "2d3cfe62"}
    assert all(v["store_path"].startswith("/nix/store/") for v in eng.values())
    assert ident["pack"]["r0"]["sha256"].startswith("6dd4272a")
    assert ident["pack"]["r0_dflash2"]["sha256"].startswith("7782d445") and ident["pack"]["r0_dflash2"]["derived_from"] == "r0"
    assert ident["pack"]["r0_dflash2"]["dflash2_section_sha256"] == ident["dflash2"]["model_safetensors_sha256"]
    assert ident["dflash2"]["revision"] == "cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7"
    assert "UP2" not in eng


def test_committed_cell_files_validate():
    cells = oc.load_all()
    assert all(c["evidence_class"] and c["assertions"] for c in cells)
    for c in cells:
        if c.get("kind") == "correctness":
            assert c["comparison"] and c["controls"]


def test_correctness_cells_are_current_and_complete():
    import gen_correctness_cells as g
    assert g.main(["--check"]) == 0, "results/wildfire/overdrive2/correctness-cells.json drifted: run tools/wildfire/gen_correctness_cells.py"
    cells = [c for c in oc.load_all() if c["_file"] == "correctness-cells.json"]
    assert len(cells) == len(g.cells())
    assert {c["engine_key"] for c in cells} == {"A", "UP", "UPDIAG"}
    for c in cells:
        assert c["kind"] == "correctness" and c["comparison"] is True
        assert c["teacher_forced_input"] and c["metric"] and c["thresholds"].get("set_before_running") is True
        assert set(c["controls"]) == set(oc.CONTROL_KEYS)
        assert c["evidence_class"] == "measured numerical correctness"
    for engine in ("A", "UP"):
        for chunk in (256, 1024):
            specs = {c["spec"] for c in cells if c["engine_key"] == engine and c["group"] == f"gen-{engine.lower()}-c{chunk}"}
            assert specs == {"off", "on"}
    assert {c["env"]["BASALT_QWEN4_DIAG_DISABLE"] for c in cells if "env" in c} == {"hc", "mid", "hc,mid"}
    assert all("BASALT_QWEN4_DIAG_DISABLE" not in c.get("env", {}) for c in cells if c["engine_key"] != "UPDIAG")
    forced = {c["teacher_forced_input"].get("sha256") for c in cells if "sha256" in c["teacher_forced_input"]}
    assert forced == {g.FORCED_SHA256}


def test_a_comparison_cell_without_controls_is_rejected_by_the_committed_validator():
    import gen_correctness_cells as g
    c = dict(g.cells()[0])
    del c["controls"]
    assert any("controls" in e for e in oc.validate_cell(c))


def test_forced_ids_file_matches_recorded_hash_and_shape():
    import hashlib
    import gen_correctness_cells as g
    path = oc.ROOT / "results" / "wildfire" / "overdrive2" / g.FORCED
    assert hashlib.sha256(path.read_bytes()).hexdigest() == g.FORCED_SHA256
    ids = [int(x) for x in path.read_text().strip().split(",")]
    prompt = [int(x) for x in (oc.ROOT / g.PROMPT_IDS).read_text().strip().replace("\n", ",").split(",")]
    assert ids[: len(prompt)] == prompt and len(ids) == len(prompt) + g.N_FORCED and g.SCORE_FROM == len(prompt) - 1
# ---- FEAT-003: dflash2-cells.json
def _flag_values(argv, flag):
    return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == flag]
def test_dflash2_cells_every_mtp_and_control_cell_passes_drafter_mtp_explicitly():
    """Upstream's default drafter on a pack with both is dflash2 (qfn_run.cpp), so a cell that means MTP or no drafter must say so."""
    doc = json.loads((oc.OVERDRIVE2 / "dflash2-cells.json").read_text())
    cells = doc["cells"]
    assert len(cells) > 50
    seen_mtp = seen_dfl = 0
    for c in cells:
        drafters = _flag_values(c["argv"], "--drafter")
        if c.get("drafter_selected_by_default"):
            assert drafters == [] and c["kind"] == "dflash2-pr1303"
            continue
        assert len(drafters) == 1, c["id"]
        if c.get("drafter") == "mtp" or c["id"].startswith(("df2-r0-", "df2-srv-ref", "df2-tf-up-c256-t1")) or "-s0-" in c["id"]:
            assert drafters == ["mtp"], c["id"]
            seen_mtp += 1
        if c.get("drafter") == "dflash2":
            assert drafters == ["dflash2"] and c["pack"] == "r0d", c["id"]
            assert "${FOXFIRE_PACK_DFLASH2}" in c["argv"], c["id"]
            seen_dfl += 1
    assert seen_mtp > 20 and seen_dfl > 20
def test_dflash2_cells_never_run_dflash2_on_the_r0_pack_and_spec0_loads_no_drafter():
    for c in json.loads((oc.OVERDRIVE2 / "dflash2-cells.json").read_text())["cells"]:
        if c["pack"] == "r0":
            assert _flag_values(c["argv"], "--drafter") == ["mtp"] and "${FOXFIRE_PACK}" in c["argv"], c["id"]
        if "--spec" in c["argv"] and _flag_values(c["argv"], "--spec")[0] in ("0", "1"):
            assert "--draft-log" not in c["argv"], c["id"]
def test_dflash2_cells_validate_declare_workload_and_carry_the_throughput_arithmetic():
    cells = oc.load_all()
    df = [c for c in cells if c["_file"] == "dflash2-cells.json"]
    assert df and all(c["feat"] == "FEAT-003" for c in df)
    arms = [c for c in df if c["kind"] in ("dflash2-arm", "dflash2-pr1341") and c["mode"] == "generate"]
    for c in arms:
        w = c["workload"]
        assert len(w["prompt_ids_sha256"]) == 64 and w["prompt_tokens"] > 0 and w["max_tokens"] > 0 and w["spec"] is not None
        if c["arm"] != "s0":
            tr = c["measure"]["throughput_requirement"]
            assert tr["committed_per_round_for_412_tok_s"] == 2.068 and tr["committed_per_round_for_600_tok_s"] == 3.012
    doc = json.loads((oc.OVERDRIVE2 / "dflash2-cells.json").read_text())
    assert doc["pending_engine_keys"] == ["UP135"] and doc["engine_keys"] == ["UP"]
    assert doc["throughput_requirement"]["committed_per_round_for_412_tok_s"] == 2.068
def test_dflash2_cells_cover_the_required_matrix():
    ids = {c["id"] for c in json.loads((oc.OVERDRIVE2 / "dflash2-cells.json").read_text())["cells"]}
    for arm in ("s0", "mtp2", "mtp8", "d8", "d6", "d4", "d2", "d8nl", "d4nl", "mtp2nl", "d8w4"):
        assert f"df2-r0d-{arm}-coding8K-up" in ids
    for wl in ("structured8K", "reasoning8K", "tools8K", "conversationshort", "coding32K"):
        assert f"df2-r0d-d8-{wl}-up" in ids and f"df2-r0d-mtp8-{wl}-up" in ids
    assert "df2-r0d-d8-coding128K-up-kvnvfp4" in ids and "df2-r0-mtp8-coding8K-up" in ids and "df2-tf-up-c256-t8" in ids
    assert {"df2-srv-eos-up", "df2-srv-spec-rejection-up", "df2-srv-spec-rejection-forced-up", "df2-srv-ref-up-spec0", "df2-pr1303-community-up"} <= ids
def test_dflash2_cells_generator_is_current():
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "wildfire" / "gen_dflash2_cells.py"), "--check"], capture_output=True)
    assert r.returncode == 0
# ---- FEAT-005: cuda135-cells.json, prefill-quality-cells.json
def _doc(name):
    return json.loads((oc.OVERDRIVE2 / name).read_text())
def test_cuda135_and_prefill_quality_cells_validate_and_generator_is_current():
    import subprocess
    cells = oc.load_all()
    mine = [c for c in cells if c["_file"] in ("cuda135-cells.json", "prefill-quality-cells.json")]
    assert len(mine) == 40 and all(c["feat"] == "FEAT-005" for c in mine)
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "wildfire" / "gen_cuda135_cells.py"), "--check"], capture_output=True)
    assert r.returncode == 0
def test_cuda135_abba_arms_differ_only_in_the_engine():
    cells = {c["id"]: c for c in _doc("cuda135-cells.json")["cells"]}
    for tag in ("dec8K", "pf32K"):
        runs = [cells[f"c135-{tag}-{k}"] for k in ("A1", "B1", "B2", "A2")]
        assert [c["engine_key"] for c in runs] == ["UP", "UP135", "UP135", "UP"]
        assert len({json.dumps([a for a in c["argv"] if "draft.log" not in a]) for c in runs}) == 1
        assert len({json.dumps(c["workload"], sort_keys=True) for c in runs}) == 1
        assert all(c["comparison"] and c["evidence_class"] == "qualified performance" for c in runs)
    assert _flag_values(cells["c135-dec8K-A1"]["argv"], "--max-new") == ["128"] and _flag_values(cells["c135-dec8K-A1"]["argv"], "--spec") == ["2"]
    assert _flag_values(cells["c135-pf32K-B1"]["argv"], "--prefill") == ["4096"]
    assert {"c135-nsys-dec8K-up", "c135-nsys-dec8K-up135", "c135-nsys-pf32K-up", "c135-nsys-pf32K-up135"} <= set(cells)
def test_dplan_cells_are_not_all_resident_and_state_the_source_facts():
    doc = _doc("cuda135-cells.json")
    cells = {c["id"]: c for c in doc["cells"]}
    assert _flag_values(cells["dplan-nsys-mixed-up"]["argv"], "--expert-cache") == ["4096"]
    assert "--expert-cache" not in cells["dplan-round-resident-up"]["argv"] and cells["dplan-round-resident-up"]["comparison"] is False
    f = doc["source_facts"]
    assert f["pr1293_device_planned_moe"]["present_in_pin"] and "min(kVerifyDmMaxRows (16)" in f["pr1293_device_planned_moe"]["rows"]
    assert f["pr1227_prefill"]["present_in_pin"] and f["pr1227_prefill"]["windows_specific_synchronization"]
def test_prefill_quality_cells_cover_every_chunk_task_kind_and_mark_token_identity_diagnostic():
    doc = _doc("prefill-quality-cells.json")
    cells = {c["id"]: c for c in doc["cells"]}
    for ch in ("c256", "c4096", "c8192", "auto"):
        for fam in ("pq-q", "pq-lat", "pq-alloc"):
            assert f"{fam}-{ch}-up" in cells
    assert {t["kind"] for t in doc["tasks"]} == {"structured", "tool_call", "coding", "retrieval"}
    assert "--concurrent-decode" in cells["pq-lat-c4096-up"]["argv"] and "--prefill" in cells["pq-q-c8192-up"]["argv"]
    assert _flag_values(cells["pq-q-auto-up"]["argv"], "--prefill") == ["auto"] and _flag_values(cells["pq-q-c4096-up"]["argv"], "--prefill") == ["4096"]
    tok = [c for c in doc["cells"] if c["id"].startswith("pq-tok-")]
    assert len(tok) == 12 and all(c["diagnostic_only"] and "DIAGNOSTIC ONLY" in c["acceptance"][0] for c in tok)
    assert "--drafter" not in cells["pq-alloc-c4096-a"]["argv"] and cells["pq-alloc-c4096-a"]["engine_key"] == "A"
