# AS-03 engine performance, c072w control vs as03e (MID_I8_CAND default 3). (1) unprofiled throughput: spec_probe2 with the deployed c072w flags, modes spec0 and
# dflash8, kinds text,code, conc 1 and 6, 8 requests, 3 runs per engine interleaved. (2) Nsight Systems of decode, 2 interleaved repeats per engine and mode:
# --cuda-graph-trace=graph (graph duration per token and gaps by graph_gaps.py) and --cuda-graph-trace=node (k_mid kernel time per token from kernels.csv).
# Verdict from measured fields: every run loaded and produced all cells; every capture has tokens, >=200 decode gaps and graphs, node captures have k_mid instances.
# The improvement is reported in perf.json, not gated.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
CW=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
CW_SHA=9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
EN=/nix/store/fg0jwpvbc6bccfgvd0zpmlla176s4sws-basalt-qwen4-as03-eng-0.7.2
EN_SHA=e2e03f19f2bcea38f5964f0b6eb6d347983122c64f07bb4918d1a0b408d6c73e
for p in "$CW $CW_SHA" "$EN $EN_SHA"; do set -- $p; [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = "$2" ] || { echo hash $1 >&2; exit 2; }; done
J=$GPUQ_JOB_DIR; bad=0
echo "c072w $CW $CW_SHA; as03e $EN $EN_SHA" | tee $J/binary.txt
NSYS=/nix/store/sas94gbhj8nwgl3a6k8f8fgibaqm1jiq-cuda13.4-nsight_systems-2026.3.2.476/bin/nsys
D=/var/lib/foxfire/aftershock/as03/perf; rm -rf $D; mkdir -p $D
FL="--max-context 149504 --vram-reserve-mib 1024 --health-loading 503"
for r in 1 2 3; do
  for arm in "cw $CW" "en $EN"; do set -- $arm
    $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/tp_$1_r$r --modes spec0,dflash8 --kinds text,code --conc 1,6 --nreq 8 --extra="$FL" || bad=1
  done
done
nsysarm() {  # nsysarm TAG ENGINE GRAPHTRACE SPEC DRAFTER
  $SERVE_PY/bin/python3 /var/lib/foxfire/ascend/nsys_decode.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $D/$1 --tag KV --graph-trace $3 --nsys $NSYS --reqs 4 --max-tokens 256 --spec $4 ${5:+--drafter $5} || bad=1
  if [ "$3" = graph ]; then
    T=$($SERVE_PY/bin/python3 -c "import json;print(json.load(open('$D/$1/KV/summary.json'))['tokens_in_capture'])")
    $SERVE_PY/bin/python3 /var/lib/foxfire/overclock/graph_gaps.py $D/$1/KV/decode.sqlite $T --out $D/$1/gaps.json > $D/$1/gaps.log 2>&1 || bad=1
  fi
}
for r in 1 2; do
  nsysarm g_cw_s0_r$r $CW graph 0; nsysarm g_en_s0_r$r $EN graph 0
  nsysarm n_cw_s0_r$r $CW node 0;  nsysarm n_en_s0_r$r $EN node 0
  nsysarm g_cw_d8_r$r $CW graph 8 dflash2; nsysarm g_en_d8_r$r $EN graph 8 dflash2
  nsysarm n_cw_d8_r$r $CW node 8 dflash2;  nsysarm n_en_d8_r$r $EN node 8 dflash2
done
$SERVE_PY/bin/python3 - <<PY > $J/verdict.why 2>&1 && echo pass > $J/verdict || echo fail > $J/verdict
import csv, json, statistics, sys
D = "$D"; ok = True; out = {"throughput": {}, "graph": {}, "k_mid": {}}
def need(c, m):
    global ok; print(("ok   " if c else "FAIL ") + m); ok = ok and bool(c)
for mode in ("spec0", "dflash8"):
    for arm in ("cw", "en"):
        cells = {}
        for r in (1, 2, 3):
            try: m = json.load(open(f"{D}/tp_{arm}_r{r}/probe.json"))["modes"][mode]
            except Exception as e: need(False, f"{arm} {mode} r{r} probe: {e}"); continue
            need(m["loaded"] and "--max-context" in m["cmd"] and "149504" in m["cmd"], f"{arm} {mode} r{r} loaded with the deployed flags")
            cs = [c for c in m["cells"] if "aggregate_tok_s" in c]; need(len(cs) == 4, f"{arm} {mode} r{r}: {len(cs)}/4 cells")
            for c in cs: cells.setdefault(f"{c['kind']}_c{c['conc']}", []).append(c["aggregate_tok_s"])
        out["throughput"][f"{arm}_{mode}"] = {k: {"runs": v, "median": statistics.median(v)} for k, v in cells.items()}
    for k in out["throughput"][f"cw_{mode}"]:
        a, b = out["throughput"][f"cw_{mode}"][k]["median"], out["throughput"][f"en_{mode}"].get(k, {}).get("median")
        if b: out["throughput"][f"en_{mode}"][k]["vs_cw_pct"] = round(100 * (b / a - 1), 2)
for sp in ("s0", "d8"):
    for arm in ("cw", "en"):
        gl, kl = [], []
        for r in (1, 2):
            try:
                g = json.load(open(f"{D}/g_{arm}_{sp}_r{r}/gaps.json")); s = json.load(open(f"{D}/g_{arm}_{sp}_r{r}/KV/summary.json"))
                need(g["decode_gaps"] >= 200 and g["graphs"] > 0 and s["tokens_in_capture"] > 0, f"graph {arm} {sp} r{r}: {g['decode_gaps']} gaps, {g['graphs']} graphs, {s['tokens_in_capture']} tokens")
                gl.append({"graph_p50_us": g["graph_duration_us"]["p50"], "graphs_per_token": g["graphs_per_token"], "gap_sum_per_token_us": g["gap_us"]["sum_per_token"],
                           "graph_us_per_token": g["graph_duration_us"]["p50"] * g["graphs_per_token"]})
            except Exception as e: need(False, f"graph {arm} {sp} r{r}: {e}")
            try:
                s = json.load(open(f"{D}/n_{arm}_{sp}_r{r}/KV/summary.json")); ls = open(f"{D}/n_{arm}_{sp}_r{r}/KV/kernels.csv").read().splitlines(); rows = list(csv.DictReader(ls[[i for i, l in enumerate(ls) if l.startswith("Time (%)")][0]:]))
                mid = [x for x in rows if "k_mid" in x["Name"]]; tot = sum(float(x["Total Time (ns)"]) for x in mid); inst = sum(int(x["Instances"]) for x in mid)
                allk = sum(float(x["Total Time (ns)"]) for x in rows)
                need(s["tokens_in_capture"] > 0 and inst > 0, f"node {arm} {sp} r{r}: {inst} k_mid instances over {s['tokens_in_capture']} tokens ({[x['Name'][:60] for x in mid][:2]})")
                kl.append({"k_mid_us_per_token": tot / 1e3 / s["tokens_in_capture"], "k_mid_avg_us": tot / 1e3 / inst, "k_mid_instances_per_token": inst / s["tokens_in_capture"], "all_kernels_us_per_token": allk / 1e3 / s["tokens_in_capture"]})
            except Exception as e: need(False, f"node {arm} {sp} r{r}: {e}")
        out["graph"][f"{arm}_{sp}"] = gl; out["k_mid"][f"{arm}_{sp}"] = kl
json.dump(out, open("$J/perf.json", "w"), indent=1); print(json.dumps(out, indent=1))
sys.exit(0 if ok else 1)
PY
cat $J/verdict.why
exit 0
