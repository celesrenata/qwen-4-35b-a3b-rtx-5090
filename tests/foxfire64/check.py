"""CPU-only checks for the built launcher. Intercept exec before Python or CUDA starts."""
import json
import os
from pathlib import Path
import subprocess
import sys

package = Path(sys.argv[1]).resolve()
launcher = (package / "bin/foxfire").read_text()
assert launcher.count("exec ") == 1
script = launcher.replace("exec ", "printf '%s\\0' ", 1)
script += '\n' + r"""printf '%s\0' "$PYTHONPATH" "${FOXFIRE_RECALL-}" "${FOXFIRE_ADAPTIVE_MIXED-}" """
for shape, slots, ctx, hot, spec, pool in [
    ("16x256k", 16, 262144, 40960, 8, 49152),
    ("12x1m", 12, 1048576, 24576, 4, 70000),
]:
    for mode in ("assisted", "raw"):
        env = {"PATH": os.environ["PATH"]}
        if shape != "16x256k":
            env["FOXFIRE_PROFILE"] = shape
        if mode != "assisted":
            env["FOXFIRE_MODE"] = mode
        output = subprocess.check_output(["bash", "-c", script, "foxfire", "pack with spaces"], env=env)
        *args, path, recall, adaptive, end = output.decode().split("\0")
        expected = {"--slot-contexts": f"{ctx}x{slots}", "--max-context": ctx,
                    "--max-running": slots, "--kv-resident": hot, "--spec": spec,
                    "--kv-ram-pool-mib": pool, "--model": "pack with spaces"}
        for flag, value in expected.items():
            assert args.count(flag) == 1 and args[args.index(flag)+1] == str(value), flag
        assert ("--vision" in args) == (slots == 16)
        assert (recall, adaptive) == (("compact", "1") if mode == "assisted" else ("", ""))
        engine = Path(args[args.index("--engine-bin")+1])
        if slots == 12:
            assert "--suffix-draft 0" in engine.read_text()
        else:
            assert engine.name == "basalt"
        tree = path.split(":")[0]
        subprocess.run([args[0], "-PB", str(Path(__file__).with_name("pause_check.py")), tree],
                       env=dict(env, PYTHONPATH=path), check=True)
        print(shape, mode, "passed")
results = Path(__file__).resolve().parents[2] / "results/foxfire64"
runs = json.loads((results / "summary.json").read_text())["runs"]
stages = [json.loads(line) for line in (results / "stages.jsonl").read_text().splitlines()]
assert len(stages) == len(runs) == 14 and all(s["rc"] == 0 for s in stages)
assert [r["label"] for r in runs] == [s["label"] for s in stages]
for arm in ("raw", "new"):
    m = next(r["metrics"] for r in runs if r["label"] == arm+"-r24576-mega-capacity")
    assert m["status"] == "pass" and m["exact"] == [True] * 12
    assert m["min_expert_slots"] == 10240 and m["max_sessions_decoding_at_once"] == 12
