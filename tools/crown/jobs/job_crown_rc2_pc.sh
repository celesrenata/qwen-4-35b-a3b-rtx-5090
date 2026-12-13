# CROWN up3 FEAT-003 item 9 (gpuq job on esnixi): #2434 prefix checkpoint batching (basalt-crown-rc2-pc) against basalt-crown-rc2, same flags, interleaved.
# $HERE/crown_rc2pc.env: CROWN_ENGINE/_SHA256 = rc2-pc (new), CROWN_CTL/_CTL_SHA256 = rc2 (control), CROWN_TESTS = rc2-pc tests.
# Parts (each writes $O/<part>.verdict; pass/fail is about harness completeness and identity, the accept/reject decision is in decision.json):
#   hash      both engines sha256, test binaries
#   parity    mid_chain_parity, dec_moe_parity (bitwise), prefill_cancel_stream_sync_test (exit 0) on the new tests
#   eq        spec_probe_crown greedy hashes ctl vs new, spec0 and dflash8, text/code/reasoning/json/tool, conc 1 and 6, every record complete (identity_guard)
#   logprob   fold_probe.py: top-2 logprobs of six short prompts alone, together (folded reads) and alone again, ctl vs new (1e-6 or near tie); batched DFlash2
#   cancel    fold_probe.py: short requests abandoned while their reads and turn-checkpoint snapshots are in flight, survivors == solo, no crash (ctl and new)
#   burst     short_burst.py: bursts 8/16/32 x3, dflash (ctl,new,ctl,new + ctl cache-off reference) and spec0 (ctl,new); `compare` gain against the A/A spread
#   mtbench   mtbench runner, production flags (spec0) ctl,new and batched DFlash2 ctl,new,ctl,new; S6 (mixed short + long) alone on DFlash2 ctl,new,ctl,new
#   prefix    CR-08 bench (native and dflash): ctl run, then the new engine with REF_BENCH = the ctl's bench (reuse on == ctl reuse on, near-tie rule from prefix_guard)
#   summary   decision.json: accept only when every identity part passed and TTFT or validated tasks per GPU-hour improves beyond the A/A spread without a regression
HERE=/var/lib/foxfire/crown/up3/jobs
. $HERE/crown_rc2pc.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
STEPS=${CROWN_STEPS:-hash,parity,eq,logprob,cancel,burst,mtbench,prefix,summary}
B=$HERE/burst; MEMJ=$HERE/mem; PY=$SERVE_PY/bin/python3
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
CTL=$CROWN_CTL; NEW=$CROWN_ENGINE
O=/var/lib/foxfire/crown/up3/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }
got=$(sha256sum $NEW/bin/basalt | cut -d" " -f1); gotc=$(sha256sum $CTL/bin/basalt | cut -d" " -f1)
if [ "$got" != "$CROWN_ENGINE_SHA256" ] || [ "$gotc" != "$CROWN_CTL_SHA256" ]; then echo "engine hash mismatch: new $got ctl $gotc" | tee $O/hash.txt; exit 2; fi
echo "rc2-pc (new) $NEW sha256 $got; rc2 (control) $CTL sha256 $gotc" | tee $O/hash.txt
for t in mid_chain_parity dec_moe_parity prefill_cancel_stream_sync_test; do
  [ -x $CROWN_TESTS/bin/$t ] || { echo "missing $CROWN_TESTS/bin/$t" | tee -a $O/hash.txt; exit 2; }
  echo "$t sha256 $(sha256sum $CROWN_TESTS/bin/$t | cut -d' ' -f1)" | tee -a $O/hash.txt
