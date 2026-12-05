"""FIREBREAK UPDF candidate bookkeeping: the series, the flake outputs, that no existing derivation moved, and the recorded identity."""
import json
import pathlib
import re
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[2]
FB = ROOT / "results" / "wildfire" / "firebreak"
PATCHES = ROOT / "patches" / "basalt"


def series_files(name):
    out = []
    for line in (PATCHES / name).read_text().splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line.split()[0])
    return out


def test_series_upstream_dflash2_is_series_upstream_plus_the_three_patches_in_order():
    assert series_files("series.upstream") == ["0004-qwen4exp-spectre-counters.patch"]
    assert series_files("series.upstream-dflash2") == [
        "0004-qwen4exp-spectre-counters.patch", "0012-qwen4exp-dflash2-loaded-representation.patch", "0013-qwen4exp-proposal-log.patch",
        "0014-qwen4exp-dflash2-feature-dump.patch"]
    for f in series_files("series.upstream-dflash2"):
        assert (PATCHES / f).is_file(), f


def test_existing_series_files_are_unchanged_since_the_base_commit():
    r = subprocess.run(["git", "-C", str(ROOT), "diff", "--stat", "25d361b", "--", "patches/basalt/series", "patches/basalt/series.upstream",
                        "patches/basalt/series.upstream-diag", "patches/basalt/0004-qwen4exp-spectre-counters.patch",
                        "patches/basalt/0011-qwen4exp-diag-disable-fused.patch"], capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.strip() == "", r.stdout


def test_flake_adds_the_two_outputs_with_fast_jobs_and_changes_nothing_else():
    text = (ROOT / "flake.nix").read_text()
    assert re.search(r'engineUpstreamDflash2 = mk \{ src = upstreamSrc; patches = seriesPatches \./patches/basalt/series\.upstream-dflash2; '
                     r'pname = "basalt-qwen4-upstream-dflash2"; jobs = fastJobs; \};', text)
    assert 'basalt-upstream-dflash2 = engineUpstreamDflash2;' in text and 'basalt-upstream-dflash2-cpu-tests = engineUpstreamDflash2CpuTests;' in text
    r = subprocess.run(["git", "-C", str(ROOT), "diff", "25d361b", "--", "flake.nix"], capture_output=True, text=True)
    removed = [l for l in r.stdout.splitlines() if l.startswith("-") and not l.startswith("---")]
    assert removed == [], "the flake edit must be additions only"


def test_existing_derivations_did_not_move():
    d = json.loads((FB / "drv-identities.json").read_text())
    assert d["unchanged"] is True and d["existing_count"] == 26
    assert all(d["new"][k] == v for k, v in d["base"].items())
    assert set(d["added"]) == {"basalt-upstream-dflash2", "basalt-upstream-dflash2-cpu-tests"}


def test_recorded_updf_identity_when_built():
    p = FB / "identities.json"
    if not p.is_file():
        return
    i = json.loads(p.read_text())
    e = i["engines"]["UPDF"]
    assert re.fullmatch(r"/nix/store/[0-9a-z]{32}-basalt-qwen4-upstream-dflash2-0\.6\.2", e["store_path"])
    assert re.fullmatch(r"[0-9a-f]{64}", e["bin_sha256"]) and e["nar_hash"].startswith("sha256-")
    assert e["base"] == "bd2629131020bb88677af5a065a3d0046126d9ba" and e["series"] == "patches/basalt/series.upstream-dflash2"
    assert e["drv"] == json.loads((FB / "drv-identities.json").read_text())["added"]["basalt-upstream-dflash2"]
    assert i["packs"]["R0"]["sha256"] == "6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa"
    assert i["packs"]["R0D"]["sha256"] == "7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141"
    assert "R0D2" not in i["packs"] and i["new_pack_needed"] is False
