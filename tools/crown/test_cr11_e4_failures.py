"""cr11_e4_failures.py on synthetic result.json trees: needle recovery, dense-versus-KV split, failure tally, the control."""
import json
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import cr11_e4_failures as F
import cr02_e4 as E
def fake_build(n, seed, ctx, decoys):
    """deterministic stand-in for lv05_ctxprobe.build: codes and positions depend on n, like the real one"""
    slots = [{"name": f"p{i}", "code": f"C{n}-{seed}-{i}", "decoys": [], "pos": round(((n * 7 + i * 13) % 97) / 100, 4)} for i in range(3)]
    return "x", slots
def tree(root, arm, ctx, seeds, ok, hay=100, tokens=1000, want_n=None, seed_start=0):
    d = pathlib.Path(root) / str(ctx)
    (d / arm).mkdir(parents=True)
    items = []
    for s in seeds:
        n = (want_n or {}).get(s, hay)
        items.append({"seed": s, "prompt_tokens": tokens + s, "slots": [
            {"name": f"p{i}", "want": f"C{n}-{s}-{i}", "got": f"C{n}-{s}-{i}" if ok(s, i) else "ZZ", "ok": ok(s, i), "kind": "ok" if ok(s, i) else "decoy"} for i in range(3)]})
    (d / arm / "result.json").write_text(json.dumps({"items": items, "banner": ["kv=int8"], "cmd": [], "env": {}}))
    (d / "run.json").write_text(json.dumps({"seed_start": seed_start, "seeds": len(seeds), "haystack_lines": hay}))
    return str(root)
def test_needle_position_recovered_from_per_seed_line_count():
    wants = {"p0": "C113-4-0", "p1": "C113-4-1", "p2": "C113-4-2"}
    pos = F.needle_positions(fake_build, "32768", 4, 100, 4, wants)
    assert pos == {p: fake_build(113, 4, 32768, 4)[1][i]["pos"] for i, p in enumerate(wants)}
    assert F.needle_positions(fake_build, "32768", 4, 100, 4, {"p0": "nope"}) == {}
    assert F.needle_positions(fake_build, "32768", 4, None, 4, wants) == {}
def test_split_labels():
    ok = {"R0/nvfp4": True, "R0/int8": True, "dense/nvfp4": True, "dense/int8": True}
    assert F.split(ok) == "none"
    assert F.split({**ok, "dense/nvfp4": False, "dense/int8": False}) == "dense"
    assert F.split({**ok, "R0/int8": False, "dense/int8": False}) == "int8"
    assert F.split({k: False for k in ok}) == "all cells"
    assert F.split({**ok, "dense/int8": False}) == "mixed"
def test_report_counts_threshold_and_failure_rows(tmp_path):
    seeds = [0, 1, 2, 3]
    ref_dir = tree(tmp_path / "ref", "fp32", 32768, seeds, lambda s, i: not (s == 1 and i == 0))
    ref_dir_fp8 = pathlib.Path(ref_dir) / "32768" / "fp8"
    ref_dir_fp8.mkdir()
    cand = tree(tmp_path / "cand", "cand", 32768, seeds, lambda s, i: not (s in (1, 3) and i == 0), want_n={3: 110})
    ref, _ = E.load([ref_dir], "fp32")
    rows, hay = F.load_full([cand], "cand")
    cmp = E.compare(ref, rows)
    assert cmp["candidate_ok"] == 10 and cmp["reference_only_ok"] == 1 and cmp["candidate_only_ok"] == 0
    failed = F.characterize(rows, ref, hay, None, fake_build)
    assert [(r["seed"], r["reference_also_failed"]) for r in failed] == [(1, True), (3, False)]
    assert failed[0]["needle_pos_fraction"] is not None and failed[1]["needle_pos_fraction"] == fake_build(110, 3, 32768, 4)[1][0]["pos"]
    assert failed[1]["needle_token_offset_approx"] == round(failed[1]["needle_pos_fraction"] * 1003)
    t = F.tally(failed)
    assert t["failed_slots"] == 2 and t["by_kind"] == {"decoy": 2} and t["reference_also_failed"] == {"False": 1, "True": 1} or t["reference_also_failed"] == {False: 1, True: 1}
def test_report_split_uses_factorial_cells(tmp_path):
    seeds = [0, 1]
    cells = {}
    for cell, run in F.CELLS.items():
        a = tree(tmp_path / "f" / run / "a", "cand", 32768, seeds, lambda s, i, cell=cell: not (s == 1 and i == 0 and cell.startswith("dense")))
        cells[cell] = F.load_full([a], "cand")[0]
    cand = tree(tmp_path / "cand", "cand", 32768, seeds, lambda s, i: not (s == 1 and i == 0))
    rows, hay = F.load_full([cand], "cand")
    failed = F.characterize(rows, {}, hay, cells, None)
    assert failed[0]["split"] == "dense" and failed[0]["needle_pos_fraction"] is None and failed[0]["reference_also_failed"] is None
def test_control_detects_difference(tmp_path):
    seeds = [0, 12]
    a = tree(tmp_path / "new", "cand", 32768, seeds, lambda s, i: True)
    same = tree(tmp_path / "old", "cand", 32768, seeds, lambda s, i: True)
    diff = tree(tmp_path / "old2", "cand", 32768, seeds, lambda s, i: not (s == 12 and i == 2))
    class A:
        pass
    args = A()
    args.cand, args.arm, args.ctx, args.seeds, args.out = a, "cand", "32768", "0,12", None
    args.stored = same
    assert F.control(args) == 0
    out = F.load_full([a], "cand")[0]
    assert len(out) == 6
    args.stored = diff
    import io, contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        F.control(args)
    r = json.loads(buf.getvalue())
    assert r["matches"] is False and len(r["differences"]) == 1 and r["differences"][0]["slot"] == ["32768", 12, "p2"]
