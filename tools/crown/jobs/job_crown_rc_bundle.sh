# CROWN step 2 RECLAMATION probes (gpuq job on esnixi). Engines from $HERE/crown_rc2.env: CROWN_RC (control, step 1 candidate), CROWN_RC2 (crown-rc + bundles B, C, E patches),
# CROWN_TESTS2 (its tests). Every arm is the same pack and flags; only the engine or one switch differs. Repeats are interleaved (ctl1 new1 ctl2 new2) so the control's own spread is the A/A noise.
# Parts (CROWN_STEPS, a skipped part makes the verdict partial):
#   hash  engine and tests binaries sha256 gate
#   par   #2385/#2387 parity programs, mid_chain_parity and dec_moe_parity bitwise, kv_stream_parity (programs' own final lines)
#   b     bundle B: crown-rc vs crown-rc2 (B on by default, gates off): greedy hashes equal and tok/s, native c1 (spec0) and six-session DFlash2 (dflash8 c6), 2 repeats each
#   c     bundle C on crown-rc2: plain vs BASALT_QWEN4_COST_DEPTH=1 (#2323) vs --draft-vocab 24K (#2177/#2194), dflash8 c1 and c6, 2 repeats; the engine's own lines are required
#   q     B and the 24K list (mtp3) on the deployment pack R0-dense-q8 (spec0 and mtp3, c1 and c6)
#   e     bundle E on crown-rc2: #2331 PREFILL_YIELD and #2380 REPLY_REUSE, switch off vs on, 2 repeats, request hashes must be equal, the engine's own lines are required when on
# The decision (kept/excluded/deferred) is made from decision.json by the reader against the rule in docs/crown/CR10_RECLAMATION.md; the job verdict is pass when every identity and load check holds.
HERE=/var/lib/foxfire/crown/rc/jobs
. $HERE/crown_rc2.env
STEPS=${CROWN_STEPS:-hash,par,b,c,e}
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
O=/var/lib/foxfire/crown/rc/run-$(basename $GPUQ_JOB_DIR); mkdir -p $O
echo fail > $GPUQ_JOB_DIR/verdict
has() { [[ ,$STEPS, == *,$1,* ]]; }
skip() { echo skipped > $O/$1.verdict; echo "$1 skipped (STEPS=$STEPS)"; }
GR=$HERE/rc_bundle_grade.py
# ---- hash gate
g1=$(sha256sum $CROWN_RC/bin/basalt | cut -d" " -f1); g2=$(sha256sum $CROWN_RC2/bin/basalt | cut -d" " -f1)
if [ "$g1" != "$CROWN_RC_SHA256" ] || [ "$g2" != "$CROWN_RC2_SHA256" ]; then echo "engine hash mismatch: crown-rc $g1 crown-rc2 $g2" | tee $O/hash.txt; exit 2; fi
echo "crown-rc (ctl) $CROWN_RC sha256 $g1; crown-rc2 $CROWN_RC2 sha256 $g2" | tee $O/hash.txt
for t in mid_chain_parity dec_moe_parity kv_stream_parity hc_fp8_mix_parity hc_fused_parity mmvf_multi_parity; do
  [ -x $CROWN_TESTS2/bin/$t ] || { echo "missing $CROWN_TESTS2/bin/$t" | tee -a $O/hash.txt; exit 2; }
  echo "$t sha256 $(sha256sum $CROWN_TESTS2/bin/$t | cut -d' ' -f1)" | tee -a $O/hash.txt
