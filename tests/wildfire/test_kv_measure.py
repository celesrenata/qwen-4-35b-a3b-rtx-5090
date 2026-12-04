"""kv_measure: log parsing and least-squares fits on synthetic allocation logs, plus the real FL-01 8K lines as a fixture."""
import json
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools"))
import kv_measure as km  # noqa: E402
FX = ROOT / "tests" / "wildfire" / "fixtures" / "fl01_real"
def synth_log(cap, main_pp, main_fix, draft_pp, draft_fix, slots):
    return (f"basalt load: kv cuda0 {main_pp * cap + main_fix} {cap} {main_pp * cap + main_fix}\n"
            f"basalt load: kv draft cuda0 {draft_pp * cap + draft_fix} {cap} {draft_pp * cap + draft_fix}\n"
            f"basalt generate: expert cache {slots} slots, 16.00 GiB of VRAM; policy is\n"
            "basalt verify: window up to 4 tokens, 97.7 MiB of device buffers (100% VRAM resident: zero-doorbell graph)\n")
def synth_gpu(base, peak):
    return "\n".join(json.dumps({"t_s": i, "total_mib": 32607.0, "used_mib": u, "util_pct": 1.0}) for i, u in enumerate([base, base + 10, peak, peak - 5])) + "\n"
def test_real_fl01_lines_parse_to_the_recorded_figures():
    r = km.make_run("fp16", 8192, (FX / "load.stderr").read_text(), (FX / "load.stdout.gpu.jsonl").read_text())
    assert r["main_bytes"] == 254_044_416 and r["main_cells"] == 8192
    assert r["draft_bytes"] == 17_837_472 and r["draft_cells"] == 8192
    assert r["verify_bytes"] == round(97.7 * 2**20) and r["verify_window_tokens"] == 4
    assert r["expert_cache_slots"] == 10240 and r["mtp_weights_mib"] == 279
    assert "warning" not in r
    assert r["footprint_bytes"] == (21496 - 1026) * 2**20 + (max(json.loads(l)["used_mib"] for l in (FX / "load.stdout.gpu.jsonl").read_text().splitlines()) - 21496) * 2**20
    assert r["other_unaccounted_bytes"] == r["footprint_bytes"] - (254_044_416 + 17_837_472 + r["verify_bytes"] + r["expert_cache_bytes"])
def test_single_capacity_is_underdetermined_and_labelled_derived():
    r = km.make_run("fp16", 8192, (FX / "load.stderr").read_text())
    fits = km.fit_runs([r])
    assert fits["fp16"]["main_bytes"]["status"] == "underdetermined" and fits["fp16"]["main_bytes"]["fixed"] is None
    row = [x for x in km.compare_to_model(fits) if x["component"] == "main"][0]
    assert row["label"] == "derived" and row["marginal_measured"] is None
def test_real_8k_implied_fixed_against_model():
    """Subtracting the model's marginal bytes from the real 8K lines leaves the implied fixed cost; it must stay inside the model's granule bound."""
    r = km.make_run("fp16", 8192, (FX / "load.stderr").read_text())
    e = km.model_expectation("fp16")
    assert e["main_marginal"] == 22_020 and e["draft_marginal"] == 2_176
    implied_main = r["main_bytes"] - e["main_marginal"] * 8192
    implied_draft = r["draft_bytes"] - e["draft_marginal"] * 8192
    assert (implied_main, implied_draft) == (73_656_576, 11_680)
    assert e["main_fixed_modelled"] <= implied_main <= e["main_fixed_modelled"] + e["main_fixed_granule_max"]
def test_fit_recovers_exact_fixed_and_marginal_per_format():
    runs = []
    for fmt, (mpp, dpp) in {"fp16": (22_020, 2_176), "nvfp4": (7_300, 704)}.items():
        for cap in (4096, 8192, 16384, 32768, 65536):
            runs.append(km.make_run(fmt, cap, synth_log(cap, mpp, 73_656_576, dpp, 11_680, 10_000 - cap // 100), synth_gpu(1000, 1000 + 21_000)))
    fits = km.fit_runs(runs)
    for fmt, (mpp, dpp) in {"fp16": (22_020, 2_176), "nvfp4": (7_300, 704)}.items():
        m, d = fits[fmt]["main_bytes"], fits[fmt]["draft_bytes"]
        assert m["status"] == "fit" and d["status"] == "fit"
        assert m["marginal"] == pytest.approx(mpp, abs=1e-6) and m["fixed"] == pytest.approx(73_656_576, abs=1e-3)
        assert d["marginal"] == pytest.approx(dpp, abs=1e-6) and d["fixed"] == pytest.approx(11_680, abs=1e-3)
        assert m["max_abs_residual"] < 1e-3 and m["r2"] == pytest.approx(1.0)
        assert fits[fmt]["verify_bytes"]["marginal"] == pytest.approx(0, abs=1e-6)       # verify buffers do not depend on capacity
    assert fits["fp16"]["expert_cache_slots"]["marginal"] < 0                           # KV displaces expert slots
    rows = km.compare_to_model(fits)
    assert all(r["label"] == "measured" and abs(r["marginal_delta_pct"]) < 1e-6 for r in rows)
def test_noise_gives_nonzero_residual_and_two_points_are_exact():
    f = km.fit_linear([1, 2, 3, 4], [10, 21, 29, 41])
    assert f["status"] == "fit" and f["max_abs_residual"] > 0 and 0.99 < f["r2"] < 1
    t = km.fit_linear([1, 2], [3, 5])
    assert t["status"] == "two_point" and (t["fixed"], t["marginal"]) == (1, 2)
def test_capacity_mismatch_is_flagged_and_partial_logs_stay_absent():
    r = km.make_run("fp16", 4096, "basalt load: kv cuda0 10 8192 10\n")
    assert "8192 cells" in r["warning"] and r["draft_bytes"] is None
    assert km.fit_linear([1, 2, 3], [None, None, None])["status"] == "no_data"
def test_cli_reads_fl_step_layout(tmp_path, capsys):
    for fmt, mpp in (("fp16", 22_020), ("nvfp4", 7_300)):
        for cap in (4096, 8192, 16384):
            (tmp_path / f"kv_{fmt}_{cap}.stderr").write_text(synth_log(cap, mpp, 1000, 100, 10, 5))
    out = tmp_path / "o.json"
    assert km.main([str(tmp_path), "--json", str(out)]) == 0
    rep = json.loads(out.read_text())
    assert len(rep["runs"]) == 6 and rep["fits"]["nvfp4"]["main_bytes"]["marginal"] == pytest.approx(7_300)