done
echo pass > $O/hash.verdict
COMMON="--max-context 262144 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --eos-ids 248046,248044 --prefill 16384 --kv-resident 40960 --kv-ram-pool-mib 24576 --prompt-cache 2 --conversation-cache-mib 8192"
F_spec0="--max-running 2 --spec 0"
F_dflash="--max-running 6 --spec 8 --drafter dflash2"
ENVS="--env BASALT_QWEN4_BASIN_STATS=1 --env BASALT_QWEN4_BASIN_FORCE_TIER=1"
vf() { $PY -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2]))' "$1" "$2" 2>/dev/null; }
eng() { [ $1 = ctl ] && echo $CTL || echo $NEW; }
# ---- GPU parity programs of the new tests
if has parity; then
PBAD=0
$CROWN_TESTS/bin/mid_chain_parity > $O/mid_chain_parity.out 2>&1; rc=$?; tail -2 $O/mid_chain_parity.out
[ $rc = 0 ] && [ "$(tail -1 $O/mid_chain_parity.out)" = "mid_chain_parity: bitwise" ] && ! grep -q "differing$" $O/mid_chain_parity.out || PBAD=1
for mode in --nvfp4 --a3b; do
  $CROWN_TESTS/bin/dec_moe_parity $mode > $O/dec_moe_parity$mode.out 2>&1; rc=$?; tail -1 $O/dec_moe_parity$mode.out
  [ $rc = 0 ] && [ "$(tail -1 $O/dec_moe_parity$mode.out)" = "dec_moe_parity: all bitwise equal" ] && ! grep -q DIFFERS $O/dec_moe_parity$mode.out || PBAD=1
done
$CROWN_TESTS/bin/prefill_cancel_stream_sync_test > $O/prefill_cancel_stream_sync_test.out 2>&1; rc=$?; tail -2 $O/prefill_cancel_stream_sync_test.out
[ $rc = 0 ] && ! grep -Eq "^(FAIL|SKIP)" $O/prefill_cancel_stream_sync_test.out || PBAD=1
[ $PBAD = 0 ] && echo pass > $O/parity.verdict || echo fail > $O/parity.verdict
echo "parity verdict: $(cat $O/parity.verdict)"
else skip parity; fi
# ---- greedy identity ctl vs new
if has eq; then
E=$O/eq; mkdir -p $E
for n in ctl new; do
  $PY $HERE/spec_probe_crown.py --engine $(eng $n) --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $E/$n \
    --modes spec0,dflash8 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 4 || true
done
$PY - "$E" "$CTL" "$NEW" <<'PY' > $O/eq.verdict
import json, sys
sys.path.insert(0, "/var/lib/foxfire/crown/up3/jobs"); import identity_guard as guard
b, ef, en = sys.argv[1:4]
try:
    p = {n: json.load(open(f"{b}/{n}/probe.json")) for n in ("ctl", "new")}
except Exception as ex:
    print("fail"); print("grader:", ex, file=sys.stderr); sys.exit(0)
bad = []
for n, eng in (("ctl", ef), ("new", en)):
    if p[n]["engine"] != eng: bad.append(f"{n} engine")
    for mode in ("spec0", "dflash8"):
        m = p[n]["modes"].get(mode)
        if not m or not m["loaded"]: bad.append(f"{n} {mode} not loaded"); continue
        if not any(eng in c for c in m["cmd"]): bad.append(f"{n} {mode} cmd does not run {eng}")
        if not any("session is up (engine 0.7.2)" in l for l in (m.get("engine_lines") or [])): bad.append(f"{n} {mode} engine log lacks its session line")
    m = p[n]["modes"].get("dflash8") or {}
    if not (m.get("windows") or 0) > 0 or m.get("acc_pct") is None: bad.append(f"{n} dflash8 shows no speculative windows (acc= lines)")
for mode in ("spec0", "dflash8"):
    for kind in ("text", "code", "reasoning", "json", "tool"):
        try:
            a = p["ctl"]["modes"][mode]["equivalence"][kind]; c = p["new"]["modes"][mode]["equivalence"][kind]
        except Exception: bad.append(f"{mode} {kind} missing"); continue
        wa, wc = guard.why(a), guard.why(c)
        if wa or wc or not a.get("sha") or not c.get("sha"): bad.append(f"{mode} {kind} incomplete: ctl {wa}, new {wc}")
        elif a["sha"] != c["sha"]: bad.append(f"{mode} {kind} differs")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "eq verdict: $(cat $O/eq.verdict)"
else skip eq; fi
# ---- logprob parity and cancellation (fold_probe.py, batched DFlash2, default prompt cache)
if has logprob || has cancel; then
for n in ctl new; do
  $PY $B/fold_probe.py run --engine $(eng $n) --pack $KVP --serve-py $SERVE_PY --prof $PROF --out $O/fold-$n --label $n --port 18095 \
    --server-args "$COMMON $F_dflash" $ENVS > $O/fold-$n.out 2>&1
  tail -3 $O/fold-$n.out
