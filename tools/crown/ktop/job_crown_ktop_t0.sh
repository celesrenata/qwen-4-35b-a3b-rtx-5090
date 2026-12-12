# CROWN KTOP-NORM Tier 0 (gpuq job on esnixi): basalt-crown-ktop = crown-rc + patches/crown/ktop-norm (opt-in BASALT_QWEN4_KTOP=<r>,
# BASALT_QWEN4_KTOP_NORM=token_alpha: sglang PR 57197 Eq. 4). Behavior-changing experiment, opt-in; not a BF16 restoration.
# Reads $HERE/crown_ktop.env: KTOP_ENGINE, KTOP_ENGINE_SHA256, KTOP_TESTS, KTOP_TESTS_RPP_SHA256 (route_plan_parity) and
# /var/lib/foxfire/crown/rc/jobs/crown_rc.env: CROWN_ENGINE, CROWN_ENGINE_SHA256 (the control, crown-rc 11339b4b...).
# Parts (each writes $O/<part>.verdict; the job verdict is pass only when every part is pass):
#   hash    engine, control, tests binaries and the R0-dense-q8 pack sha256 gates
#   par     route_plan_parity (default loop + the ktop cases), dec_moe_parity --a3b/--nvfp4, dec_commit_parity, on the card
#   ident   KTOP unset: greedy replies and logprobs of the new engine equal the control's on R0-dense-q8 --kv int8 --spec 0 (5 kinds),
#           the engine's own '[server] ... kv=int8 ... spec=0' line in both, no ktop line in the new arm
#   ktop    KTOP=12 KTOP_NORM=token_alpha on the same pack and flags: the ktop line, finite logprobs, two requests and a second boot equal,
#           and at least one kind different from the K8 reply (the override is not a no-op)
#   spec    the DFlash2 pack (R0-dense-q8-dflash2 when its sha matches its graft record, else R0M-KV qwen4-radixark-nvfp4-text-dflash2, labelled):
#           KTOP=12 token_alpha spec0 vs --spec 8 --drafter dflash2 greedy equal on every kind where the default engine's own spec0/dflash8 are equal
#   refuse  engine argv runs that must exit 2 with their message (r=17, r=abc, NORM=foo, token_alpha r=6, r=13, NORM without KTOP, MTP drafter, --resident-budget-gib)
HERE=/var/lib/foxfire/crown/ktop/jobs
. $HERE/crown_ktop.env
. /var/lib/foxfire/crown/rc/jobs/crown_rc.env
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
unset BASALT_QWEN4_KTOP BASALT_QWEN4_KTOP_NORM
STEPS=${KTOP_STEPS:-hash,par,ident,ktop,spec,refuse}
R0Q8=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
R0Q8_SHA=def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8
R0DF=/var/lib/foxfire/packs-candidates/crown-final/R0-dense-q8-dflash2.basalt
R0DF_REC=/var/lib/foxfire/packs-candidates/crown-final/new.sha
R0MDF=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt
O=/var/lib/foxfire/crown/ktop/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }
PY=$SERVE_PY/bin/python3
PROBE="$PY $HERE/ktop_probe.py"
# ---- hash gate
ge=$(sha256sum $KTOP_ENGINE/bin/basalt | cut -d" " -f1); gc=$(sha256sum $CROWN_ENGINE/bin/basalt | cut -d" " -f1)
gt=$(sha256sum $KTOP_TESTS/bin/route_plan_parity | cut -d" " -f1)
if [ "$ge" != "$KTOP_ENGINE_SHA256" ] || [ "$gc" != "$CROWN_ENGINE_SHA256" ] || [ "$gt" != "$KTOP_TESTS_RPP_SHA256" ]; then
  echo "hash mismatch: crown-ktop $ge (want $KTOP_ENGINE_SHA256) crown-rc $gc (want $CROWN_ENGINE_SHA256) route_plan_parity $gt" | tee $O/hash.txt; exit 2; fi
