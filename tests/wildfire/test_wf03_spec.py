"""wf-03 baseline spec: equals the generator output, fixed-length and natural-EOS separated, conditional long contexts guarded, depth flags legal, freezes on CPU."""
import json
import pathlib
import sys

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools"))
import gen_baseline_specs as g  # noqa: E402
import prepare_prompts_v2 as pv2  # noqa: E402
from quantize import executor as xe  # noqa: E402

SPEC = ROOT / "recipes" / "foxfire" / "wildfire" / "wf-03-baseline-unprofiled.yaml"


def cmds():
    return {c["id"]: c for c in yaml.safe_load(SPEC.read_text())["commands"]}


def engine_argv(c):
    a = c["argv"]
    return a[a.index("--", a.index("--step")) + 1:]


def test_committed_spec_equals_generated():
    assert yaml.safe_load(SPEC.read_text()) == yaml.safe_load(yaml.safe_dump(g.build()))
    assert json.loads((ROOT / "results/wildfire/wf03_precheck.json").read_text()) == json.loads(json.dumps(g.static_precheck()))


def test_fixed_length_has_no_eos_ids_and_natural_has_them():
    for name, c in cmds().items():
        if name == "version":
            continue
        e = engine_argv(c)
        if name.startswith(("fixed_", "depth_")):
            assert "--eos-ids" not in e, name
        if name.startswith("natural_"):
            assert e[e.index("--eos-ids") + 1] == "248046,248044"


def test_every_context_and_workload_is_present():
    c = cmds()
    for label in pv2.CONTEXTS:
        assert f"fixed_coding_{label}" in c
    for w in ("coding", "reasoning", "structured", "tool_call"):
        assert f"natural_{w}_1K" in c and f"natural_{w}_8K" in c


def test_long_contexts_are_guarded_and_calibrated_on_the_32k_step():
    c = cmds()
    order = list(c)
    for label, ctx in (("128K", 131072), ("256K", 262144)):
        a = c[f"fixed_coding_{label}"]["argv"]
        assert a[a.index("--guard-context") + 1] == str(ctx)
        assert a[a.index("--guard-calib-gpu-jsonl") + 1].endswith("/fixed_coding_32K.stdout.gpu.jsonl")
        assert order.index(f"fixed_coding_{label}") > order.index("fixed_coding_32K")
    for name, cc in c.items():
        if name not in ("fixed_coding_128K", "fixed_coding_256K"):
            assert "--guard-context" not in cc["argv"]


def test_cold_start_names_only_the_pack_and_warm_is_default():
    c = cmds()
    a = c["cold_load_1K"]["argv"]
    assert a[a.index("--cold") + 1] == "${FOXFIRE_PACK}" and "--cold" not in c["warm_load_1K"]["argv"]


def test_depth_steps_use_only_spec_values_the_engine_accepts_and_prompt_lookup_widening_cap():
    for name, c in cmds().items():
        if name.startswith("depth_"):
            e = engine_argv(c)
            spec = int(e[e.index("--spec") + 1])
            assert 2 <= spec <= 8                                   # generate mode refuses < 2 (load/model.cpp:67); lookup widening caps at kVerifySegMaxT = 8
    c = cmds()
    assert {n for n in c if n.startswith("depth_coding_8K_spec") and not n.endswith("nolookup")} == {f"depth_coding_8K_spec{s}" for s in (2, 3, 4, 6, 8)}
    e = engine_argv(c["depth_coding_8K_spec4_nolookup"])
    assert "--suffix-draft" not in engine_argv(c["depth_coding_8K_spec2"]) and e[e.index("--suffix-draft") + 1] == "0"


def test_every_engine_step_runs_through_the_harness_with_a_prompt_file_that_exists():
    for name, c in cmds().items():
        if name == "version":
            continue
        assert c["argv"][1:3] == ["tools/wildfire/baseline_harness.py", "run"]
        ids = pathlib.Path(ROOT / engine_argv(c)[engine_argv(c).index("--tokens-file") + 1])
        assert ids.is_file(), ids


def test_prompt_files_fit_their_context_and_match_the_index():
    idx = json.loads((ROOT / "results/wildfire/prompts_v2.json").read_text())["prompts"]
    for name, meta in idx.items():
        ids = (ROOT / "results/wildfire/ids" / f"{name}.txt").read_text().strip().split(",")
        assert len(ids) == meta["n_tokens"] <= meta["target_tokens"] < meta["max_context"]
        assert meta["n_tokens"] > 0.95 * meta["target_tokens"] or meta["max_context"] == 1024
    assert len(idx) == sum(len(v) for v in pv2.MATRIX.values())


def test_spec_freezes_on_cpu_without_a_gpu(monkeypatch, tmp_path):
    env = {"FOXFIRE_ENGINE_BIN": "/nix/store/x-basalt/bin/basalt", "FOXFIRE_ENGINE_ROOT": "/nix/store/x-basalt", "FOXFIRE_CLOSURE_MANIFEST": "/tmp/closure.txt",
           "FOXFIRE_PACK": "/var/lib/foxfire/packs/p.basalt", "FOXFIRE_PY": "/nix/store/x-py/bin/python3", "FOXFIRE_RUN_ROOT": str(tmp_path / "run")}
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    plan = xe.freeze(yaml.safe_load(SPEC.read_text()), hash_inputs=False)
    assert plan.experiment_id == "wf-03-baseline-unprofiled" and len(plan.plan_sha256) == 64
    assert any(c["id"] == "fixed_coding_256K" for c in plan.body["commands"])