done
fi
if has logprob; then
$PY $B/fold_probe.py compare $O/fold-ctl/probe.json $O/fold-new/probe.json --out $O/logprob.json > $O/logprob.out 2>&1 && echo pass > $O/logprob.verdict || echo fail > $O/logprob.verdict
cat $O/logprob.out; echo "logprob verdict: $(cat $O/logprob.verdict)"
else skip logprob; fi
if has cancel; then
CV=pass
for n in ctl new; do [ "$(vf $O/fold-$n/probe.json cancel_verdict)" = pass ] || CV=fail; done
echo $CV > $O/cancel.verdict; echo "cancel verdict: $CV (ctl $(vf $O/fold-ctl/probe.json cancel_verdict), new $(vf $O/fold-new/probe.json cancel_verdict))"
else skip cancel; fi
# ---- short bursts
burst() {  # burst MODE NAME ENGINEKIND CACHEFLAGS
  local mode=$1 name=$2 kind=$3 cache=$4 fl; eval fl=\$F_$mode
  $PY $B/short_burst.py run --engine $(eng $kind) --pack $KVP --serve-py $SERVE_PY --prof $PROF --out $O/burst-$mode-$name --label $mode-$name --port 18093 \
    --server-args "$COMMON $fl $cache" $ENVS --sizes 8,16,32 --repeats 3 > $O/burst-$mode-$name.out 2>&1
  tail -4 $O/burst-$mode-$name.out
  [ "$(vf $O/burst-$mode-$name/burst.json verdict)" = pass ] || BBAD=1
}
if has burst; then
BBAD=0
for r in 1 2; do burst dflash ctl$r ctl ""; burst dflash new$r new ""; done
burst dflash ctloff ctl "--prompt-cache 0"
for r in 1; do burst spec0 ctl$r ctl ""; burst spec0 new$r new ""; done
for mode in dflash spec0; do
  nc=$(ls -d $O/burst-$mode-ctl[0-9] | wc -l)
  $PY $B/short_burst.py compare --ctl $O/burst-$mode-ctl[0-9]/burst.json --new $O/burst-$mode-new[0-9]/burst.json --out $O/burst-compare-$mode.json > $O/burst-compare-$mode.out 2>&1 || BBAD=1
  cat $O/burst-compare-$mode.out
done
[ $BBAD = 0 ] && echo pass > $O/burst.verdict || echo fail > $O/burst.verdict
echo "burst verdict: $(cat $O/burst.verdict)"
else skip burst; fi
# ---- mtbench (S1-S6 full, and S6 alone: one long prefill with short requests)
mtb() {  # mtb MODE NAME KIND SCENARIOS
  local mode=$1 name=$2 kind=$3 sc=$4 fl; eval fl=\$F_$mode
  $PY $B/mtbench/runner.py --engine $(eng $kind) --expect-engine-sha $([ $kind = ctl ] && echo $CROWN_CTL_SHA256 || echo $CROWN_ENGINE_SHA256) --pack $KVP --serve-py $SERVE_PY --prof $PROF \
    --out $O/mtb-$mode-$name --seed 1212 --label $mode-$name --port 18094 $ENVS ${sc:+--scenarios $sc} --server-args "$COMMON $fl" > $O/mtb-$mode-$name.out 2>&1
  tail -2 $O/mtb-$mode-$name.out
  [ "$(vf $O/mtb-$mode-$name/result.json verdict)" = pass ] || MBAD=1
}
if has mtbench; then
MBAD=0
for r in 1 2; do mtb dflash ctl$r ctl ""; mtb dflash new$r new ""; done
mtb spec0 ctl1 ctl ""; mtb spec0 new1 new ""
for r in 1 2; do mtb dflash s6ctl$r ctl S6; mtb dflash s6new$r new S6; done
[ $MBAD = 0 ] && echo pass > $O/mtbench.verdict || echo fail > $O/mtbench.verdict
echo "mtbench verdict: $(cat $O/mtbench.verdict)"
else skip mtbench; fi
# ---- CR-08 prefix reuse bench: control first, then the new engine with the control's bench as REF_BENCH
sub() {  # sub NAME ENVFILE SCRIPT VAR=VAL...: a crown-mem job script with its own GPUQ_JOB_DIR; prints its verdict last
  local name=$1 envf=$2 script=$3; shift 3
  mkdir -p $O/sub-$name; env GPUQ_JOB_DIR=$O/sub-$name CROWN_ENV=$envf "$@" bash $MEMJ/$script > $O/sub-$name/stdout 2>&1
  grep -E "^MODE|^VERDICT|job verdict" $O/sub-$name/stdout | tail -12; cat $O/sub-$name/verdict 2>/dev/null || echo fail
}
if has prefix; then
PV=pass
for spec in native dflash; do
  P=/var/lib/foxfire/crown/mem/prefix
  rm -rf $P/up3pc-$spec-ctl $P/up3pc-$spec-new
  v=$(sub prefix-$spec-ctl $HERE/crown_rc2.env job_crown_mem_prefix_bench.sh SPEC=$spec TAG=up3pc-$spec-ctl | tail -1); echo "prefix $spec ctl: $v"
  [ "$v" = pass ] || PV=fail
  REF=$P/up3pc-$spec-ctl/sub-prefix-$spec-ctl/run/bench.json
  v=$(sub prefix-$spec-new $HERE/crown_rc2pc.env job_crown_mem_prefix_bench.sh SPEC=$spec TAG=up3pc-$spec-new REF_BENCH=$REF | tail -1); echo "prefix $spec new (REF_BENCH = ctl): $v"
  [ "$v" = pass ] || PV=fail
  $PY - $REF $P/up3pc-$spec-new/sub-prefix-$spec-new/run/bench.json > $O/prefix-$spec.guard 2>&1 <<'PY' || PV=fail