gp=$(sha256sum $R0Q8 | cut -d" " -f1)
[ "$gp" = "$R0Q8_SHA" ] || { echo "pack hash mismatch: $R0Q8 $gp" | tee -a $O/hash.txt; exit 2; }
{ echo "crown-ktop $KTOP_ENGINE bin/basalt sha256 $ge"; echo "crown-rc (control) $CROWN_ENGINE bin/basalt sha256 $gc"
  echo "crown-ktop-tests $KTOP_TESTS route_plan_parity sha256 $gt"; echo "pack $R0Q8 sha256 $gp"; } | tee $O/hash.txt
for t in route_plan_parity dec_moe_parity dec_commit_parity; do
  [ -x $KTOP_TESTS/bin/$t ] || { echo "missing $KTOP_TESTS/bin/$t" | tee -a $O/hash.txt; exit 2; }
done
echo pass > $O/hash.verdict
# ---- parity programs on the card
if has par; then
P=$O/par; mkdir -p $P; bad=0
$KTOP_TESTS/bin/route_plan_parity > $P/route_plan.out 2>&1; r1=$?
$KTOP_TESTS/bin/dec_moe_parity --a3b > $P/dec_moe_a3b.out 2>&1; r2=$?
$KTOP_TESTS/bin/dec_moe_parity --nvfp4 > $P/dec_moe_nvfp4.out 2>&1; r3=$?
$KTOP_TESTS/bin/dec_commit_parity > $P/dec_commit.out 2>&1; r4=$?
echo "exit status: route_plan $r1 dec_moe_a3b $r2 dec_moe_nvfp4 $r3 dec_commit $r4"
for r in $r1 $r2 $r3 $r4; do [ $r -eq 0 ] || bad=1; done
grep -Eq "^route_plan_parity: [1-9][0-9]* windows, 0 mismatches$" $P/route_plan.out || { echo "grader: route_plan_parity default loop line missing or nonzero"; bad=1; }
grep -Eq "^route_plan_parity: ktop [1-9][0-9]* cases, 0 mismatches, worst weight rel err" $P/route_plan.out || { echo "grader: route_plan_parity ktop summary missing or nonzero"; bad=1; }
grep -Eq "^route_plan_parity: ktop 64-row r=16 window: .*entries 1024, ok$" $P/route_plan.out || { echo "grader: 64-row r=16 plan line"; bad=1; }
grep -Eq "^route_plan_parity: ktop 65-row r=16 window \(1040 entries\): plan refused, multi matches$" $P/route_plan.out || { echo "grader: 65-row fallback line"; bad=1; }
grep -Eq "^route_plan_parity: ktop invalid combinations: ([0-9]+) of \1 threw, supported table ok$" $P/route_plan.out || { echo "grader: invalid combinations line"; bad=1; }
for f in dec_moe_a3b dec_moe_nvfp4; do
  [ "$(tail -1 $P/$f.out)" = "dec_moe_parity: all bitwise equal" ] && ! grep -q DIFFERS $P/$f.out || { echo "grader: $f not all bitwise"; bad=1; }
done
grep -q BITWISE $P/dec_commit.out && ! grep -q FAILED $P/dec_commit.out || { echo "grader: dec_commit_parity lacks BITWISE or has FAILED"; bad=1; }
grep -E "^route_plan_parity:" $P/route_plan.out; tail -1 $P/dec_moe_a3b.out $P/dec_moe_nvfp4.out
[ $bad = 0 ] && echo pass > $O/par.verdict || echo fail > $O/par.verdict
echo "par verdict: $(cat $O/par.verdict)"
else skip par; fi
# ---- default identity: control crown-rc vs crown-ktop, KTOP unset
if has ident; then
I=$O/ident; mkdir -p $I
$PROBE probe --engine $CROWN_ENGINE --serve-py $SERVE_PY --pack $R0Q8 --prof $PROF --out $I/ctl --kv int8 --spec 0 || true
$PROBE probe --engine $KTOP_ENGINE --serve-py $SERVE_PY --pack $R0Q8 --prof $PROF --out $I/new --kv int8 --spec 0 || true
$PY - $I > $O/ident.verdict <<'PY'
import json, re, sys
d = sys.argv[1]; bad = []
p = {}
for n in ("ctl", "new"):
    try: p[n] = json.load(open(f"{d}/{n}/probe.json"))
    except Exception as ex: bad.append(f"{n}: {ex}"); continue
    if not p[n]["loaded"] or p[n].get("error"): bad.append(f"{n}: not loaded or error {p[n].get('error')}")
    if not any(re.search(r"^\[server\] .* kv=int8 .*spec=0\b", l) for l in p[n]["engine_lines"]): bad.append(f"{n}: no '[server] ... kv=int8 ... spec=0' line")
