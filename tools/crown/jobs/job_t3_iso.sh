. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN Tier 3: cross-session isolation, conversation-checkpoint snapshot and speculative rollback (Gate v2 section 8, isolation_rollback.py) for the finalist pack
# R0-dense-q8 on the crown-acc engine, with the int8 KV (the finalist's) and the nvfp4 KV (the capacity-preserving variant). The script's own checks decide each part
# (canary containment against solo runs, equal outputs for the repeated prompt, equal text speculative vs non-speculative); the verdict is `pass` only when both
# result files exist and say PASS.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
E=/nix/store/2mxa4ap29azwamwsimn80a1ksfgc27dd-basalt-qwen4-crown-acc-0.7.2
P=/var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = b70a27b4c71e6c9ff1ea565497cd9a82e50a28f9b08e0ae18ca88e60bc4bb5b1 ] || { echo "engine hash" >&2; exit 2; }
[ "$(sha256sum $P | cut -d" " -f1)" = def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8 ] || { echo "pack hash" >&2; exit 2; }
O=/var/lib/foxfire/crown/tier3/iso; rm -rf $O; mkdir -p $O
S=/var/lib/foxfire/revised/scripts
SP=${SERVE_PY:-/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env}
for KV in int8 nvfp4; do
  python3 $S/isolation_rollback.py --tag dq8-$KV --pack $P --engine $E --out $O --kv $KV --serve-py $SP --port 18291 > $O/run-$KV.log 2>&1
done
python3 - $O <<'PY' > $GPUQ_JOB_DIR/verdict
import json, pathlib, sys
o = pathlib.Path(sys.argv[1])
ok = True
for kv in ("int8", "nvfp4"):
    f = o / f"dq8-{kv}" / f"isolation-rollback-{kv}.json"
    ok = ok and f.exists() and json.loads(f.read_text()).get("verdict") == "PASS"
print("pass" if ok else "fail")
PY
exit 0