import json, sys
sys.path.insert(0, "/var/lib/foxfire/crown/up3/jobs"); import identity_guard as guard
a, b = (json.load(open(p)) for p in sys.argv[1:3]); bad = []; n = 0
for d, who in ((a, "ctl"), (b, "new")):
    for mode, rec in d["modes"].items():
        for step, r in rec["steps"].items():
            n += 1; w = guard.why(r)
            if w: bad.append(f"{who} {mode} {step}: {w}")
# reuse off must also match exactly between the engines (no cache involved)
for step, r in a["modes"]["off"]["steps"].items():
    if r["sha"] != b["modes"]["off"]["steps"][step]["sha"]: bad.append(f"reuse off {step} differs ctl vs new")
for x in bad: print("grader:", x)
print(f"{n} steps checked, {len(bad)} incomplete or different")
sys.exit(1 if bad or n == 0 else 0)
PY
  cat $O/prefix-$spec.guard
done
echo $PV > $O/prefix.verdict; echo "prefix verdict: $PV"
else skip prefix; fi
# ---- summary and decision
if has summary; then
$PY - $O <<'PY' > $O/decision.out 2>&1
import json, os, sys
o = sys.argv[1]
def j(p):
    try: return json.load(open(p))
    except Exception: return None
def v(p):
    try: return open(p).read().strip()
    except Exception: return "missing"
parts = {k: v(f"{o}/{k}.verdict") for k in ("hash", "parity", "eq", "logprob", "cancel", "burst", "mtbench", "prefix")}
d = {"parts": parts, "identity_ok": all(parts[k] == "pass" for k in ("hash", "parity", "eq", "logprob", "cancel", "prefix")), "harness_ok": all(x == "pass" for x in parts.values())}
bc = {m: j(f"{o}/burst-compare-{m}.json") for m in ("dflash", "spec0")}
d["burst"] = {m: ({"improved_sizes": c["improved_sizes"], "regressed_sizes": c["regressed_sizes"], "per_size": {s: {k: p.get(k) for k in ("ttft_gain_s", "ttft_gain_pct", "aa_spread_s", "tok_s_gain", "tok_s_aa_spread")} for s, p in c["per_size"].items()}} if c else None) for m, c in bc.items()}
# mtbench: validated tasks per GPU-hour and TTFT of each arm, A/A spread = max-min over the repeats of the arm
def mt(mode, kind, names):
    rows = []
    for n in names:
        r = j(f"{o}/mtb-{mode}-{n}/result.json")
        if r and r.get("verdict") == "pass":
            m = r["metrics"]; rows.append({"name": n, "tasks": m["tasks"], "validated": m["validated_tasks"], "tasks_per_gpu_hour": m["validated_tasks_per_gpu_hour"], "run_wall_s": m["run_wall_s"],
                                           "ttft_p50": m["ttft_s"]["p50"], "ttft_p95": m["ttft_s"]["p95"], "decode_tok_s": m["decode_tok_s"], "avoided_prefill_pct": m["avoided_prefill_pct"]})
    return rows
