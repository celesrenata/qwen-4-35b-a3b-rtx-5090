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
    assert {k: v["bin_sha256"][:8] for k, v in eng.items()} == {"A": "2a4a5a79", "B": "86a4db34", "GW": "717facad", "UP": "91d60ed1"}
    assert all(v["store_path"].startswith("/nix/store/") for v in eng.values())
    assert ident["pack"]["r0"]["sha256"].startswith("6dd4272a")
    assert ident["dflash2"]["revision"] == "cb9d9b21871526620506c9a6fb4d3f5ffff1bdc7"
    assert "UP2" not in eng


def test_committed_cell_files_validate():
    cells = oc.load_all()
    assert all(c["evidence_class"] and c["assertions"] for c in cells)
    for c in cells:
        if c.get("kind") == "correctness":
            assert c["comparison"] and c["controls"]
