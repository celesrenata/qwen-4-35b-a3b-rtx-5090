"""tools/wildfire/serve_stdin.py (the stdin feeder of the teacher-forced and free-running no-speculation cells) and tools/wildfire/closure_manifest.py (closure manifests of staged engines). CPU only, stub engines."""
import json
import pathlib
import subprocess
import sys
import pytest
REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "tools" / "wildfire"))
import closure_manifest as cm  # noqa: E402
import serve_stdin as ss  # noqa: E402
# A stub with the engine's stdin behaviour (src/program/serve/protocol.cpp): the request runs for a moment, and END OF INPUT while it runs is a lost client, so the request
# is cancelled (DONE ... cancel) with nothing written. Flags: --refuse (ERR line), --rc N, --hang, --empty (writes an empty rows file), --cancel (finish=cancel), --ids N (T lines).
STUB = """import os, select, sys, time
a = sys.argv[1:]
buf = b""
while b"\\n" not in buf:
    chunk = os.read(0, 65536)
    if not chunk:
        sys.exit(0)
    buf += chunk
line = buf.split(b"\\n", 1)[0].decode()
if "--hang" in a:
    time.sleep(60)
time.sleep(0.4)
eof = False
while select.select([0], [], [], 0)[0]:
    chunk = os.read(0, 65536)
    if not chunk:
        eof = True
        break
    buf += chunk
if "--refuse" in a:
    print("ERR bad request: max_new", flush=True)
else:
    finish = "cancel" if eof or "--cancel" in a else "length"
    rows = "" if eof or "--empty" in a else line + "\\n"
    if "--ppl-out" in a:
        open(a[a.index("--ppl-out") + 1], "w").write(rows)
    n = int(a[a.index("--ids") + 1]) if "--ids" in a and finish != "cancel" else 0
    for i in range(n):
        print("T", 100 + i, flush=True)
    print("DONE", n, 5, 1.0, 1.0, finish, 0, 0, 0, flush=True)
if not eof:
    while b"QUIT" not in buf:
        chunk = os.read(0, 65536)
        if not chunk:
            break
        buf += chunk
sys.exit(int(a[a.index("--rc") + 1]) if "--rc" in a else 0)
"""
def _run(tmp_path, extra=(), gen="GEN 1 temperature=0 score=3 score_top=2 ppl_t=4", timeout="20", driver=()):
    ids = tmp_path / "ids.txt"
    ids.write_text("1,2,3,4,5\n")
    stub = tmp_path / "stub.py"
    stub.write_text(STUB)
    out = tmp_path / "out"
    rc = ss.main(["--gen", gen, "--ids-file", str(ids), "--out-dir", str(out), "--timeout", timeout, *driver, "--", sys.executable, str(stub), "--ppl-out", str(tmp_path / "rows.tsv"), *extra])
    return rc, out
def test_feeds_one_gen_line_waits_for_done_then_quits_and_records_the_hashes(tmp_path, capsys):
    rc, out = _run(tmp_path, driver=["--require-done", "--require-file", str(tmp_path / "rows.tsv")])
    assert rc == 0
    assert (tmp_path / "rows.tsv").read_text().splitlines() == ["GEN 1 temperature=0 score=3 score_top=2 ppl_t=4 1,2,3,4,5"]
    meta = json.loads((out / "serve_stdin.json").read_text())
    assert meta["returncode"] == 0 and meta["err_lines"] == [] and meta["n_ids"] == 5 and len(meta["line_sha256"]) == 64 and meta["finish"] == "length" and meta["failures"] == []
    assert "finish=length" in capsys.readouterr().out                       # the harness stdout of the step is never empty
def test_the_defect_of_cq_w1_r1_an_engine_that_cancels_at_end_of_input_gives_an_empty_file_and_exit_0_for_a_driver_that_closes_stdin_at_once(tmp_path):
    stub = tmp_path / "stub.py"
    stub.write_text(STUB)
    p = subprocess.run([sys.executable, str(stub), "--ppl-out", str(tmp_path / "old.tsv")], input="GEN 1 temperature=0 score=3 1,2,3\nQUIT\n", capture_output=True, text=True)
    assert p.returncode == 0 and "cancel" in p.stdout and (tmp_path / "old.tsv").read_text() == ""          # what the old driver got: DONE ... cancel, 0-byte rows, exit 0
    rc, out = _run(tmp_path, driver=["--require-done", "--require-file", str(tmp_path / "rows.tsv")])        # the new driver keeps stdin open until DONE
    assert rc == 0 and (tmp_path / "rows.tsv").stat().st_size > 0 and json.loads((out / "serve_stdin.json").read_text())["finish"] == "length"
