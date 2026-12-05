#!/usr/bin/env python3
"""FIREBREAK sustained six-agent continuous-batching workload (CPU side client; the server is the system under test).
The Q v2 six-session correctness run had 185 of 190 verify windows at width 1: it proved isolation, not concurrent speculative throughput. This workload keeps
`--agents` (6) clients busy at once, each looping over its own seeded sequence of requests with a seeded think time (0.2 to 1.0 s) between a reply and the next
request, against one server started with `--max-running` at least the agent count, so requests overlap for the whole measured window.
Requests: the graded task set of task_eval.py at 8K context (structured, tool_call, coding, retrieval at 8K; the 32K retrievals are left out) and the two
novel_code-8K workloads of gen_spec_workloads.py (ungraded, they supply decode-heavy load). Phases (seconds, defaults 30 / 240 / 30): warmup (agents run, nothing counted),
measure (counted), drain (no new requests; in-flight ones finish). A request counts when it was submitted inside the measure window; its tokens are attributed to
the window in proportion to the share of its content events that fell inside it (a speculative round delivers several tokens in one event).
  agent_load.py --base-url URL --out DIR [--agents 6] [--seed N] [--warmup 30 --measure 240 --drain 30] [--draft-log FILE] [--speculative]
                [--workloads DIR] [-- SERVER_COMMAND]
Report (report.json): per-agent tok/s, aggregate tok/s, Jain fairness of the per-agent tok/s, TTFT P50/P95/P99, request latency P95/P99, inter-token gap P95/P99,
validated tasks (the task_eval checkers; novel_code is ungraded and never counts) per GPU-hour from the harness wall time, and with --draft-log the fraction of
verify windows wider than 1. On a speculative arm a fraction below 25 % marks the cell `not_speculative_concurrency`: it measured batching, not concurrent speculation.
Exit 0 when the run completed and every agent finished at least one measured request, 1 otherwise, 2 on bad usage."""
from __future__ import annotations
import argparse
import json
import pathlib
import sys
import threading
import time
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_spec_workloads as gw  # noqa: E402
import spec_bench_client as sbc  # noqa: E402
import task_eval as te  # noqa: E402
ROOT = HERE.parents[1]
WORKLOADS = ROOT / "results" / "wildfire" / "firebreak" / "workloads"
NOVEL_ITEMS = ("novel_code-8K-0", "novel_code-8K-1")
SPECULATIVE_WIDTH_MIN = 0.25
THINK_S = (0.2, 1.0)
def graded_ids() -> list[str]:
    return [t["id"] for t in te.all_tasks() if not (t["kind"] == "retrieval" and t["approx_prompt_tokens"] > 8192)]
def agent_schedule(seed: int, agent: int, n: int = 400) -> list[dict]:
    """The agent's request sequence: a pure function of (seed, agent). 70 % graded tasks, 30 % novel code; think time uniform in THINK_S."""
    r = gw.Rng(seed * 1000003 + agent * 7919 + 11)
    tasks = graded_ids()
    out = []
    for _ in range(n):
        pick = r.next() % 10
        item = tasks[r.next() % len(tasks)] if pick < 7 else NOVEL_ITEMS[r.next() % len(NOVEL_ITEMS)]
        out.append({"item": item, "think_s": round(THINK_S[0] + (r.next() % 1000) / 1000.0 * (THINK_S[1] - THINK_S[0]), 3)})
    return out
def request_for(item: str, workloads: pathlib.Path = WORKLOADS) -> tuple[list[dict], int]:
    if item in NOVEL_ITEMS:
        e = json.loads((workloads / "workloads.json").read_text())["items"][item]
        return gw.messages_for(e["recipe"]), e["max_new"]
    t = next(t for t in te.all_tasks() if t["id"] == item)
    return te.messages(t), te.MAX_NEW[t["kind"]]
# ---------------------------------------------------------------- metrics (pure)
def jain(xs: list[float]) -> float | None:
    """Jain's fairness index (sum x)^2 / (n sum x^2): 1.0 for equal shares, 1/n when one agent takes everything; None for no throughput at all."""
    s2 = sum(x * x for x in xs)
    return (sum(xs) ** 2) / (len(xs) * s2) if xs and s2 > 0 else None
