"""FEAT-008: end-to-end expert benchmark, CPU side (routing generator, NVFP4 float64 reference, pack reader, result schema and comparator) on synthetic blobs,
plus the committed patch, flake, routing and cell files. Nothing here uses a GPU."""
import hashlib
import json
import pathlib
import shutil
import struct
import subprocess
import sys
import numpy as np
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
from expert_e2e import nvfp4, pack, results, routing  # noqa: E402
import o2_cells as oc  # noqa: E402
import pack_equiv as pe  # noqa: E402
nf = nvfp4.nf
def main_root():
    """The main checkout (a worktree has no work/ or packs): the parent of the git common dir."""
    g = pathlib.Path(subprocess.run(["git", "rev-parse", "--git-common-dir"], cwd=ROOT, capture_output=True, text=True).stdout.strip())
    return (g if g.is_absolute() else ROOT / g).resolve().parent
N, FFD = 128, 64   # small blob geometry for the tests (multiples of 64)
def test_block_layout_known_answer():
    # one row of 64 values: scale bytes 0x38 (1.0), 0x40 (2.0), 0x30 (0.5), 0x38; sub-block 0: byte j low nibble = value j (code 2 = 1.0), high = value j+8 (code 9 = -0.5)
    raw = np.zeros((1, 36), np.uint8)
    raw[0, :4] = [0x38, 0x40, 0x30, 0x38]
    raw[0, 4:12] = 0x92
    raw[0, 12:20] = 0x07   # sub-block 1: low nibble 7 (6.0), high 0
    out = nvfp4.decode_rows(raw, 1, 64)[0]
    assert (out[:8] == 1.0).all() and (out[8:16] == -0.5).all()
    assert (out[16:24] == 12.0).all() and (out[24:32] == 0.0).all()   # 6.0 * 2.0
    assert (out[32:] == 0.0).all()
def test_basalt_rows_roundtrip_matches_modelopt_dequant():
    rng = np.random.default_rng(3)
    w = rng.normal(size=(7, N)).astype(np.float32)
    q = nf.quantize(w, scale2=1.0)
    ref = nf.dequantize_arrays(q.codes, q.scales, np.float32(1.0), q.shape)
    got = nvfp4.decode_rows(nvfp4.basalt_rows(q.codes, q.scales), 7, N)
    np.testing.assert_allclose(got, ref, rtol=1e-6, atol=0)
def synth_blob(seed, n=N, ff=FFD):
    rng = np.random.default_rng(seed)
    g, u, d = (rng.normal(size=s).astype(np.float32) for s in ((ff, n), (ff, n), (n, ff)))
    blob, sc = nvfp4.encode_blob(g, u, d)
    assert len(blob) == nvfp4.blob_bytes(n, ff)
    return blob, (g, u, d)
def test_decode_blob_matches_the_quantizer_and_tail():
    blob, (g, u, d) = synth_blob(5)
    dec = nvfp4.decode_blob(blob, N, FFD)
    t = nf.quantize(np.concatenate([g, u]), scale2=dec["s_gate"])
    np.testing.assert_allclose(dec["gate"] * dec["s_gate"], nf.dequantize(t)[:FFD], rtol=2e-6, atol=1e-9)
    np.testing.assert_allclose(dec["up"] * dec["s_up"], nf.dequantize(t)[FFD:], rtol=2e-6, atol=1e-9)
    assert dec["s_gate"] == dec["s_up"] and dec["tail_pad"] == 0.0
    # the format reproduces the source to the usual 4-bit error
    assert np.linalg.norm(dec["gate"] * dec["s_gate"] - g) / np.linalg.norm(g) < 0.2
    with pytest.raises(ValueError):
        nvfp4.decode_blob(blob[:-1], N, FFD)
def test_expert_forward_matches_dense_formula():
    blob, _ = synth_blob(6)
    dec = nvfp4.decode_blob(blob, N, FFD)
    x = np.random.default_rng(1).normal(size=N)
    gv = dec["s_gate"] * (dec["gate"] @ x)
    uv = dec["s_up"] * (dec["up"] @ x)
    h = dec["s_down"] * (gv / (1 + np.exp(-gv))) * uv
    np.testing.assert_allclose(nvfp4.expert_forward(x, dec), dec["down"] @ h, rtol=1e-12)
    assert np.isfinite(nvfp4.expert_forward(x, dec)).all()
