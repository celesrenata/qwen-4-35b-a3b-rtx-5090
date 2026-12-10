. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# AS-04 draft-count noise floor.  as04-eq2 and as04-eq3 compare the engine log's 'drafts accepted A of B' of the five fixed
# equivalence requests between the gates-off and gates-on runs; c072w and the gates-off AS-04 run already differ there
# (as04-eq2: 193/255 vs 194/257), so that comparison needs the run-to-run spread of one configuration.  This job repeats
# the gates-off run of the third engine (modes dflash8, dflash4) into eq7/as04-off-b and compares with eq6 (as04-eq3).
# Verdict: pass only if, for every fixed request, |on - off| <= the largest |off - off_b| over the requests of that mode
# (accepted and proposed counts separately), i.e. the gates move the draft counts no more than a repeat does.
export BASALT_QWEN4_PROMPT_WHOLE=1
E=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
[ "$(sha256sum $E/bin/basalt | cut -d" " -f1)" = 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb ] || { echo hash >&2; exit 2; }
PACK=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
B=/var/lib/foxfire/aftershock/eq7; rm -rf $B; mkdir -p $B
$SERVE_PY/bin/python3 /var/lib/foxfire/overclock/spec_probe2.py --serve-py $SERVE_PY --pack $PACK --prof $PROF --modes dflash8,dflash4 --kinds text,code,reasoning,json,tool --conc 1,6 --nreq 8 --engine $E --out $B/as04-off-b || true
$SERVE_PY/bin/python3 - <<'PY' > $GPUQ_JOB_DIR/verdict
import json, glob, re
K = ("text", "code", "reasoning", "json", "tool")
def accepted(d, mode):
    logs = sorted(glob.glob(f"{d}/{mode}/home/.cache/basalt/*/engine.log"))
    lines = re.findall(r"drafts accepted (\d+) of (\d+)", open(logs[-1]).read()) if logs else []
    return [tuple(map(int, lines[1 + i * 17])) if len(lines) > 1 + i * 17 else None for i in range(len(K))]
ok = True; rep = {}
try:
    for m in ("dflash8", "dflash4"):
        off = accepted("/var/lib/foxfire/aftershock/eq6/as04-off", m); on = accepted("/var/lib/foxfire/aftershock/eq6/as04-on", m)
        offb = accepted("/var/lib/foxfire/aftershock/eq7/as04-off-b", m)
        if None in off or None in on or None in offb: ok = False; rep[m] = "missing"; continue
        noise = [max(abs(a[j] - b[j]) for a, b in zip(off, offb)) for j in (0, 1)]
        delta = [max(abs(a[j] - b[j]) for a, b in zip(on, off)) for j in (0, 1)]
        rep[m] = {"off": off, "off_b": offb, "on": on, "noise_max": noise, "gates_max": delta}
        ok = ok and delta[0] <= noise[0] and delta[1] <= noise[1]
except Exception as ex:
    ok = False; rep["error"] = repr(ex)
json.dump(rep, open("/var/lib/foxfire/aftershock/eq7/drafts_noise.json", "w"), indent=1)
print("pass" if ok else "fail")
PY
exit 0
