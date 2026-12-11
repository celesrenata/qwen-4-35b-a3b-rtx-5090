# CROWN CR-07 item 7 (gpuq job on esnixi): engine boot probes with the crown-mem engine (crown.env, hash-gated). One server boot per configuration, no requests:
# basin_capacity.py --probe-only records the engine's own 'expert cache auto' accounting line, its 'load: kv slot' bytes and its KV ledger line. The refit of
# the memory model (tools/leviathan/basin_model.py fit) reads these results. GROUP=dflash|native|extra selects the list. Verdict: every probe has result.json
# status probe with the parsed accounting line and a ledger line whose slots, host kind (pool: committed, else pinned) and hot cells match what was asked.
HERE=/var/lib/foxfire/crown/mem/jobs
. $HERE/crown.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
O=/var/lib/foxfire/crown/mem/boots/$GROUP/$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
got=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
[ "$got" = "$CROWN_ENGINE_SHA256" ] || { echo "engine hash mismatch: $got" | tee $O/hash.txt; exit 2; }
echo "engine $CROWN_ENGINE sha256 $got group $GROUP" | tee $O/hash.txt
probe() { # tag sessions ctx spec indexer hot pool_mib
  mkdir -p $O/$1
  $SERVE_PY/bin/python3 $HERE/basin_capacity.py --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/$1 --tag $1 --sessions $2 --ctx $3 --spec $4 --indexer $5 \
    --kv-resident $6 --kv-ram-pool-mib $7 --probe-only --no-preflight > $O/$1/stdout.txt 2>&1
  echo "$1 rc $?: $(grep ^RESULT $O/$1/stdout.txt)"
}
case $GROUP in
dflash) for n in 2 16 28 32; do probe b-d$n-pool0 $n 262144 dflash8 fp8 20480 0; probe b-d$n-pool16384 $n 262144 dflash8 fp8 20480 16384; done ;;
native) for n in 1 12 36; do probe b-n$n-pool0 $n 262144 native fp8 20480 0; probe b-n$n-pool16384 $n 262144 native fp8 20480 16384; done ;;
extra)
  probe b-n1-1m 1 1048000 native fp8 20480 0
  probe b-n1-512k-fp32 1 524288 native fp32 20480 0
  probe b-n12-1m 12 1048000 native fp8 20480 0
  probe b-d2-1m 2 1048000 dflash8 fp8 20480 0
  probe b-d4-512k 4 524288 dflash8 fp8 20480 0
  probe b-d12-1m 12 1048000 dflash8 fp8 20480 0
  probe b-auto-d4-256k 4 262144 dflash8 fp8 auto 16384
  probe b-auto-d28-256k 28 262144 dflash8 fp8 auto 16384 ;;
esac
$SERVE_PY/bin/python3 - $O $GROUP > $GPUQ_JOB_DIR/verdict <<'PY'
import glob, json, sys
rs = [json.load(open(f)) for f in sorted(glob.glob(sys.argv[1] + "/*/result.json"))]
want = {"dflash": 8, "native": 6, "extra": 8}[sys.argv[2]]; ok = len(rs) == want
for r in rs:
    a = r["args"]; b = r.get("boot") or {}; l = (r.get("ledger") or {}).get("last") or {}
    pool = a["kv_ram_pool_mib"] > 0
    hot = {"b-auto-d4-256k": 81920, "b-auto-d28-256k": 20480}.get(a["tag"], a["kv_resident"])
    good = (r["status"] == "probe" and b.get("expert_auto") and l.get("slots") == a["sessions"] and l.get("host_kind") == ("committed" if pool else "pinned")
            and (not pool or l.get("host_budget_mib") == a["kv_ram_pool_mib"]) and (b.get("hot_cells") == hot))
    print(a["tag"], "ok" if good else "BAD", r["status"], b.get("hot_cells"), (b.get("expert_auto") or {}), l, file=sys.stderr); ok = ok and bool(good)
print("pass" if ok else "fail")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