def test_nan_scale_is_refused():
    raw = np.zeros((1, 36), np.uint8)
    raw[0, 0] = 0x7F
    with pytest.raises(ValueError):
        nvfp4.decode_rows(raw, 1, 64)
# ------------------------------------------------------------------ pack reader
def write_pack(path, n_expert=3, layers=2, n=N, ff=FFD):
    nb = nvfp4.blob_bytes(n, ff)
    blobs = {(l, e): synth_blob(100 * l + e, n, ff)[0] for l in range(layers) for e in range(n_expert)}
    experts = b"".join(blobs[(l, e)] for l in range(layers) for e in range(n_expert))
    lay = f"# experts v6: layer gu_type d_type offset blob_bytes (n_expert {n_expert}, total {len(experts)}); an NVFP4 blob ends in FP32 {{s_gate, s_up, s_down, 0}}\n"
    lay += "".join(f"{l} 40 40 {l * n_expert * nb} {nb}\n" for l in range(layers))
    secs, off, body, entries = [("experts", experts), ("experts.layout", lay.encode())], pe.HEADER_BYTES, b"", []
    for name, data in secs:
        off = (off + 4095) // 4096 * 4096
        body += b"\0" * (off - pe.HEADER_BYTES - len(body)) + data
        entries.append(pe.ENTRY.pack(name.encode(), off, len(data), hashlib.sha256(data).digest(), b""))
        off += len(data)
    head = pe.HEADER.pack(pe.MAGIC, 2, len(entries), off, b"") + b"".join(entries)
    path.write_bytes(head + b"\0" * (pe.HEADER_BYTES - len(head)) + body)
    return blobs
def test_pack_reader_reads_blobs_and_stays_read_only(tmp_path):
    p = tmp_path / "p.basalt"
    blobs = write_pack(p)
    before = hashlib.sha256(p.read_bytes()).hexdigest()
    ep = pack.ExpertPack(p)
    assert ep.n_expert == 3 and sorted(ep.layers) == [0, 1]
    assert all(ep.blob(l, e) == blobs[(l, e)] for l in range(2) for e in range(3))
    with pytest.raises(IndexError):
        ep.blob(0, 3)
    assert hashlib.sha256(p.read_bytes()).hexdigest() == before
    assert "'rb'" in (ROOT / "tools/wildfire/expert_e2e/pack.py").read_text() or '"rb"' in (ROOT / "tools/wildfire/expert_e2e/pack.py").read_text()
def test_layout_parser_errors():
    with pytest.raises(ValueError):
        pack.parse_layout("0 40 40 0 10\n")
    with pytest.raises(ValueError):
        pack.parse_layout("# experts (n_expert 4, total 1)\n0 40 40 0\n")
def test_pack_reader_on_the_real_pack_layout_when_present():
    cand = main_root() / "work/packs/qwen4-radixark-nvfp4-text.basalt"
    if not cand.exists():
        pytest.skip("R0 pack not present")
    ep = pack.ExpertPack(cand)
    assert ep.n_expert == 256 and len(ep.layers) == 40 and ep.layers[0][3] == nvfp4.blob_bytes()
    dec = nvfp4.decode_blob(ep.blob(20, 7))
    assert dec["gate"].shape == (512, 2048) and dec["down"].shape == (2048, 512) and dec["tail_pad"] == 0.0
    assert all(dec[k] > 0 and np.isfinite(dec[k]) for k in ("s_gate", "s_up", "s_down"))
# ------------------------------------------------------------------ routing
def test_sample_rows_distinct_and_deterministic():
    p = routing.probs_zipf(256, 1.0, 1)
    a = routing.sample_rows(p, 64, 8, np.random.default_rng(5))
    b = routing.sample_rows(p, 64, 8, np.random.default_rng(5))
    assert (a == b).all() and a.shape == (64, 8) and a.dtype == np.int32
    assert all(len(set(r)) == 8 for r in a)
    assert a.min() >= 0 and a.max() < 256
def test_zero_probability_experts_never_chosen_and_too_few_raises():
    p = np.zeros(16)
    p[:9] = 1.0
    p /= p.sum()
    ids = routing.sample_rows(p, 200, 8, np.random.default_rng(0))
    assert ids.max() < 9
    p[:7] = 0
    with pytest.raises(ValueError):
        routing.sample_rows(p / p.sum(), 3, 8, np.random.default_rng(0))