def tokens_in_window(rec: dict, w0: float, w1: float) -> float:
    st = rec["stamps"]
    if not st or not rec.get("completion_tokens"):
        return 0.0
    return rec["completion_tokens"] * sum(1 for t in st if w0 <= t < w1) / len(st)
def pct(values, q):
    return te.percentile(values, q)
def compute_metrics(recs: list[dict], agents: int, w0: float, w1: float, wall_s: float, graded_pass: dict | None = None) -> dict:
    """recs: one per request with t_submit, t_end, stamps (all in the same clock as w0, w1), completion_tokens, agent, ok. Counted: submitted in [w0, w1)."""
    counted = [r for r in recs if w0 <= r["t_submit"] < w1 and r.get("ok")]
    span = w1 - w0
    per_agent = {a: sum(tokens_in_window(r, w0, w1) for r in recs if r["agent"] == a and r.get("ok")) / span for a in range(agents)}
    ttft = [(r["stamps"][0] - r["t_submit"]) * 1000 for r in counted if r["stamps"]]
    lat = [(r["t_end"] - r["t_submit"]) * 1000 for r in counted]
    gaps = [(b - a) * 1000 for r in counted for a, b in zip(r["stamps"], r["stamps"][1:])]
    validated = sum(1 for r in counted if graded_pass and graded_pass.get(r["key"]))
    graded = sum(1 for r in counted if graded_pass is not None and r["key"] in graded_pass)
    return {"window_s": span, "per_agent_tok_s": {str(a): v for a, v in per_agent.items()}, "aggregate_tok_s": sum(per_agent.values()),
            "jain_fairness": jain(list(per_agent.values())), "min_agent_over_mean": (min(per_agent.values()) / (sum(per_agent.values()) / agents)) if sum(per_agent.values()) > 0 else None,
            "ttft_ms": {"p50": pct(ttft, 50), "p95": pct(ttft, 95), "p99": pct(ttft, 99), "n": len(ttft)},
            "latency_ms": {"p50": pct(lat, 50), "p95": pct(lat, 95), "p99": pct(lat, 99), "n": len(lat)},
            "inter_token_ms": {"p50": pct(gaps, 50), "p95": pct(gaps, 95), "p99": pct(gaps, 99), "n": len(gaps)},
            "requests_counted": len(counted), "requests_per_agent": {str(a): sum(1 for r in counted if r["agent"] == a) for a in range(agents)},
            "graded_requests": graded, "validated_tasks": validated, "wall_s": wall_s,
            "validated_tasks_per_gpu_hour": validated * 3600.0 / wall_s if wall_s > 0 else None,
            "validated_tasks_per_gpu_hour_basis": "harness wall time (warmup + measure + drain), not the measure window alone"}
def width_fraction(draft_log_text: str) -> dict:
    import spec_counters as sc
    d = sc.parse_draft_log(draft_log_text)
    wh = d["width_hist"]
    total = sum(wh.values())
    wide = sum(v for t, v in wh.items() if t > 1)
    return {"windows": total, "wider_than_1": wide, "fraction": wide / total if total else None, "width_hist": {str(t): v for t, v in wh.items()}}
def cell_status(width: dict | None, speculative: bool) -> str:
    if not speculative:
        return "non_speculative_arm"
    if width is None or width["fraction"] is None:
        return "width_fraction_unknown"
    return "not_speculative_concurrency" if width["fraction"] < SPECULATIVE_WIDTH_MIN else "speculative_concurrency"
