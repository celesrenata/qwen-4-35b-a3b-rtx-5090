"""Nsight parsers on synthetic fixtures: a tiny sqlite built here (nsys schema subset) and ncu csv text. No GPU, no Nsight binary."""
import json
import pathlib
import sqlite3
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire" / "nsight"))
import metrics  # noqa: E402
import parse_ncu  # noqa: E402
import parse_nsys as pn  # noqa: E402
import report  # noqa: E402
FIX = pathlib.Path(__file__).parent / "fixtures" / "nsight"
def make_db(path, with_nvtx=True):
    con = sqlite3.connect(path)
    con.executescript("""
    create table StringIds(id integer primary key, value text);
    create table CUPTI_ACTIVITY_KIND_RUNTIME(start int, end int, nameId int, correlationId int);
    create table CUPTI_ACTIVITY_KIND_KERNEL(start int, end int, deviceId int, streamId int, demangledName int, shortName int, correlationId int, graphId int);
    create table CUPTI_ACTIVITY_KIND_MEMCPY(start int, end int, bytes int, copyKind int, streamId int, srcKind int);
    create table SYNCHRONIZATION(start int, end int, syncType int);
    create table NVTX_EVENTS(start int, end int, text text, textId int, domainId int, eventType int);
    """)
    names = ["void basalt::kernels::dm_gu_kernel<1>(int*)", "void basalt::prefill::fp4::gemm_kernel<256>(int*)",
             "void basalt::prefill::mmq::gather_q8_kernel(int*)", "cudaGraphLaunch", "cudaLaunchKernel", "basalt::kernels::hc_fused_kernel"]
    con.executemany("insert into StringIds values (?,?)", list(enumerate(names)))
    # runtime launches (host): correlation id -> host time
    rt = [(1000, 1100, 4, 1), (1200, 1300, 4, 2), (5000, 5100, 3, 3), (5200, 5300, 4, 4), (9000, 9100, 4, 5)]
    con.executemany("insert into CUPTI_ACTIVITY_KIND_RUNTIME values (?,?,?,?)", rt)
    # kernels: two overlap on different streams (100..200 on s7, 150..250 on s8): union 150, sum 200
    ks = [(10_000, 10_200, 0, 7, 1, 1, 1, 0),      # prefill fp4 gemm, launched in prefill range
          (10_300, 10_500, 0, 7, 2, 2, 2, 0),      # prefill mmq
          (20_000, 20_100, 0, 7, 0, 0, 3, 55),     # decode, graph node
          (20_050, 20_150, 0, 8, 5, 5, 4, 55),     # decode, overlaps the previous one on another stream
          (30_000, 30_040, 0, 7, 0, 0, 5, 0)]      # launched at 9000, before any range: load/first use
    con.executemany("insert into CUPTI_ACTIVITY_KIND_KERNEL values (?,?,?,?,?,?,?,?)", ks)
    con.executemany("insert into CUPTI_ACTIVITY_KIND_MEMCPY values (?,?,?,?,?,?)", [(100, 200, 4096, 1, 7, 2), (150, 250, 1000, 1, 7, 1), (300, 310, 8, 2, 7, 2)])
    con.executemany("insert into SYNCHRONIZATION values (?,?,?)", [(20_200, 20_900, 1)])
    if with_nvtx:
        con.executemany("insert into NVTX_EVENTS values (?,?,?,?,?,?)", [
            (900, 1400, "prefill_chunk", None, 1, 59), (4900, 5400, "decode_window", None, 1, 59), (4950, 5000, "verify", None, 1, 59),
            (5300, 5350, "commit", None, 1, 59), (800, 810, "mark", None, 1, 34)])
    con.commit()
    con.close()
