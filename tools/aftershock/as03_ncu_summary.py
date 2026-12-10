#!/usr/bin/env python3
"""AS-03: the k_mid rows of an ncu raw-page CSV as a table of the metrics the pair-phase analysis uses (median over the profiled launches).

    python3 as03_ncu_summary.py RAW.csv [--json OUT.json]      (RAW.csv: ncu -i REPORT --page raw --csv --print-metric-instances values)
Units: as in the ncu CSV (gpu__time_duration us, fbpa__dram_read_bytes Mbyte, dram__bytes.sum.per_second Tbyte/s).
Exit 1 if there is no k_mid row or a key metric is missing (the verdict of the job that calls it)."""
import csv, json, statistics, sys
KEYS = ["gpu__time_duration.sum", "dram__bytes.sum.per_second", "dram__throughput.avg.pct_of_peak_sustained_elapsed", "fbpa__dram_read_bytes.sum", "fbpa__dram_read_bytes.avg", "fbpa__dram_read_bytes.max", "fbpa__dram_read_bytes.min",
        "lts__t_sectors_srcunit_tex_op_read.sum", "lts__t_sectors_srcunit_tex_op_read_lookup_hit.sum", "lts__t_requests_srcunit_tex_op_read.sum",
        "l1tex__data_bank_conflicts_pipe_lsu_mem_shared_op_ld.sum", "l1tex__data_pipe_lsu_wavefronts_mem_shared_op_ld.sum",
        "l1tex__data_bank_conflicts_pipe_lsu_mem_shared.sum", "l1tex__data_pipe_lsu_wavefronts_mem_shared.sum", "launch__registers_per_thread",
        "sm__warps_active.avg.pct_of_peak_sustained_active", "smsp__inst_executed.sum", "launch__occupancy_limit_registers", "launch__shared_mem_per_block_dynamic",
        "launch__grid_size", "launch__block_size", "smsp__average_warp_latency_issue_stalled_barrier.ratio" ]
def num(x):
    try: return float(str(x).split()[0].replace(",", ""))
    except ValueError: return None
def main():
    lines = [l for l in open(sys.argv[1]) if not l.startswith("==")]
    rows = list(csv.reader(lines))
    hdr = rows[0]
    ix = {h: i for i, h in enumerate(hdr)}
    kn = ix["Kernel Name"]
    data = [r for r in rows[1:] if len(r) == len(hdr) and "k_mid" in r[kn]]
    out = {"launches": len(data), "metrics": {}, "stall_cols": {}}
    stall = [h for h in hdr if "warp_issue_stalled" in h and h.endswith("per_warp_active.pct")]
    for k in KEYS + stall:
        if k in ix:
            v = [num(r[ix[k]]) for r in data]
            v = [x for x in v if x is not None]
            if v: out["metrics"][k] = statistics.median(v)
    print("k_mid launches:", len(data))
    for k, v in sorted(out["metrics"].items()):
        print("  %-80s %s" % (k, v))
    if "--json" in sys.argv:
        json.dump(out, open(sys.argv[sys.argv.index("--json") + 1], "w"), indent=1)
    need = ["gpu__time_duration.sum", "fbpa__dram_read_bytes.sum", "launch__registers_per_thread"]
    sys.exit(0 if data and all(k in out["metrics"] for k in need) else 1)
main()
