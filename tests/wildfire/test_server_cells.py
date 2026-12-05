"""server-cells.json: drift, validation through o2_cells, gate-cell coverage, request counts against the stub, and the GHOSTWIRE mixed-residency
source checks (D2H guarded by n_cpu > 0 in patch 0005 on a scratch extract; the residency flag read from the flag parsers)."""
import json
import pathlib
import re
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tests" / "wildfire"))
import gen_server_cells as g  # noqa: E402
import o2_cells as oc  # noqa: E402
import stub_server as ss  # noqa: E402
from server_regress.runner import main as regress  # noqa: E402
from server_regress.scenarios import SCENARIOS  # noqa: E402

CELLS = json.loads(g.OUT.read_text())["cells"]
BY_ID = {c["id"]: c for c in CELLS}
GATE_IDS = [c["id"] for c in json.loads((ROOT / "results/wildfire/upstream/gate-cells.json").read_text())["cells"]]
COMMON = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--git-common-dir"], capture_output=True, text=True).stdout.strip()
MAIN = (ROOT / COMMON).resolve().parent if COMMON else ROOT
CONTROL_SRC = [p for p in (ROOT / "third_party/basalt", MAIN / "third_party/basalt") if (p / "src").exists()]


def test_server_cells_are_current():
    assert g.main(["--check"]) == 0, "results/wildfire/overdrive2/server-cells.json drifted: run tools/wildfire/gen_server_cells.py"


def test_server_cells_validate_through_o2_cells():
    assert oc.validate_all(CELLS, oc.known_engines()) == []
    assert any(c["id"] == "ghostwire-mixed-residency" for c in oc.load_all())


def test_all_nine_gate_cells_and_ghostwire_are_present():
    assert len(GATE_IDS) == 9
    for gid in GATE_IDS + ["ghostwire-mixed-residency", "reused-slot-ple-1349"]:
        assert gid in BY_ID, gid
    assert BY_ID["ghostwire-mixed-residency"]["engine_key"] == "GW"


def test_every_serve_cell_names_a_scenario_and_an_existing_reference():
    for c in CELLS:
        if c.get("scenario"):
            assert c["scenario"] in SCENARIOS and BY_ID[c["reference_cell"]]["kind"] == "server-reference", c["id"]
            assert BY_ID[c["reference_cell"]]["engine_key"] in (c["engine_key"], "A"), c["id"]
            assert "--reference" in c["argv"] and "--" in c["argv"]
        assert c["evidence_class"] in oc.EVIDENCE_CLASSES and c["controls"]


def test_a_reference_has_the_same_engine_as_its_run_except_the_ghostwire_pair():
    for c in CELLS:
        if c.get("reference_cell"):
            ref = BY_ID[c["reference_cell"]]
            assert ref["engine_key"] == c["engine_key"] or c["id"] == "ghostwire-mixed-residency"


def test_request_counts_and_unique_reference_requests_match_the_stub(tmp_path):
    st = ss.Stub(spec=True)
    url = st.start()
    try:
        assert regress(["reference", "--base-url", url, "--scenarios", ",".join(SCENARIOS), "--out", str(tmp_path), "--max-tokens", "32", "--long-tokens", "8192",
                        "--needle-tokens", "8192,32768", "--settle-s", "0.05"]) == 0
        ref = json.loads((tmp_path / "reference.json").read_text())
        assert len(ref["records"]) == g.UNIQUE_REFERENCE_REQUESTS
        for name in SCENARIOS:
            assert json.loads((tmp_path / f"{name}.json").read_text())["requests"] == g.SIZES[name][0], name
    finally:
        st.stop()


# ---------------------------------------------------------------- GHOSTWIRE mixed residency (source-derived)
def _flag_sources():
    """Every C++ source of the control engine's flag parsers (the flags are spread over program/cli, program/*.cpp and models/qwen4exp)."""
    root = CONTROL_SRC[0] / "src"
    return "\n".join(p.read_text(errors="replace") for p in list((root / "program").rglob("*.cpp")) + list((root / "models/qwen4exp").rglob("*.cpp")) + list((root / "core").glob("*.cpp")))


