"""End-to-end CPU rehearsal of the real FL-01 spec: freeze, authorize, execute_gpu with a stub engine, every step through
fl_step.py, outputs and bookkeeping under the run root, the ledger consumed once. Catches plan plumbing defects (attempt 2 of
FIRST LIGHT failed because the step output directory was never created) without a GPU."""
import json

import pathlib
import shutil
import stat
import sys

import yaml

from foxfire_quantize import executor as xe
from foxfire_quantize import ledger

REPO = pathlib.Path(__file__).resolve().parents[2]
SPEC = REPO / "recipes" / "foxfire" / "firstlight" / "fl-01-load-greedy.yaml"

STUB = """#!{py}
import sys, time
a = sys.argv[1:]
if a == ["--version"]:
    print("v0.6.2"); sys.exit(0)
n = int(a[a.index("--max-new") + 1])
for line in ["NVFP4 experts", "PLE host table", "GDN layers", "QSA layers", "hc8 ready", "experts live in VRAM: 10240/10240",
             "R4 hit path ON", "token graph hit path", "session is up"]:
    print(line, file=sys.stderr, flush=True)
print("prompt  : 33 tokens")
print("output  : " + ",".join(str(1000 + i) for i in range(n)))
print("decode {{}} tokens in 1.0 ms".format(n))
"""


def test_fl01_spec_runs_end_to_end_with_a_stub_engine(tmp_path, monkeypatch):
    root = tmp_path / "repo"
    for d in ("tools", "results/firstlight", "recipes/foxfire/firstlight", "pins"):
        shutil.copytree(REPO / d, root / d, ignore=shutil.ignore_patterns("__pycache__", "sm120"))
    (root / "docs").mkdir()
    engine = tmp_path / "engine"
    (engine / "bin").mkdir(parents=True)
    exe = engine / "bin" / "basalt"
    exe.write_text(STUB.format(py=sys.executable))
    exe.chmod(exe.stat().st_mode | stat.S_IEXEC)
    pack = tmp_path / "pack.basalt"
    pack.write_bytes(b"pack")
    run_root = tmp_path / "runs" / "fl-01-rehearsal"
    for k, v in {"FOXFIRE_ENGINE_ROOT": engine, "FOXFIRE_ENGINE_BIN": exe, "FOXFIRE_PY": sys.executable, "FOXFIRE_PACK": pack,
                 "FOXFIRE_CLOSURE_MANIFEST": root / "results/firstlight/closure-manifest.txt", "FOXFIRE_RUN_ROOT": run_root}.items():
        monkeypatch.setenv(k, str(v))
    spec = yaml.safe_load(SPEC.read_text())
    lp = root / "docs" / "QUANTIZATION_EXECUTION_LEDGER.md"
    plan = xe.freeze(spec, root=root)
    ledger.record_authorization(plan.authorization_step, "rehearsal", ledger_path=lp, experiment_id=plan.experiment_id, plan_sha256=plan.plan_sha256)
    run_root.mkdir(parents=True)          # the window controller creates it empty, as root, before the unit starts
    before = {p: p.stat().st_mtime_ns for p in tmp_path.rglob("*") if p.is_file()}
    rec = xe.execute_gpu(spec, run_dir=run_root / "executor", ledger_path=lp, root=root)
    changed = {p for p in tmp_path.rglob("*") if p.is_file() and before.get(p) != p.stat().st_mtime_ns}
    outside = sorted(str(p) for p in changed if run_root not in p.parents and p != lp)
    assert not outside, f"the run wrote outside its declared boundary: {outside}"
    assert rec["outcome"] == "completed", json.dumps(rec["commands"], indent=1)[:3000]
    assert [c["id"] for c in rec["commands"]] == ["version", "load", "greedy_run_1", "greedy_run_2"]
    for step in ("load", "greedy_run_1", "greedy_run_2"):
        for suffix in (".stdout", ".stderr", ".stdout.gpu.jsonl"):
            assert (run_root / "fl-01" / f"{step}{suffix}").exists()
    m = {r["step"]: r for r in rec["measurements"] if "step" in r}
    assert m["load"]["load_marker_s"] is not None and m["greedy_run_1"]["expect_counts"]["experts live in VRAM"] == 1
    assert (run_root / "executor" / "result.json").exists()
    kinds = [e["kind"] for e in ledger.read_entries(lp)]
    assert kinds.count("consumption") == 1 and kinds.count("run") == 1