if "new" in p and any(l.startswith("ktop:") or "ktop: routed" in l for l in p["new"]["engine_lines"]): bad.append("new: a ktop line with KTOP unset")
if len(p) == 2 and not bad:
    kinds = sorted(p["ctl"]["kinds"])
    if kinds != sorted(p["new"]["kinds"]) or len(kinds) != 5: bad.append(f"kinds differ or missing: {kinds} {sorted(p['new']['kinds'])}")
    for k in kinds:
        c, n = p["ctl"]["kinds"][k][0], p["new"]["kinds"].get(k, [{}])[0]
        if "error" in c or "error" in n: bad.append(f"{k}: request error {c.get('error')} {n.get('error')}"); continue
        if c["sha"] != n["sha"]: bad.append(f"{k}: reply sha differs ctl {c['sha'][:16]} new {n['sha'][:16]}")
        if c["lp_sha"] is None or c["lp_sha"] != n["lp_sha"]: bad.append(f"{k}: logprobs differ or absent ctl {c['lp_sha']} new {n['lp_sha']}")
        if not (c["lp_finite"] and n["lp_finite"]): bad.append(f"{k}: logprobs not finite")
        print(k, "ctl", c["sha"][:16], c["completion_tokens"], "new", n["sha"][:16], n["completion_tokens"], "lp", (n["lp_sha"] or "")[:16], file=sys.stderr)
for n in p: print(n, [l for l in p[n]["engine_lines"] if l.startswith("[server]")][:1], file=sys.stderr)
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "ident verdict: $(cat $O/ident.verdict)"
else skip ident; fi
# ---- KTOP=12 token_alpha on R0-dense-q8, int8 KV, spec 0
if has ktop; then
K=$O/ktop; mkdir -p $K
for b in 1 2; do
  $PROBE probe --engine $KTOP_ENGINE --serve-py $SERVE_PY --pack $R0Q8 --prof $PROF --out $K/boot$b --kv int8 --spec 0 --repeat $((3 - b)) \
    --env BASALT_QWEN4_KTOP=12 --env BASALT_QWEN4_KTOP_NORM=token_alpha || true
done
$PY - $K $O/ident/new/probe.json > $O/ktop.verdict <<'PY'
import json, sys
d, k8 = sys.argv[1], sys.argv[2]; bad = []
want = "ktop: routed experts per token r=12 (pack k=8) norm=token_alpha source=env"
p = {}
for b in ("boot1", "boot2"):
    try: p[b] = json.load(open(f"{d}/{b}/probe.json"))
    except Exception as ex: bad.append(f"{b}: {ex}"); continue
    if not p[b]["loaded"] or p[b].get("error"): bad.append(f"{b}: not loaded or error {p[b].get('error')}")
    if not any(l.endswith(want) for l in p[b]["engine_lines"]): bad.append(f"{b}: the engine's ktop line is missing")
    print(b, [l for l in p[b]["engine_lines"] if "ktop:" in l or l.startswith("[server]")][:2], file=sys.stderr)
