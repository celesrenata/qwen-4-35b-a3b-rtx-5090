"""FOXFIRE corrected DFlash2 cells (gen_dflash2_cells_g.py): isolated HOME, serve-mode evidence, --no-pool, the NVFP4 arm, UP versus UPDF, diagnostic-only capture."""
import pathlib
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_campaign_f as gcf  # noqa: E402
import gen_dflash2_cells_g as gg  # noqa: E402
CELLS = gg.cells()
BY = {c["id"]: c for c in CELLS}
def test_cells_validate_and_pass_the_cli_conformance_tables():
    assert gg.validate(CELLS) == []
def test_ids_do_not_collide_with_the_frozen_campaign_f_cells():
    assert not set(BY) & set(gcf.CELLS)
    assert all(c["id"].startswith("g0") for c in CELLS)
def test_campaign_f_cells_are_untouched():
    f02 = gcf.CELLS["f02-dump-short-updf"]
    assert "--no-capture" in f02["argv"] and "--no-pool" not in f02["argv"]       # the frozen defect stays as history
    assert "HOME" not in (gcf.CELLS["f01-bf16-updf"].get("env") or {})
def test_no_capture_always_comes_with_no_pool():
    n = 0
    for c in CELLS:
        if "--no-capture" in c["argv"]:
            n += 1
            assert "--no-pool" in c["argv"], c["id"]
    assert n == 3
def test_every_dflash2_server_cell_has_its_own_home_proposal_log_and_explicit_precision():
    servers = [c for c in CELLS if gg._is_dflash2_server(c)]
    assert {c["id"] for c in servers} == {"g01-bf16-updf", "g01-nvfp4-updf", "g02-dump-short-updf", "g02-dump-8k-updf", "g02-dump-8k-chunk1024-updf"}
    for c in servers:
        assert c["env"]["HOME"] == "${RUN}/home" and c["isolated_home"].endswith(f"/{c['id']}/home")
        assert c["env"]["BASALT_QWEN4_PROPOSAL_LOG"].endswith(f"/{c['id']}/proposals.jsonl")
        assert gcf.rc.requested_in_argv(c["argv"]) in ("bf16", "nvfp4")
        if c["kind"] == "feature-capture":
            assert "--suffix-draft" in c["argv"]          # lookup off: every proposal is the drafter's (the loader arms keep Campaign F's lookup-on flags; serve-check counts dflash2 windows only)
def test_the_nvfp4_arm_and_the_up_updf_equality_pair_exist():
    assert gcf.rc.requested_in_argv(BY["g01-nvfp4-updf"]["argv"]) == "nvfp4"
    assert "--want" in BY["g01-nvfp4-updf-repr"]["argv"] and BY["g01-nvfp4-updf-repr"]["argv"][BY["g01-nvfp4-updf-repr"]["argv"].index("--want") + 1] == "nvfp4"
    assert BY["g01-eq-up"]["engine_key"] == "UP" and BY["g01-eq-updf"]["engine_key"] == "UPDF"
    assert "g01-eq-up" in " ".join(BY["g01-eq-compare"]["argv"]) and "g01-eq-updf" in " ".join(BY["g01-eq-compare"]["argv"])
def test_checks_read_the_engine_log_of_the_cell_not_stdout_stderr():
    for c in CELLS:
        if c["id"].endswith("-repr"):
            a = c["argv"]
            assert a[2] == "serve-check" and "--stderr" not in a and "--also" not in a
            sid = c["id"][:-5]
            assert a[a.index("--home") + 1].endswith(f"/{sid}/home") and a[a.index("--provenance") + 1].endswith(f"/{sid}-prov/prov.json")
            assert a[a.index("--proposals") + 1].endswith(f"/{sid}/proposals.jsonl") and "--seal" in a
def test_provenance_cell_runs_before_its_server_and_the_check_after():
    ids = [c["id"] for c in CELLS]
    for sid in ("g01-bf16-updf", "g01-nvfp4-updf", "g02-dump-short-updf", "g02-dump-8k-updf", "g02-dump-8k-chunk1024-updf"):
        assert ids.index(sid + "-prov") < ids.index(sid) < ids.index(sid + "-repr")
    prov = BY["g01-bf16-updf-prov"]["argv"]
    assert prov[prov.index("--expected-sha256") + 1] == gcf.IDENT["engines"]["UPDF"]["bin_sha256"] and prov[prov.index("--prompt-tokens") + 1] == "84"
def test_capture_cells_are_diagnostic_only_and_never_compared_with_the_captured_path():
    cap = [c for c in CELLS if c["kind"] == "feature-capture"]
    assert len(cap) == 3
    for c in cap:
        assert c["diagnostic_only"] is True and "captured production-style path" in c["never_compare_with"]
        assert c["numerics_changed_by"] and c["env"]["BASALT_QWEN4_DFLASH2_DUMP"].endswith("/dump")
        assert f"{gg.RUN}/{c['id']}/dump" in [m for m in c["mkdirs"]]
    assert not any(c.get("diagnostic_only") for c in CELLS if c["kind"] != "feature-capture")
def test_preserves_the_campaign_f_bf16_loader_result_as_an_assertion():
    text = " ".join(BY["g01-bf16-updf-repr"]["assertions"])
    assert "requested=bf16 loaded=bf16 big=bf16 small=bf16" in text and "dispatch big=bf16" in text and "verifier consumed" in text
