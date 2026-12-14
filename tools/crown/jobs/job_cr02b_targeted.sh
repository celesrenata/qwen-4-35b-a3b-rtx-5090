. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN CR-02B targeted known failures (gpuq job on esnixi): F6 KV writer arms F0..F3 (BASALT_QWEN4_KV_F6 unset|k|v|kv, the engine's default policy; --kv nvfp4) on the
# R0-dense-q8 pack, engine basalt-crown-f6 (FP32 indexer, --spec 0, greedy; the same engine for every arm).
#  tool: the Gate v2 harness run_v2_agent.py copied unchanged (as job_cr06_fact_tool.sh), tasks toolcall-act1-026, act1-027, refuse-001 (the three critical regressions) and
#        ask-011 (genuine failure, kept), each arm twice (deterministic repeat), --kv nvfp4.
#  ret : the 32K reasoning-retrieval slots of E4 (lv05_ctx_think2 seeds 0-39 start 0, lv05_ctx_think3 seeds 2000-2079: 120 seeds, 360 slots), the probe pinned by sha256 as in
#        job_cr06_fact_ret.sh, decoys 4, reasoning low, 6000 tokens, target 25500, the E4 AS-06 environment, one run per arm (the probe's own --kv nvfp4).
# Verdict `pass` when hashes match, every cell wrote 4 rows (tool) and 40 and 80 items of 3 slots (ret), the engine's own logs show the kv-f6 line of the intended policy
# for F1..F3 and none for F0, and the probe selftest passes. The counts are the measurement; grading is tools/crown/cr02b_targeted.py.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
ENG=/nix/store/1xg3bwjy43l9vzkjwas8skap2d5sway7-basalt-qwen4-crown-f6-0.7.2
[ "$(sha256sum $ENG/bin/basalt | cut -d" " -f1)" = 07e8e0246fd4b5781c9aa3a63c5cef788ef6e732081e983cfad14c05b8658c54 ] || { echo "engine hash" >&2; exit 2; }
DQ=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
[ "$(sha256sum $DQ | cut -d" " -f1)" = def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8 ] || { echo "dense pack hash" >&2; exit 2; }
L=/var/lib/foxfire/leviathan/lv05
[ "$(sha256sum $L/tools/lv05_ctxprobe.py | cut -d" " -f1)" = ec2eaa323428527e6e3498fe63984b13f9bdce7863763a33606dce59d0f182e1 ] || { echo "probe hash" >&2; exit 2; }
S=/var/lib/foxfire/revised
D=/var/lib/foxfire/crown/f6/targeted/$(basename $GPUQ_JOB_DIR); rm -rf $D; mkdir -p $D/corpus/toolcall; cd $D
for t in act1-026 act1-027 refuse-001 ask-011; do ln -s $S/corpus/toolcall/toolcall-$t.json corpus/toolcall/toolcall-$t.json; done
sha256sum $S/corpus/toolcall/toolcall-{act1-026,act1-027,refuse-001,ask-011}.json $DQ $ENG/bin/basalt $L/tools/lv05_ctxprobe.py > $D/hashes.sha256
rm -rf scripts && cp -r $S/scripts scripts
python3 - <<PY
import re
p = "scripts/v2_engine.py"
t = open(p).read()
t = re.sub(r'^KV_PACK = .*$', 'KV_PACK = "$DQ"', t, flags=re.M)
open(p, "w").write(t)
PY
diff $S/scripts/v2_engine.py scripts/v2_engine.py > $D/v2_engine.diff
cmp $S/scripts/run_v2_agent.py scripts/run_v2_agent.py || exit 2
pol() { case $1 in f0) echo "";; f1) echo k;; f2) echo v;; f3) echo kv;; esac; }
rc=0
for A in f0 f1 f2 f3; do
  P=$(pol $A)
  for REP in 1 2; do
    if [ -n "$P" ]; then export BASALT_QWEN4_KV_F6=$P; else unset BASALT_QWEN4_KV_F6; fi
    python3 scripts/run_v2_agent.py tool --tag KV --rep $REP --out $D/tool/$A --engine $ENG --kv nvfp4 --corpus $D/corpus > $D/run-tool-$A-rep$REP.log 2>&1 || rc=1
  done