try: base = json.load(open(k8))["kinds"]
except Exception as ex: base = {}; bad.append(f"no K8 reference probe: {ex}")
differs = 0
if len(p) == 2:
    for k, reps in p["boot1"]["kinds"].items():
        allr = reps + p["boot2"]["kinds"].get(k, [])
        if len(allr) != 3 or any("error" in r for r in allr): bad.append(f"{k}: missing or failed requests {[r.get('error') for r in allr]}"); continue
        if len({r["sha"] for r in allr}) != 1 or len({r["lp_sha"] for r in allr}) != 1: bad.append(f"{k}: not deterministic across repeats and boots")
        if not all(r["lp_finite"] for r in allr): bad.append(f"{k}: non-finite or absent logprobs")
        b8 = (base.get(k) or [{}])[0].get("sha")
        differs += b8 is not None and b8 != allr[0]["sha"]
        print(k, allr[0]["sha"][:16], allr[0]["completion_tokens"], "lp_n", allr[0]["lp_n"], "differs_from_k8", b8 != allr[0]["sha"], allr[0]["head"][:60].replace("\n", " "), file=sys.stderr)
    if len(p["boot1"]["kinds"]) != 5: bad.append("not all 5 kinds ran")
    if differs == 0: bad.append("every KTOP=12 reply equals the K8 reply: the override did not change the output")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "ktop verdict: $(cat $O/ktop.verdict)"
else skip ktop; fi
# ---- speculative equivalence under KTOP=12 token_alpha (DFlash2)
if has spec; then
S=$O/spec; mkdir -p $S
DFP=$R0MDF; DFL="R0M-KV qwen4-radixark-nvfp4-text-dflash2 (not the R0 accuracy pack)"; got=""
if [ -f $R0DF ] && [ -f $R0DF_REC ]; then
  want=$(cut -d" " -f1 $R0DF_REC); got=$(sha256sum $R0DF | cut -d" " -f1)
  if [ "$want" = "$got" ]; then DFP=$R0DF; DFL="R0-dense-q8-dflash2 (graft record)"; else echo "R0-dense-q8-dflash2 sha $got != record $want: not used"; got=""; fi
fi
[ -n "$got" ] || got=$(sha256sum $DFP | cut -d" " -f1)
echo "dflash2 pack: $DFP $DFL sha256 $got" | tee $S/pack.txt
for arm in base-spec0:0: base-dflash8:8:dflash2; do
  IFS=: read n sp dr <<< "$arm"
  $PROBE probe --engine $KTOP_ENGINE --serve-py $SERVE_PY --pack $DFP --prof $PROF --out $S/$n --kv int8 --spec $sp ${dr:+--drafter $dr} --no-logprobs || true
  n2=${n/base/ktop}
  $PROBE probe --engine $KTOP_ENGINE --serve-py $SERVE_PY --pack $DFP --prof $PROF --out $S/$n2 --kv int8 --spec $sp ${dr:+--drafter $dr} --no-logprobs \
    --env BASALT_QWEN4_KTOP=12 --env BASALT_QWEN4_KTOP_NORM=token_alpha || true
done
$PY - $S > $O/spec.verdict <<'PY'
import json, re, sys
d = sys.argv[1]; bad = []
p = {}
for n in ("base-spec0", "base-dflash8", "ktop-spec0", "ktop-dflash8"):
    try: p[n] = json.load(open(f"{d}/{n}/probe.json"))
    except Exception as ex: bad.append(f"{n}: {ex}"); continue
    if not p[n]["loaded"] or p[n].get("error"): bad.append(f"{n}: not loaded or error {p[n].get('error')}")
    spec = "8" if "dflash" in n else "0"
    if not any(re.search(rf"^\[server\] .* kv=int8 .*spec={spec}\b", l) and (("drafter=dflash2" in l) == (spec == "8")) for l in p[n]["engine_lines"]):
        bad.append(f"{n}: no '[server] ... kv=int8 ... spec={spec}' line with the right drafter")
    has_k = any(l.endswith("ktop: routed experts per token r=12 (pack k=8) norm=token_alpha source=env") for l in p[n]["engine_lines"])
    if has_k != n.startswith("ktop"): bad.append(f"{n}: ktop line {'missing' if not has_k else 'present with KTOP unset'}")
