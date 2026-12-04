"""wf-01-fl04-v2: committed spec equals the generator, covers the capacity x format grid, forced-rejection steps differ only in the flags, freezes on CPU."""
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools"))
import gen_wf01_spec as g  # noqa: E402
from quantize import executor as xe  # noqa: E402
SPEC = ROOT / "recipes" / "foxfire" / "wildfire" / "wf-01-fl04-v2.yaml"
def cmds():
    return {c["id"]: c for c in yaml.safe_load(SPEC.read_text())["commands"]}
def engine(c):
    a = c["argv"]
    return a[a.index("--", a.index("--step")) + 1:]
def flag(e, name):
    return e[e.index(name) + 1]
def test_committed_spec_equals_generated_and_is_a_new_identity():
    s = yaml.safe_load(SPEC.read_text())
    assert s == yaml.safe_load(yaml.safe_dump(g.build())) and s["id"] == "wf-01-fl04-v2" and s["authorization_step"] == "gpu:wf-01-fl04-v2"
    assert s["id"] != "fl-04-kv-allocation-rollback"
def test_capacity_format_grid():
    c = cmds()
    for cap in (4096, 8192, 16384, 32768, 65536):
        for fmt in ("fp16", "nvfp4"):
            e = engine(c[f"kv_{fmt}_{cap}"])
            assert flag(e, "--max-context") == str(cap) and flag(e, "--kv") == fmt and flag(e, "--max-new") == "1"
            assert flag(e, "--tokens-file").endswith("greedy_short.txt")
def test_rollback_steps_differ_only_in_speculation_flags():
    c = cmds()
    off, on, f3, f1, rr = (engine(c[n]) for n in ("rb_off", "rb_on", "rb_forced_3", "rb_forced_1", "rb_rerun"))
    assert flag(off, "--spec") == "0" and "--spec-corrupt" not in off and "--spec-corrupt" not in on
    assert flag(f3, "--spec-corrupt") == "3" and flag(f1, "--spec-corrupt") == "1" and f3 == rr
    for e in (off, on, f3, f1):
        assert flag(e, "--kv") == "nvfp4" and flag(e, "--max-context") == "32768" and flag(e, "--greedy") is not None and flag(e, "--max-new") == "64"
    strip = lambda e: [x for i, x in enumerate(e) if x not in ("--spec-corrupt",) and (i == 0 or e[i - 1] not in ("--spec", "--spec-corrupt"))]
    assert strip(off) == strip(on) == strip(f3) == strip(f1)
def test_first_light_spec_is_untouched_and_ids_exist():
    fl = ROOT / "recipes" / "foxfire" / "firstlight" / "fl-04-kv-allocation-rollback.yaml"
    assert yaml.safe_load(fl.read_text())["id"] == "fl-04-kv-allocation-rollback"
    for p in (g.KV_PROMPT, g.RB_PROMPT):
        assert (ROOT / p).exists()
def test_spec_freezes_on_cpu_without_a_gpu(monkeypatch, tmp_path):
    env = {"FOXFIRE_ENGINE_BIN": "/nix/store/x-basalt/bin/basalt", "FOXFIRE_ENGINE_ROOT": "/nix/store/x-basalt", "FOXFIRE_CLOSURE_MANIFEST": "/tmp/closure.txt",
           "FOXFIRE_PACK": "/var/lib/foxfire/packs/p.basalt", "FOXFIRE_PY": "/nix/store/x-py/bin/python3", "FOXFIRE_RUN_ROOT": str(tmp_path / "run")}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    plan = xe.freeze(yaml.safe_load(SPEC.read_text()), hash_inputs=False)
    assert plan.experiment_id == "wf-01-fl04-v2" and len(plan.plan_sha256) == 64
    assert len([c for c in plan.body["commands"] if c["id"].startswith(("kv_", "rb_"))]) == 15
