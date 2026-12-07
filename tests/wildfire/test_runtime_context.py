"""The canonical runtime context (tools/wildfire/runtime_context.py) shared by the E plan generator (v2), the benchmark runner's paths and the VRAM validator (FOXFIRE FLIGHTCHECK,
directive section 5). The end-to-end run of all five E-A cells through the stub is tests/wildfire/test_flightcheck_regressions.py::test_ea_sweep_of_five_chunks_resolves_every_step_to_its_own_cell."""
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_wildfire2_e as ge  # noqa: E402
import gen_wildfire2_campaign as gwc  # noqa: E402
import runtime_context as rc  # noqa: E402
import vram_measure as vm  # noqa: E402

PLAN, CELL = "wf2-e1a-prefill-32k-v2", "wf2e-32k-c256-upgl"


def test_derived_paths_follow_the_harness_layout():
    c = rc.RuntimeContext("/r", PLAN, CELL)
    assert c.gpu_jsonl == f"/r/{PLAN}/{CELL}.stdout.gpu.jsonl" and c.step_stdout == f"/r/{PLAN}/{CELL}.stdout"
    assert (c.cell_dir, c.home, c.bench_json, c.server_stdout, c.vram_json) == (f"/r/{CELL}", "/r/home", f"/r/{CELL}/bench.json", f"/r/{CELL}/bench.server.stdout", f"/r/{CELL}-vram/vram.json")
    assert rc.stage_plan_id("E-A") == PLAN and rc.stage_plan_id("E-A", "v1") == "wf2-e1a-prefill-32k-v1"


def test_verify_same_cell_refuses_another_plan_another_cell_and_another_root():
    c = rc.RuntimeContext("/r", PLAN, CELL)
    c.verify_same_cell(c.gpu_jsonl, c.bench_json, c.server_stdout, f"/r/{CELL}/anything", "/r/home/.cache/basalt/x/engine.log")
    for bad in (f"/r/wf2-e-prefill-v1/{CELL}.stdout.gpu.jsonl",                       # the WILDFIRE II path: another plan directory
                f"/r/{PLAN}/wf2e-32k-c1024-upgl.stdout.gpu.jsonl",                     # another cell of the same plan
                f"/other/{PLAN}/{CELL}.stdout.gpu.jsonl",                              # another run root
                f"/r/wf2e-32k-c1024-upgl/bench.json"):                                 # another cell directory
        with pytest.raises(rc.ContextError):
            c.verify_same_cell(bad)


def test_engine_log_is_the_one_the_cells_server_named_and_must_lie_below_home(tmp_path):
    c = rc.RuntimeContext(str(tmp_path), PLAN, CELL)
    assert c.engine_log() is None
    pathlib.Path(c.cell_dir).mkdir()
    pathlib.Path(c.server_stdout).write_text(f"[server] engine log: {c.home}/.cache/basalt/abc/engine.log\n")
    assert c.engine_log() == f"{c.home}/.cache/basalt/abc/engine.log"
    c.verify_engine_log(c.engine_log())
    with pytest.raises(rc.ContextError):
        c.verify_engine_log(f"{tmp_path}/{CELL}/home/.cache/basalt/abc/engine.log")     # the WILDFIRE II --home: a directory no step used
    with pytest.raises(rc.ContextError):
        c.verify_engine_log("/elsewhere/.cache/basalt/abc/engine.log")


def samples(n=30, total=32607, base=600, peak=25000):
    return "".join(json.dumps({"t_s": i * 0.5, "used_mib": base if i < 3 else (peak if i < n - 3 else base), "total_mib": total}) + "\n" for i in range(n))


def lay_out(tmp_path, gpu=True, log_in_home=True, name_log=True, peak=25000):
    c = rc.RuntimeContext(str(tmp_path), PLAN, CELL)
    for d in (c.step_dir, c.cell_dir):
        pathlib.Path(d).mkdir(parents=True, exist_ok=True)
    if gpu:
        pathlib.Path(c.gpu_jsonl).write_text(samples(peak=peak))
    log = pathlib.Path(c.home if log_in_home else c.cell_dir + "/home") / ".cache/basalt/abc/engine.log"
    log.parent.mkdir(parents=True)
    log.write_text("12-06 10:00:00 serve: 9000 MiB of VRAM free with everything loaded\n")
    pathlib.Path(c.server_stdout).write_text((f"[server] engine log: {log}\n" if name_log else "") + "[server] ready\n")
    return c


