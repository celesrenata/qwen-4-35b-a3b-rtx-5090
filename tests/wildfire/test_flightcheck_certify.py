"""End-to-end certification of the five FLIGHTCHECK plans against the CPU stub (directive section 1). The generated plan runs through the real controller; every step of its graph must finish.
The suite runs the A3, C, E-A and D1-A graphs in full and the B1 graph in the part that exercises the profiled-server lifecycle (the complete 22-step B1 graph takes about 13 minutes of stub wall time
because its burst trains and capture windows are the plan's real durations; it is certified by `python tests/wildfire/flightcheck/certify.py` and recorded in results/wildfire/wildfire2/flightcheck/certification.json, whose binding
to the frozen identities is tested here). A plan whose recorded certification is missing, failed or for another spec is not freezable."""
import json
import os
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
from flightcheck.conftest import sandbox as _sandbox  # noqa: E402,F401
import flightcheck.certify as ce  # noqa: E402
import flightcheck.plan_runner as pr  # noqa: E402

CERT = ROOT / "results/wildfire/wildfire2/flightcheck/certification.json"
IDENT = json.loads((ROOT / "results/wildfire/wildfire2/flightcheck/identities-v2.json").read_text())


@pytest.fixture
def sb_for(tmp_path):
    made = []

    def make(gate, **extra):
        s = ce.sandbox(tmp_path / f"sb{len(made)}", gate, **extra)
        made.append(s)
        return s
    yield make
    for s in made:
        s.cleanup()
        assert not s.prod_calls(), "a production mechanism was called"


def assert_positive(rec):
    assert rec["complete_graph"] and rec["all_steps_zero"], {k: v for k, v in rec["step_exit_codes"].items() if v}
    assert rec["status"] == "evidence_complete" and not rec["missing_evidence"] and not rec["evidence_outputs_missing"] and rec["release"]["ok"] is True
    assert rec["processes_left"] == [] and rec["production_calls"] == []
    assert rec["steps_run"] == rec["steps_in_spec"]


def test_a3_whole_graph_finishes_the_geometry_is_recorded_and_ambiguous_done_lines_give_no_rate(sb_for, tmp_path):
    rec = ce.positive(sb_for("A3"), "A3")
    assert_positive(rec)
    a = ce.a3_analysis(rec["_rr"], "collapse_not_reproduced", {"nvfp4_8192": "scales", "fp16_16384": "scales", "nvfp4_16384_repro": "scales"})
    assert a["ok"]
    cells = a["cells"]
    assert {c["max_context"] for c in cells.values()} == {8192, 16384} and {c["kv"] for c in cells.values()} == {"nvfp4", "fp16"}
    assert all(c["prompt_tokens"] and c["occupied_share"] < 0.1 and c["max_active_sequences"] >= 2 for c in cells.values()), "occupied context is small against the configured capacity"
    assert len({c["kv_allocated_gib"] for c in cells.values()}) == 3, "the allocation differs by KV precision and context and is recorded"
    n = ce.ambiguous_done_lines_negative(tmp_path, rec["_rr"])
    assert n["caught"], n


def test_c_whole_graph_finishes_with_a_proceed_verdict_that_names_the_plan(sb_for):
    rec = ce.positive(sb_for("C"), "C")
    assert_positive(rec)
    v = json.loads(rec["_rr"].path("wf2c-verdict", "verdict.json").read_text())
    rq = json.loads(rec["_rr"].path("wf2c-requests", "requests.json").read_text())
    assert v["verdict"] == "proceed" and v["plan"] == "wf2-c-proposal-reconcile-v2" and rq["pass"] is True and rq["reconcile_version"] == 3
    assert list(rec["step_exit_codes"])[-1] == "wf2c-verdict"