# ---------------------------------------------------------------- the run
def run_load(base_url: str, agents: int, seed: int, warmup: float, measure: float, drain: float, workloads=WORKLOADS, stream=sbc.stream_chat, think_scale: float = 1.0):
    """Runs the agents; returns (records, (w0, w1), wall_s). Times are time.monotonic()."""
    t_start = time.monotonic()
    w0, w1 = t_start + warmup, t_start + warmup + measure
    stop_submit = w1
    recs: list[dict] = []
    lock = threading.Lock()
    def agent_loop(a: int):
        seq = agent_schedule(seed, a)
        i = 0
        while time.monotonic() < stop_submit:
            step = seq[i % len(seq)]
            i += 1
            msgs, mx = request_for(step["item"], workloads)
            raw = stream(base_url, msgs, mx)
            m = sbc.request_metrics(raw)
            rec = {"agent": a, "seq": i, "item": step["item"], "key": f"{a}:{i}", "t_submit": raw["t_submit"], "t_end": raw["t_end"], "stamps": raw["stamps"],
                   "completion_tokens": m["completion_tokens"], "prompt_tokens": m["prompt_tokens"], "finish_reason": m["finish_reason"], "ok": m["counts_valid"],
                   "error": m["error"], "text": raw["text"]}
            with lock:
                recs.append(rec)
            end = time.monotonic() + step["think_s"] * think_scale
            while time.monotonic() < min(end, stop_submit):
                time.sleep(0.01)
    threads = [threading.Thread(target=agent_loop, args=(a,), daemon=True) for a in range(agents)]
    for th in threads:
        th.start()
    for th in threads:
        th.join(timeout=warmup + measure + drain + 600)
    return recs, (w0, w1), time.monotonic() - t_start
def grade_requests(recs: list[dict], w0: float, w1: float) -> dict:
    """{key: passed} for the graded requests submitted in the window (checkers run after the load, so they never compete with it for the CPU)."""
    tasks = {t["id"]: t for t in te.all_tasks()}
    out = {}
    for r in recs:
        if w0 <= r["t_submit"] < w1 and r.get("ok") and r["item"] in tasks:
            out[r["key"]] = bool(te.CHECKERS[tasks[r["item"]]["kind"]](r["text"], tasks[r["item"]])["pass"])
    return out
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base-url", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--agents", type=int, default=6)
    ap.add_argument("--seed", type=int, default=20260101)
    ap.add_argument("--warmup", type=float, default=30.0)
    ap.add_argument("--measure", type=float, default=240.0)
    ap.add_argument("--drain", type=float, default=30.0)
    ap.add_argument("--draft-log")
    ap.add_argument("--speculative", action="store_true", help="the arm speculates: apply the width-fraction guard")
    ap.add_argument("--workloads", default=str(WORKLOADS))
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = []
    if "--" in argv:
        i = argv.index("--")
        argv, cmd = argv[:i], argv[i + 1:]
    a = ap.parse_args(argv)
    if a.agents < 1 or a.measure <= 0:
        print("agent_load: --agents and --measure must be positive", file=sys.stderr)
        return 2
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    proc = None
    if cmd:
        from server_regress.client import ServerProc
        proc = ServerProc(cmd, a.base_url, str(out / "server"))
        if not proc.start():
            print(json.dumps({"server": "did not become healthy", "stop": proc.stop()}))
            return 1
    try:
        recs, (w0, w1), wall = run_load(a.base_url, a.agents, a.seed, a.warmup, a.measure, a.drain, pathlib.Path(a.workloads))
    finally:
        stop = proc.stop() if proc else None
    passed = grade_requests(recs, w0, w1)
    rep = compute_metrics(recs, a.agents, w0, w1, wall, passed)
    width = None
    if a.draft_log and pathlib.Path(a.draft_log).exists():
        width = width_fraction(pathlib.Path(a.draft_log).read_text(errors="replace"))
    rep.update({"width": width, "cell_status": cell_status(width, a.speculative), "agents": a.agents, "seed": a.seed, "phases_s": {"warmup": a.warmup, "measure": a.measure, "drain": a.drain},
                "server_stop": stop, "task_set": graded_ids() + list(NOVEL_ITEMS)})
    t0 = w0 - a.warmup
    (out / "requests.json").write_text(json.dumps([{k: (round(v - t0, 4) if k in ("t_submit", "t_end") else ([round(x - t0, 4) for x in v] if k == "stamps" else v)) for k, v in r.items() if k != "text"}
                                                  for r in recs], indent=1) + "\n")
    (out / "report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: rep[k] for k in ("aggregate_tok_s", "jain_fairness", "validated_tasks_per_gpu_hour", "cell_status", "requests_counted")}, sort_keys=True))
    return 0 if all(v > 0 for v in rep["requests_per_agent"].values()) else 1
if __name__ == "__main__":
    sys.exit(main())