def test_empty_output_a_cancelled_request_and_a_wrong_id_count_are_exit_4_not_0(tmp_path):
    f = str(tmp_path / "rows.tsv")
    assert _run(tmp_path, ["--empty"], driver=["--require-done", "--require-file", f])[0] == 4
    assert json.loads((tmp_path / "out" / "serve_stdin.json").read_text())["failures"] == [f"{f} is empty"]
    assert _run(tmp_path, ["--cancel"], driver=["--require-done"])[0] == 4
    assert _run(tmp_path, ["--ids", "3"], driver=["--require-done", "--require-ids", "4"])[0] == 4
    assert _run(tmp_path, ["--ids", "4"], driver=["--require-done", "--require-ids", "4"])[0] == 0
    assert (tmp_path / "out" / "ids.txt").read_text() == "100,101,102,103\n"
def test_an_engine_err_line_is_exit_3_a_nonzero_engine_exit_is_kept_and_a_hang_is_killed(tmp_path):
    assert _run(tmp_path, ["--refuse"])[0] == 3
    assert _run(tmp_path, ["--rc", "7"])[0] == 7
    rc, out = _run(tmp_path, ["--hang"], timeout="1")
    assert rc == 124 and json.loads((out / "serve_stdin.json").read_text())["returncode"] == 124
def test_bad_usage_is_exit_2(tmp_path):
    assert _run(tmp_path, gen="not a gen line")[0] == 2
    assert ss.main(["--gen", "GEN 1 x", "--ids-file", str(tmp_path / "missing"), "--out-dir", str(tmp_path / "o"), "--", "true"]) == 2
    assert ss.main(["--gen", "GEN 1 x", "--ids-file", str(tmp_path / "missing"), "--out-dir", str(tmp_path / "o")]) == 2
def test_the_line_of_the_real_cells_matches_their_declared_stdin():
    cells = json.loads((REPO / "results/wildfire/overdrive2/correctness-cells.json").read_text())["cells"]
    cell = next(c for c in cells if c["id"] == "tf-up-c256-t4")
    gen = cell["stdin"].split(" <")[0]
    line = ss.build_line(gen, (REPO / cell["teacher_forced_input"]["file"]).read_text())
    assert line.startswith("GEN 1 temperature=0 score=7662 score_top=256 ppl_t=4 ") and len(line.split(" ", 6)[-1].split(",")) == 7791
def _doc():
    return {"/nix/store/b-two": {"narHash": "sha256-BBBB", "narSize": 2}, "/nix/store/a-one": {"narHash": "sha256-AAAA", "narSize": 1}}
def test_closure_manifest_lines_are_sorted_by_hash_and_check_detects_every_difference():
    lines = cm.lines_from_json(_doc())
    assert lines == ["sha256-AAAA 1 /nix/store/a-one", "sha256-BBBB 2 /nix/store/b-two"]
    assert cm.diff("\n".join(lines) + "\n", _doc()) == []
    changed = _doc()
    changed["/nix/store/a-one"]["narHash"] = "sha256-CCCC"
    changed["/nix/store/c-three"] = {"narHash": "sha256-DDDD", "narSize": 3}
    del changed["/nix/store/b-two"]
    errs = cm.diff("\n".join(lines), changed)
    assert any("missing from the store: /nix/store/b-two" in e for e in errs) and any("not in the manifest: /nix/store/c-three" in e for e in errs) and any("a-one" in e and "CCCC" in e for e in errs)
    assert cm.lines_from_json([{"path": "/nix/store/x", "narHash": "sha256-X", "narSize": 5}]) == ["sha256-X 5 /nix/store/x"]
    with pytest.raises(ValueError):
        cm.lines_from_json({"/nix/store/x": None})
def test_committed_upstream_manifest_round_trips_through_the_tool():
    text = (REPO / "results/wildfire/closure/upstream-assimilation-closure-manifest.txt").read_text()
    doc = {p: {"narHash": h, "narSize": n} for p, (h, n) in cm.parse_manifest(text).items()}
    assert "\n".join(cm.lines_from_json(doc)) + "\n" == text
    r = subprocess.run([sys.executable, str(REPO / "tools/wildfire/closure_manifest.py"), "check", str(REPO / "results/wildfire/closure/upstream-assimilation-closure-manifest.txt")],
                       input=json.dumps(doc), capture_output=True, text=True)
    assert r.returncode == 0 and "equal" in r.stdout
