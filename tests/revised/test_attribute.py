import json, pathlib, subprocess, sys

SERVING = pathlib.Path(__file__).resolve().parents[2] / "results" / "revised" / "serving"
sys.path.insert(0, str(SERVING))
import attribute  # noqa: E402
import run_cells  # noqa: E402


def test_parsers():
    assert attribute.parse_engine_done("DONE 1 32768 1000.5 12.0 length 0 0 7 0 0")["reused"] == 7
    p = attribute.parse_prompt_log("prompt 33323 tokens = 0 reused + 33322 read in 922 ms (36142.1 tok/s)")
    assert (p["prompt_ms"], p["reused"]) == (922, 0)
    assert attribute.parse_generate_log("batched prefill 100 tokens in 5 ms\nbatched prefill 50 tokens in 3 ms")["chunk_ms"] == 8
    assert attribute.parse_bench_line("run 2 pp32768 33323 tokens, 36142 t/s engine, 35000 t/s wall")["wall_tok_s"] == 35000


def test_attribution_gaps():
    c = attribute.attribute_cell({"arm": "serve", "prompt": 33323, "reused": 0, "engine_prompt_ms": 1000.0,
                                  "client_ttft_ms": 1300.0, "chunk_ms": [300.0, 310.0, 290.0]})
    assert c["gap_client_engine_ms"] == 300.0
    assert c["gap_engine_chunks_ms"] == 100.0
    assert c["engine_tok_s"] == 33323.0 and c["client_tok_s"] < c["engine_tok_s"]


def test_nsys_pair():
    a = attribute.nsys_kernel_summary("Total Time (ns),Instances,Name\n654200000,30,prompt_attn_kernel<5>\n")
    b = attribute.nsys_kernel_summary("Total Time (ns),Instances,Name\n162800000,30,prompt_attn_warp_kernel<2,true>\n")
    assert attribute.nsys_pair_diff(a, b)["category_delta_ms"]["attention"] == -491.4


def test_matrix_changes_one_variable():
    cells = run_cells.matrix()
    base = cells[0]
    for c in cells[1:]:
        diff = [k for k in c if k != "id" and c[k] != base[k]]
        assert len(diff) == 1, (c["id"], diff)


def test_dry_run_json():
    out = subprocess.run([sys.executable, str(SERVING / "run_cells.py"), "--dry-run"], capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    assert d["mode"] == "dry-run"
    assert {c["arm"] for c in d["attributed"]} == set(run_cells.ARMS)
    assert d["attributed"][3]["client_ttft_ms"] > 0
    assert d["plan"]["cells"][0]["commands"].keys() == set(run_cells.ARMS)


def test_real_run_refuses_without_gate():
    r = subprocess.run([sys.executable, str(SERVING / "run_cells.py"), "--run", "--gate-markers", "/nonexistent/marker.json"],
                       capture_output=True, text=True)
    assert r.returncode == 3