done
echo pass > $O/hash.verdict
# ---- parity programs
if has par; then
P=$O/par; mkdir -p $P; bad=0
$CROWN_TESTS2/bin/hc_fp8_mix_parity > $P/hc_fp8_mix.out 2>&1; r1=$?
$CROWN_TESTS2/bin/mmvf_multi_parity 20 > $P/mmvf_multi.out 2>&1; r2=$?
$CROWN_TESTS2/bin/hc_fused_parity 20 1 8 --check-only --stress 200 > $P/hc_fused.out 2>&1; r3=$?
$CROWN_TESTS2/bin/mid_chain_parity > $P/mid_chain.out 2>&1; r4=$?
$CROWN_TESTS2/bin/dec_moe_parity --nvfp4 > $P/dec_nvfp4.out 2>&1; r5=$?
$CROWN_TESTS2/bin/dec_moe_parity --a3b > $P/dec_a3b.out 2>&1; r6=$?
$CROWN_TESTS2/bin/kv_stream_parity > $P/kv_stream.out 2>&1; r7=$?
echo "exit status: hc_fp8_mix $r1 mmvf_multi $r2 hc_fused $r3 mid_chain $r4 dec_moe_nvfp4 $r5 dec_moe_a3b $r6 kv_stream $r7"
for r in $r1 $r2 $r3 $r4 $r5 $r6 $r7; do [ $r -eq 0 ] || bad=1; done
grep -q "^hc_fp8_mix_parity: 0 window/token mismatches (must be 0)" $P/hc_fp8_mix.out || { echo "grader: hc_fp8_mix_parity lacks its zero-mismatch line"; bad=1; }
grep -q "wide T=81..256 vs T=1: 0 mismatches (must be 0)" $P/hc_fp8_mix.out || { echo "grader: hc_fp8_mix_parity lacks its wide-window line"; bad=1; }
[ "$(tail -1 $P/mmvf_multi.out)" = PASSED ] || { echo "grader: mmvf_multi_parity last line is not PASSED"; bad=1; }
grep -q "stress [0-9]* reads, 0 differ from the first read" $P/hc_fused.out || { echo "grader: hc_fused_parity lacks its zero-differ stress line"; bad=1; }
[ "$(tail -1 $P/mid_chain.out)" = "mid_chain_parity: bitwise" ] || { echo "grader: mid_chain_parity not bitwise"; bad=1; }
if [ $bad = 0 ]; then echo pass > $O/par.verdict; else echo fail > $O/par.verdict; fi
tail -2 $P/dec_nvfp4.out $P/dec_a3b.out $P/kv_stream.out
echo "par verdict: $(cat $O/par.verdict)"
else skip par; fi
# ---- runs: arm name, engine, extra switch env, extra server flags
probe() {   # dir engine modes conc nreq kinds extra
  $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $1 --modes $3 --kinds ${6:-text,code,reasoning,json,tool} --conc $4 --nreq $5 --extra "${7:-}" || true
}
if has b; then
B=$O/b; mkdir -p $B
for r in 1 2; do
  for arm in ctl:$CROWN_RC new:$CROWN_RC2; do
    n=${arm%%:*}; e=${arm#*:}
    probe $B/$n-r$r/spec0 $e spec0 1 4
    probe $B/$n-r$r/dflash8 $e dflash8 6 12
  done
done
# the grader reads <dir>/<arm>-r<k>/probe.json: one dir per mode
for m in spec0 dflash8; do mkdir -p $B/$m; for r in 1 2; do for n in ctl new; do mkdir -p $B/$m/$n-r$r; cp $B/$n-r$r/$m/probe.json $B/$m/$n-r$r/probe.json 2>/dev/null; done; done; done
for m in spec0 dflash8; do $SERVE_PY/bin/python3 $GR $B/$m --ctl ctl --new new --mode $m > $B/$m.grade.json; done
$SERVE_PY/bin/python3 - $B > $O/b.verdict <<'PY'
import json, sys
b = sys.argv[1]; bad = []
for m in ("spec0", "dflash8"):
    g = json.load(open(f"{b}/{m}.grade.json"))
    if not g["ok"]: bad += [f"{m}: " + w for w in g["why"]]; continue
    if not g["identity"]: bad.append(f"{m}: greedy hashes differ between crown-rc and crown-rc2 or across repeats: {g['identity_detail']}")
    print(m, "gain_pct", g["gain_pct"], "noise_pct", g["noise_pct"], "repeatable", g["repeatable"], "ctl", g["arms"]["ctl"]["rates"], "new", g["arms"]["new"]["rates"], file=sys.stderr)
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "b verdict: $(cat $O/b.verdict)"
else skip b; fi
if has c; then
C=$O/c; mkdir -p $C
V=$C/vocab; mkdir -p $V
$SERVE_PY/bin/python3 $HERE/draft_vocab_bin.py $HERE/basalt-tree/data/draft-vocab/qwen4-mtp-24k.txt $V/24k.bin | tee $V/24k.bin.txt
for r in 1 2; do
  probe $C/plain-r$r/dflash8 $CROWN_RC2 dflash8 1,6 12 text,code,json
  BASALT_QWEN4_COST_DEPTH=1 probe $C/depth-r$r/dflash8 $CROWN_RC2 dflash8 1,6 12 text,code,json
  probe $C/vocab24k-r$r/dflash8 $CROWN_RC2 dflash8 1,6 12 text,code,json "--draft-vocab $V/24k.bin"
done
for arm in depth vocab24k; do for c in 1 6; do
  mkdir -p $C/g-c$c; for r in 1 2; do for n in plain $arm; do mkdir -p $C/g-c$c/$n-r$r; cp $C/$n-r$r/dflash8/probe.json $C/g-c$c/$n-r$r/probe.json; done; done
  $SERVE_PY/bin/python3 $GR $C/g-c$c --ctl plain --new $arm --mode dflash8 --conc $c > $C/$arm.c$c.grade.json
done; done
{ for n in depth vocab24k; do for r in 1 2; do echo "== $n-r$r"; grep -h -E "up2: BASALT_QWEN4_COST_DEPTH|cost-aware draft depth|draft vocabulary: [0-9]+ tokens|draft head over [0-9]+ listed" $C/$n-r$r/dflash8/dflash8/server.out $C/$n-r$r/dflash8/dflash8/home/.cache/basalt/*/engine.log 2>/dev/null | sort -u | head -4; done; done; } > $C/engine_lines.txt
cat $C/engine_lines.txt
$SERVE_PY/bin/python3 - $C <<'PY' > $O/c.verdict
import json, sys, re
c = sys.argv[1]; bad = []
txt = open(f"{c}/engine_lines.txt").read()
if not re.search(r"cost-aware draft depth active for solo DFlash2", txt): bad.append("no engine line for #2323 active for solo DFlash2")
if not re.search(r"draft (vocabulary: 24000 tokens|head over 24000 listed)", txt): bad.append("no engine line for the 24K draft list")
for arm in ("depth", "vocab24k"):
    for k in (1, 6):
        g = json.load(open(f"{c}/{arm}.c{k}.grade.json"))
        if not g["ok"]: bad += [f"{arm} c{k}: " + w for w in g["why"]]; continue
        print(arm, f"c{k}", "gain_pct", g["gain_pct"], "noise_pct", g["noise_pct"], "repeatable", g["repeatable"], "identity", g["identity"], "plain", g["arms"]["plain"]["rates"], "arm", g["arms"][arm]["rates"], "acc", g["arms"][arm]["acc_pct"], "tpw", g["arms"][arm]["tokens_per_window"], file=sys.stderr)
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "c verdict: $(cat $O/c.verdict)"
else skip c; fi
if has e; then
E=$O/e; mkdir -p $E
for r in 1 2; do
  for sc in yield reply; do
    sw=BASALT_QWEN4_PREFILL_YIELD; [ $sc = reply ] && sw=BASALT_QWEN4_REPLY_REUSE
    $SERVE_PY/bin/python3 $HERE/probe_rc_e.py --engine $CROWN_RC2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $E/$sc-off-r$r --scenario $sc || true
    env $sw=1 $SERVE_PY/bin/python3 $HERE/probe_rc_e.py --engine $CROWN_RC2 --serve-py $SERVE_PY --pack $KVP --prof $PROF --out $E/$sc-on-r$r --scenario $sc || true
  done
done
$SERVE_PY/bin/python3 - $E <<'PY' > $O/e.verdict
import json, sys, re
e = sys.argv[1]; bad = []; rep = {}
for sc, pats in (("yield", [r"up2: BASALT_QWEN4_PREFILL_YIELD", r"gives way at \d+ of \d+ tokens"]), ("reply", [r"up2: BASALT_QWEN4_REPLY_REUSE", r"gave back \d+ tokens of this conversation \(all it holds\)"])):
    for r in (1, 2):
        try: off = json.load(open(f"{e}/{sc}-off-r{r}/probe.json")); on = json.load(open(f"{e}/{sc}-on-r{r}/probe.json"))
        except Exception as ex: bad.append(f"{sc} r{r}: {ex}"); continue
        for n, p in (("off", off), ("on", on)):
            if not p.get("loaded") or p.get("error"): bad.append(f"{sc} {n} r{r}: not loaded or error {p.get('error')}")
        if not (off.get("loaded") and on.get("loaded")): continue
        so = {q["name"]: q["sha"] for q in off["requests"]}; sn = {q["name"]: q["sha"] for q in on["requests"]}
        if so != sn: bad.append(f"{sc} r{r}: request hashes differ between switch off and on")
        L = on.get("engine_lines") or []
        for pat in pats:
            if not any(re.search(pat, l) for l in L): bad.append(f"{sc} on r{r}: engine lines lack /{pat}/")
        if any(re.search(pats[0], l) for l in (off.get("engine_lines") or [])): bad.append(f"{sc} off r{r}: switch line present with the switch off")
        rep[f"{sc}-r{r}"] = {"off": [(q["name"], q["wall_s"], q.get("prompt_tokens"), q.get("finished_before_long")) for q in off["requests"]], "on": [(q["name"], q["wall_s"], q.get("prompt_tokens"), q.get("finished_before_long")) for q in on["requests"]]}
json.dump(rep, open(f"{e}/summary.json", "w"), indent=1)
for k, v in rep.items(): print(k, json.dumps(v), file=sys.stderr)
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "e verdict: $(cat $O/e.verdict)"
else skip e; fi
if has q; then
# the deployment pack (R0-dense-q8, Q8_0 dense, no dflash2 section): B and the 24K list (mtp drafter) on the pack the release would use
R0Q8=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
R0Q8_SHA=def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8
Q=$O/q; mkdir -p $Q
gotp=$(sha256sum $R0Q8 | cut -d" " -f1); echo "pack $R0Q8 sha256 $gotp" | tee $Q/pack.txt
[ "$gotp" = "$R0Q8_SHA" ] || { echo "pack hash mismatch" | tee -a $Q/pack.txt; exit 2; }
qprobe() { $SERVE_PY/bin/python3 $HERE/spec_probe_crown.py --engine $2 --serve-py $SERVE_PY --pack $R0Q8 --prof $PROF --out $1 --modes $3 --kinds ${6:-text,code,reasoning,json,tool} --conc $4 --nreq $5 --extra "${7:-}" || true; }
$SERVE_PY/bin/python3 $HERE/draft_vocab_bin.py $HERE/basalt-tree/data/draft-vocab/qwen4-mtp-24k.txt $Q/24k.bin | tee $Q/24k.bin.txt
for r in 1 2; do
  for arm in ctl:$CROWN_RC new:$CROWN_RC2; do
    n=${arm%%:*}; e=${arm#*:}
    qprobe $Q/$n-r$r/spec0 $e spec0 1 4
    qprobe $Q/$n-r$r/mtp3 $e mtp3 1,6 12 text,code,json
  done
  qprobe $Q/vocab24k-r$r/mtp3 $CROWN_RC2 mtp3 1,6 12 text,code,json "--draft-vocab $Q/24k.bin"
done
for m in spec0 mtp3; do for r in 1 2; do for n in ctl new; do mkdir -p $Q/g-$m/$n-r$r; cp $Q/$n-r$r/$m/probe.json $Q/g-$m/$n-r$r/probe.json 2>/dev/null; done; done; done
$SERVE_PY/bin/python3 $GR $Q/g-spec0 --ctl ctl --new new --mode spec0 > $Q/spec0.grade.json
for c in 1 6; do
  $SERVE_PY/bin/python3 $GR $Q/g-mtp3 --ctl ctl --new new --mode mtp3 --conc $c > $Q/mtp3.c$c.grade.json
  mkdir -p $Q/g-v$c; for r in 1 2; do mkdir -p $Q/g-v$c/new-r$r $Q/g-v$c/vocab24k-r$r; cp $Q/new-r$r/mtp3/probe.json $Q/g-v$c/new-r$r/probe.json; cp $Q/vocab24k-r$r/mtp3/probe.json $Q/g-v$c/vocab24k-r$r/probe.json; done
  $SERVE_PY/bin/python3 $GR $Q/g-v$c --ctl new --new vocab24k --mode mtp3 --conc $c > $Q/vocab24k.c$c.grade.json
done
grep -h -E "draft vocabulary: [0-9]+ tokens|draft head over [0-9]+ listed" $Q/vocab24k-r*/mtp3/mtp3/server.out $Q/vocab24k-r*/mtp3/mtp3/home/.cache/basalt/*/engine.log 2>/dev/null | sort -u | head -4 > $Q/engine_lines.txt; cat $Q/engine_lines.txt
$SERVE_PY/bin/python3 - $Q <<'PY' > $O/q.verdict
import json, sys, re
q = sys.argv[1]; bad = []
for name in ("spec0.grade.json", "mtp3.c1.grade.json", "mtp3.c6.grade.json"):
    g = json.load(open(f"{q}/{name}"))
    if not g["ok"]: bad += [f"{name}: " + w for w in g["why"]]; continue
    if not g["identity"]: bad.append(f"{name}: greedy hashes differ between crown-rc and crown-rc2 or across repeats: {g['identity_detail']}")
    print(name, "gain_pct", g["gain_pct"], "noise_pct", g["noise_pct"], "repeatable", g["repeatable"], "ctl", g["arms"]["ctl"]["rates"], "new", g["arms"]["new"]["rates"], file=sys.stderr)
for c in (1, 6):
    g = json.load(open(f"{q}/vocab24k.c{c}.grade.json"))
    if not g["ok"]: bad += [f"vocab24k c{c}: " + w for w in g["why"]]; continue
    print("vocab24k", f"c{c}", "gain_pct", g["gain_pct"], "noise_pct", g["noise_pct"], "repeatable", g["repeatable"], "identity", g["identity"], "plain", g["arms"]["new"]["rates"], "24k", g["arms"]["vocab24k"]["rates"], "acc", g["arms"]["vocab24k"]["acc_pct"], "tpw", g["arms"]["vocab24k"]["tokens_per_window"], "plain_tpw", g["arms"]["new"]["tokens_per_window"], file=sys.stderr)
if not re.search(r"draft (vocabulary: 24000 tokens|head over 24000 listed)", open(f"{q}/engine_lines.txt").read()): bad.append("no engine line for the 24K draft list")
for x in bad: print("grader:", x, file=sys.stderr)
print("fail" if bad else "pass")
PY
echo "q verdict: $(cat $O/q.verdict)"
else skip q; fi
R=pass; sum=""
for part in $(echo $STEPS | tr , ' '); do
  v=$(cat $O/$part.verdict 2>/dev/null || echo fail); sum="$sum $part=$v"
  if [ "$v" = fail ]; then R=fail; elif [ "$v" != pass ] && [ "$R" = pass ]; then R=partial; fi
done
echo $R > $GPUQ_JOB_DIR/verdict
echo "job verdict: $R ($sum )"
exit 0
