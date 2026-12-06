#!/usr/bin/env python3
"""Campaign H ch-w1-r1 offline trace analysis supplement (CPU only; reads raw/ and index copies under /tmp, never writes raw files).
Writes CSV/JSON tables next to this file. The repo's gridlock_trace.py / gridlock_critical_path.py (parallel, 16 workers) are run separately; they read the
kernel table only, and these traces were taken with --cuda-graph-trace=graph, so this script reads GRAPH_TRACE, RUNTIME and SYNCHRONIZATION tables directly."""
import collections, csv, glob, json, pathlib, re, sqlite3, statistics, subprocess, sys
import numpy as np

HERE = pathlib.Path(__file__).resolve().parent
RAW = HERE.parent / "raw" / "run"
REPO = HERE.parents[2]
T = HERE / "tables"
T.mkdir(exist_ok=True)


def wcsv(name, rows, cols):
    with open(T / name, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, "") if isinstance(r, dict) else r[i] for i, c in enumerate(cols)] if isinstance(r, dict) else r)


def jl(p):
    return [json.loads(x) for x in pathlib.Path(p).read_text().splitlines() if x.strip()]


def med(x):
    x = [v for v in x if v is not None]
    return statistics.median(x) if x else None


# ---------------------------------------------------------------- labels (the repo's own rule, recomputed offline)
def labels():
    cells = []
    for pre, arm, lv in (("h04", "s0", None), ("h05", "mtp2", None)):
        cells += [f"{pre}-conc-{arm}-off-upgl:off", f"{pre}-conc-{arm}-host-upgl:host", f"{pre}-conc-{arm}-expert-upgl:expert",
                  f"{pre}-ctl-{arm}-l1-upgl:ctl", f"{pre}-trace-{arm}-l1-upgl:trace:{pre}-ctl-{arm}-l1-upgl"]
        cells += [f"{pre}-{k}-{arm}-l{n}-upgl:{kind}" for n in (2, 4) for k, kind in (("ctl", "ctl"), ("trace", "trace"))]
    cells += ["h08-conc6-s0-host-upgl:host", "h08-conc6-mtp2-host-upgl:host"]
    args = []
    for c in cells:
        args += ["--cell", c]
    out = HERE / "labels-recomputed.json"
    subprocess.run([sys.executable, str(REPO / "tools/wildfire/h_evidence.py"), "classify", "--verdict", str(RAW / "h01-verdict/verdict.json"),
                    "--root", str(RAW), "--plan", "H-04+H-05+H-08(recomputed offline)", *args, "--out", str(out)], check=True, cwd=REPO)
    d = json.loads(out.read_text())
    # analysis override: the repo gate labels a trace cell by clean shutdown + profiled/unprofiled ratio only. These two trace cells exited rc 1 (nsys --duration ended the
    # target server mid-run, 3 of 12/13 requests failed), their plans aborted, and the ratio covers whole-run rates of 9/10 completed bursts: not qualified performance evidence.
    for cid, rec in d["cells"].items():
        if rec["kind"] == "trace" and rec["label"] == "qualified":
            rec["gate_label"] = "qualified"
            rec["label"] = "diagnostic_only"
            rec["reasons"].append("ANALYSIS OVERRIDE: mechanical gate said quantitative, but the cell failed (rc 1), the server was terminated at the nsys --duration end, 3 requests errored, and its plan aborted afterwards")
    out.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    return d


# ---------------------------------------------------------------- concurrency throughput
sys.path.insert(0, str(REPO / "tools/wildfire"))
import h_evidence as he  # noqa: E402