def test_union_less_than_sum_on_two_streams(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    tr = pn.load(str(db))
    dec = [k for k in tr.kernels if k.start == 20_000 or k.start == 20_050]
    assert sum(k.dur for k in dec) == 200
    assert pn.union_ns((k.start, k.end) for k in dec) == 150
    assert pn.union_ns((k.start, k.end) for k in dec) < sum(k.dur for k in dec)
    rep = report.build(tr)
    t = rep["totals"]
    assert t["busy_union_ns"] < t["summed_kernel_ns"]
    assert t["busy_union_ns"] == 200 + 200 + 150 + 40
    assert sum(r["exclusive_ns"] for r in rep["kernels_by_name"]) == t["busy_union_ns"]      # exclusive time adds up to the union
    assert "NOT elapsed" in rep["labels"]["summed_kernel_ns"]
def test_apportion_shares_overlap():
    a, b = pn.Kernel("a", 0, 100, 1), pn.Kernel("b", 50, 150, 2)
    assert pn.apportion([a, b]) == {"a": 75.0, "b": 75.0}
    assert pn.union_ns([(0, 100), (50, 150), (300, 310)]) == 160
def test_graph_launch_detection_and_phase_attribution(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    tr = pn.load(str(db))
    assert len(tr.graph_launches) == 1 and tr.graph_launches[0].start == 5000
    rep = report.build(tr)
    assert rep["phase_source"] == "nvtx"
    assert rep["phases"]["prefill"]["kernels"] == 2
    assert rep["phases"]["decode"]["kernels"] == 2
    assert rep["phases"]["between_ranges"]["kernels"] == 1      # launched after the first range, outside every phase range
    assert rep["graph_launches"] == {"count": 1, "kernels_inside_graphs": 2}
    assert rep["phases"]["decode"]["busy_union_ns"] == 150
def test_family_phase_fallback_without_nvtx(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db, with_nvtx=False)
    rep = report.build(pn.load(str(db)))
    assert rep["phase_source"] == "family_fallback"
    assert rep["phases"]["prefill"]["kernels"] == 2
def test_top_ten_ordering_and_families(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    rep = report.build(pn.load(str(db)))
    ex = [r["exclusive_ns"] for r in rep["hotspots_top10"]]
    assert ex == sorted(ex, reverse=True) and len(ex) <= 10
    assert rep["hotspots_top10"][0]["short"] == "basalt::prefill::fp4::gemm_kernel"      # 200 ns, ties broken by name
    fams = {r["family"] for r in rep["families"]}
    assert {"prefill::fp4", "MMQ", "dm_*", "hc_*"} <= fams
    assert report.family("void basalt::kernels::native_q6_k_staged_kernel<1>(int)") == "native_*"
    assert report.family("void cutlass::Kernel2<x>()") == "cublas"
def test_rounds_sync_memcpy_and_control(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    base = {"decode_tokens_per_s": 100.0}
    rep = report.build(pn.load(str(db)), baseline=base, baseline_source="b.json", decode_tokens=10)
    assert rep["rounds"]["count"] == 1
    r = rep["rounds"]["per_round"][0]
    assert r["kernels"] == 2 and r["host_subranges_ns"] == {"verify": 50, "commit": 50}
    assert rep["cpu_sync"]["count"] == 1
    m = rep["memcpy"]
    assert m["by_kind"]["H2D"]["copies"] == 2 and m["by_kind"]["H2D"]["bytes"] == 5096
    assert m["by_kind"]["H2D"]["busy_union_ns"] == 150 and m["h2d_pinned_bytes"] == 4096 and m["h2d_pageable_bytes"] == 1000
    c = rep["unprofiled_control"]
    assert c["profiled"]["label"] == "instrumented, not production"
    assert c["profiled"]["decode_tokens_per_s"] == 10 / (500 / 1e9)
    assert "decode_tokens_per_s" in c["ratios_profiled_over_baseline"]
    assert "status" not in c
    assert "no unprofiled baseline" in report.build(pn.load(str(db)))["unprofiled_control"]["status"]
def test_gaps(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    rep = report.build(pn.load(str(db)), min_gap_ns=1000)
    assert rep["gpu_idle_gaps"]["count"] == 2
    assert rep["totals"]["idle_ns"] == rep["totals"]["trace_window_ns"] - rep["totals"]["busy_union_ns"]
def test_missing_tables_are_reported(tmp_path):
    db = tmp_path / "e.sqlite"
    con = sqlite3.connect(db)
    con.execute("create table StringIds(id integer primary key, value text)")
    con.commit()
    con.close()
    tr = pn.load(str(db))
    assert "CUPTI_ACTIVITY_KIND_KERNEL" in tr.missing and tr.kernels == []
    rep = report.build(tr)
    assert rep["totals"]["busy_union_ns"] == 0 and rep["hotspots_top10"] == []
def test_select_for_ncu(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    sel = report.select_for_ncu(report.build(pn.load(str(db))), top=2)
    assert sel["kernels"][0] == "gemm_kernel" and len(sel["kernels"]) == 2
    assert sel["ncu_args"][0] == "--kernel-name" and sel["ncu_args"][1].startswith("regex:(gemm_kernel|")
def test_ncu_raw_csv_parsing_and_missing_columns():
    p = parse_ncu.parse_raw_csv((FIX / "ncu_raw.csv").read_text())
    assert len(p["launches"]) == 3 and p["units"]["gpu__time_duration.sum"] == "ns"
    agg = parse_ncu.aggregate(p, ["gpu__time_duration.sum", "dram__bytes_op_read.sum"])
    assert agg["dm_gu_kernel"]["launches"] == 2
    assert agg["dm_gu_kernel"]["metrics"]["gpu__time_duration.sum"]["mean"] == 1117.5          # thousands separators handled
    req = ["gpu__time_duration.sum", "sm__pipe_tensor_cycles_active.avg.pct_of_peak_sustained_elapsed", "lts__t_sector_hit_rate.pct"]
    cl = parse_ncu.classify(p, req)
    assert cl["dm_gu_kernel"]["gpu__time_duration.sum"] == "present"
    assert cl["dm_gu_kernel"]["sm__pipe_tensor_cycles_active.avg.pct_of_peak_sustained_elapsed"] == "not_applicable"      # n/a cell
    assert cl["gemm_kernel"]["sm__pipe_tensor_cycles_active.avg.pct_of_peak_sustained_elapsed"] == "present"
    assert cl["gemm_kernel"]["lts__t_sector_hit_rate.pct"] == "not_collected"                                             # no column
def test_ncu_details_text():
    text = ("  dm_gu_kernel (170, 1, 1)x(256, 1, 1), Context 1, Stream 7, Device 0, CC 12.0\n    Section: GPU Speed Of Light Throughput\n"
            "    ----------------------- ----------- ------------\n    Metric Name             Metric Unit Metric Value\n"
            "    DRAM Throughput                   %        81.20\n    Duration                     usecond        12.30\n")
    k = parse_ncu.parse_details(text)
    assert k[0]["kernel"] == "dm_gu_kernel" and k[0]["stream"] == 7
    assert k[0]["metrics"]["DRAM Throughput"] == ("%", 81.2) and k[0]["metrics"]["Duration"][1] == 12.3
def test_metrics_supported_on_gb202():
    assert metrics.validate(metrics.QUERY_FILE.read_text()) == []
    assert metrics.validate("dram__throughput  Ratio  %  x\n") != []
    assert "--metrics" in metrics.ncu_args()
def test_ncu_graph_granularity_rows_parse_like_kernels():
    """Synthetic graph-granularity export (the layout is ASSUMED from `--graph-profiling graph`: one row per graph workload, named by the graph; no capture exists
    yet, FEAT-006 cell o2-ncu-graph-probe produces the first). The parser needs no change: a graph row is a launch whose name is the graph's."""
    text = ('==PROF== Connected to process 1\n"ID","Process ID","Process Name","Kernel Name","Context","Stream","Device","gpu__time_duration.sum"\n'
            '"","","","","","","","nsecond"\n"0","1","basalt","graph_0x1f","1","7","0","3719645"\n"1","1","basalt","graph_0x1f","1","7","0","3720101"\n')
    p = parse_ncu.parse_raw_csv(text)
    assert [l["kernel"] for l in p["launches"]] == ["graph_0x1f", "graph_0x1f"]
    agg = parse_ncu.aggregate(p, ["gpu__time_duration.sum"])["graph_0x1f"]
    assert agg["launches"] == 2 and agg["metrics"]["gpu__time_duration.sum"]["min"] == 3719645.0
    assert parse_ncu.classify(p, ["gpu__time_duration.sum", "dram__bytes_op_read.sum"])["graph_0x1f"] == {
        "gpu__time_duration.sum": "present", "dram__bytes_op_read.sum": "not_collected"}