rep = {}
if len(p) == 4:
    for k in p["base-spec0"]["kinds"]:
        g = {n: (p[n]["kinds"].get(k) or [{}])[0] for n in p}
        if any("error" in r or "sha" not in r for r in g.values()): bad.append(f"{k}: request error"); continue
        base_eq = g["base-spec0"]["sha"] == g["base-dflash8"]["sha"]; k_eq = g["ktop-spec0"]["sha"] == g["ktop-dflash8"]["sha"]
        rep[k] = {"default_spec_eq": base_eq, "ktop_spec_eq": k_eq}
        if base_eq and not k_eq: bad.append(f"{k}: KTOP=12 dflash8 differs from its spec0 (the default engine's are equal)")
    if not any(v["default_spec_eq"] for v in rep.values()): bad.append("the default engine's spec0 and dflash8 differ on every kind: no kind to judge")
print(json.dumps(rep), file=sys.stderr)
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "spec verdict: $(cat $O/spec.verdict)"
else skip spec; fi
# ---- refusals: the engine argv of the default probe, exit code 2 and the message
if has refuse; then
R=$O/refuse; mkdir -p $R
SRC=$O/ident/new/probe.json
[ -f $SRC ] || SRC=$O/ktop/boot1/probe.json
$PROBE refuse --from-probe $SRC --out $R --cases '[
 {"name":"r17","env":{"BASALT_QWEN4_KTOP":"17"}},
 {"name":"rabc","env":{"BASALT_QWEN4_KTOP":"abc"}},
 {"name":"normfoo","env":{"BASALT_QWEN4_KTOP":"12","BASALT_QWEN4_KTOP_NORM":"foo"}},
 {"name":"alpha_r6","env":{"BASALT_QWEN4_KTOP":"6","BASALT_QWEN4_KTOP_NORM":"token_alpha"}},
 {"name":"r13","env":{"BASALT_QWEN4_KTOP":"13"}},
 {"name":"norm_only","env":{"BASALT_QWEN4_KTOP_NORM":"token_alpha"}},
 {"name":"mtp","env":{"BASALT_QWEN4_KTOP":"12","BASALT_QWEN4_KTOP_NORM":"token_alpha"},"set":{"--spec":"3","--drafter":"mtp"}},
 {"name":"budget","env":{"BASALT_QWEN4_KTOP":"12","BASALT_QWEN4_KTOP_NORM":"token_alpha"},"add":["--resident-budget-gib","8"]}
]' || true
$PY - $R/refuse.json > $O/refuse.verdict <<'PY'
import json, sys
r = json.load(open(sys.argv[1])); bad = []
want = {"r17": "r must be 1..16", "rabc": "is not a whole number", "normfoo": "the engine knows token_alpha only", "alpha_r6": "is below the pack's k=8",
        "r13": "the native router is built for", "norm_only": "is set without BASALT_QWEN4_KTOP", "mtp": "the MTP drafter", "budget": "tiered or CPU experts"}
if r.get("error"): bad.append(r["error"])
for n, msg in want.items():
    c = r.get("cases", {}).get(n)
    if c is None: bad.append(f"{n}: not run"); continue
    if c["exit"] != 2: bad.append(f"{n}: exit {c['exit']} (want 2)")
    if not any(msg in l for l in c["lines"]): bad.append(f"{n}: no line with '{msg}'")
    print(n, c["exit"], (c["lines"] or [""])[0][:160], file=sys.stderr)
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "refuse verdict: $(cat $O/refuse.verdict)"
else skip refuse; fi
# ---- the job verdict from the parts
V=pass; sum=""
for part in hash $(echo $STEPS | tr , ' '); do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then V=fail; elif [ "$v" != pass ] && [ "$V" = pass ]; then V=partial; fi
done
echo $V > $GPUQ_JOB_DIR/verdict
echo "job verdict: $V ($sum )"
exit 0
