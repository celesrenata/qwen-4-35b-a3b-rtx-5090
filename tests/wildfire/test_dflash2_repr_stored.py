"""PHOENIX FEAT-002: the `requested=stored` rule of dflash2_repr_check.py for the U7 engine (a8c99e07, patch 0020) and the R0D BF16 drafter.
The fixtures are the golden lines of tests/models/qwen4exp/dflash2_report_test.cpp in patch 0020 (the loader's own text) [V source];
no U7 engine log exists yet, so they stand in for the first window's log [H]."""
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_repr_check as rc  # noqa: E402

STORED_BF16 = ("basalt generate: dflash2: weights requested=stored loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0 "
               "section_bytes=790326352 device_weight_bytes=790900000\n"
               "basalt generate: dflash2: dispatch big=bf16 small=bf16 selector=bf16\n")
STORED_NVFP4 = ("basalt generate: dflash2: weights requested=stored loaded=nvfp4 big=nvfp4 small=q8 tensors bf16=35 q8=11 nvfp4=35 "
                "section_bytes=790326352 device_weight_bytes=422000000\n"
                "basalt generate: dflash2: dispatch big=nvfp4 small=q8 selector=bf16\n")


def sub(text, a, b):
    assert a in text
    return text.replace(a, b)


def test_stored_bf16_r0d_fixture_passes():
    assert rc.check(STORED_BF16, "stored") == ("pass", [])


def test_stored_requested_but_nvfp4_loaded_is_a_mismatch():
    v, why = rc.check(STORED_NVFP4, "stored")
    assert v == "mismatch" and any("loaded=nvfp4" in w for w in why) and any("nvfp4=35" in w for w in why)


def test_unknown_representation_strings_are_rejected():
    for a, b, frag in (("requested=stored", "requested=fp8", "unknown requested"),
                       ("loaded=bf16", "loaded=fp8", "unknown loaded"),
                       ("big=bf16 small=bf16 tensors", "big=fp8 small=bf16 tensors", "unknown big"),
                       ("big=bf16 small=bf16 tensors", "big=bf16 small=fp4 tensors", "unknown small")):
        v, why = rc.check(sub(STORED_BF16, a, b), "stored")
        assert v == "mismatch" and any(frag in w for w in why), (a, b, why)


def test_unknown_want_raises_and_cli_is_usage(tmp_path):
    for fn in (lambda: rc.check(STORED_BF16, "fp8"), lambda: rc.with_precision([], "fp8"), lambda: rc.cell_assertions("fp8")):
        try:
            fn()
        except ValueError:
            continue
        raise AssertionError("unknown want accepted")
    f = tmp_path / "e.log"
    f.write_text(STORED_BF16)
    py = [sys.executable, str(ROOT / "tools" / "wildfire" / "dflash2_repr_check.py"), "check", "--stderr", str(f)]
    assert subprocess.run(py + ["--want", "stored"], capture_output=True).returncode == 0
    assert subprocess.run(py + ["--want", "fp8"], capture_output=True).returncode == 2
    f.write_text(STORED_NVFP4)
    assert subprocess.run(py + ["--want", "stored"], capture_output=True).returncode == 5


def test_missing_dispatch_or_load_line_is_a_mismatch():
    v, why = rc.check(STORED_BF16.splitlines()[0] + "\n", "stored")
    assert v == "mismatch" and any("no `dflash2: dispatch" in w for w in why)
    v, why = rc.check(STORED_BF16.splitlines()[1] + "\n", "stored")
    assert v == "mismatch" and any("no `dflash2: weights" in w for w in why)
    assert rc.check("", "stored")[0] == "mismatch"


def test_dispatch_must_match_the_stored_bf16_load():
    v, why = rc.check(sub(STORED_BF16, "dispatch big=bf16 small=bf16", "dispatch big=nvfp4 small=q8"), "stored")
    assert v == "mismatch" and any("dispatch big=nvfp4" in w for w in why)
    v, why = rc.check(sub(STORED_BF16, "selector=bf16", "selector=int8"), "stored")
    assert v == "mismatch" and any("selector=int8" in w for w in why)


