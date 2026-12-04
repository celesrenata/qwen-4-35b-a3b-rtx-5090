"""Nsight Compute metric list for the stage-2 campaign. Names are `base.suffix`; every base is validated against
`ncu --query-metrics --chip gb202` output (results/wildfire/nsight/ncu-metrics-gb202.txt, captured without a GPU).
Launch statistics and occupancy limits are not queryable metrics; they come from the LaunchStats and Occupancy sections."""
from __future__ import annotations
import pathlib
ROOT = pathlib.Path(__file__).resolve().parents[3]
QUERY_FILE = ROOT / "results" / "wildfire" / "nsight" / "ncu-metrics-gb202.txt"
SECTIONS = ("LaunchStats", "Occupancy", "SpeedOfLight", "MemoryWorkloadAnalysis", "SourceCounters", "WorkloadDistribution")
METRICS = {
    "time": ["gpu__time_duration.sum"],
    "memory_throughput": ["dram__throughput.avg.pct_of_peak_sustained_elapsed", "dram__bytes_op_read.sum", "dram__bytes_op_write.sum",
                          "lts__throughput.avg.pct_of_peak_sustained_elapsed", "l1tex__throughput.avg.pct_of_peak_sustained_elapsed"],
    "cache": ["l1tex__t_sector_hit_rate.pct", "lts__t_sector_hit_rate.pct"],
    "tensor": ["sm__pipe_tensor_cycles_active.avg.pct_of_peak_sustained_elapsed",
               "sm__inst_executed_pipe_tensor_subpipe_imma.sum", "sm__inst_executed_pipe_tensor_subpipe_hmma.sum"],
    "occupancy": ["sm__warps_active.avg.pct_of_peak_sustained_active"],
    "local_memory": ["l1tex__t_bytes_pipe_lsu_mem_local_op_ld.sum", "l1tex__t_bytes_pipe_lsu_mem_local_op_st.sum"],
    "warp_stalls": ["smsp__average_warp_latency_issue_stalled_long_scoreboard.ratio", "smsp__average_warp_latency_issue_stalled_short_scoreboard.ratio",
                    "smsp__average_warp_latency_issue_stalled_barrier.ratio", "smsp__average_warp_latency_issue_stalled_math_pipe_throttle.ratio",
                    "smsp__average_warp_latency_issue_stalled_wait.ratio", "smsp__average_warp_latency_issue_stalled_membar.ratio"],
    "execution_efficiency": ["smsp__issue_active.avg.pct_of_peak_sustained_active", "smsp__thread_inst_executed_per_inst_executed.ratio",
                             "smsp__inst_executed.sum"],
}
def all_metrics() -> list[str]:
    return [m for g in METRICS.values() for m in g]
def base(name: str) -> str:
    return name.split(".", 1)[0]
def query_names(text: str) -> set[str]:
    """Metric names (first column) of `ncu --query-metrics` output."""
    out = set()
    for line in text.splitlines():
        parts = line.split()
        if parts and "__" in parts[0] and not set(parts[0]) <= {"-"}:
            out.add(parts[0])
    return out
def validate(query_text: str) -> list[str]:
    """Metrics whose base name the chip's query list does not contain (empty when all are supported)."""
    known = query_names(query_text)
    return [m for m in all_metrics() if base(m) not in known]
def ncu_args() -> list[str]:
    a = []
    for s in SECTIONS:
        a += ["--section", s]
    return a + ["--metrics", ",".join(all_metrics())]
if __name__ == "__main__":
    bad = validate(QUERY_FILE.read_text())
    print("unsupported:", bad or "none")
    raise SystemExit(1 if bad else 0)