@pytest.mark.skipif(not CONTROL_SRC, reason="third_party/basalt not present")
def test_residency_flags_of_the_ghostwire_cells_exist_in_the_control_flag_parsers():
    src = _flag_sources()
    for c in CELLS:
        if c["id"].startswith("gw-mixed-") and c["mode"] == "generate":
            for flag in [a for a in c["argv"] if a.startswith("--")]:
                assert f'"{flag}"' in src, (c["id"], flag)
    opts = (CONTROL_SRC[0] / "src/models/qwen4exp/cli/options.cpp").read_text()
    # with --expert-profile the host copies are on by default, so --expert-cache alone moves experts outside the cache
    assert re.search(r"!o\.expert_profile\.empty\(\)\) \{\s*o\.mmap_experts = o\.resident_cpu_experts = o\.resident_pin = o\.resident_soft = true", opts)
    sel = (CONTROL_SRC[0] / "src/models/qwen4exp/prefill/cpu_experts.cpp").read_text()
    assert "m.cache->slot_of(l, e) >= 0" in sel and "c <= basalt::kernels::cpu::MAXT" in sel          # only experts outside the cache, with at most 8 rows


@pytest.fixture(scope="module")
def patched(tmp_path_factory):
    if not CONTROL_SRC:
        pytest.skip("third_party/basalt not present")
    d = tmp_path_factory.mktemp("scratch")
    arch = subprocess.run(["git", "-C", str(CONTROL_SRC[0]), "archive", "HEAD"], capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", str(d)], input=arch, check=True)
    subprocess.run(["git", "init", "-q"], cwd=d, check=True)
    series = [l.split("#")[0].strip() for l in (ROOT / "patches/basalt/series.ghostwire").read_text().splitlines() if l.split("#")[0].strip()]
    assert any(s.startswith("0005-") for s in series)
    return d, series


def _group_function(text):
    start = text.index("bool Prefill::Run::Chunk::Experts::Group::group()")
    return text[start:text.index("\n}\n", start)]


def test_patch_0005_guards_the_d2h_download_by_n_cpu(patched):
    d, series = patched
    routing = d / "src/models/qwen4exp/prefill/routing.cpp"
    before = _group_function(routing.read_text())
    assert len(re.findall(r"\bcpu_download\(\)", before)) == 1 and "if (!cpu_download()) return false;" in before      # the control copies unconditionally
    for s in series:
        subprocess.run(["git", "apply", "--check", str(ROOT / "patches/basalt" / s)], cwd=d, check=True)
        subprocess.run(["git", "apply", str(ROOT / "patches/basalt" / s)], cwd=d, check=True)
    after = _group_function(routing.read_text())
    calls = [m.start() for m in re.finditer(r"\bcpu_download\(\)", after)]
    assert len(calls) == 1
    line = after[after.rfind("\n", 0, calls[0]) + 1:after.index("\n", calls[0])]
    assert re.search(r"if \(n_cpu > 0 && !cpu_download\(\)\) return false;", line), line
    assert after.index("cpu_select();") < calls[0]                       # n_cpu is known (cpu_select) before the copy is decided
    stream = (d / "src/models/qwen4exp/prefill/expert_stream.cpp").read_text()
    assert "if (cpu_maybe && n_cpu > 0) cudaEventRecord(m.cpu_gev[0], m.cs);" in stream      # the event exists only once the download ran


def test_ghostwire_cells_declare_the_flag_and_the_d2h_acceptance():
    for cid in ("gw-mixed-a-c256", "gw-mixed-gw-c256", "gw-mixed-a-c1024", "gw-mixed-gw-c1024", "gw-mixed-nsys-gw-c256", "gw-mixed-nsys-gw-c1024", "gw-mixed-nsys-a-c256"):
        c = BY_ID[cid]
        assert c["argv"][c["argv"].index("--expert-cache") + 1] == "4096" and "--spec" in c["argv"] and c["argv"][c["argv"].index("--spec") + 1] == "0"
        assert any("on the CPU N" in a and "N > 0" in a for a in c["assertions"])
        assert c["mode"] == "generate" and c["comparison"] and c["controls"]["expert_placement"].startswith("--expert-cache 4096")
    nsys = BY_ID["gw-mixed-nsys-gw-c256"]
    assert nsys["wrapper"][0] == "${FOXFIRE_NSYS_BIN}" and nsys["evidence_class"] == "runtime dispatch"
    assert any("n_cpu > 0" in a and "D2H" in a for a in nsys["acceptance"])
    assert {BY_ID[i]["argv"][BY_ID[i]["argv"].index("--prefill") + 1] for i in BY_ID if i.startswith("gw-mixed-")} == {"256", "1024"}
