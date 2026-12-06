"""The recorded UPGL engine identity is internally consistent and the frozen things did not move."""
import hashlib
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[2]
G = ROOT / "results/wildfire/gridlock"
IDENT = json.loads((G / "engine-upgl-identity.json").read_text())


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def test_identity_fields_and_files():
    assert IDENT["engine_key"] == "UPGL" and IDENT["series"] == "patches/basalt/series.upstream-gridlock"
    assert re.fullmatch(r"/nix/store/[0-9a-z]{32}-basalt-qwen4-upstream-gridlock-0\.6\.2", IDENT["store_path"])
    assert re.fullmatch(r"[0-9a-f]{64}", IDENT["bin_sha256"]) and IDENT["bin_sha256"] != json.loads((ROOT / "results/wildfire/firebreak/identities.json").read_text())["engines"]["UPDF"]["bin_sha256"]
    assert sha(ROOT / IDENT["closure_manifest"]) == IDENT["closure_manifest_sha256"]
    assert sha(ROOT / IDENT["sm_120"]["list"]) == IDENT["sm_120"]["list_sha256"]
    assert sha(ROOT / IDENT["cpu_tests"]["log"]) == IDENT["cpu_tests"]["log_sha256"]
    assert IDENT["cpu_tests"]["build_exit"] == 0 and "106" in IDENT["cpu_tests"]["ctest"]
    assert len((ROOT / IDENT["closure_manifest"]).read_text().splitlines()) == IDENT["closure_paths"]


def test_cubins_of_updf_are_all_present_unchanged():
    def hashes(p):
        return [l.split()[0] for l in pathlib.Path(p).read_text().splitlines() if len(l.split()) == 2 and l.split()[1].endswith(".cubin")]
    from collections import Counter
    u, g = Counter(hashes(ROOT / "results/wildfire/firebreak/updf-cubin-sha256.txt")), Counter(hashes(ROOT / IDENT["sm_120"]["list"]))
    assert not (u - g), "an UPDF cubin changed"
    assert list((g - u).elements()) == [IDENT["sm_120"]["new_cubin"]["sha256"]]
    assert sum(u.values()) == IDENT["sm_120"]["updf_cubins"] == IDENT["sm_120"]["updf_cubins_byte_identical_in_upgl"]


def test_existing_derivations_and_engines_unchanged():
    d = json.loads((G / "drv-identities.json").read_text())
    assert d["unchanged"] is True and not d["changed"] and not d["missing"]
    assert sorted(d["added"]) == ["basalt-upstream-gridlock", "basalt-upstream-gridlock-cpu-tests"]
    assert d["added"]["basalt-upstream-gridlock"] == IDENT["drv"]
    old = json.loads((ROOT / "results/wildfire/firebreak/identities.json").read_text())["engines"]
    for k, v in IDENT["existing_identities_unchanged"].items():
        assert old[k]["bin_sha256"] == v["bin_sha256"]
    assert old["A"]["bin_sha256"].startswith("2a4a5a79") and old["UP"]["bin_sha256"].startswith("91d60ed1") and old["UPDF"]["bin_sha256"].startswith("1aa0d213") and old["UPDIAG"]["bin_sha256"].startswith("3c730a72")


def test_series_flake_and_frozen_files():
    series = [l.split()[0] for l in (ROOT / "patches/basalt/series.upstream-gridlock").read_text().splitlines() if l.strip() and not l.startswith("#")]
    dflash2 = [l.split()[0] for l in (ROOT / "patches/basalt/series.upstream-dflash2").read_text().splitlines() if l.strip() and not l.startswith("#")]
    assert series[:len(dflash2)] == dflash2 and [s[:4] for s in series[len(dflash2):]] == ["0015", "0016", "0017", "0018"]
    assert all((ROOT / "patches/basalt" / s).is_file() for s in series)
    flake = (ROOT / "flake.nix").read_text()
    assert "basalt-upstream-gridlock = engineUpstreamGridlock;" in flake and "basalt-upstream-gridlock-cpu-tests = engineUpstreamGridlockCpuTests;" in flake
    assert sha(ROOT / "tools/wildfire/campaign.py").startswith("d37f3add") and sha(ROOT / "tools/deploy/qwen4-campaign.sh").startswith("df6313e7")
    for p in ("0004", "0012", "0013", "0014"):   # the earlier patches are not edited
        assert (next((ROOT / "patches/basalt").glob(p + "-*"))).is_file()