def test_stored_requires_the_drafters_81_bf16_tensors_and_full_bytes():
    v, why = rc.check(sub(STORED_BF16, "bf16=81", "bf16=80"), "stored")
    assert v == "mismatch" and any("tensor provenance" in w for w in why)
    v, why = rc.check(sub(STORED_BF16, "bf16=81", "bf16=84"), "stored")      # a tensor that is not in the R0D set
    assert v == "mismatch" and any("tensor provenance" in w for w in why)
    v, why = rc.check(sub(STORED_BF16, "device_weight_bytes=790900000", "device_weight_bytes=421686352"), "stored")
    assert v == "mismatch" and any("smaller than the section" in w for w in why)


def test_r0d_without_new_vocab_tensors_passes_and_new_vocab_evidence_is_refused():
    """R0D has no mtp/draft_vocab section: its log must pass without any draft-vocabulary line (nothing new-pack-only is required)."""
    assert "draft" not in STORED_BF16.replace("dflash2", "") and rc.check(STORED_BF16, "stored")[0] == "pass"
    v, why = rc.check(STORED_BF16 + "basalt dflash2: draft head over 32768 listed tokens and 4096 context rows\n", "stored")
    assert v == "mismatch" and any("draft vocabulary" in w for w in why)


def test_legacy_rounding_line_is_refused_for_stored():
    v, why = rc.check(STORED_BF16 + rc.LEGACY_NVFP4_LINE + "\n", "stored")
    assert v == "mismatch" and any("rounding line" in w for w in why)


def test_bf16_and_nvfp4_gates_are_unchanged_for_the_legacy_engine():
    bf = STORED_BF16.replace("requested=stored", "requested=bf16")
    assert rc.check(bf, "bf16")[0] == "pass" and rc.check(bf, "stored")[0] == "mismatch"      # requested=bf16 is not `stored`
    assert rc.check(STORED_BF16, "bf16")[0] == "mismatch"                                      # a U7 line does not satisfy the old gates
    assert rc.check(STORED_BF16, "nvfp4")[0] == "mismatch"


def test_with_precision_stored_passes_no_flag_and_cell_checks():
    assert rc.with_precision(["a", "--dflash2-weights", "bf16", "--dflash2-weights=nvfp4", "b"], "stored") == ["a", "b"]
    assert rc.with_precision(["a"], "bf16") == ["a", "--dflash2-weights", "bf16"]
    cell = {"cells": [{"id": "u7", "mode": "serve", "argv": ["--drafter", "dflash2", "--serve"]}]}
    assert rc.check_cells(cell, want="stored") == []
    assert rc.check_cells(cell) and rc.check_cells(cell)[0]["finding"] == "no explicit --dflash2-weights"      # legacy behaviour unchanged
    bad = {"cells": [{"id": "u7", "mode": "serve", "argv": ["--drafter", "dflash2", "--serve", "--dflash2-weights", "bf16"]}]}
    assert "removed" in rc.check_cells(bad, want="stored")[0]["finding"]
    assert any("requested=stored" in a for a in rc.cell_assertions("stored"))


def test_serve_check_accepts_stored_with_log_provenance():
    home = "/var/lib/foxfire/runs/u7-stored/home"
    path = home + "/.cache/basalt/abc/engine.log"
    stdout = f"[server] engine log: {path}\n[server] s1 done  pp=84/84c  1.0s  tg=8\n"
    props = "\n".join(json.dumps({"window": w, "T": 4, "source": "dflash2", "proposals": [1, 2, 3], "target_rows": [0, 1, 2, 3], "accepted": 2,
                                  "committed": [1, 2, 3]}) for w in range(4)) + "\n"
    v, why, facts = rc.serve_check(stdout, {path: STORED_BF16}, "stored", {"cell": "u7-stored", "home": home}, props)
    assert (v, why) == ("pass", []) and facts["representation"]["loaded"]["requested"] == "stored"
    v, why, _ = rc.serve_check(stdout, {path: STORED_NVFP4}, "stored", {"cell": "u7-stored", "home": home}, props)
    assert v == "mismatch"