def throughput(lab):
    rows = []
    cells = []
    for pre, arm in (("h04", "s0"), ("h05", "mtp2")):
        cells += [(arm, f"{pre}-conc-{arm}-off-upgl", [1, 2, 4]), (arm, f"{pre}-conc-{arm}-host-upgl", [1, 2, 4]),
                  (arm, f"{pre}-conc-{arm}-expert-upgl", [1, 2, 4]), (arm, f"{pre}-ctl-{arm}-l1-upgl", [1]), (arm, f"{pre}-trace-{arm}-l1-upgl", [1]),
                  (arm, f"h08-conc6-{arm}-host-upgl", [6])]
    for arm, cid, levels in cells:
        rep = json.loads((RAW / cid / "report.json").read_text())
        label = lab["cells"].get(cid, {}).get("label", "diagnostic_only")
        base = None
        for lv in levels:
            bs = [b for b in rep["bursts"] if b["level"] == lv]
            ok = [b for b in bs if b.get("aggregate_tok_s_in_saturation_window") is not None]
            agg = [b["aggregate_tok_s_in_saturation_window"] for b in ok]
            per = [x for b in ok for x in b["server_decode_tok_s_per_request"]]
            ov = [b["overlap"] for b in ok]
            rows.append(dict(arm=arm, cell=cid, level=lv, label=label, bursts=len(bs), bursts_with_data=len(ok),
                             bursts_overlap_ge_0_80=sum(1 for o in ov if o is not None and o >= 0.8),
                             agg_tok_s_median=round(med(agg), 1) if agg else "", agg_tok_s_min=round(min(agg), 1) if agg else "",
                             agg_tok_s_max=round(max(agg), 1) if agg else "", per_request_tok_s_p50=med(per) if per else "",
                             min_overlap=min(ov) if ov else "", tokens_in_window=med([b["tokens_in_saturation_window"] for b in ok]) if ok else ""))
    # scaling versus level 1 of the same cell (only where the cell has level 1) and versus the off cell
    byc = {(r["cell"], r["level"]): r for r in rows}
    for r in rows:
        l1 = byc.get((r["cell"], 1))
        r["scaling_vs_level1_same_cell"] = round(r["agg_tok_s_median"] / l1["agg_tok_s_median"], 3) if l1 and r["agg_tok_s_median"] != "" and l1["agg_tok_s_median"] != "" else ""
    cols = ["arm", "cell", "level", "label", "bursts", "bursts_with_data", "bursts_overlap_ge_0_80", "agg_tok_s_median", "agg_tok_s_min", "agg_tok_s_max",
            "per_request_tok_s_p50", "scaling_vs_level1_same_cell", "min_overlap", "tokens_in_window"]
    wcsv("throughput_by_level.csv", [[r.get(c, "") for c in cols] for r in rows], cols)
    # post-hoc H-08 comparison against the same-arm conc host cell (levels 1,2,4) because the frozen reference cells (ctl l2/l4) never ran
    post = {}
    for arm, pre in (("s0", "h04"), ("mtp2", "h05")):
        for ref in ("host", "off"):
            lv = {}
            for L in (1, 2, 4):
                lv[L] = he.level_summary(json.loads((RAW / f"{pre}-conc-{arm}-{ref}-upgl" / "report.json").read_text()), L)
            lv[6] = he.level_summary(json.loads((RAW / f"h08-conc6-{arm}-host-upgl" / "report.json").read_text()), 6)
            post[f"{arm}_ref_{ref}"] = {"decision_with_frozen_thresholds": he.decide(lv), "levels": lv,
                                        "status": f"POST-HOC (not the frozen criterion): reference is the {pre} conc {ref} cell (levels 1,2,4), because the frozen ctl l2/l4 cells never ran; level 6 is the H-08 host cell; never qualified"}
    (HERE / "h08_posthoc_comparison.json").write_text(json.dumps(post, indent=1, default=str) + "\n")
    return rows, post


