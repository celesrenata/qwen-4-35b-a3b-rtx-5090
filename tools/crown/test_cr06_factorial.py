"""cr06_factorial.py on synthetic cells: all pass, KV-only failure, dense-only, interaction, non-deterministic repeat, retrieval contrasts."""
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr06_factorial as F
def cells(failing, flaky=()):
    return {c: ([True, False] if c in flaky else [c in failing] * 2) for c in F.CELLS}
def test_all_pass():
    assert F.attribute(cells(set()))[0] == "none"
def test_kv_only_failure():
    v, d = F.attribute(cells({("R0", "int8"), ("dense", "int8")}))
    assert v == "KV" and d["main_effect_kv"] == 1 and d["interaction"] == 0
def test_dense_only_failure():
    assert F.attribute(cells({("dense", "nvfp4"), ("dense", "int8")}))[0] == "dense"
def test_interaction():
    v, d = F.attribute(cells({("dense", "int8")}))
    assert v == "interaction" and d["interaction"] == 1
def test_all_cells_fail_is_not_attributed_to_a_factor():
    assert F.attribute(cells(set(F.CELLS)))[0] == "all cells"
def test_nondeterministic_repeat_is_noise():
    assert F.attribute(cells({("dense", "int8")}, flaky={("R0", "nvfp4")}))[0] == "noise"
def slots(n, bad):
    return {("a", i, "p"): i not in bad for i in range(n)}
def runs(r0nv, r0i, dnv, di, rep=True):
    r = {("R0", "nvfp4"): [r0nv], ("R0", "int8"): [r0i], ("dense", "nvfp4"): [dnv], ("dense", "int8"): [di]}
    if rep:
        r[("R0", "nvfp4")].append(dict(r0nv)); r[("dense", "int8")].append(dict(di))
    return r
def test_retrieval_kv_effect():
    base = slots(300, set()); bad = slots(300, set(range(30)))
    r = F.attribute_retrieval(runs(base, bad, base, bad))
    assert r["verdict"] == "KV" and r["main_effect_int8_ok_slots"] == -30
def test_retrieval_noise_when_equal_or_repeat_differs():
    base = slots(300, set())
    assert F.attribute_retrieval(runs(base, base, base, base))["verdict"].startswith("noise")
    d = slots(300, {1}); rr = runs(base, base, base, base); rr[("dense", "int8")][1] = d
    assert F.attribute_retrieval(rr)["verdict"].startswith("noise (a repeat")
def test_mcnemar_exact():
    assert F.mcnemar_two_sided(0, 0) == 1.0 and abs(F.mcnemar_two_sided(0, 10) - 2 / 1024) < 1e-12