def test_zipf_is_more_concentrated_than_uniform():
    rng = np.random.default_rng(2)
    u = routing.occupancy(routing.sample_rows(routing.probs_uniform(256), 2000, 8, rng), 256)
    z = routing.occupancy(routing.sample_rows(routing.probs_zipf(256, 1.0, 1), 2000, 8, rng), 256)
    assert z["max_rows"] > 2 * u["max_rows"] and z["experts_hit"] <= u["experts_hit"]
    # sampling follows the probabilities (a token holds an expert at most once, so a row count is at most M): the likeliest expert is the most chosen
    p = routing.probs_zipf(256, 1.0, 1)
    assert z["counts"].argmax() == p.argmax() and z["counts"].max() <= 2000 and z["counts"].max() > 0.5 * 2000
def test_occupancy_histogram_partitions_the_experts():
    ids = np.array([[0, 1, 2], [0, 1, 3], [0, 4, 5]], np.int32)
    o = routing.occupancy(ids, 8)
    assert o["rows"] == 9 and o["experts_hit"] == 6 and o["max_rows"] == 3
    assert sum(o["hist"]) == 8 and o["hist"][:4] == [2, 4, 1, 1]
def test_profile_reader_and_the_real_profile_is_an_index_order_ranking(tmp_path):
    nl, ne = 3, 4
    order = [(l, e) for e in range(ne) for l in range(nl)]
    def write(path, pairs):
        table = np.full(nl * ne, -1, np.int32)
        for r, (l, e) in enumerate(pairs):
            table[l * ne + e] = r
        path.write_bytes(struct.pack("<5I", 1, nl, ne, len(pairs), len(pairs)) + np.array(pairs, "<u2").tobytes() + table.tobytes())
    write(tmp_path / "id.prof", order)
    info = routing.profile_info(routing.read_profile(tmp_path / "id.prof"))
    assert info["identity_order"] and not info["informative"] and not info["carries_frequency"]
    shuffled = list(reversed(order))
    write(tmp_path / "sh.prof", shuffled)
    prof = routing.read_profile(tmp_path / "sh.prof")
    assert not routing.profile_info(prof)["identity_order"]
    p = routing.probs_profile_rank(prof, 0, 1.0)
    assert abs(p.sum() - 1) < 1e-12 and p.argmax() == int(np.argmin(prof["rank_table"][0]))
    (tmp_path / "bad.prof").write_bytes((tmp_path / "id.prof").read_bytes()[:-3])
    with pytest.raises(ValueError):
        routing.read_profile(tmp_path / "bad.prof")
    real = ROOT / "results/firstlight/expert-profile-qwen4exp-40x256.prof"
    ri = routing.profile_info(routing.read_profile(real))
    assert ri["n_layers"] == 40 and ri["n_expert"] == 256 and ri["identity_order"] is True   # the finding: it carries no routing frequency
def test_occupancy_log_parser_and_counts_source():
    text = "x\nbasalt prefill: route occupancy: layer 3 p0 0 T 4 ...\nbasalt prefill: route occupancy counts: layer 3 p0 0 0,2,0,5\nroute occupancy counts: layer 4 p0 256 1,1,1,1\n"
    got = routing.parse_occupancy_log(text)
    assert [(l, p) for l, p, _ in got] == [(3, 0), (4, 256)] and list(got[0][2]) == [0, 2, 0, 5]
    p = routing.probs_from_counts(got[0][2])
    assert p[0] == 0 and abs(p.sum() - 1) < 1e-12
    with pytest.raises(ValueError):
        routing.probs_from_counts([0, 0])
def test_routing_file_roundtrip_and_validation(tmp_path):
    cases = routing.generate_cases({"uniform": (routing.probs_uniform(32), "assumption")}, 32, 4, 9, ms=(1, 3))
    f = tmp_path / "r.txt"
    routing.write_routing(f, 32, 4, cases)
    E, K, back = routing.read_routing(f)
    assert (E, K) == (32, 4) and [c["label"] for c in back] == ["uniform_M1", "uniform_M3"]
    assert all((b["ids"] == c["ids"]).all() for b, c in zip(back, cases))
    again = routing.generate_cases({"uniform": (routing.probs_uniform(32), "assumption")}, 32, 4, 9, ms=(1, 3))
    assert all((a["ids"] == c["ids"]).all() for a, c in zip(again, cases))
    f.write_text(f.read_text().replace("case uniform_M1 1 ", "case uniform_M1 1 999 "))
    with pytest.raises(ValueError):
        routing.read_routing(f)
    f.write_text("nope\n")
    with pytest.raises(ValueError):
        routing.read_routing(f)
    assert routing.parse_label("profile_rank_M16") == ("profile_rank", 16)
