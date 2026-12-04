"""X-RAY specs: committed files equal the generator output, profiler spliced before the engine, stage 2 is an unfrozen template, staging manifest consistent."""
import json
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire" / "nsight"))
import gen_wf05_08_specs as g  # noqa: E402
import metrics  # noqa: E402
import stage  # noqa: E402
D = ROOT / "recipes" / "foxfire" / "wildfire"
def load(eid):
    return yaml.safe_load((D / f"{eid}.yaml").read_text())
def test_committed_specs_equal_generated():
    assert load(g.NSYS_ID) == yaml.safe_load(yaml.safe_dump(g.build_stage1()))
    assert load(g.NCU_ID) == yaml.safe_load(yaml.safe_dump(g.build_stage2()))
def test_stage1_profiler_precedes_control_engine_and_is_bounded():
    cmds = {c["id"]: c for c in load(g.NSYS_ID)["commands"]}
    for k in ("nsys_prefill_1024", "nsys_decode_spec2", "nsys_decode_spec0", "nsys_decode_spec2_graphmode"):
        a = cmds[k]["argv"]
        t = a[a.index("--") + 1:]
        assert t[0] == "${FOXFIRE_NSYS_BIN}" and t[1] == "profile"
        assert any(x.startswith("--duration=") for x in t) and "--export=sqlite" in t
        assert t.index("${FOXFIRE_ENGINE_BIN}") > t.index("--", 1)
    assert "--cuda-graph-trace=node" in cmds["nsys_decode_spec2"]["argv"] and "--cuda-graph-trace=graph" in cmds["nsys_decode_spec2_graphmode"]["argv"]
    assert "${FOXFIRE_NSYS_BIN}" not in cmds["control_decode_spec2_unprofiled"]["argv"]
def test_stage2_is_unfrozen_template_with_bounded_kernel_replay():
    spec = load(g.NCU_ID)
    assert spec["template"]["frozen"] is False and "FOXFIRE_NCU_KERNEL_REGEX" in spec["variables"]
    for c in spec["commands"][1:]:
        a = c["argv"]
        assert a[a.index("--replay-mode") + 1] == "kernel" and "application" not in a
        assert "--launch-count" in a and "--launch-skip" in a and "${FOXFIRE_NCU_KERNEL_REGEX}" in a
        assert a[a.index("--clock-control") + 1] == "none"
        assert a[a.index("--metrics") + 1] == ",".join(metrics.all_metrics())
def test_stage_manifest_matches_lock_and_hashes():
    m = json.loads((ROOT / "results/wildfire/nsight/stage-manifest.json").read_text())
    assert m["nsight_systems"]["package_version"] == "2026.1.3.425" and m["nsight_compute"]["package_version"] == "2026.2.1.5"
    assert (ROOT / "pins/nsight.lock").read_text() == stage.lock_text(m)
    assert len(m["closure"]["closure_sha256"]) == 64
    assert "cuda13.3" in m["nsight_systems"]["out"] and "cuda13.3" in m["nsight_compute"]["out"]
def test_stage_record_is_deterministic_and_checks_paths():
    info = {"/nix/store/a-c": {"narHash": "sha256-x", "narSize": 1}, "/nix/store/b-s-1": {"narHash": "sha256-y", "narSize": 2}, "/nix/store/c-n-2": {"narHash": "sha256-z", "narSize": 3}}
    m = stage.record(info, "/nix/store/a-c", "/nix/store/b-s-1", "/nix/store/c-n-2", ("v1", "v2"))
    assert m == stage.record(dict(reversed(list(info.items()))), "/nix/store/a-c", "/nix/store/b-s-1", "/nix/store/c-n-2", ("v1", "v2"))
    assert m["closure"]["paths"] == 3 and stage.verify(m, False)       # paths absent on this host: reported, not raised
