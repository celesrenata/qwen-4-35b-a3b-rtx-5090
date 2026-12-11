#!/usr/bin/env python3
"""CROWN Tier 1: one gpuq job script per candidate, from a JSON spec.

A job runs `basalt-bench --quality` (the NUMERICAL_REFERENCE.md command: BF16 assistant reference, 5120 context, spec 0, kv
nvfp4, rows kept) with the candidate's pack and engine flags, then writes its verdict. The verdict is `pass` only when the
engine's own result and log show it ran as asked; it is never written unconditionally:
  - the engine binary and the pack match the sha256 the spec names (checked before the run, exit 2 otherwise),
  - result.json says quality.ran, no error, rows > 0, kld_mean finite and top-1 above 50 percent (a model that emits
    finite logits but is wrong fails here), and the row count equals `expect_rows` when the spec gives it,
  - every `expect_log` pattern of the candidate is a line of the engine's own log, and no `forbid_log` pattern is (so a
    candidate that was meant to run the BF16 hyper-connection path fails when the log shows the 8-bit copies).
tier1_report.py reads the output directories.

  mk_tier1_jobs.py SPEC.json --out DIR       writes DIR/job_<name>.sh, DIR/submit.sh and DIR/manifest.json; submits nothing

SPEC:
  {"run": "t1-a",                                   # output tree on esnixi: /var/lib/foxfire/crown/tier1/<run>/<name>/
   "engine": {"bin": "/nix/store/.../bin", "sha256": "<basalt binary>"},   # bin dir holding basalt-bench
   "set": "full" | "smoke",                         # smoke: the bench's fixed slice (every 20th conversation under 5000 tokens)
   "reference": "/var/lib/foxfire/quality/qwen4-35b-a3b/ref_qwen4_35b_assistant.safetensors",   # default
   "expect_rows": 201448,                           # optional, per set
   "candidates": [{"name": "r0", "pack": "/var/lib/foxfire/packs-candidates/.../x.basalt", "pack_sha256": "...",
                   "engine_flags": ["--exp", "hc_bf16=1"],      # after `--` in basalt-bench's command line
                   "bench_flags": [], "env": {"BASALT_X": "1"},
                   "expect_log": ["ple: n-gram table from"], "forbid_log": ["basalt hc8"]}]}"""
import argparse
import json
import re
import shlex
import sys
from pathlib import Path

REF = "/var/lib/foxfire/quality/qwen4-35b-a3b/ref_qwen4_35b_assistant.safetensors"
ROOT = "/var/lib/foxfire/crown/tier1"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,60}")
SHA = re.compile(r"[0-9a-f]{64}")
ENV_KEY = re.compile(r"[A-Z_][A-Z0-9_]*")


class SpecError(Exception):
    pass


def check(spec: dict) -> None:
    for k in ("run", "engine", "candidates"):
        if k not in spec:
            raise SpecError(f"spec lacks {k!r}")
    if not NAME.fullmatch(spec["run"]):
        raise SpecError(f"run {spec['run']!r}: letters, digits, . _ -")
    e = spec["engine"]
    if not isinstance(e, dict) or not e.get("bin", "").startswith("/") or not SHA.fullmatch(e.get("sha256", "")):
        raise SpecError("engine: {\"bin\": an absolute directory with basalt and basalt-bench, \"sha256\": the basalt binary's}")
    if spec.get("set", "full") not in ("full", "smoke"):
        raise SpecError("set is full or smoke")
    names = set()
    for c in spec["candidates"]:
        n = c.get("name", "")
        if not NAME.fullmatch(n) or n in names:
            raise SpecError(f"candidate name {n!r} is missing, malformed or repeated")
        names.add(n)
        if not str(c.get("pack", "")).startswith("/") or not SHA.fullmatch(c.get("pack_sha256", "")):
            raise SpecError(f"{n}: pack (absolute path) and pack_sha256 are required")
        for k in ("engine_flags", "bench_flags", "expect_log", "forbid_log"):
            if not all(isinstance(x, str) for x in c.get(k, [])):
                raise SpecError(f"{n}: {k} is a list of strings")
        for k in c.get("env", {}):
            if not ENV_KEY.fullmatch(k):
                raise SpecError(f"{n}: env name {k!r}")
    if not names:
        raise SpecError("no candidates")