# ---------------------------------------------------------------- expert statistics
def expert_stats():
    out = []
    for cid in ("h01-expert-mtp2-upgl", "h04-conc-s0-expert-upgl", "h05-conc-mtp2-expert-upgl"):
        ev = [e for e in jl(RAW / cid / "sched.jsonl") if e["ev"] == "expert"]
        g = collections.defaultdict(list)
        for e in ev:
            g[(e["path"], e["segs"], e["rows"])].append(e)
        for (path, segs, rows), es in sorted(g.items(), key=lambda kv: (kv[0][1], kv[0][2], kv[0][0])):
            f = lambda k: [e[k] for e in es if e.get(k) is not None]
            ent = np.mean(f("entries"))
            out.append(dict(cell=cid, path=path, sessions_segs=segs, packed_rows=rows, iterations=len(es), entries_per_iter=round(float(ent), 1),
                            union_per_layer_mean=round(float(np.mean(f("unique_mean"))), 3), union_per_layer_p5=round(float(np.percentile([e["unique_mean"] for e in es], 5)), 2),
                            union_per_layer_p95=round(float(np.percentile([e["unique_mean"] for e in es], 95)), 2),
                            union_of_256=round(float(np.mean(f("unique_mean"))) / 256, 4),
                            union_over_entries=round(float(np.mean(f("unique_mean"))) / float(ent), 4),
                            occupancy_mean=round(float(np.mean(f("occupancy_mean"))), 3), tokens_per_expert_max_mean=round(float(np.mean(f("tokens_per_expert_max"))), 3),
                            overlap_mean=round(float(np.mean(f("overlap_mean"))), 3) if f("overlap_mean") else "", shared_mean=round(float(np.mean(f("shared_mean"))), 3) if f("shared_mean") else "",
                            weight_GB_unique=round(float(np.mean(f("weight_bytes_unique"))) / 1e9, 3), weight_GB_per_entry_basis=round(float(np.mean(f("weight_bytes_per_entry"))) / 1e9, 3),
                            repeat_GB_avoided=round(float(np.mean(f("repeat_bytes_avoided"))) / 1e9, 3),
                            reuse_fraction=round(float(np.mean(f("repeat_bytes_avoided"))) / float(np.mean(f("weight_bytes_per_entry"))), 4),
                            traffic_GB_per_row=round(float(np.mean(f("weight_bytes_unique"))) / 1e9 / rows, 3),
                            device_planned_dm=sum(1 for e in es if e.get("dm"))))
    cols = list(out[0].keys())
    wcsv("expert_stats_by_geometry.csv", [[r[c] for c in cols] for r in out], cols)
    return out


