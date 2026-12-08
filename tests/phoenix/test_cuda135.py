"""Targeted CPU tests of the FOXFIRE CUDA 13.5 comparison (no GPU, no engine): the chunk-substituting driver, the chunk choice, the cell table and the generator's currency.
The orchestration end to end is tests/phoenix/cuda135_certify.py."""
import json
import pathlib
import subprocess
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
for d in ("tools/phoenix", "tools/wildfire"):
    sys.path.insert(0, str(ROOT / d))
import cuda135_cells as cc  # noqa: E402
import cuda135_validate as cv  # noqa: E402
def test_driver_rewrites_prefill_from_the_chunk_file_and_records_it(tmp_path):
    eng = tmp_path / "eng.py"
    eng.write_text("import sys\nprint('prompt : 1 2\\noutput : 3')\nopen(sys.argv[sys.argv.index('--rec')+1],'w').write(sys.argv[sys.argv.index('--prefill')+1])\n")
    ids = tmp_path / "ids.txt"
    ids.write_text("1,2\n")
    cf = tmp_path / "chunk.json"
    cf.write_text(json.dumps({"chunk": "8192", "source": "t"}))
    out = tmp_path / "out"
    cmd = [sys.executable, str(ROOT / "tools/phoenix/cuda135_drive.py"), "generate", "--chunk-file", str(cf), "--chunk-default", "4096", "--cell-id", "T", "--out", str(out), "--ids-file", str(ids), "--"]
    r = subprocess.run(cmd + [sys.executable, str(eng), "--tokens-file", "x", "--prefill", "4096", "--rec", str(tmp_path / "rec")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "rec").read_text() == "8192" and json.loads((out / "chunk-used.json").read_text())["chunk"] == "8192"
    cf.write_text("not json")
    r = subprocess.run(cmd + [sys.executable, str(eng), "--tokens-file", "x", "--prefill", "1", "--rec", str(tmp_path / "rec2")], capture_output=True, text=True)
    assert (tmp_path / "rec2").read_text() == "4096"
def test_chunk_choice_excludes_256_and_ids_that_differ_and_falls_back(tmp_path):
    g = tmp_path / "b" / "gates"
    g.mkdir(parents=True)
    pairs = [{"kind": "arm_vs_base", "b": f"x.c{c}.r1", "ids_identical": c != "16384"} for c in cc.CHUNK_CHOICES]
    (g / "BO-PF-32K.verdict.json").write_text(json.dumps({"verdict": "recorded", "measured": {"prefill_tok_s_by_variant": {"base": {"median": 99999}, "c1024": {"median": 1}, "c4096": {"median": 5}, "c16384": {"median": 9}}, "pairs": pairs}}))
    class A: pass
    a = A()
    a.run_root, a.plan_id, a.breakout_root, a.out, a.default = str(tmp_path / "r"), "p", str(tmp_path / "b"), str(tmp_path / "chunk.json"), "4096"
    assert cv.chunk(a) == 0 and json.loads(pathlib.Path(a.out).read_text())["chunk"] == "4096"      # 16384 is fastest but its ids differ; 256 (base) is never a choice
    a.breakout_root = str(tmp_path / "none")
    cv.chunk(a)
    assert "default" in json.loads(pathlib.Path(a.out).read_text())["source"]
def test_cell_table_is_abba_matched_and_both_toolchains_have_the_same_cells():
    cells = cc.build()
    for fam in ("DM", "PF"):
        assert [i for i in cells if i.startswith(f"CX-{fam}-")] == [f"CX-{fam}-33-a", f"CX-{fam}-35-a", f"CX-{fam}-35-b", f"CX-{fam}-33-b"]
    k33 = sorted(i.replace("-33", "-XX") for i in cells if "-33" in i and i != "CX-TF-33-w1-b")
    k35 = sorted(i.replace("-35", "-XX") for i in cells if "-35" in i)
    assert k33 == k35
    assert all(c["engine_key"] == ("U7" if "-33" in c["id"] else "C5") for c in cells.values())
    pf = [c for i, c in cells.items() if i.startswith(("CX-PF-", "CX-NSYS-PF"))]
    assert pf and all("CX-chunk" in c["workload"]["depends_on"] and cc.DRIVER in c["wrapper"] for c in pf)
def test_generator_outputs_are_current():
    r = subprocess.run([sys.executable, str(ROOT / "tools/phoenix/gen_cuda135.py"), "--check"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
