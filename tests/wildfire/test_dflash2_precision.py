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
# ---- serve-mode evidence (FOXFIRE FIREBREAK recovery): the engine log the server names, bound to this process, plus real proposals --------------------------
SERVE_FX = pathlib.Path(__file__).parent / "fixtures" / "dflash2_serve"
F_STDOUT = (SERVE_FX / "f01-bf16.server.stdout").read_text()          # Campaign F window 1, f01-bf16-updf (real)
F_LOG = (SERVE_FX / "f01-bf16.engine.log").read_text()
F_LOG_PATH = "/var/lib/foxfire/runs/cf-w1-r1/home/.cache/basalt/93e15fb8a8f14942/engine.log"
CELL_HOME = "/var/lib/foxfire/runs/g-f01-bf16/home"
def cell_stdout(home=CELL_HOME):
    return F_STDOUT.replace("/var/lib/foxfire/runs/cf-w1-r1/home", home)
def cell_logs(text=F_LOG, home=CELL_HOME):
    return {F_LOG_PATH.replace("/var/lib/foxfire/runs/cf-w1-r1/home", home): text}
PROV = {"cell": "g-f01-bf16", "home": CELL_HOME, "start_stamp": "12-05 12:27:40", "end_stamp": "12-05 12:30:00", "expected_engine_sha256": "1aa0d213" + "0" * 56,
        "engine_sha256": "1aa0d213" + "0" * 56, "server_pid": 4242, "request_pid": 4242, "prompt_tokens": 84}
def proposals(n=4, source="dflash2", T=4, accepted=2, corrupted=False):
    rows = []
    for w in range(n):
        rows.append({"window": w, "session": 1, "pos": 84 + w * 3, "T": T, "source": source, "corrupted": corrupted, "anchor": 7, "proposals": list(range(T - 1)),
                     "target_rows": list(range(T)), "sampled": list(range(T)), "accepted": accepted, "reject_row": accepted, "committed": list(range(accepted + 1)), "verify_rows": list(range(T))})
    return "\n".join(json.dumps(r) for r in rows) + "\n"
def test_campaign_f_bf16_result_is_preserved_by_the_engine_log_check():
    """The BF16 loader and runtime dispatch result of Campaign F window 1 still passes `check` when the engine log (not stdout) is read."""
    assert rc.check(F_LOG, "bf16")[0] == "pass"
    assert rc.check(F_STDOUT, "bf16")[0] == "mismatch"                      # the Campaign F defect: stdout carries none of the lines
def test_serve_check_passes_with_log_provenance_and_consumed_proposals():
    v, why, facts = rc.serve_check(cell_stdout(), cell_logs(), "bf16", PROV, proposals())
    assert (v, why) == ("pass", []) and facts["proposals"]["verified"] == 4 and facts["home"] == CELL_HOME
def test_serve_check_init_only_is_not_a_pass():
    v, why, _ = rc.serve_check(cell_stdout(), cell_logs(), "bf16", PROV, None)
    assert v == "mismatch" and any("initialisation" in w for w in why)
    v, why, _ = rc.serve_check(cell_stdout(), cell_logs(), "bf16", PROV, "")
    assert v == "mismatch" and any("0 natural dflash2 windows" in w for w in why)
def test_serve_check_rejects_proposals_the_verifier_did_not_consume_or_from_another_source():
    assert rc.serve_check(cell_stdout(), cell_logs(), "bf16", PROV, proposals(source="mtp"))[0] == "mismatch"
    assert rc.serve_check(cell_stdout(), cell_logs(), "bf16", PROV, proposals(corrupted=True))[0] == "mismatch"
    broken = proposals().replace('"target_rows": [0, 1, 2, 3]', '"target_rows": []')
    v, why, _ = rc.serve_check(cell_stdout(), cell_logs(), "bf16", PROV, broken)
    assert v == "mismatch" and any("verifier consumption" in w for w in why)
    v, why, _ = rc.serve_check(cell_stdout(), cell_logs(), "bf16", PROV, proposals() + "not json\n")
    assert v == "mismatch" and any("malformed" in w for w in why)
def test_serve_check_rejects_a_stale_log():
    twice = F_LOG + F_LOG                                                     # a second server appended to the same file
    assert rc.serve_check(cell_stdout(), cell_logs(twice), "bf16", PROV, proposals())[0] == "mismatch"
    old = dict(PROV, start_stamp="12-05 13:00:00", end_stamp="12-05 14:00:00")
    v, why, _ = rc.serve_check(cell_stdout(), cell_logs(), "bf16", old, proposals())
    assert v == "mismatch" and any("stale" in w for w in why)
    late = dict(PROV, end_stamp="12-05 12:28:00")
    assert any("another process" in w for w in rc.serve_check(cell_stdout(), cell_logs(), "bf16", late, proposals())[1])