def test_validator_with_the_context_passes_on_its_own_cells_evidence(tmp_path):
    c = lay_out(tmp_path)
    out = tmp_path / "v.json"
    rcode = vm.main(["check", "--run-root", c.runroot, "--plan-id", PLAN, "--cell-id", CELL, "--json", str(out)])
    v = json.loads(out.read_text())
    assert rcode == 0 and v["pass"] and v["gpu_jsonl"] == c.gpu_jsonl and v["engine_log"].startswith(c.home + "/") and v["engine_reported_free_mib"] == 9000
    assert v["min_free_mib"] >= vm.RESERVE_MIB == 1024.0


def test_validator_fails_closed_without_samples_with_a_foreign_log_or_without_a_named_log(tmp_path):
    c = lay_out(tmp_path / "a", gpu=False)
    v = vm.check_context(c.runroot, PLAN, CELL)
    assert not v["pass"] and "the step was not sampled" in v["reasons"][0]
    c = lay_out(tmp_path / "b", log_in_home=False)
    v = vm.check_context(c.runroot, PLAN, CELL)
    assert not v["pass"] and any("not <HOME>/.cache/basalt/<id>/engine.log below the plan's HOME" in x for x in v["reasons"])
    c = lay_out(tmp_path / "c", name_log=False)
    v = vm.check_context(c.runroot, PLAN, CELL)
    assert not v["pass"] and any("does not name an engine log" in x for x in v["reasons"])


def test_the_1024_mib_free_vram_gate_is_preserved(tmp_path):
    c = lay_out(tmp_path, peak=32607 - 1000)
    v = vm.check_context(c.runroot, PLAN, CELL)
    assert not v["pass"] and any("below the 1024 MiB safety reserve" in x for x in v["reasons"])


def test_validator_refuses_mixed_path_sources(tmp_path, capsys):
    for argv in (["check", "--run-root", "/r", "--plan-id", PLAN, "--cell-id", CELL, "--gpu-jsonl", "/x"], ["check", "--run-root", "/r", "--plan-id", PLAN],
                 ["check", "--run-root", "/r", "--plan-id", PLAN, "--cell-id", CELL, "--home", "/h"], ["check"]):
        with pytest.raises(SystemExit) as e:
            vm.main(argv)
        assert e.value.code == 2


def test_v2_generator_derives_every_e_a_path_from_the_context_and_keeps_the_sweep():
    d = ge.doc("v2")
    cells = {c["id"]: c for c in d["cells"]}
    ea = [c for c in d["cells"] if c.get("kind") == "prefill-benchmark" and c["context"] == "32K"]
    assert sorted(c["chunk"] for c in ea) == [256, 1024, 2048, 4096, 8192]
    assert "wf2-e-prefill-v1" not in json.dumps([c for c in d["cells"] if c.get("stage") in ("E-A", "E-B")])
    for b in ea:
        ctx = ge.ctx_of("32K", b["id"])
        assert ctx.plan_id == PLAN and b["plan_id"] == PLAN
        a = b["argv"]
        assert a[a.index("--out") + 1] == ctx.bench_json and a[a.index("--done-log") + 1] == ctx.server_stdout
        v = cells[b["id"] + "-vram"]["argv"]
        assert v[v.index("--run-root") + 1] == rc.RUNROOT_VAR and v[v.index("--plan-id") + 1] == PLAN and v[v.index("--cell-id") + 1] == b["id"]
        assert "--gpu-jsonl" not in v and "--home" not in v
        s = cells[b["id"].replace("-upgl", "-sum")]["argv"]
        assert s[s.index("--bench") + 1] == ctx.bench_json


def test_v2_plan_ids_are_the_ones_the_harness_writes_under():
    defs = {d["gate"]: d for d in gwc.plans_e("v2")}
    assert defs["E-A"]["id"] == PLAN and defs["E-B"]["id"] == "wf2-e1b-prefill-128k-v2"
    v1 = {d["gate"]: d["id"] for d in gwc.plans_e("v1")}
    assert v1["E-A"] == "wf2-e1a-prefill-32k-v1", "the frozen WILDFIRE II plan ids are unchanged"


def test_v1_frozen_data_is_unchanged_and_v2_is_written_separately():
    assert ge.main(["--check"]) == 0, "plan-e-cells.json still describes the frozen WILDFIRE II plan byte for byte"
    assert ge.main(["--check", "--revision", "v2"]) == 0, "plan-e-cells-v2.json is current"