def arm(rows, k):
    xs = [r[k] for r in rows if r[k] is not None]
    return {"values": xs, "mean": round(sum(xs) / len(xs), 4) if xs else None, "range": round(max(xs) - min(xs), 4) if xs else None}
mtb = {}
for tag, names_c, names_n, mode in (("dflash_full", ["ctl1", "ctl2"], ["new1", "new2"], "dflash"), ("dflash_s6", ["s6ctl1", "s6ctl2"], ["s6new1", "s6new2"], "dflash"), ("spec0_full", ["ctl1"], ["new1"], "spec0")):
    rc, rn = mt(mode, "ctl", names_c), mt(mode, "new", names_n)
    e = {"ctl_runs": rc, "new_runs": rn}
    for k in ("tasks_per_gpu_hour", "ttft_p50", "ttft_p95", "run_wall_s"):
        a, b = arm(rc, k), arm(rn, k)
        sp = max(a["range"] or 0, b["range"] or 0)
        gain = (b["mean"] - a["mean"]) if (a["mean"] is not None and b["mean"] is not None) else None
        if k != "tasks_per_gpu_hour" and gain is not None: gain = -gain   # lower is better for times
        e[k] = {"ctl": a, "new": b, "gain": round(gain, 4) if gain is not None else None, "aa_spread": sp, "improved": gain is not None and gain > sp, "regressed": gain is not None and -gain > sp}
    e["validated_equal"] = bool(rc and rn) and all(r["validated"] == rc[0]["validated"] for r in rc + rn)
    mtb[tag] = e
d["mtbench"] = mtb
improved = [f"burst {m} n={s}" for m, c in d["burst"].items() if c for s in c["improved_sizes"]] + [f"mtbench {t} {k}" for t, e in mtb.items() for k in ("tasks_per_gpu_hour", "ttft_p50", "ttft_p95") if e[k]["improved"]]
regressed = [f"burst {m} n={s}" for m, c in d["burst"].items() if c for s in c["regressed_sizes"]] + [f"mtbench {t} {k}" for t, e in mtb.items() for k in ("tasks_per_gpu_hour", "ttft_p50", "ttft_p95") if e[k]["regressed"]]
d["improved"], d["regressed"] = improved, regressed
d["tasks_validated_not_lower"] = all(e["validated_equal"] or not e["ctl_runs"] for e in mtb.values())
d["accept"] = bool(d["identity_ok"] and d["harness_ok"] and improved and not regressed and d["tasks_validated_not_lower"])
d["why"] = ("accepted: identity parts pass, improvement beyond the A/A spread, no regression" if d["accept"] else
            "rejected: " + "; ".join(x for x in [("identity part failed " + str({k: x for k, x in parts.items() if x != "pass"})) if not d["identity_ok"] else "",
                                                  "no improvement beyond the A/A spread" if not improved else "", ("regressions " + str(regressed)) if regressed else "",
                                                  "harness incomplete" if not d["harness_ok"] else "", "mtbench validated tasks differ between arms" if not d["tasks_validated_not_lower"] else ""] if x))
json.dump(d, open(f"{o}/decision.json", "w"), indent=1, sort_keys=True)
print(json.dumps({k: d[k] for k in ("parts", "identity_ok", "harness_ok", "improved", "regressed", "accept", "why")}, indent=1))
sys.exit(0 if d["harness_ok"] else 1)
PY
src=$?
cat $O/decision.out
[ $src = 0 ] && echo pass > $O/summary.verdict || echo fail > $O/summary.verdict
else skip summary; fi
ALL=pass
for p in hash parity eq logprob cancel burst mtbench prefix summary; do
  case "$(cat $O/$p.verdict 2>/dev/null)" in pass) ;; skipped) [ $ALL = pass ] && ALL=partial ;; *) ALL=fail ;; esac
done
echo $ALL > $GPUQ_JOB_DIR/verdict
echo "job verdict: $ALL"
exit 0