def test_ea_v2_graph_runs_its_bench_cells_and_now_fails_at_the_first_quality_cell(sb_for):
    """ASCENSION E2: the stub applies the server's admission check, so the v2 graph fails where the GPU run did: the q cell's 64.8K-token rt-32k prompts get HTTP 400 at 40,960 and
    task_eval exits 1 (FLIGHTCHECK certified this graph only because the stub answered them). The 32K bench cells before it still finish and resolve their own cells; the corrected plan is E-A3."""
    rec = ce.positive(sb_for("E-A"), "E-A")
    codes = rec["step_exit_codes"]
    first_bad = [s for s, c in codes.items() if c]
    assert first_bad == ["wf2e-q-c256-upgl"] and rec["status"] != "evidence_complete", codes
    assert all(codes[f"wf2e-32k-c{c}-{x}"] == 0 for c in (256, 1024, 2048, 4096, 8192) for x in ("upgl", "upgl-vram", "sum"))
    rep = json.loads(rec["_rr"].path("wf2e-q-c256-upgl", "report.json").read_text())
    assert rep["refused_requests"] == ["rt-32k-d25", "rt-32k-d75"] and rep["requests"]["rt-8k-d25"]["status"] == 200
    a = ce.ea_analysis(rec["_rr"])
    assert a["ok"] and [c["chunk"] for c in a["chunks"]] == [256, 1024, 2048, 4096, 8192] and a["select_exit"] == 5 and a["selected"] in (None, False)
    for n in ce.ea_wrong_context_negatives(rec["_rr"]):
        assert n["caught"], n


def test_d1a_refusals_start_nothing(tmp_path):
    for n in ce.d1_refusals(tmp_path):
        assert n["caught"], n


def test_d1a_whole_graph_runs_only_after_a_real_c_proceed(sb_for):
    c = ce.positive(sb_for("C"), "C")
    assert_positive(c)
    sb = sb_for("D1-A")
    (sb.stage / "wf2c-v2-verdict.json").write_text(c["_rr"].path("wf2c-verdict", "verdict.json").read_text())
    rec = ce.positive(sb, "D1-A")
    assert_positive(rec)
    assert list(rec["step_exit_codes"])[1] == "wf2d1-precondition" and rec["steps_run"] == 36
    a = ce.d1_analysis(rec["_rr"])
    assert a["ok"] and a["requests_total"] == 14, "fourteen graded tasks: the report lists them by id, the server ran them in task order (the reconciler matches by execution order)"


B1_PART = ["wf2b-b1-off-s0-l1-upgl", "wf2b-b1-graph-s0-l2-upgl", "wf2b-b1-node-s0-l2-upgl", "wf2b-b1-enum-s0-l2-upgl"]
# Where the 138 s went (profile, one gremlin or the Mac): per profiled cell 52 to 54 s = 1.5 s server start + 10 synchronized bursts x (3.1 s synthetic decode at the stub's tok_s
# + 2.1 s fixed gap in agent_load.run_bursts) + 0.6 s clean stop; the nsys stub's 32 s delay + 10 s capture run in parallel with the bursts, so they set the minimum length of the cell, not extra time.
# Every one of those seconds is a synthetic wait (a stub time.sleep per token, the harness gap, the shim's capture timer), none is a poll that waits for a state.
# The default test therefore runs the same real processes (controller, harness, owned process group, supervisor/child engine stub, nsys shim, lifecycle state machine and its independent check)
# on a compressed synthetic clock: the stub decodes B1_FAST_SPEEDUP times faster, the burst train is B1_FAST_REPEATS bursts and the capture window is placed over the same decode
# fraction (delay/duration scaled in the plan argv of the run only; the frozen plan, its sha and the recorded certification are not touched). All lifecycle assertions are unchanged
# and the profiler_lifecycle gates (warm request before capture start, duty >= 0.30, coverage >= 0.80 at the nominal level, server alive past capture end) are still evaluated on the evidence.
# The plan's real durations (10 bursts, 32 s delay, 10 s capture) stay covered by the opt-in run: FOXFIRE_B1_REAL_TIME=1 (marked slow), and by certify.py (the full 22-step graph).
B1_FAST_SPEEDUP = 3.1
B1_FAST_REPEATS = "4"
B1_FAST_CAPTURE = {"--capture-delay": 4.0, "--capture-duration": 5.0, "--delay": 4, "--duration": 5}
@pytest.fixture
def b1_fast_clock(monkeypatch):
    real = ce.pr._subst                                                  # certify.py imports plan_runner under its own module name: patch the copy it calls
    def subst(sb, spec, steps):
        spec = real(sb, spec, steps)
        for c in spec["commands"]:
            a = c["argv"]
            for i, t in enumerate(a):
                if t == "--repeats" and "--burst" in a:
                    a[i + 1] = B1_FAST_REPEATS
                elif t in ("--capture-delay", "--capture-duration"):
                    a[i + 1] = str(B1_FAST_CAPTURE[t])
                elif isinstance(t, str) and t.startswith(("--delay=", "--duration=")):
                    a[i] = f"{t.split('=')[0]}={B1_FAST_CAPTURE[t.split('=')[0]]}"
        return spec
    monkeypatch.setattr(ce.pr, "_subst", subst)
