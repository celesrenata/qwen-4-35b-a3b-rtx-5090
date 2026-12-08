"""FOXFIRE BREAKOUT copy of runner.py (runner.py is a bound input of earlier frozen plans and stays unchanged), entry tools/wildfire/server_regress_breakout.py. Differences: the
scenario table is server_regress/breakout.SCENARIOS (adds prefix-reuse-4k/8k), the client is breakout.ChatClient (adds /v1/chat/completions), and a scenario that sets
notes["mismatches_informational"] keeps its output differences as informational_mismatches instead of failing on them (PR 1327).
Original docstring: run and reference modes of tools/wildfire/server_regress.py, and the argument parser.
    server_regress.py list
    server_regress.py reference --base-url URL --scenarios a,b|all --out DIR [--restart-cmd CMD] [options] [-- SERVER_COMMAND ...]
    server_regress.py run       --base-url URL --scenarios a,b|all --out DIR --reference DIR [options] [-- SERVER_COMMAND ...]
Without `-- SERVER_COMMAND` the server is already running (the caller owns it). With it, the harness starts the command as a child,
waits for /health, runs, and stops it with SIGINT. `reference` runs every request alone (concurrent groups sequentially, no cancellations);
start it against a fresh server, or pass --restart-cmd (run, then wait for /health, before every request) so that no request sees a
cache or history. `run` compares each request to the reference by key (prompt text + max tokens) and writes <scenario>.json, run.json and
MANIFEST.sha256 into --out. Exit: 0 all pass, 1 any scenario fails, 3 a scenario is invalid_workload (and none failed), 2 usage error."""
from __future__ import annotations
import argparse
import json
import pathlib
import shlex
import subprocess
import sys
import time
from . import compare, workload as wl
from .client import ServerProc
from .scenarios import Ctx
from .breakout import SCENARIOS, ChatClient as Client
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import spec_counters  # noqa: E402
def _windows_reader(path, offset):
    def read():
        if not path or not pathlib.Path(path).exists():
            return None
        text = pathlib.Path(path).read_bytes()[offset:].decode(errors="replace")
        return spec_counters.parse_draft_log(text)
    return read
def _size(path):
    return pathlib.Path(path).stat().st_size if path and pathlib.Path(path).exists() else 0
def select(names: str) -> list[str]:
    out = list(SCENARIOS) if names == "all" else [n.strip() for n in names.split(",") if n.strip()]
    unknown = [n for n in out if n not in SCENARIOS]
    if unknown:
        raise SystemExit(f"unknown scenario(s) {unknown}; known: {sorted(SCENARIOS)}")
    return out
def run_one(name, a, client, solo, restart, prompts, reference, server_argv, seen=None):
    fn, desc = SCENARIOS[name]
    off = _size(a.draft_log)
    ctx = Ctx(client, prompts, solo=solo, settle_s=a.settle_s, max_tokens=a.max_tokens, long_tokens=a.long_tokens, needle_tokens=a.needle_tokens,
              windows=_windows_reader(a.draft_log, off), engine_log=a.engine_log, expect_rejections=a.expect_rejections, restart=restart, seen=seen)
    t0 = time.time()
    res = {"scenario": name, "description": desc, "mode": "reference" if solo else "run", "server_argv": server_argv}
    try:
        fn(ctx)
    except Exception as e:  # noqa: BLE001 - a scenario that cannot run is a failed scenario with its reason, never a crash of the batch
        ctx.check("scenario-completed", False, repr(e)[:300])
    w = ctx.windows()
    observed = {**wl.spec_config_from_argv(server_argv), "width_hist": (w or {}).get("width_hist")}
    declared = json.loads(a.declare_json) if a.declare_json else {}
    cell = wl.check_workload(declared, observed) if declared else {"status": wl.VALID, "mismatches": [], "checked": []}
    bad = [f"{r['name']}: {m}" for r in ctx.records for m in r.get("workload", {}).get("mismatches", [])] + [f"cell: {m}" for m in cell["mismatches"]]
    res.update({"requests": len(ctx.records), "records": ctx.records, "assertions": ctx.assertions, "notes": ctx.notes, "elapsed_s": round(time.time() - t0, 2),
                "workload": {"status": wl.INVALID if bad else wl.VALID, "mismatches": bad, "cell_declared": declared, "cell_observed": observed,
                             "note": "invalid_workload cells are excluded from performance numbers"}})
    if not solo:
        cmp_ = compare.compare_all(ctx.records, reference)
        if ctx.notes.get("mismatches_informational"):       # prefix-reuse scenarios: kept in the result, not a failure (PR 1327)
            res["informational_mismatches"] = cmp_["mismatches"]
            cmp_ = dict(cmp_, mismatches=[])
        failed = [x for x in ctx.assertions if not x["ok"]]
        res.update({"compared": cmp_["compared"], "mismatches": cmp_["mismatches"], "failed_assertions": failed})
        res["status"] = "fail" if (cmp_["mismatches"] or failed) else (wl.INVALID if bad else "pass")
    else:
        res["status"] = "reference-ok" if all(r["status"] == 200 for r in ctx.records) else "fail"
    return res