# ------------------------------------------------------------------ results: schema, comparator, crossover
def make_doc(reps=3, ms=(1, 8, 64), lat=None):
    lat = lat or {"1": lambda m: 100 + 4 * m, "2": lambda m: 400 + m, "3": lambda m: 500, "4": lambda m: 150 + m}
    cases = []
    for src in ("uniform", "zipf"):
        for m in ms:
            arms = {}
            for a, f in lat.items():
                s = [float(f(m)) + i for i in range(reps)]
                arms[a] = {"name": results.ARMS[a], "latency_us": {"median": s[1], "p10": s[0], "p90": s[2], "min": s[0], "samples": s}, "stages_us_median": {"plan": 5.0}}
            cases.append({"label": f"{src}_M{m}", "M": m, "rows": m * 8, "arms": arms})
    return {"schema": results.SCHEMA, "harness": "qwen4exp_expert_e2e_bench", "option": "A", "gpu": "x", "layer": 20, "n_expert": 256, "k": 8, "n_embd": N, "ff": FFD, "reps": reps, "cases": cases}
def test_validate_result_accepts_a_good_document_and_names_each_defect():
    doc = make_doc()
    assert results.validate_result(doc) == []
    bad = json.loads(json.dumps(doc))
    bad["cases"][0]["arms"]["1"]["latency_us"]["samples"] = [1.0]
    bad["cases"][1]["rows"] = 5
    bad["cases"][2]["arms"]["9"] = bad["cases"][2]["arms"]["1"]
    bad["cases"][3]["arms"]["2"]["latency_us"]["p90"] = 0.1
    bad["cases"][4]["arms"]["3"]["stages_us_median"] = {}
    errs = " | ".join(results.validate_result(bad))
    for frag in ("samples must be 3", "rows != M * k", "unknown arm 9", "out of order", "no stage breakdown"):
        assert frag in errs
    assert results.validate_result({"schema": "other"})
def test_crossover_curve_and_recoverable_share():
    cx = results.crossover(make_doc())["uniform"]
    # arm 1: 104, 132, 356 at M 1, 8, 64; arm 4: 151, 158, 214 -> faster only at 64
    assert cx["fastest_by_M"] == {1: "1", 8: "1", 64: "4"}
    assert cx["crossover_vs_arm1"]["4"]["faster_than_arm1_from_M"] == 64 and cx["crossover_vs_arm1"]["4"]["faster_at"] == [64]
    assert cx["crossover_vs_arm1"]["2"]["faster_than_arm1_from_M"] is None
    doc = make_doc(lat={"1": lambda m: 100, "3": lambda m: 500})
    assert results.crossover(doc)["zipf"]["crossover_vs_arm1"]["3"]["faster_than_arm1_from_M"] is None
    assert results.recoverable_share(100, 50) == pytest.approx(0.13)
    assert results.recoverable_share(100, 150) == 0.0
    with pytest.raises(ValueError):
        results.recoverable_share(0, 1)
def test_crossover_ignores_graph_columns_and_reports_them_separately():
    doc = make_doc()
    for c in doc["cases"]:
        c["arms"]["1"]["graph"] = {"median": 1.0}
    t = results.latency_table(doc)
    assert "graph:1" in t["uniform"] and "graph:1" not in results.crossover(doc)["uniform"]["crossover_vs_arm1"]
def test_error_metrics():
    ref = np.arange(1, 9, dtype=np.float64)
    assert results.error_metrics(ref, ref)["rel_l2"] == 0.0
    m = results.error_metrics(ref * 1.01, ref)
    assert m["finite"] and m["rel_l2"] == pytest.approx(0.01) and m["rel_max"] == pytest.approx(0.01)
    assert results.error_metrics(np.array([np.nan] * 8), ref)["finite"] is False
    with pytest.raises(ValueError):
        results.error_metrics(ref[:3], ref)
