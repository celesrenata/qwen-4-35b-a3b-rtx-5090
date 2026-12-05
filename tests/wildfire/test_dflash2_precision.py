"""The precision-selection defect (FIREBREAK A): canned-log accept/reject matrix, the committed Campaign Q cell kept as history,
the upstream source facts the root cause rests on (skipped when work/upstream is absent), and the feature-path audit document."""
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_repr_check as rc  # noqa: E402

CELLS = ROOT / "results" / "wildfire" / "overdrive2" / "dflash2-cells.json"
UP_SRC = ROOT / "work" / "upstream" / "basalt"
REAL_Q2 = ROOT / "results" / "campaign-q2" / "raw" / "cq2-w1-r1" / "q-02-dflash2-v2"

LEGACY_NVFP4 = "basalt generate: dflash2: projections rounded at load to NVFP4 (fc and convolutions Q8)\n"
UPDF_BF16 = ("basalt generate: dflash2: weights requested=bf16 loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0 "
             "section_bytes=790326352 device_weight_bytes=790326352\n"
             "basalt generate: dflash2: dispatch big=bf16 small=bf16 selector=bf16\n")
UPDF_NVFP4 = ("basalt generate: dflash2: weights requested=nvfp4 loaded=nvfp4 big=nvfp4 small=q8 tensors bf16=35 q8=11 nvfp4=35 "
              "section_bytes=790326352 device_weight_bytes=421686352\n"
              "basalt generate: dflash2: dispatch big=nvfp4 small=q8 selector=bf16\n"
              "basalt generate: dflash2: projections rounded at load to NVFP4 (fc and convolutions Q8)\n")


def sub(text, a, b):
    assert a in text
    return text.replace(a, b)


# ---- the harness assertion ------------------------------------------------------------------------------------------------
def test_updf_pass_matrix():
    assert rc.check(UPDF_BF16, "bf16")[0] == "pass"
    assert rc.check(UPDF_NVFP4, "nvfp4")[0] == "pass"


def test_updf_rejects_the_other_precision():
    v, why = rc.check(UPDF_NVFP4, "bf16")
    assert v == "mismatch" and any("requested=nvfp4" in w for w in why)
    v, why = rc.check(UPDF_BF16, "nvfp4")
    assert v == "mismatch" and any("requested=bf16" in w for w in why)


def test_updf_rejects_a_load_that_rounded_despite_the_request():
    log = sub(UPDF_BF16, "loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0", "loaded=nvfp4 big=nvfp4 small=q8 tensors bf16=35 q8=11 nvfp4=35")
    v, why = rc.check(log, "bf16")
    assert v == "mismatch" and any("loaded=nvfp4" in w for w in why)


def test_updf_rejects_dispatch_that_differs_from_the_load():
    log = sub(UPDF_BF16, "dispatch big=bf16 small=bf16", "dispatch big=nvfp4 small=q8")
    v, why = rc.check(log, "bf16")
    assert v == "mismatch" and any("dispatch big=nvfp4" in w for w in why)


def test_updf_requires_the_dispatch_line_and_the_load_line():
    no_dispatch = "\n".join(UPDF_BF16.splitlines()[:1]) + "\n"
    assert rc.check(no_dispatch, "bf16")[0] == "mismatch"
    assert rc.check(LEGACY_NVFP4, "nvfp4", "updf")[0] == "mismatch"      # no 0012 line: not an UPDF log
    assert rc.check("", "bf16", "updf")[0] == "mismatch"


def test_updf_bf16_must_not_report_rounded_tensors_or_fewer_bytes():
    log = sub(UPDF_BF16, "q8=0 nvfp4=0", "q8=3 nvfp4=0")
    assert rc.check(log, "bf16")[0] == "mismatch"
    log = sub(UPDF_BF16, "device_weight_bytes=790326352", "device_weight_bytes=421686352")
    assert rc.check(log, "bf16")[0] == "mismatch"


def test_legacy_nvfp4_line_is_the_campaign_q_defect():
    v, why = rc.check(LEGACY_NVFP4, "bf16", "legacy")
    assert v == "mismatch" and "Campaign Q v2" in why[0]
    assert rc.check(LEGACY_NVFP4, "nvfp4", "legacy")[0] == "pass"