# the verdict: python run on esnixi against the output directory; prints exactly `pass` or `fail`
VERDICT = r'''
import json, math, re, sys
d, rows_want = sys.argv[1], int(sys.argv[2])
expect, forbid = json.loads(sys.argv[3]), json.loads(sys.argv[4])
why = []
try:
    q = json.load(open(d + "/result.json"))["quality"]
    if not q.get("ran") or q.get("error"):
        why.append("quality did not run: %r" % q.get("error"))
    if not q.get("rows", 0) > 0:
        why.append("no rows")
    if rows_want and q.get("rows") != rows_want:
        why.append("rows %s != %d" % (q.get("rows"), rows_want))
    if not (isinstance(q.get("kld_mean"), (int, float)) and math.isfinite(q["kld_mean"])):
        why.append("kld_mean is not finite")
    if not q.get("top1_pct", 0) > 50:
        why.append("top1 %.2f%% is not above 50" % q.get("top1_pct", 0))
    log = open(d + "/logs/engine-quality.log", errors="replace").read() + open(d + "/stderr", errors="replace").read()
    for p in expect:
        if not re.search(p, log):
            why.append("engine log lacks /%s/" % p)
    for p in forbid:
        if re.search(p, log):
            why.append("engine log has /%s/" % p)
except Exception as e:
    why.append("%s: %s" % (type(e).__name__, e))
open(d + "/why.txt", "w").write("\n".join(why) + "\n")
print("fail" if why else "pass")
'''

JOB = '''. /var/lib/foxfire/nw01/scripts/env_nw01.sh
# CROWN Tier 1 job {name} (run {run}, set {set}); generated by tools/crown/mk_tier1_jobs.py. Verdict from the engine's own result and log.
export BASALT_QWEN4_PROMPT_WHOLE=1
{env}E={ebin}
[ "$(sha256sum $E/basalt | cut -d" " -f1)" = {esha} ] || {{ echo "engine hash" >&2; exit 2; }}
P={pack}
[ "$(sha256sum $P | cut -d" " -f1)" = {psha} ] || {{ echo "pack hash" >&2; exit 2; }}
Q=$(dirname {ref}); ( cd $Q && sha256sum -c SHA256SUMS ) || {{ echo "reference hash" >&2; exit 2; }}
B={root}/{run}/{name}; rm -rf $B; mkdir -p $B/home
HOME=$B/home $E/basalt-bench --model $P --quality {ref} --quality-role assistant --quality-max-context 5120 --quality-boot 2000 {bench} \\
  --logs $B/logs -o json -- --kv nvfp4 --spec 0 --max-context 5120 {flags} > $B/result.json 2> $B/stderr || true
nvidia-smi --query-gpu=name,driver_version,clocks.max.sm,power.limit,temperature.gpu --format=csv > $B/gpu.csv 2>&1 || true
cat > $B/verdict.py <<'PY'
{verdict}
PY
$SERVE_PY/bin/python3 $B/verdict.py $B {rows} {expect} {forbid} > $GPUQ_JOB_DIR/verdict
cp $GPUQ_JOB_DIR/verdict $B/verdict
exit 0
'''


def job_for(spec: dict, c: dict) -> str:
    env = "".join(f"export {k}={shlex.quote(str(v))}\n" for k, v in sorted(c.get("env", {}).items()))
    sm = spec.get("set", "full") == "smoke"
    bench = " ".join(shlex.quote(x) for x in (["--smoke"] if sm else []) + list(c.get("bench_flags", [])))
    return JOB.format(
        name=c["name"], run=spec["run"], set=spec.get("set", "full"), env=env, ebin=shlex.quote(spec["engine"]["bin"]),
        esha=spec["engine"]["sha256"], pack=shlex.quote(c["pack"]), psha=c["pack_sha256"],
        ref=shlex.quote(spec.get("reference", REF)), root=ROOT, bench=bench, flags=" ".join(shlex.quote(x) for x in c.get("engine_flags", [])),
        verdict=VERDICT.strip("\n"), rows=int(spec.get("expect_rows", 0)),
        expect=shlex.quote(json.dumps(c.get("expect_log", []))), forbid=shlex.quote(json.dumps(c.get("forbid_log", []))))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("spec")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text())
    try:
        check(spec)
    except SpecError as e:
        print(f"mk_tier1_jobs: {e}", file=sys.stderr)
        return 1
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    manifest, submit = [], ["#!/bin/sh", "# submit each job to gpuq on esnixi: scp this directory, then run it there", "G=/var/lib/foxfire/gpuq/bin/gpuq"]
    for c in spec["candidates"]:
        p = out / f"job_{c['name']}.sh"
        p.write_text(job_for(spec, c))
        manifest.append({"name": c["name"], "script": p.name, "pack": c["pack"], "pack_sha256": c["pack_sha256"],
                         "output": f"{ROOT}/{spec['run']}/{c['name']}", "set": spec.get("set", "full")})
        submit.append(f"$G submit {spec['run']}-{c['name']} \"$(dirname \"$0\")/{p.name}\" --cap {int(c.get('cap_s', 5400))}")
    (out / "submit.sh").write_text("\n".join(submit) + "\n")
    (out / "manifest.json").write_text(json.dumps({"run": spec["run"], "engine": spec["engine"], "set": spec.get("set", "full"),
                                                   "reference": spec.get("reference", REF), "jobs": manifest}, indent=1) + "\n")
    print(f"{len(manifest)} job scripts in {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