done
unset BASALT_QWEN4_KV_F6
$SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py selftest > $D/selftest.txt 2>&1; st=$?
export BASALT_QWEN4_PROMPT_WHOLE=1
export BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0
for A in f0 f1 f2 f3; do
  P=$(pol $A)
  if [ -n "$P" ]; then export BASALT_QWEN4_KV_F6=$P; else unset BASALT_QWEN4_KV_F6; fi
  $SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $ENG --serve-py $SERVE_PY --pack $DQ --decoys 4 --arm cand --reasoning low --max-tokens 6000 \
    --out $D/ret/$A/a/32768 --ctx 32768 --seeds 40 --target 25500 --seed-start 0 > $D/ret-$A-a.log 2>&1 || true
  $SERVE_PY/bin/python3 $L/tools/lv05_ctxprobe.py run --engine $ENG --serve-py $SERVE_PY --pack $DQ --decoys 4 --arm cand --reasoning low --max-tokens 6000 \
    --out $D/ret/$A/b/32768 --ctx 32768 --seeds 80 --target 25500 --seed-start 2000 > $D/ret-$A-b.log 2>&1 || true
done
unset BASALT_QWEN4_KV_F6
python3 - "$D" $st $rc > $GPUQ_JOB_DIR/verdict <<'PY'
import json, pathlib, subprocess, sys
d, st, rc = pathlib.Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]); ok = st == 0 and rc == 0
want = {"f0": None, "f1": "kv-f6: NVFP4 writer policy k ", "f2": "kv-f6: NVFP4 writer policy v ", "f3": "kv-f6: NVFP4 writer policy kv "}
def has(root, pat):   # the engine's own lines anywhere under root
    r = subprocess.run(["grep", "-rIl", "--include=*.err", "--include=*.log", "--include=server.out", pat, str(root)], capture_output=True, text=True)
    return bool(r.stdout.strip())
for a, pat in want.items():
    for rep in (1, 2):
        f = d / "tool" / a / f"tool-KV-rep{rep}.jsonl"
        rows = [json.loads(l) for l in f.read_text().splitlines() if l.strip()] if f.exists() else []
        ok = ok and len(rows) == 4 and len({r["id"] for r in rows}) == 4
        e = d / "tool" / a / f"engine-tool-KV-rep{rep}"
        ok = ok and e.exists() and (e / "engine.err").exists() and "experts" in (e / "engine.err").read_text()
        ok = ok and (has(e, "kv-f6: ") == bool(pat)) and (not pat or has(e, pat))
    for part, n in (("a", 40), ("b", 80)):
        f = d / "ret" / a / part / "32768" / "cand" / "result.json"
        if not f.exists(): ok = False; continue
        r = json.load(open(f)); cmd = " ".join(map(str, r.get("cmd", [])))
        ok = ok and len(r["items"]) == n and all(len(i["slots"]) == 3 for i in r["items"])
        ok = ok and "kv=nvfp4" in " ".join(map(str, r.get("banner", []))) and "--indexer-fp8" not in cmd and "R0-dense-q8" in cmd
        ok = ok and r.get("env", {}).get("BASALT_QWEN4_KV_F6") == {"f0": None, "f1": "k", "f2": "v", "f3": "kv"}[a]
        root = d / "ret" / a / part / "32768"
        ok = ok and (has(root, "kv-f6: ") == bool(pat)) and (not pat or has(root, pat))
print("pass" if ok else "fail")
PY
mkdir -p $GPUQ_JOB_DIR/cells; cd $D && tar cf - --exclude='*.bin' . | tar xf - -C $GPUQ_JOB_DIR/cells
exit 0