def test_legacy_silence_is_never_bf16():
    v, _ = rc.check("basalt generate: nothing relevant\n", "bf16", "legacy")
    assert v == "unproven"
    assert rc.check("basalt generate: nothing relevant\n", "nvfp4", "legacy")[0] == "mismatch"


def test_cli_exit_codes(tmp_path):
    f = tmp_path / "e.log"
    f.write_text(LEGACY_NVFP4)
    py = [sys.executable, str(ROOT / "tools" / "wildfire" / "dflash2_repr_check.py"), "check", "--stderr", str(f)]
    assert subprocess.run(py + ["--want", "bf16", "--engine", "legacy"], capture_output=True).returncode == 5
    assert subprocess.run(py + ["--want", "nvfp4", "--engine", "legacy"], capture_output=True).returncode == 0
    assert subprocess.run(py + ["--want", "fp8"], capture_output=True).returncode == 2
    assert subprocess.run(py[:-1] + [str(tmp_path / "missing"), "--want", "bf16"], capture_output=True).returncode == 2
    f.write_text("silence\n")
    assert subprocess.run(py + ["--want", "bf16", "--engine", "legacy"], capture_output=True).returncode == 5
    assert subprocess.run(py + ["--want", "bf16", "--engine", "legacy", "--allow-unproven"], capture_output=True).returncode == 0


def test_requested_in_argv_forms():
    assert rc.requested_in_argv(["--drafter", "dflash2"]) is None
    assert rc.requested_in_argv(["--dflash2-weights", "bf16"]) == "bf16"
    assert rc.requested_in_argv(["--dflash2-weights=nvfp4"]) == "nvfp4"
    assert rc.requested_in_argv(["--dflash2-weights", "nvfp4", "--dflash2-weights", "bf16"]) == "bf16"


# ---- history: the committed Campaign Q cell is the defect, and is kept as such -----------------------------------------------
@pytest.mark.skipif(not CELLS.is_file(), reason="Campaign Q cells not present")
def test_committed_q_cell_d8_names_no_precision_and_d8w4_names_nvfp4():
    cells = {c["id"]: c for c in json.loads(CELLS.read_text())["cells"]}
    d8 = cells["df2-r0d-d8-coding8K-up"]["argv"]
    assert "--drafter" in d8 and d8[d8.index("--drafter") + 1] == "dflash2"
    assert rc.requested_in_argv(d8) is None, "the historical d8 cell relied on the engine default (the defect)"
    assert rc.requested_in_argv(cells["df2-r0d-d8w4-coding8K-up"]["argv"]) == "nvfp4"
    findings = rc.check_cells(json.loads(CELLS.read_text()))
    d8f = {f["finding"].split(" (")[0] for f in findings if f["cell"] == "df2-r0d-d8-coding8K-up"}
    assert d8f == {"no explicit --dflash2-weights", "generate mode never drafts with DFlash2"}, "both defects are on the historical cell"
    assert {f["finding"] for f in findings if f["cell"] == "df2-r0d-d8w4-coding8K-up"} and all(
        "explicit" not in f["finding"] for f in findings if f["cell"] == "df2-r0d-d8w4-coding8K-up")


def test_check_cells_accepts_explicit_and_flags_implicit():
    doc = {"cells": [{"id": "a", "argv": ["--drafter", "dflash2", "--dflash2-weights", "bf16"]},
                     {"id": "b", "argv": ["--drafter", "dflash2"]},
                     {"id": "c", "argv": ["--drafter", "mtp"]},
                     {"id": "d", "argv": ["--drafter", "dflash2", "--dflash2-weights", "fp8"]}]}
    assert {f["cell"] for f in rc.check_cells(doc)} == {"b", "d"}


@pytest.mark.skipif(not (REAL_Q2 / "df2-r0d-d8-coding8K-up.stderr").is_file(), reason="Campaign Q v2 raw evidence not present")
def test_real_q02_stderr_is_the_nvfp4_defect():
    d8 = (REAL_Q2 / "df2-r0d-d8-coding8K-up.stderr").read_text(errors="replace")
    w4 = (REAL_Q2 / "df2-r0d-d8w4-coding8K-up.stderr").read_text(errors="replace")
    assert rc.check(d8, "bf16", "legacy")[0] == "mismatch"
    assert rc.check(d8, "nvfp4", "legacy")[0] == "pass"
    assert rc.check(w4, "nvfp4", "legacy")[0] == "pass"


