"""The generated CUDA 13.3 vs 13.5 A/B spec (ABBA, fresh process per arm, one variable differs) and its id-identity checker."""
import pathlib
import sys
import yaml
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_wf06_spec as g  # noqa: E402
import ab_compare as ab  # noqa: E402
SPEC = ROOT / "recipes" / "foxfire" / "wildfire" / "wf-06-cuda133-vs-135.yaml"
def test_committed_spec_equals_generated():
    assert yaml.safe_load(SPEC.read_text()) == yaml.safe_load(yaml.safe_dump(g.build()))
def test_abba_order_and_only_the_binary_differs():
    cmds = {c["id"]: c for c in yaml.safe_load(SPEC.read_text())["commands"]}
    order = [c for c in cmds if c.startswith("greedy_")]
    assert order == ["greedy_A1", "greedy_B1", "greedy_B2", "greedy_A2"]
    def tail(c):
        a = c["argv"]
        return a[a.index("--") + 1:]
    base = tail(cmds["greedy_A1"])
    for k in order:
        t = tail(cmds[k])
        assert t[0] == ("${FOXFIRE_ENGINE_BIN}" if k[7] == "A" else "${FOXFIRE_ENGINE_BIN_135}")
        assert t[1:] == base[1:]                              # same pack, ids, profile, flags
        assert cmds[k]["env"] == cmds["greedy_A1"]["env"]
def test_flags_are_fl01s():
    fl01 = yaml.safe_load((ROOT / "recipes/foxfire/firstlight/fl-01-load-greedy.yaml").read_text())
    ref = next(c for c in fl01["commands"] if c["id"] == "greedy_run_1")
    ab_cmd = next(c for c in yaml.safe_load(SPEC.read_text())["commands"] if c["id"] == "greedy_A1")
    tail = lambda c: c["argv"][c["argv"].index("--") + 1:]
    assert tail(ref) == tail(ab_cmd)
def test_variables_declared():
    v = yaml.safe_load(SPEC.read_text())["variables"]
    assert {"FOXFIRE_ENGINE_BIN", "FOXFIRE_ENGINE_BIN_135", "FOXFIRE_ENGINE_ROOT_135", "FOXFIRE_CLOSURE_MANIFEST_135"} <= set(v)
def _out(ids, tok_s, ttft):
    return f"prompt  : 1 2\noutput  : {' '.join(map(str, ids))}\ndecode                   {len(ids)} tokens in 200.0 ms  ->  {tok_s} tok/s\nprefill                  32 tokens in 500.0 ms  ->  60.0 tok/s  (time to first token {ttft} ms)\n"
def test_ab_compare_identity_and_means():
    t = {"A1": _out([5, 6, 7], 250.0, 3000.0), "B1": _out([5, 6, 7], 260.0, 2900.0), "B2": _out([5, 6, 7], 270.0, 2800.0), "A2": _out([5, 6, 7], 254.0, 3100.0)}
    r = ab.evaluate(t)
    assert r["identical_ids"] and r["arms"]["A"]["decode_tok_s"]["mean"] == 252.0 and r["arms"]["B"]["decode_tok_s"]["mean"] == 265.0
    assert abs(r["decode_ratio_B_over_A"] - 265.0 / 252.0) < 1e-12
def test_ab_compare_reports_first_divergence():
    t = {"A1": _out([5, 6, 7], 250.0, 1.0), "B1": _out([5, 9, 7], 250.0, 1.0), "B2": _out([5, 6, 7], 250.0, 1.0), "A2": _out([5, 6, 7], 250.0, 1.0)}
    r = ab.evaluate(t)
    assert not r["identical_ids"] and r["first_difference"] == {"run": "B1", "position": 1}
