"""Six-agent pool derivation: arithmetic checked by hand, labels, measured override, document equals the generator."""
import pathlib
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools"))
import kv_pool_derive as kp  # noqa: E402
GIB = 2**30
def test_nvfp4_arithmetic_by_hand():
    r = kp.derive("nvfp4")
    assert r["marginal_bytes_per_position"] == 5760 + 1280 + 576 + 128 == 7744
    assert r["demand_positions"] == 6 * 262_144
    ctx_arrays = 260 * 6 * 262_144
    assert r["fixed_terms"]["session_context_arrays (rope + cell scores, every session at its full context)"]["value"] == ctx_arrays
    free = 32 * GIB - 20.5 * GIB - 1 * GIB - r["fixed_total_bytes"]
    assert r["free_for_pool_bytes"] == free and r["pooled_positions"] == int(free // 7744)
    assert r["pooled_positions"] == 1_200_290 and not r["fits_full_context"]
    assert r["labels"] == ["derived"]
def test_fp16_cannot_fit_and_resident_drafter_costs_more():
    a, b = kp.derive("fp16"), kp.derive("fp16", draft_fully_resident=True)
    assert not a["fits_full_context"] and a["min_weights_gib_for_demand"] < 0
    assert b["pooled_positions"] < a["pooled_positions"]
    assert kp.derive("nvfp4", draft_fully_resident=True)["pooled_positions"] < kp.derive("nvfp4")["pooled_positions"]
def test_measured_fit_replaces_derived_terms_and_is_labelled():
    fit = {"main_bytes": {"status": "fit", "marginal": 7_300.0, "fixed": 73_000_000.0}, "draft_bytes": {"status": "fit", "marginal": 704.0, "fixed": 11_680.0}}
    r = kp.derive("nvfp4", measured=fit)
    assert r["marginal_bytes_per_position"] == 8_004 and "measured" in r["labels"]
    assert not any(k.startswith(("gdn_", "ple_")) for k in r["fixed_terms"])
    under = kp.derive("nvfp4", measured={"main_bytes": {"status": "underdetermined"}})
    assert under["labels"] == ["derived"] and under["marginal_bytes_per_position"] == 7_744
def test_enough_vram_flips_fit():
    assert kp.derive("nvfp4", weights_gib=17.0)["fits_full_context"]
def test_document_is_current():
    text = (ROOT / "docs" / "KV_SIX_AGENT_POOL.md").read_text()
    assert kp.render(kp.build()) in text and text.startswith(kp.HEAD) and "1,200,290" in text