def test_compare_outputs_against_the_float64_reference_end_to_end(tmp_path):
    p = tmp_path / "p.basalt"
    write_pack(p, n_expert=6, layers=1)
    ep = pack.ExpertPack(p)
    blob_of = lambda e: ep.blob(0, e)  # noqa: E731
    cases = routing.generate_cases({"uniform": (routing.probs_uniform(6), "assumption")}, 6, 3, 4, ms=(1, 4))
    routing.write_routing(tmp_path / "r.txt", 6, 3, cases)
    doc = make_doc(ms=(1, 4))
    doc["cases"] = [c for c in doc["cases"] if c["label"].startswith("uniform")]
    doc["k"], doc["n_expert"] = 3, 6
    for c in doc["cases"]:
        c["rows"] = c["M"] * 3
        x = np.random.default_rng(c["M"]).normal(size=(c["M"], N)).astype(np.float32)
        x.tofile(tmp_path / f"{c['label']}_x.f32")
        ids = next(k["ids"] for k in cases if k["label"] == c["label"])
        ref = results.reference_output(x.astype(np.float64), ids, np.full(ids.shape, 1 / 3), blob_of, N, FFD)
        (ref.astype(np.float32)).tofile(tmp_path / f"{c['label']}_arm1.f32")
        (ref.astype(np.float32) * 1.05).tofile(tmp_path / f"{c['label']}_arm2.f32")
        np.full(ref.shape, np.nan, np.float32).tofile(tmp_path / f"{c['label']}_arm3.f32")
        c["arms"] = {a: c["arms"][a] for a in ("1", "2", "3")}
        for a in c["arms"]:
            c["arms"][a]["output"] = f"{c['label']}_arm{a}.f32"
    rep = results.report(doc, tmp_path, tmp_path / "r.txt", blob_of)
    err = rep["error_vs_float64"]["uniform_M4"]
    assert err["1"]["rel_l2"] < 1e-6 and err["2"]["rel_l2"] == pytest.approx(0.05, rel=1e-3) and err["3"]["finite"] is False
    assert rep["arm_paths"]["4"].startswith("harness kernels") and set(rep["crossover"]) == {"uniform"}
# ------------------------------------------------------------------ committed files: patches, flake, routing, cells
def added_file(patch_text, path):
    lines, out, on = patch_text.splitlines(), [], False
    for i, ln in enumerate(lines):
        if ln == f"+++ b/{path}":
            on = True
            continue
        if on and ln.startswith("diff --git"):
            break
        if on and ln.startswith("+") and not ln.startswith("+++"):
            out.append(ln[1:])
    return "\n".join(out) + "\n"
def test_patch_0008_carries_exactly_the_harness_source_and_one_cmake_target():
    patch = (ROOT / "patches/basalt/0008-qwen4exp-expert-e2e-bench.patch").read_text()
    src = (ROOT / "tools/wildfire/microbench/expert_e2e/expert_e2e_bench.cu").read_text()
    assert added_file(patch, "tests/models/qwen4exp/prefill/expert_e2e_bench.cu") == src
    assert patch.count("add_executable(qwen4exp_expert_e2e_bench") == 1 and "basalt_gpu_test(NAME qwen4exp_expert_e2e_bench" not in patch   # not a ctest
    assert "src/" not in "\n".join(l for l in patch.splitlines() if l.startswith("diff --git"))   # engine sources untouched
def test_patch_0007_is_env_gated_and_log_only():
    patch = (ROOT / "patches/basalt/0007-qwen4exp-routing-occupancy.patch").read_text()
    assert patch.count("BASALT_QWEN4_ROUTE_OCC") >= 2 and "route_occ_mode() > 0" in patch.replace("const int occ = route_occ_mode(); occ > 0", "route_occ_mode() > 0")
    assert [l for l in patch.splitlines() if l.startswith("diff --git")] == ["diff --git a/src/models/qwen4exp/prefill/routing.cpp b/src/models/qwen4exp/prefill/routing.cpp"]
    assert "publish_route" in patch   # inserted before it, which stays
    removed = [l for l in patch.splitlines() if l.startswith("-") and not l.startswith("---")]
    assert removed == []   # nothing of the engine is removed or rewritten