# ---------------------------------------------------------------- scheduler events: graph, sync, dispatch flags, GDN state traffic
def sched_summary():
    rows, sync_rows, kp_rows = [], [], []
    for cd in sorted(glob.glob(str(RAW / "h0*-*upgl"))):
        cid = pathlib.Path(cd).name
        f = pathlib.Path(cd) / "sched.jsonl"
        if not f.exists():
            continue
        ev = jl(f)
        its = [e for e in ev if e["ev"] == "iter"]
        kp = [e for e in ev if e["ev"] == "kpath"]
        end = [e for e in ev if e["ev"] == "end"]
        if "active_count" not in (its[0] if its else {}):
            continue  # expert arms carry no scheduler fields
        gm = collections.Counter((e.get("graph"), e.get("graph_mode")) for e in its)
        dec = [e for e in its if e["prefill_tokens"] == 0]
        dur = np.array([e["t_end_ns"] - e["t_ns"] for e in its], float) / 1e6
        syn = [s for e in its for s in e.get("sync", [])]
        sync_ms = sum(s["ns"] for s in syn) / 1e6
        by_active = collections.defaultdict(list)
        for e in dec:
            by_active[e["active_count"]].append(e)
        for a, es in sorted(by_active.items()):
            d = np.array([e["t_end_ns"] - e["t_ns"] for e in es], float) / 1e6
            s_ns = np.array([sum(s["ns"] for s in e.get("sync", [])) for e in es], float) / 1e6
            rows.append(dict(cell=cid, active=a, iterations=len(es), packed_rows_mean=round(float(np.mean([e["packed_rows"] for e in es])), 2),
                             serviced_mean=round(float(np.mean([len(e["serviced"]) for e in es])), 2), target_calls_mean=round(float(np.mean([e["target_calls"] for e in es])), 3),
                             iter_ms_median=round(float(np.median(d)), 3), iter_ms_p95=round(float(np.percentile(d, 95)), 3), sync_ms_per_iter_mean=round(float(s_ns.mean()), 3),
                             sync_share_of_iter=round(float(s_ns.sum() / d.sum()), 4), graph_replay_frac=round(sum(1 for e in es if e.get("graph_mode") == "replay") / len(es), 4),
                             path_batch_frac=round(sum(1 for e in es if e["path"] == "batch") / len(es), 3),
                             state_snapshot=sum(e["state_snapshot"] for e in es), state_commit=sum(e["state_commit"] for e in es), state_restore=sum(e["state_restore"] for e in es)))
        c = collections.Counter((s["reason"], s["site"]) for s in syn)
        for (r, s), n in c.items():
            tot = sum(x["ns"] for x in syn if x["reason"] == r and x["site"] == s) / 1e6
            sync_rows.append(dict(cell=cid, reason=r, site=s, count=n, total_ms=round(tot, 2), mean_us=round(tot / n * 1e3, 1), share_of_iteration_time=round(tot / float(dur.sum()), 4)))
        for k in kp:
            kp_rows.append(dict(cell=cid, path=k["path"], graph_key=k["graph_key"], rows=k["rows"], zero_doorbell=k["zero_doorbell"], device_planned_tail=k["device_planned_tail"],
                                dm_rows=k["dm_rows"], pdl=k.get("pdl"), pdl_launches=k.get("pdl_launches"), layers_in_graph=k.get("layers_in_graph"), head_screened=k.get("head_screened")))
        rows.append(dict(cell=cid, active="ALL", iterations=len(its), graph_replay_frac=round(sum(v for k, v in gm.items() if k[1] == "replay") / len(its), 4),
                         graph_modes=";".join(f"{k[0]}/{k[1]}={v}" for k, v in gm.items()), dropped=end[0].get("dropped") if end else "", iter_ms_median=round(float(np.median(dur)), 3),
                         sync_ms_per_iter_mean=round(sync_ms / len(its), 3)))
    cols = ["cell", "active", "iterations", "packed_rows_mean", "serviced_mean", "target_calls_mean", "iter_ms_median", "iter_ms_p95", "sync_ms_per_iter_mean", "sync_share_of_iter",
            "graph_replay_frac", "path_batch_frac", "state_snapshot", "state_commit", "state_restore", "graph_modes", "dropped"]
    wcsv("scheduler_by_active_sessions.csv", [[r.get(c, "") for c in cols] for r in rows], cols)
    c2 = ["cell", "reason", "site", "count", "total_ms", "mean_us", "share_of_iteration_time"]
    wcsv("scheduler_sync_sites.csv", [[r[c] for c in c2] for r in sync_rows], c2)
    c3 = ["cell", "path", "graph_key", "rows", "zero_doorbell", "device_planned_tail", "dm_rows", "pdl", "pdl_launches", "layers_in_graph", "head_screened"]
    wcsv("kpath_events.csv", [[r[c] for c in c3] for r in kp_rows], c3)
    return rows, sync_rows, kp_rows


# ---------------------------------------------------------------- nsys (graph-trace) tables, from the /tmp index copies made by the parallel analyzer
def union(iv):
    iv = sorted(iv)
    out = []
    for s, e in iv:
        if out and s <= out[-1][1]:
            if e > out[-1][1]:
                out[-1][1] = e
        else:
            out.append([s, e])
    return out


def meas(iv):
    return sum(e - s for s, e in iv)


def inter(a, b):
    i = j = 0
    out = []
    while i < len(a) and j < len(b):
        s, e = max(a[i][0], b[j][0]), min(a[i][1], b[j][1])
        if e > s:
            out.append([s, e])
        if a[i][1] < b[j][1]:
            i += 1
        else:
            j += 1
    return out


