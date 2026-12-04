"""The generated FP4 dispatch spec: deterministic, policy variable only on the fp4_16 steps, prompt slices one token longer than the chunk."""
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_wf07_spec as g  # noqa: E402

SPEC = ROOT / "recipes" / "foxfire" / "wildfire" / "wf-07-fp4-dispatch-candidate.yaml"


def test_committed_spec_equals_generated():
    assert yaml.safe_load(SPEC.read_text()) == yaml.safe_load(yaml.safe_dump(g.build()))


def test_policy_variable_only_on_fp4_16_steps():
    cmds = yaml.safe_load(SPEC.read_text())["commands"]
    steps = [c for c in cmds if c["id"].startswith("prefill_")]
    assert len(steps) == 2 * len(g.LENGTHS)
    for c in steps:
        assert (g.ENVVAR in c["env"]) == c["id"].endswith("fp4_16")
        n = int(c["id"].split("_")[1])
        assert ["--prefill", str(n)] == c["argv"][c["argv"].index("--prefill"):c["argv"].index("--prefill") + 2]
        ids = (ROOT / g.IDS / f"ramp_{n}.txt").read_text().strip().split(",")
        assert len(ids) == n + 1


def test_microbench_spec_lists_the_three_kernels_and_m_sweep():
    import json
    j = json.loads((ROOT / "tools" / "wildfire" / "fp4_microbench_spec.json").read_text())
    assert j["m_sweep"] == [1, 2, 4, 8, 16, 32, 64, 128]
    assert [k["name"] for k in j["kernels"]] == ["dp4a", "bf16_window", "block_scaled_fp4"]