def test_series_and_flake_outputs():
    assert (ROOT / "patches/basalt/series.upstream-occupancy").read_text().split("\n")[0] == "0004-qwen4exp-spectre-counters.patch"
    assert [l.split()[0] for l in (ROOT / "patches/basalt/series.upstream-occupancy").read_text().splitlines()] == ["0004-qwen4exp-spectre-counters.patch", "0007-qwen4exp-routing-occupancy.patch"]
    assert [l.split()[0] for l in (ROOT / "patches/basalt/series.upstream-e2e").read_text().splitlines()] == ["0004-qwen4exp-spectre-counters.patch", "0008-qwen4exp-expert-e2e-bench.patch"]
    flake = (ROOT / "flake.nix").read_text()
    assert "basalt-upstream-occupancy = engineUpstreamOccupancy;" in flake and "basalt-expert-e2e = engineExpertE2e;" in flake
    assert "series.upstream-occupancy" in flake and "series.upstream-e2e" in flake
    series = (ROOT / "patches/basalt/series").read_text()
    assert "0007" not in series and "0008" not in series   # the control series is untouched
def upstream_clone():
    c = main_root() / "work/upstream/basalt"
    return c if (c / ".git").exists() else None
def test_patches_apply_on_the_upstream_base_and_stacked(tmp_path):
    clone = upstream_clone()
    if clone is None or shutil.which("git") is None:
        pytest.skip("work/upstream/basalt not present")
    tree = tmp_path / "up"
    tree.mkdir()
    arch = subprocess.run(["git", "archive", "bd262913"], cwd=clone, capture_output=True)
    if arch.returncode:
        pytest.skip("bd262913 not in the clone")
    subprocess.run(["tar", "-x", "-C", str(tree)], input=arch.stdout, check=True)
    subprocess.run(["git", "init", "-q"], cwd=tree, check=True)
    pd = ROOT / "patches/basalt"
    def apply(name, check):
        return subprocess.run(["git", "apply"] + (["--check"] if check else []) + [str(pd / name)], cwd=tree, capture_output=True, text=True)
    assert apply("0004-qwen4exp-spectre-counters.patch", False).returncode == 0
    for n in ("0007-qwen4exp-routing-occupancy.patch", "0008-qwen4exp-expert-e2e-bench.patch"):
        assert apply(n, True).returncode == 0, n
    assert apply("0007-qwen4exp-routing-occupancy.patch", False).returncode == 0
    assert apply("0008-qwen4exp-expert-e2e-bench.patch", True).returncode == 0   # stacked
def test_routing_file_and_cell_files():
    routing_file = ROOT / "results/wildfire/overdrive2/expert-routing.txt"
    side = json.loads((ROOT / "results/wildfire/overdrive2/expert-routing.txt.json").read_text())
    assert hashlib.sha256(routing_file.read_bytes()).hexdigest() == side["routing_sha256"]
    E, K, cases = routing.read_routing(routing_file)
    assert (E, K) == (256, 8) and len(cases) == 3 * len(routing.MS)
    assert {c["M"] for c in cases} == set(routing.MS) and {c["label"].rsplit("_M", 1)[0] for c in cases} == {"uniform", "zipf", "profile_rank"}
    assert all(len(set(row)) == K for c in cases for row in c["ids"])
    assert side["profile"]["identity_order"] is True and side["profile"]["informative"] is False
    assert all(c["evidence"] for c in side["cases"]) and "ASSUMED" in side["note"]
    doc = json.loads((ROOT / "results/wildfire/overdrive2/expert-cells.json").read_text())
    assert doc["routing"]["sha256"] == side["routing_sha256"] and len(doc["cells"]) == 1
    cell = doc["cells"][0]
    assert cell["id"] == "o2-expert-e2e" and cell["feat"] == "FEAT-008" and cell["mode"] == "bench" and cell["engine_key"] == "E2E"
    assert cell["est_s"] <= cell["worst_s"] and "--graph" in cell["argv"] and "--pack" in cell["argv"]
    ident = json.loads((ROOT / "results/wildfire/overdrive2/identities.json").read_text())["engines"]
    assert oc.validate_cell(cell, set(ident)) == []
    assert "o2-expert-e2e" in {c["id"] for c in oc.load_all()}   # strict: every cell of the directory validates
    e2e, occ = ident["E2E"], ident["OCC"]
    assert e2e["store_path"].startswith("/nix/store/") and len(e2e["bin_sha256"]) == 64 and len(e2e["program_sha256"]["qwen4exp_expert_e2e_bench"]) == 64
    assert occ["series"].endswith("series.upstream-occupancy") and e2e["series"].endswith("series.upstream-e2e") and e2e["never_run"] and occ["never_run"]