def test_serve_check_rejects_a_log_that_is_not_in_the_cell_home():
    shared = "/var/lib/foxfire/runs/cf-w1-r1/home"
    v, why, _ = rc.serve_check(cell_stdout(shared), cell_logs(home=shared), "bf16", PROV, proposals())
    assert v == "mismatch" and any("isolated HOME" in w for w in why)
    other = dict(PROV, home=shared)                                           # provenance names the shared home but the cell id is missing from it
    assert any("isolated per-cell" in w for w in rc.serve_check(cell_stdout(shared), cell_logs(home=shared), "bf16", other, proposals())[1])
def test_serve_check_rejects_wrong_pid_engine_and_request():
    assert any("pid 77" in w for w in rc.serve_check(cell_stdout(), cell_logs(), "bf16", dict(PROV, request_pid=77), proposals())[1])
    assert any("frozen identity" in w for w in rc.serve_check(cell_stdout(), cell_logs(), "bf16", dict(PROV, engine_sha256="ab" * 32), proposals())[1])
    assert any("done pp=999" in w for w in rc.serve_check(cell_stdout(), cell_logs(), "bf16", dict(PROV, prompt_tokens=999), proposals())[1])
def test_serve_check_stdout_only_or_uncollected_log_is_absent_evidence():
    v, why, _ = rc.serve_check("[server] ready\n", {}, "bf16", PROV, proposals())
    assert v == "mismatch" and any("names 0 engine logs" in w for w in why)
    v, why, _ = rc.serve_check(cell_stdout(), {}, "bf16", PROV, proposals())
    assert v == "mismatch" and any("not collected" in w for w in why)
def test_serve_check_asserts_the_requested_precision_against_the_loaded_one():
    v, why, _ = rc.serve_check(cell_stdout(), cell_logs(), "nvfp4", PROV, proposals())
    assert v == "mismatch" and any("requested=bf16" in w for w in why)
    nv = F_LOG.replace("requested=bf16 loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0", "requested=nvfp4 loaded=nvfp4 big=nvfp4 small=q8 tensors bf16=35 q8=11 nvfp4=35") \
        .replace("dispatch big=bf16 small=bf16", "dispatch big=nvfp4 small=q8")
    assert rc.serve_check(cell_stdout(), cell_logs(nv), "nvfp4", PROV, proposals())[0] == "pass"
def test_serve_check_cli_reads_only_the_isolated_home(tmp_path):
    home = tmp_path / "g-f01-bf16" / "home"
    d = home / ".cache" / "basalt" / "93e15fb8a8f14942"
    d.mkdir(parents=True)
    (d / "engine.log").write_text(F_LOG)
    so = tmp_path / "server.stdout"
    so.write_text(F_STDOUT.replace("/var/lib/foxfire/runs/cf-w1-r1/home", str(home)))
    pr = tmp_path / "proposals.jsonl"
    pr.write_text(proposals())
    prov = tmp_path / "prov.json"
    prov.write_text(json.dumps(dict(PROV, cell="g-f01-bf16", home=str(home), server_pid=None)))
    args = ["serve-check", "--stdout", str(so), "--home", str(home), "--want", "bf16", "--provenance", str(prov), "--proposals", str(pr), "--json", str(tmp_path / "o.json")]
    assert rc.main(args) == 0 and json.loads((tmp_path / "o.json").read_text())["verdict"] == "pass"
    assert rc.main(args[:-4] + ["--proposals", str(tmp_path / "missing")]) == rc.EXIT_MISMATCH
    assert rc.main(["serve-check", "--stdout", str(so), "--home", str(home), "--want", "fp8"]) == rc.EXIT_USAGE
def test_provenance_begin_records_the_real_engine_hash(tmp_path):
    import hashlib
    binf = tmp_path / "basalt"
    binf.write_bytes(b"engine bytes")
    sha = hashlib.sha256(b"engine bytes").hexdigest()
    out = tmp_path / "p" / "prov.json"
    argv = ["provenance-begin", "--out", str(out), "--cell", "g-x", "--home", "/h/g-x/home", "--engine-bin", str(binf), "--expected-sha256", sha, "--prompt-tokens", "84"]
    assert rc.main(argv) == 0
    d = json.loads(out.read_text())
    assert d["engine_sha256"] == sha and d["prompt_tokens"] == 84 and re.fullmatch(r"\d\d-\d\d \d\d:\d\d:\d\d", d["start_stamp"])
    argv[argv.index("--expected-sha256") + 1] = "0" * 64
    assert rc.main(argv) == rc.EXIT_MISMATCH                                  # a binary that is not the frozen identity
def test_done_line_regex_reads_lines_with_and_without_the_prefill_rate():
    assert [int(m.group(1)) for m in rc.DONE_RE.finditer("[server] s5 done  pp=15702/0c 4.1s 3873t/s  tg=26 5.2t/s acc=83% dl=2.0  ttft=11.1s  end=stop\n"
                                                           "[server] s1 done  pp=84/0c 11.3s  tg=105 868.5t/s acc=93% dl=6.6  ttft=11.4s  end=stop\n")] == [15702, 84]