def minus(a, b):
    out = []
    for s, e in a:
        cur = s
        for bs, be in b:
            if be <= cur:
                continue
            if bs >= e:
                break
            if bs > cur:
                out.append([cur, bs])
            cur = max(cur, be)
            if cur >= e:
                break
        if cur < e:
            out.append([cur, e])
    return out


def clip(iv, lo, hi):
    return [[max(s, lo), min(e, hi)] for s, e in iv if min(e, hi) > max(s, lo)]


def nsys(cid, arm):
    f = glob.glob(f"/tmp/gridlock-index/{cid}.*.indexed.sqlite")[0]
    con = sqlite3.connect(f"file:{f}?mode=ro", uri=True)
    q = lambda s: con.execute(s).fetchall()
    sysclk = q("select systemClockNs, utcEpochNs from TARGET_INFO_SESSION_START_TIME")[0]
    t0 = sysclk[0]
    names = dict(q("select id,value from StringIds"))
    rt = q("select r.start,r.end,r.nameId,r.correlationId from CUPTI_ACTIVITY_KIND_RUNTIME r")
    api = collections.defaultdict(lambda: [0, 0])
    for s, e, n, c in rt:
        k = re.sub(r"_v\d+$", "", names[n])
        api[k][0] += 1
        api[k][1] += e - s
    gt = q("select start,end,graphId,correlationId,streamId from CUPTI_ACTIVITY_KIND_GRAPH_TRACE order by start")
    kern = q("select k.start,k.end,k.demangledName from CUPTI_ACTIVITY_KIND_KERNEL k")
    memc = q("select start,end,bytes,copyKind from CUPTI_ACTIVITY_KIND_MEMCPY")
    syncs = q("select start,end,syncType from CUPTI_ACTIVITY_KIND_SYNCHRONIZATION")
    sync_enum = dict(q("select id,name from ENUM_CUPTI_SYNC_TYPE"))
    gev = q("select start,end,eventClass,graphId from CUDA_GRAPH_EVENTS")
    clsn = dict(q("select id,label from ENUM_NSYS_EVENT_CLASS")) if True else {}
    ev = jl(HERE / "events" / f"{cid}.iter.jsonl")
    its = [(e["t_ns"] - t0, e["t_end_ns"] - t0, e) for e in ev]
    lo_tr, hi_tr = min(g[0] for g in gt), max(g[1] for g in gt)
    in_win = [(a, b, e) for a, b, e in its if b >= lo_tr and a <= hi_tr]
    info = dict(cell=cid, arm=arm, trace_start_ns=int(lo_tr), trace_end_ns=int(hi_tr), events_total=len(its), events_in_trace_window=len(in_win),
                kernel_rows=len(kern), kernel_names=sorted({names[k[2]] for k in kern}), graph_launches=len(gt), memcpy_rows=len(memc),
                memcpy_bytes_by_kind=dict(collections.Counter()), sync_enum=sync_enum, clock_note="trace ns = event CLOCK_MONOTONIC ns minus TARGET_INFO_SESSION_START_TIME.systemClockNs")
    mk = collections.Counter()
    for s, e, b, k in memc:
        mk[int(k)] += b
    info["memcpy_bytes_by_kind"] = dict(mk)
    # graph launches
    per_graph = collections.defaultdict(list)
    for s, e, g, c, st in gt:
        per_graph[g].append(e - s)
    gr = [dict(cell=cid, graphId=g, launches=len(v), total_ms=round(sum(v) / 1e6, 2), mean_us=round(float(np.mean(v)) / 1e3, 1), p5_us=round(float(np.percentile(v, 5)) / 1e3, 1),
               p95_us=round(float(np.percentile(v, 95)) / 1e3, 1)) for g, v in sorted(per_graph.items(), key=lambda kv: -sum(kv[1]))]
    # launch API call vs graph start: queued or host-limited
    rtc = {c: (s, e, names[n]) for s, e, n, c in rt}
    G = union([[s, e] for s, e, g, c, st in gt])
    S_api = union([[s, e] for s, e, n, c in rt if re.match(r"cuda(Stream|Event|Device)Synchronize", names[n])])
    S_tbl = union([[s, e] for s, e, ty in syncs])
    # active serving spans: runs of iterations with gaps < 2 ms, clipped to the trace
    runs = []
    for a, b, e in sorted(in_win, key=lambda x: x[0]):
        a, b = max(a, lo_tr), min(b, hi_tr)
        if runs and a - runs[-1][1] < 2_000_000:
            runs[-1][1] = max(runs[-1][1], b)
        else:
            runs.append([a, b])
    A = runs
    Ga, Sa, St = inter(G, A), inter(S_api, A), inter(S_tbl, A)
    span = meas(A)
    idle = minus(A, G)
    # idle GPU gaps: split by whether a launch (cudaGraphLaunch call) had already begun when the GPU went idle (queued behind work) or began after (host-limited)
    gl = sorted((rtc[c][0], rtc[c][1], s, e) for s, e, g, c, st in gt if c in rtc)
    host_limited, no_launch_pending = 0, 0
    gap_rows = 0
    for k in range(1, len(gt)):
        pe, ns_ = gt[k - 1][1], gt[k][0]
        if ns_ <= pe:
            continue
        # clip gap to serving spans
        gap = inter([[pe, ns_]], A)
        gl_start = rtc.get(gt[k][3], (None,))[0]
        for s, e in gap:
            gap_rows += 1
            if gl_start is not None and gl_start > pe:
                host_limited += e - s  # the next launch call began only after the GPU had gone idle
            else:
                no_launch_pending += e - s
    sync_in_idle = meas(inter(Sa, idle))
    res = dict(cell=cid, serving_span_ms=round(span / 1e6, 2), gpu_busy_graphs_ms=round(meas(Ga) / 1e6, 2), gpu_busy_frac=round(meas(Ga) / span, 4),
               host_sync_api_union_ms=round(meas(Sa) / 1e6, 2), host_sync_api_share=round(meas(Sa) / span, 4),
               sync_overlapping_gpu_ms=round(meas(inter(Sa, Ga)) / 1e6, 2), sync_overlap_fraction_of_sync=round(meas(inter(Sa, Ga)) / meas(Sa), 4) if meas(Sa) else None,
               sync_exposed_gpu_idle_ms=round(sync_in_idle / 1e6, 2), sync_exposed_share_of_span=round(sync_in_idle / span, 4),
               sync_table_union_ms=round(meas(St) / 1e6, 2), gpu_idle_ms=round(meas(idle) / 1e6, 2), gpu_idle_share=round(meas(idle) / span, 4),
               idle_before_late_launch_ms=round(host_limited / 1e6, 2), idle_before_late_launch_share=round(host_limited / span, 4),
               idle_other_ms=round(no_launch_pending / 1e6, 2), serving_runs=len(A))
    # a bound, not a measure: upper = exposed sync idle + host-limited idle (not summed twice if both), lower = host-limited idle with no sync span covering it
    host_idle_intervals = []
    for k in range(1, len(gt)):
        pe, ns_ = gt[k - 1][1], gt[k][0]
        gl_start = rtc.get(gt[k][3], (None,))[0]
        if ns_ > pe and gl_start is not None and gl_start > pe:
            host_idle_intervals += inter([[pe, ns_]], A)
    HI = union(host_idle_intervals)
    ext_upper = union(inter(Sa, idle) + HI)
    res["extension_upper_ms"] = round(meas(ext_upper) / 1e6, 2)
    res["extension_upper_share"] = round(meas(ext_upper) / span, 4)
    res["extension_lower_ms"] = round(meas(minus(HI, Sa)) / 1e6, 2)
    res["extension_lower_share"] = round(meas(minus(HI, Sa)) / span, 4)
    # sync-call decomposition by API
    sy = []
    for nm in ("cudaStreamSynchronize", "cudaEventSynchronize", "cudaDeviceSynchronize", "cudaEventQuery", "cudaStreamWaitEvent"):
        iv = union([[s, e] for s, e, n, c in rt if re.sub(r"_v\d+$", "", names[n]) == nm])
        ivA = inter(iv, A)
        sy.append(dict(cell=cid, call=nm, calls=api[nm][0] if nm in api else 0, union_ms_in_serving=round(meas(ivA) / 1e6, 2), overlapping_gpu_ms=round(meas(inter(ivA, Ga)) / 1e6, 2),
                       exposed_ms=round(meas(minus(ivA, Ga)) / 1e6, 2)))
    cap = {k: v for k, v in api.items() if re.search(r"Graph|Capture", k)}
    capture_ms = sum(v[1] for k, v in cap.items() if re.search(r"Capture|Instantiate|ExecUpdate|GraphDestroy|GraphUpload", k)) / 1e6
    launch_ms = api["cudaGraphLaunch"][1] / 1e6 if "cudaGraphLaunch" in api else 0
    gv = collections.Counter(g[2] for g in gev)
    cap_times = sorted(s for s, e, n, c in rt if names[n].startswith("cudaStreamBeginCapture"))
    graph = dict(cell=cid, graph_api={k: dict(calls=v[0], total_ms=round(v[1] / 1e6, 3)) for k, v in sorted(cap.items())}, capture_setup_api_ms=round(capture_ms, 3),
                 capture_setup_share_of_trace=round(capture_ms * 1e6 / (hi_tr - lo_tr), 5), graphlaunch_call_ms=round(launch_ms, 2), graph_event_classes={str(k): v for k, v in gv.items()},
                 begin_capture_times_s=[round(t / 1e9, 3) for t in cap_times], first_begin_capture_after_trace_start_s=round((cap_times[0] - lo_tr) / 1e9, 3) if cap_times else None,
                 last_begin_capture_after_trace_start_s=round((cap_times[-1] - lo_tr) / 1e9, 3) if cap_times else None, trace_duration_s=round((hi_tr - lo_tr) / 1e9, 3),
                 cudaGraphInstantiate_calls=sum(v[0] for k, v in api.items() if "Instantiate" in k))
    info.update(top_api={k: dict(calls=v[0], total_ms=round(v[1] / 1e6, 2)) for k, v in sorted(api.items(), key=lambda kv: -kv[1][1])[:14]})
    return info, gr, res, sy, graph