def _b1_lifecycle(sb_for, **extra):
    rec = ce.positive(sb_for("B1", **extra), "B1", B1_PART)
    assert rec["all_steps_zero"] and rec["status"] == "evidence_complete" and rec["release"]["ok"] and rec["processes_left"] == []
    a = ce.b1_analysis(rec["_rr"], B1_PART[:3])
    assert a["ok"] and a["distinct_cell_identities"] == 3
    en = json.loads(rec["_rr"].path("wf2b-b1-enum-s0-l2-upgl", "families.json").read_text())
    assert en["node_level"] is True and en["kernels_total"] > 0
    return rec
def test_b1_lifecycle_part_of_the_graph_finishes_and_each_cell_owns_its_server(sb_for, b1_fast_clock):
    rec = _b1_lifecycle(sb_for, tok_s=ce.STUB["B1"]["tok_s"] * B1_FAST_SPEEDUP)
    assert rec["_rr"].plan["release"]["ok"] is True
@pytest.mark.slow
@pytest.mark.skipif(not os.environ.get("FOXFIRE_B1_REAL_TIME"), reason="opt-in: the plan's real 10-burst, 32 s delay, 10 s capture timing (about 140 s); set FOXFIRE_B1_REAL_TIME=1")
def test_b1_lifecycle_part_of_the_graph_in_the_plans_real_time(sb_for):
    _b1_lifecycle(sb_for)
@pytest.mark.parametrize("gate,step,key", [("A3", "wf2a-g-up-nvfp48k-l1_2", "UP"), ("B1", "wf2b-b1-off-s0-l1-upgl", "UPGL")])
def test_a_stale_server_of_another_identity_is_refused_and_receives_no_request(tmp_path, gate, step, key):
    n = ce.stale_server_negative(tmp_path, gate, step, key)
    assert n["caught"], n


# ---------------------------------------------------------------------------------------------------------------------------------- the recorded certification binds to the frozen identities
def test_recorded_certification_covers_every_frozen_plan_with_its_complete_graph():
    assert CERT.is_file(), "results/wildfire/wildfire2/flightcheck/certification.json is missing: run tests/wildfire/flightcheck/certify.py; a plan without a certified graph is not freezable"
    cert = json.loads(CERT.read_text())
    assert cert["all_ok"] is True and cert["negatives_all_caught"] is True
    assert set(cert["plans"]) == set(IDENT["plans"]), "certification and identities must cover the same five plans"
    for pid, p in cert["plans"].items():
        ident = IDENT["plans"][pid]
        assert p["spec_sha256"] == ident["spec_sha256"], f"{pid}: the certified spec is not the frozen spec: regenerate and recertify"
        assert p["complete_graph"] and p["all_steps_zero"] and p["ok"] and p["steps_run"] == p["steps_in_spec"] == ident["steps"]
        assert p["processes_left"] == [] and p["production_calls"] == [] and p["analysis"]["ok"]
    assert cert["controller_sha256"] == IDENT["controller_sha256"]
    col = cert["plans"]["wf2-a3-repro-config-v2"]["collapse_fixture_run"]
    assert col["ok"] and col["complete_graph"] and col["analysis"]["outcome"] == "interaction" and col["analysis"]["b2_trace"]["authorized"] is False, \
        "the A3 graph with the synthetic configuration-dependent collapse reads an interaction and authorizes nothing"
    names = " | ".join(n["name"] for n in cert["negatives"])
    for must in ("D1-A with no Plan C verdict file", "D1-A with Plan C verdict `stop`", "stale plan directory", "mismatched HOME", "stale server", "ambiguous done-line"):
        assert must in names, must
