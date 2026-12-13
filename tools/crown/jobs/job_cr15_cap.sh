# CROWN CR-07 item 9 capacity run (gpuq job on esnixi): tools/leviathan/basin_capacity.py against the crown-mem engine (crown.env, hash-gated), after Tier 0 is green.
# The wrapper sets NAME SPEC (native|dflash8) RES (--kv-resident N or auto) POOL (--kv-ram-pool-mib) and either SLOTS (--slot-contexts CxN,CxN) or SESS+CTX, GEN, ATTEMPTS.
# One server boot per attempt; attempts repeat only while the result is not exact. Verdict derived from result.json (the engine's own lines/counters and the streamed usage):
# pass = an attempt with status pass (exact occupancy, all sessions decoding at once, 10,240 experts, ledger lines, no overflow line); infeasible = the accounting refused it
# before anything was allocated; anything else = fail. summary.json records the ledger, memory and PCIe telemetry and committed vs held tokens. Reads nothing from file names.
HERE=/var/lib/foxfire/crown/mem/jobs
CROWN_ENGINE=/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2; CROWN_ENGINE_SHA256=549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/crown/cr15/cap/$NAME-$(basename $GPUQ_JOB_DIR); mkdir -p $O; true
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$CROWN_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $CROWN_ENGINE sha256 $got config $NAME" | tee $O/hash.txt
if [ -n "${SLOTS:-}" ]; then SHAPE="--slot-contexts $SLOTS"; else SHAPE="--sessions $SESS --ctx $CTX"; fi
for at in $(seq 1 ${ATTEMPTS:-2}); do
  mkdir -p $O/a$at
  $SERVE_PY/bin/python3 $HERE/basin_capacity.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/a$at --tag $NAME \
    $SHAPE --spec $SPEC --indexer fp32 --kv-resident $RES --kv-ram-pool-mib ${POOL:-0} --reserve ${RSV:-128} --gen ${GEN:-24000} --model $HERE/data_gpu_model.json ${EXTRA_ARGS:-} > $O/a$at/stdout.txt 2>&1
  rc=$?; echo "attempt $at rc $rc: $(grep ^RESULT $O/a$at/stdout.txt)"
  [ $rc -ne 0 ] && break   # 3 infeasible, 4 boot gate: not repeated
  $SERVE_PY/bin/python3 -c "import json,sys; sys.exit(0 if json.load(open('$O/a$at/result.json'))['status']=='pass' else 1)" && break
done
$SERVE_PY/bin/python3 - $O > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys, glob
rs = [json.load(open(f)) for f in sorted(glob.glob(sys.argv[1] + "/a*/result.json"))]
sts = [r["status"] for r in rs]
def row(r):
    t = r.get("telemetry") or {}; h = t.get("host") or {}; c = r.get("counters") or {}; l = r.get("ledger") or {}
    held = sum(x[0] + x[1] for x in (r.get("occupancy") or []) if x)
    return {"status": r["status"], "why": r.get("why"), "exact": r.get("exact"), "ctxs": r.get("ctxs"), "occupancy_tokens_held": held, "ledger_max_committed_tokens": l.get("max_committed_tokens"),
            "ledger_max_admitted": l.get("max_admitted"), "ledger_max_active": l.get("max_active"), "ledger_last": l.get("last"), "ledger_lines": l.get("lines"),
            "min_expert_slots": r.get("min_expert_slots"), "max_sessions_decoding_at_once": r.get("max_sessions_decoding_at_once"), "peak_vram_mib": t.get("peak_mib"),
            "host_peak_rss_gib": h.get("peak_rss_gib"), "host_min_mem_available_gib": h.get("min_mem_available_gib"), "pcie_rx_MBps": (t.get("pcie_overlap_window") or t.get("pcie_all") or {}).get("rx_MBps"),
            "hit_pct": c.get("hit_pct"), "decode_tokps_overlap_total": r.get("decode_tokps_overlap_total"), "boot_s": r.get("boot_s"), "wall_s": r.get("wall_s"), "checks": r.get("checks"),
            "preflight_feasible": (r.get("preflight") or {}).get("feasible"), "preflight_gpu": (r.get("preflight") or {}).get("gpu")}
json.dump({"attempts": [row(r) for r in rs]}, open(sys.argv[1] + "/summary.json", "w"), indent=1, default=str)
print("pass" if "pass" in sts else ("infeasible" if sts and sts[-1] == "infeasible_by_accounting" else "fail"))
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
