"""GRIDLOCK U7 matrix: 12 cells, one factor per pair, matched workload, speculation off, determinism, read-only A3 reader."""
import hashlib
import itertools
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
import gen_gridlock_u7_cells as g  # noqa: E402

PLAN = g.build_plan()
CELLS = PLAN["cells"]


def flag(argv, name):
    return argv[argv.index(name) + 1]


def test_twelve_distinct_cells_cover_the_grid():
    assert len(CELLS) == 12 == 3 * 2 * 2
    assert len({c["id"] for c in CELLS}) == 12
    assert {(c["factors"]["kv"], c["factors"]["max_context"], c["factors"]["sessions"]) for c in CELLS} == set(itertools.product(g.KVS, g.CONTEXTS, g.SESSIONS))


def test_argv_matches_factors_and_speculation_is_off():
    for c in CELLS:
        s = c["argv"][c["argv"].index("--") + 1:]
        assert s[0] == "${FOXFIRE_ENGINE_BIN}" and s[1] == "serve"
        assert flag(s, "--kv") == c["factors"]["kv"]
        assert flag(s, "--max-context") == str(c["factors"]["max_context"])
        assert flag(s, "--spec") == "0" and "--drafter" not in s
        assert flag(s, "--prefill") == "256" and flag(s, "--vram-reserve-mib") == "1024"
        assert flag(c["argv"], "--levels") == str(c["factors"]["sessions"])
        assert flag(c["argv"], "--burst") == "conc"


def test_matched_workload_and_constants_do_not_vary():
    for key in ("--seed", "--repeats", "--workloads", "--burst"):
        assert len({flag(c["argv"], key) for c in CELLS}) == 1
    assert len({flag(c["argv"][c["argv"].index("--") + 1:], "--max-running") for c in CELLS}) == 1
    assert len({json.dumps(c["constants"], sort_keys=True) for c in CELLS}) == 1
    assert all(c["env"] == {} for c in CELLS)


def test_pairs_differ_in_exactly_one_factor():
    by = {c["id"]: c for c in CELLS}
    assert PLAN["pairs"]
    for p in PLAN["pairs"]:
        diff = [f for f in g.FACTORS if by[p["a"]]["factors"][f] != by[p["b"]]["factors"][f]]
        assert diff == [p["factor"]]
    expected = sum(1 for a, b in itertools.combinations(CELLS, 2) if sum(a["factors"][f] != b["factors"][f] for f in g.FACTORS) == 1)
    assert len(PLAN["pairs"]) == expected == 24
    assert {p["factor"] for p in PLAN["pairs"]} == set(g.FACTORS)


def test_accounting_context_and_engine_facts_recorded():
    for c in CELLS:
        assert c["accounting"]["basis"] == "server_decode_interval"
        assert c["context_record"]["configured"] == c["factors"]["max_context"] and "occupied" in c["context_record"]
        ids = {f["id"] for f in c["engine_facts"]}
        assert {"turns", "solo_window_warnings", "expert_cache_shrink"} <= ids
    import throughput_accounting as ta
    assert g.BASIS in ta.BASES


def test_deterministic_and_hash_matches(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.json"
    for o in (a, b):
        assert g.main(["--root", str(tmp_path), "--out", o.name]) == 0
    assert a.read_bytes() == b.read_bytes()
    plan = json.loads(a.read_text())
    h = plan.pop("plan_sha256")
    assert h == hashlib.sha256(json.dumps(plan, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def test_a3_reader_absent_is_not_yet_available_and_never_writes(tmp_path):
    assert g.read_a3_results({})["status"] == "not yet available"
    assert g.read_a3_results({g.A3_ENV: str(tmp_path / "missing")})["status"] == "not yet available"
    empty = tmp_path / "empty"
    empty.mkdir()
    assert g.read_a3_results({g.A3_ENV: str(empty)})["status"] == "not yet available"
    assert list(empty.iterdir()) == []
    d = tmp_path / "a3"
    d.mkdir()
    (d / "r.json").write_text('{"x": 1}')
    (d / "bad.json").write_text("{")
    before = sorted((p.name, p.stat().st_mtime_ns, p.read_bytes()) for p in d.iterdir())
    r = g.read_a3_results({g.A3_ENV: str(d)})
    assert r["status"] == "available" and r["json"]["r.json"] == {"x": 1} and r["json"]["bad.json"] is None
    assert sorted((p.name, p.stat().st_mtime_ns, p.read_bytes()) for p in d.iterdir()) == before