def main():
    lab = labels()
    thr, post = throughput(lab)
    ex = expert_stats()
    sc, sy, kp = sched_summary()
    summary = {"labels": {k: v["label"] for k, v in lab["cells"].items()}, "label_reasons": {k: v["reasons"] for k, v in lab["cells"].items()}}
    nsys_out = {}
    gr_all, res_all, sy_all = [], [], []
    for cid, arm in (("h04-trace-s0-l1-upgl", "s0"), ("h05-trace-mtp2-l1-upgl", "mtp2")):
        info, gr, res, syd, graph = nsys(cid, arm)
        nsys_out[cid] = dict(info=info, graphs=gr, critical_path=res, graph_api=graph)
        gr_all += gr
        res_all.append(res)
        sy_all += syd
    cols = list(gr_all[0].keys())
    wcsv("nsys_graph_launches.csv", [[r[c] for c in cols] for r in gr_all], cols)
    cols = list(res_all[0].keys())
    wcsv("nsys_critical_path_graph_granularity.csv", [[r[c] for c in cols] for r in res_all], cols)
    cols = list(sy_all[0].keys())
    wcsv("nsys_sync_calls.csv", [[r[c] for c in cols] for r in sy_all], cols)
    summary["nsys"] = nsys_out
    (HERE / "trace_summary.json").write_text(json.dumps(summary, indent=1, default=str) + "\n")
    print("ok")


if __name__ == "__main__":
    main()
