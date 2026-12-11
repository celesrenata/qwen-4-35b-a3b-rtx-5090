# CROWN CR-03 greedy equivalence (gpuq job on esnixi): the crown-idx engine against the base stack it was built on (LV-01 BASIN + LV-05 serving fixes,
# the same flake with an empty patches/crown/indexer), by the 10-hash pattern of job_crown_base.sh / job_lv05_final.sh: spec_probe2.py, modes spec0 and
# dflash8, kinds text,code,reasoning,json,tool, one fixed greedy prompt each = 10 response hashes an arm.
#   arms: ctl32 = base, no flag        new32 = crown-idx, no flag               (default behavior unchanged)
#         ctl8  = base --indexer-fp8   new8  = crown-idx --indexer-fp8          (the legacy plain-E4M3 rows bit-identical)
#         newr8 = crown-idx --indexer-repr e4m3                                  (the new flag spelling = the legacy flag)
# Reads $HERE/cr03_eq.env: CR03_BASE (store path), CR03_BASE_SHA256, CR03_ENGINE, CR03_ENGINE_SHA256.
# Verdict pass only when every probe loaded, its recorded server command names its own engine (and its own flag), no hash errored, and all 10 hashes of
# new32 = ctl32, new8 = ctl8, newr8 = new8 - read from the probes' own result files, never from file names.
HERE=${CR03_HERE:-/var/lib/foxfire/crown/idx/jobs}
. $HERE/cr03_eq.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
O=/var/lib/foxfire/crown/idx/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
for p in "$CR03_BASE $CR03_BASE_SHA256" "$CR03_ENGINE $CR03_ENGINE_SHA256"; do
  set -- $p
  got=$(sha256sum $1/bin/basalt | cut -d" " -f1)
  if [ "$got" != "$2" ]; then echo "engine hash mismatch: $1 $got != $2" | tee $O/hash.txt; exit 2; fi
  echo "engine $1 sha256 $got" | tee -a $O/hash.txt
done
probe() {  # NAME ENGINE EXTRA
  $SERVE_PY/bin/python3 /var/lib/foxfire/crown/base/jobs/spec_probe2.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $O/$1 \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1 --nreq 1 --extra="$3" > $O/$1.log 2>&1 || true
}
probe ctl32 $CR03_BASE ""
probe new32 $CR03_ENGINE ""
probe ctl8 $CR03_BASE "--indexer-fp8"
probe new8 $CR03_ENGINE "--indexer-fp8"
probe newr8 $CR03_ENGINE "--indexer-repr e4m3"
$SERVE_PY/bin/python3 - "$O" "$CR03_BASE" "$CR03_ENGINE" <<'PY' > $O/eq.verdict
import json, sys
o, base, new = sys.argv[1:4]
arms = {"ctl32": (base, None), "new32": (new, None), "ctl8": (base, "--indexer-fp8"), "new8": (new, "--indexer-fp8"), "newr8": (new, "--indexer-repr")}
bad, p = [], {}
for n, (eng, flag) in arms.items():
    try:
        p[n] = json.load(open(f"{o}/{n}/probe.json"))
    except Exception as ex:
        bad.append(f"{n}: no probe.json ({ex!r})"); continue
    if p[n].get("engine") != eng: bad.append(f"{n}: probe ran {p[n].get('engine')}, wanted {eng}")
    for mode in ("spec0", "dflash8"):
        m = p[n]["modes"].get(mode)
        if not m or not m.get("loaded"): bad.append(f"{n} {mode} not loaded"); continue
        if not any(eng in c for c in m["cmd"]): bad.append(f"{n} {mode}: recorded command does not run {eng}")
        has = any(flag in c for c in m["cmd"]) if flag else not any("--indexer" in c for c in m["cmd"])
        if not has: bad.append(f"{n} {mode}: recorded command {'lacks' if flag else 'carries'} the indexer flag")
def hashes(n):
    out = {}
    for mode in ("spec0", "dflash8"):
        for kind in ("text", "code", "reasoning", "json", "tool"):
            try:
                e = p[n]["modes"][mode]["equivalence"][kind]
            except Exception:
                bad.append(f"{n} {mode} {kind}: missing"); continue
            if "error" in e or not e.get("sha"): bad.append(f"{n} {mode} {kind}: error")
            else: out[(mode, kind)] = e["sha"]
    return out
h = {n: hashes(n) for n in p}
for a, b in (("new32", "ctl32"), ("new8", "ctl8"), ("newr8", "new8")):
    if a in h and b in h:
        if len(h[a]) != 10 or len(h[b]) != 10: bad.append(f"{a} vs {b}: fewer than 10 hashes ({len(h[a])}, {len(h[b])})")
        for k in h[a]:
            if h[b].get(k) != h[a][k]: bad.append(f"{a} vs {b}: {k} differs")
print(json.dumps({n: {"%s/%s" % k: v[:12] for k, v in hh.items()} for n, hh in h.items()}, indent=1), file=open(f"{o}/hashes.json", "w"))
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "eq verdict: $(cat $O/eq.verdict)"
cp $O/eq.verdict $O/hashes.json $GPUQ_JOB_DIR/ 2>/dev/null
cp $O/eq.verdict $GPUQ_JOB_DIR/verdict
exit 0
