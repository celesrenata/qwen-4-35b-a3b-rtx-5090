# CROWN CR-07: host VMM vs whole-cudaHostAlloc backend byte identity. Compares the tiered responses (sha256 of the text, token counts,
# finish reason) of the latest identity-native-vmm and identity-native-pinned runs case by case; both must also have passed vs resident.
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
R=/var/lib/foxfire/crown/mem/c
echo fail > $GPUQ_JOB_DIR/verdict
V=$(ls -1d $R/identity-native-vmm/*/run | sort | tail -1); P=$(ls -1d $R/identity-native-pinned/*/run | sort | tail -1)
echo "vmm $V"; echo "pinned $P"
$SERVE_PY/bin/python3 - $V/matrix.json $P/matrix.json > $GPUQ_JOB_DIR/verdict <<'PY'
import json, sys
a, b = (json.load(open(p)) for p in sys.argv[1:3]); ok = a.get("verdict") == "pass" and b.get("verdict") == "pass" and a["engine_sha256"] == b["engine_sha256"]
keys = ("sha", "completion_tokens", "prompt_tokens", "finish_reason"); n = 0
for c in a["cases"]:
    ta, tb = a["cases"][c].get("tiered_tiered", {}), b["cases"].get(c, {}).get("tiered_tiered", {})
    for r in ta:
        if r.startswith("_") or not isinstance(ta[r], dict) or "sha" not in ta[r]: continue
        n += 1; same = r in tb and all(ta[r].get(k) == tb[r].get(k) for k in keys)
        print(f"{c}.{r} {'identical' if same else 'DIFFERS'} {ta[r].get('sha','')[:16]} {tb.get(r,{}).get('sha','')[:16]}", file=sys.stderr); ok = ok and same
print("pass" if ok and n > 0 else "fail")
PY
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
