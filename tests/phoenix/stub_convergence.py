#!/usr/bin/env python3
"""CPU stand-ins for the CONVERGENCE certification (never used on the host, never evidence). Wraps stub_breakout.py (itself a wrapper of the FLIGHTCHECK stub engine, both unchanged):
  --diag-batch-check          prints the upstream summary line (windows compared, differ, not repeatable alone, differ in the control pass), from stub-config `cv_check`
  --mtp-window, --expert-cache  accepted (value flags); `--dump-routing` with `--expert-cache 0` writes a non-empty file, otherwise an empty one (the real engine's behaviour, engine_local.cpp drive_pool)
and two programs the sandbox engine trees carry next to bin/basalt:
  qwen4exp_expert_e2e_bench   writes a schema-valid foxfire.expert_e2e.v1 result (arms 1 to 3, every case of the routing file) and small dump files
  conversation_snapshot_test, qsa_scores_parity   print a PASS line and exit with stub-config `cv_gputest_rc` (default 0)"""
import hashlib
import json
import os
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import stub_breakout  # noqa: E402
stub_breakout.stub_engine.count_tokens = lambda text: max(1, int(len(text) / 3.3))     # the real tokenizer's measured ratio on the workload prompts (3.31 to 3.36 characters a token), so occupied prompts have the size the validator demands
class _Locked:
    """The stub supervisor writes request lines to its child's stdin from one thread per HTTP request without a lock: a 200 KB prompt is larger than a pipe's atomic write, so concurrent long prompts can interleave
    and a request is lost. The stand-in serialises the writes (a defect of the stand-in, not of the engine)."""
    def __init__(self, f):
        import threading
        self._f, self._l = f, threading.Lock()
    def write(self, data):
        with self._l:
            return self._f.write(data)
    def flush(self):
        with self._l:
            return self._f.flush()
    def __getattr__(self, name):
        return getattr(self._f, name)
_orig_spawn = stub_breakout.stub_engine.Supervisor.spawn_child
def _spawn(self):
    _orig_spawn(self)
    if self.child is not None and not isinstance(self.child.stdin, _Locked):
        self.child.stdin = _Locked(self.child.stdin)
stub_breakout.stub_engine.Supervisor.spawn_child = _spawn
stub_breakout.stub_engine.QuietServer.request_queue_size = 64     # socketserver's default listen backlog is 5: six simultaneous sessions can be reset by the stand-in's kernel queue (the real server is not this one)
_orig_emit = stub_breakout.stub_engine.Child.emit
def _emit(self, **ev):
    if ev.get("ev") == "error":                        # the stand-in's own request errors go to its stderr, so a certification failure names its cause
        print(f"[stub child] request {ev.get('id')} error: {ev.get('error')}", file=sys.stderr, flush=True)
    return _orig_emit(self, **ev)
stub_breakout.stub_engine.Child.emit = _emit
CHECK = {"windows": 24, "differ": 0, "unstable": 0, "control": 0}
def cfg_of(engine: str) -> dict:
    return json.loads((pathlib.Path(engine).parent.parent / "stub-config.json").read_text())
def bench(argv):
    a = {argv[i]: argv[i + 1] for i in range(1, len(argv) - 1) if argv[i].startswith("--")}
    reps = int(a.get("--reps", 10))
    cases = []
    for ln in pathlib.Path(a["--routing"]).read_text().splitlines():
        if ln.startswith("case "):
            _, label, m, *_ = ln.split()
            cases.append((label, int(m)))
    out = pathlib.Path(a["--out-dir"])
    out.mkdir(parents=True, exist_ok=True)
    doc = {"schema": "foxfire.expert_e2e.v1", "harness": "stub", "option": "A", "gpu": "stub", "layer": int(a.get("--layer", 20)), "n_expert": 256, "k": 8, "n_embd": 2048, "ff": 512, "reps": reps, "cases": []}
    for label, m in cases:
        arms = {}
        for arm in a.get("--arms", "1,2,3").split(","):
            base = 100.0 * (1 + int(arm)) + m * 0.01
            s = [base + i * 0.1 for i in range(reps)]
            f = f"{label}_arm{arm}.f32"
            (out / f).write_bytes(hashlib.sha256((label + arm).encode()).digest())
            arms[arm] = {"latency_us": {"samples": s, "min": s[0], "p10": s[0], "median": s[len(s) // 2], "p90": s[-1]}, "stages_us_median": {"all": base}, "output": f}
        (out / f"{label}_x.f32").write_bytes(b"x" * 16)
        doc["cases"].append({"label": label, "M": m, "rows": m * 8, "arms": arms})
    pathlib.Path(a["--out-json"]).write_text(json.dumps(doc))
    print(f"stub expert e2e bench: {len(cases)} cases")
    return 0
def gputest(argv):
    cfg = cfg_of(argv[0])
    name = pathlib.Path(argv[0]).name
    rc = int(cfg.get("cv_gputest_rc", 0))
    print(f"[stub] {name} {' '.join(argv[1:])}: {'PASS' if rc == 0 else 'FAIL'}")
    return rc
def main(argv):
    name = pathlib.Path(argv[0]).name
    if name == "qwen4exp_expert_e2e_bench":
        return bench(argv)
    if name in ("conversation_snapshot_test", "qsa_scores_parity"):
        return gputest(argv)
    cfg = cfg_of(argv[0])
    if "--diag-batch-check" in argv:
        n = argv[argv.index("--max-running") + 1] if "--max-running" in argv else "2"
        c = dict(CHECK, **cfg.get("cv_check", {}))
        if not cfg.get("cv_no_summary"):
            print(f"batch check: {c['windows']} windows compared, {c['differ']} differ, {c['unstable']} not repeatable alone, {c['control']} differ in the control pass: {'FAILED' if c['differ'] or c['unstable'] or c['control'] else 'PASSED'} ({n} sessions, STUB)")
        sys.stdout.flush()
        return 1 if (c["differ"] or c["unstable"] or c["control"]) else 0
    rest = list(argv)
    routing = None
    if "--expert-cache" in rest:                       # value flag the stub engine does not know
        i = rest.index("--expert-cache")
        pool_off = rest[i + 1] == "0"
        del rest[i:i + 2]
        if "--dump-routing" in rest:
            routing = (rest[rest.index("--dump-routing") + 1], pool_off)
    rc = stub_breakout.main(rest)
    if routing:                                        # drive_pool writes records only when the CPU pool is dispatched
        pathlib.Path(routing[0]).write_bytes(hashlib.sha256(b"routing").digest() * 4 if routing[1] else b"")
    return rc
if __name__ == "__main__":
    sys.exit(main(sys.argv))