# ---- the upstream source the root cause cites (source-derived; skipped when the pin is absent) --------------------------------
def git_show(path):
    r = subprocess.run(["git", "-C", str(UP_SRC), "show", f"bd262913:{path}"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


@pytest.mark.skipif(not (UP_SRC / ".git").exists(), reason="work/upstream/basalt not present")
def test_upstream_default_is_nvfp4():
    opt = git_show("include/basalt/models/qwen4exp/options.hpp")
    if opt is None:
        pytest.skip("pin bd262913 not in the clone")
    assert re.search(r'std::string dflash2_weights = "nvfp4";', opt)


@pytest.mark.skipif(not (UP_SRC / ".git").exists(), reason="work/upstream/basalt not present")
def test_upstream_flag_accepts_exactly_bf16_and_nvfp4_and_logs_only_nvfp4():
    flags = git_show("src/models/qwen4exp/flags.cpp")
    drafter = git_show("src/models/qwen4exp/decode/dflash2.cpp")
    hpp = git_show("include/basalt/models/qwen4exp/decode/dflash2.hpp")
    if flags is None or drafter is None or hpp is None:
        pytest.skip("pin bd262913 not in the clone")
    assert 'o.dflash2_weights != "bf16" && o.dflash2_weights != "nvfp4"' in flags
    # anything that is not exactly "nvfp4" selects BF16 in the loader, so the default string is the only selector
    assert 'return v == "nvfp4" ? Dflash2Weights::Nvfp4 : Dflash2Weights::Bf16;' in hpp
    assert drafter.count("projections rounded at load to NVFP4") == 1
    assert "if (wf == Dflash2Weights::Nvfp4)\n        basalt::log::info" in drafter, "only the NVFP4 path logs"
    assert "if (wf == Dflash2Weights::Bf16) {\n        w_ = (uint8_t*) dev(section.bytes, ok);" in drafter, "BF16 copies the section bytes unchanged"
    assert not re.search(r"getenv\(\"[A-Z0-9_]*DFLASH2[A-Z0-9_]*WEIGHTS", drafter + flags), "no environment override exists"


# ---- the feature-path audit document: one row per directive item, no empty verdict ---------------------------------------------
AUDIT = ROOT / "docs" / "DFLASH2_FEATURE_PATH_AUDIT.md"
ITEMS = ["target layer numbering", "hidden state captured", "residual update", "normalization", "hyper-connection", "feature order",
         "concatenation layout", "feature projection and normalization", "position alignment", "draft token alignment",
         "prefix and speculative feature restoration", "non-expert quantization"]


def test_feature_path_audit_has_one_row_per_directive_item_and_no_empty_verdict():
    assert AUDIT.is_file(), "docs/DFLASH2_FEATURE_PATH_AUDIT.md is missing"
    rows = [l for l in AUDIT.read_text().splitlines() if l.startswith("| ") and not l.startswith("| ---") and not l.startswith("| Item")]
    verdicts = {"MATCH", "MISMATCH", "UNDETERMINED"}
    for item in ITEMS:
        hit = [r for r in rows if r.lower().startswith("| " + item.lower())]
        assert len(hit) == 1, f"{item!r}: {len(hit)} rows"
        cells = [c.strip() for c in hit[0].strip().strip("|").split("|")]
        assert len(cells) == 4 and all(cells), f"{item!r} has an empty cell"
        assert cells[3].split()[0].rstrip(".,;:") in verdicts, f"{item!r} verdict {cells[3]!r}"


# ---- the second finding: the generate decode loop never drafts with the block drafter --------------------------------------------
NEVER = ("speculation              231 rounds of 8, drafts accepted 25 of 1440 (0.017), 1.11 tokens per round\n"
         "window sizes             T1:1 T2:13 T3:16 T4:3 T5:0 T6:0 T7:0 T8:198  (cumulative draft rule)\n"
         "spectre counters         non-lookup windows 198 (T>1), drafts accepted 0 of 1386; lookup windows 32, drafts accepted 25 of 54; "
         "windows cut short by EOS 0 (0 tokens not delivered), tokens cut by --max-new 0\n")
MTP_OK = ("speculation              143 rounds of 4, drafts accepted 114 of 146 (0.781), 1.80 tokens per round\n"
          "window sizes             T1:12 T2:120 T3:7 T4:4  (cumulative draft rule)\n"
          "spectre counters         non-lookup windows 120 (T>1), drafts accepted 98 of 120; lookup windows 11, drafts accepted 16 of 26; "
          "windows cut short by EOS 0 (0 tokens not delivered), tokens cut by --max-new 0\n")


def test_never_drafted_signature_on_the_campaign_q_report():
    never, facts = rc.never_drafted(NEVER, 8)
    assert never and facts["non_lookup_windows"] == 198 and facts["accepted"] == 0 and facts["offered"] == 1386
    assert not rc.never_drafted(MTP_OK, 4)[0]
    assert not rc.never_drafted("no counters here\n", 8)[0]


@pytest.mark.skipif(not (REAL_Q2 / "df2-r0d-d8-coding8K-up.stdout").is_file(), reason="Campaign Q v2 raw evidence not present")
def test_real_q02_stdout_never_drafted_and_the_mtp_arm_did():
    d8 = (REAL_Q2 / "df2-r0d-d8-coding8K-up.stdout").read_text(errors="replace")
    mtp = (REAL_Q2 / "df2-r0d-mtp2-coding8K-up.stdout").read_text(errors="replace")
    never, facts = rc.never_drafted(d8, 8)
    assert never and facts["full_width_windows"] == 198
    assert not rc.never_drafted(mtp, 4)[0]


def test_generate_mode_dflash2_cells_are_rejected_and_serve_cells_pass():
    doc = {"cells": [{"id": "g", "mode": "generate", "argv": ["--drafter", "dflash2", "--dflash2-weights", "bf16"]},
                     {"id": "s", "mode": "serve", "argv": ["--serve", "--drafter", "dflash2", "--dflash2-weights", "bf16"]},
                     {"id": "m", "mode": "generate", "argv": ["--drafter", "mtp"]}]}
    f = rc.check_cells(doc)
    assert [x["cell"] for x in f] == ["g"] and "never drafts" in f[0]["finding"]


@pytest.mark.skipif(not (UP_SRC / ".git").exists(), reason="work/upstream/basalt not present")
def test_upstream_generate_loop_has_no_block_drafter():
    dec = git_show("src/models/qwen4exp/load/decode.cpp")
    solo = git_show("src/models/qwen4exp/serve/qfn_solo.cpp")
    if dec is None or solo is None:
        pytest.skip("pin bd262913 not in the clone")
    assert "const bool use_mtp = !o.mtp.empty();" in dec
    assert not re.search(r"dflash2|df_on", dec, re.I), "the generate loop does not mention the block drafter"
    assert ": at < oracle.size() ? (int32_t) oracle[at] : 0;" in dec, "a slot nobody fills is token 0"
    assert "if (df_on) return solo_draft_block(anchor, pos);" in solo, "the serve engine is where the block drafter is driven"


def test_with_precision_makes_exactly_one_explicit_flag():
    assert rc.with_precision(["--drafter", "dflash2"], "bf16") == ["--drafter", "dflash2", "--dflash2-weights", "bf16"]
    assert rc.with_precision(["--dflash2-weights", "nvfp4", "--spec", "8"], "bf16") == ["--spec", "8", "--dflash2-weights", "bf16"]
    assert rc.with_precision(["--dflash2-weights=nvfp4", "--x"], "nvfp4") == ["--x", "--dflash2-weights", "nvfp4"]
    for w in ("bf16", "nvfp4"):
        a = rc.with_precision(["--drafter", "dflash2", "--serve"], w)
        assert rc.requested_in_argv(a) == w and rc.check_cells({"cells": [{"id": "x", "mode": "serve", "argv": a}]}) == []
    with pytest.raises(ValueError):
        rc.with_precision([], "fp8")


def test_cell_assertions_name_the_lines_the_check_demands():
    for w, small in (("bf16", "bf16"), ("nvfp4", "q8")):
        text = " ".join(rc.cell_assertions(w))
        assert f"requested={w} loaded={w}" in text and f"small={small}" in text and "exits 0" in text and "--serve" in text
        # the lines the assertion quotes are exactly what the check accepts
        log = f"dflash2: weights requested={w} loaded={w} big={w} small={small} tensors bf16={81 if w == 'bf16' else 35} q8={0 if w == 'bf16' else 11} nvfp4={0 if w == 'bf16' else 35} section_bytes=790326352 device_weight_bytes=790326352\ndflash2: dispatch big={w} small={small} selector=bf16\n"
        assert rc.check(log, w)[0] == "pass"