def _setup(a, argv_tail):
    server, base = None, a.base_url
    cmd = argv_tail[1:] if argv_tail[:1] == ["--"] else argv_tail
    argv = shlex.split(a.server_argv) if a.server_argv else cmd
    if cmd:
        server = ServerProc(cmd, base, str(pathlib.Path(a.out) / "server"), a.ready_timeout)
        if not server.start():
            print("server did not become healthy", file=sys.stderr)
            server.stop()
            return None, None, argv
    elif not Client(base).wait_healthy(a.ready_timeout):
        print(f"{base} is not healthy", file=sys.stderr)
        return None, None, argv
    return server, Client(base), argv
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="server_regress", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["list", "run", "reference"])
    ap.add_argument("--base-url", default="http://127.0.0.1:18190")
    ap.add_argument("--scenarios", default="all")
    ap.add_argument("--out")
    ap.add_argument("--reference")
    ap.add_argument("--prompts", help="JSON overriding the prompt sets (short, repetitive, eos, system, unit, needle_code)")
    ap.add_argument("--max-tokens", type=int, default=32)
    ap.add_argument("--long-tokens", type=int, default=8192)
    ap.add_argument("--needle-tokens", type=lambda s: tuple(int(x) for x in s.split(",")), default=(8192, 32768))
    ap.add_argument("--settle-s", type=float, default=1.0)
    ap.add_argument("--draft-log", help="the server's --draft-log file (effective verification width, rejections)")
    ap.add_argument("--engine-log", help="the server's stderr file (ghostwire-mixed-residency reads 'on the CPU N')")
    ap.add_argument("--expect-rejections", action="store_true", help="forced rejection run (server started with --spec-corrupt): drafts must be rejected")
    ap.add_argument("--declare-json", help="declared workload of the cell, e.g. '{\"spec\":2,\"max_verify_width\":4}' (workload.check_workload)")
    ap.add_argument("--server-argv", help="the server command line when the harness does not start it (for the speculation configuration)")
    ap.add_argument("--restart-cmd", help="reference mode: command that restarts the server; run before every request (an identical request is issued once per reference run)")
    ap.add_argument("--fresh", choices=["request", "none"], default="none", help="reference mode with a server command: restart the server before every request")
    ap.add_argument("--ready-timeout", type=float, default=900.0)
    argv = list(sys.argv[1:] if argv is None else argv)
    tail = argv[argv.index("--"):] if "--" in argv else []
    a = ap.parse_args(argv[:len(argv) - len(tail)])
    if a.mode == "list":
        for n, (_, d) in SCENARIOS.items():
            print(f"{n}: {d}")
        return 0
    if not a.out or (a.mode == "run" and not a.reference):
        print("usage: --out is required; run also needs --reference; a server command goes after `--`", file=sys.stderr)
        return 2
    names = select(a.scenarios)
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    prompts = json.loads(pathlib.Path(a.prompts).read_text()) if a.prompts else None
    reference = {}
    if a.mode == "run":
        reference = json.loads((pathlib.Path(a.reference) / "reference.json").read_text())["records"]
    server, client, server_argv = _setup(a, tail)
    if client is None:
        return 1
    def restart():
        if a.restart_cmd:
            subprocess.run(shlex.split(a.restart_cmd), check=True)
        else:
            server.stop()
            if not server.start():
                raise RuntimeError("server did not restart")
        client.wait_healthy(a.ready_timeout)
    can_restart = bool(a.restart_cmd or (server and a.fresh == "request"))
    seen: dict = {}
    try:
        results = [run_one(n, a, client, a.mode == "reference", restart if can_restart else None, prompts, reference, server_argv, seen) for n in names]
    finally:
        stop = server.stop() if server else None
    summary = {"mode": a.mode, "scenarios": {r["scenario"]: r["status"] for r in results}, "server_stop": stop, "server_argv": server_argv, "base_url": a.base_url}
    if a.mode == "reference":
        recs = {r["key"]: r for res in results for r in res["records"]}
        dirty = sorted(k for k, r in recs.items() if (r.get("cached_tokens") or 0) > 0)
        (out / "reference.json").write_text(json.dumps({"schema": 1, "server_argv": server_argv, "restart_cmd": a.restart_cmd, "records": recs,
                                                        "requests_with_cache_hits": dirty,
                                                        "note": "a nonzero cached_tokens means the request was not a fresh run"}, indent=1, sort_keys=True))
        summary["requests_with_cache_hits"] = len(dirty)
    for r in results:
        (out / f"{r['scenario']}.json").write_text(json.dumps(r, indent=1, sort_keys=True))
    (out / "run.json").write_text(json.dumps(summary, indent=1, sort_keys=True))
    compare.write_manifest(out)
    print(json.dumps(summary["scenarios"], indent=1))
    st = [r["status"] for r in results]
    return 1 if "fail" in st else 3 if wl.INVALID in st else 0
