#!/usr/bin/env python3
"""FOXFIRE corrected DFlash2 diagnostic cells (data only; nothing here starts an engine or a server). Corrects Campaign F's F-01 and F-02 (docs/FIREBREAK_CAMPAIGN_F_RESULTS.md section 2) under new
cell ids `g01-*` (loader and dispatch, NVFP4 arm, UP versus UPDF) and `g02-*` (first-draft tensor capture); the frozen Campaign F plans and cells are not edited.
Repairs relative to Campaign F:
  1. evidence is read from the engine log the SERVER names on its own stdout, under a per-cell HOME (`HOME=${RUN}/home`), by `dflash2_repr_check.py serve-check`, bound to this process by
     a `provenance-begin` step that runs before the server (start stamp on the engine-log clock, real engine SHA-256 against the frozen identity, the request's prompt tokens);
  2. every DFlash2 server cell sets BASALT_QWEN4_PROPOSAL_LOG and prompt lookup is off, so the check demands real DFlash2 proposals that the verifier consumed, not a load line or a first dispatch;
  3. the capture cells pass `--no-pool` next to `--no-capture` (the engine refuses `--no-capture` alone: it has no CPU expert pool hook);
  4. capture cells are `diagnostic_only`: `--no-capture --no-pool` changes the numerical path (no captured graphs), residency (no CPU expert pool) and scheduling, so their timings are never compared
     with the captured production-style path (`never_compare_with`); the verdict is read from taps, stage tensors and proposals.
The BF16 loader and dispatch result of Campaign F (server mode loads BF16 and dispatches the drafter) is preserved by the `bf16` arm re-asserting it from the engine log.
  gen_dflash2_cells_g.py [--check]    print the cells' summary, or with --check exit 1 when a cell fails o2_cells / cli_conformance validation"""
from __future__ import annotations
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cli_conformance as cc  # noqa: E402
import gen_campaign_f as gcf  # noqa: E402
import o2_cells  # noqa: E402
ROOT = HERE.parents[1]
RUN = gcf.gs.RUN
MIN_PROPOSAL_WINDOWS = 3
PREFIX = {"f01": "g01", "f02": "g02"}
PLAN = {"F-01": "G-01", "F-02": "G-02"}
CO_FIZZ_PROMPT_TOKENS = 84          # Campaign F window 1: `[server] s1 done pp=84` for co-fizz; tools/wildfire/preflight.py re-derives it with the authoritative encoder
NEVER_COMPARE = ("the captured production-style path: --no-capture --no-pool removes CUDA graph capture and the CPU expert pool, so numerics, residency and scheduling differ; "
                 "no tok/s, TTFT or round time of these cells enters any performance table")
def _rename(cells: list[dict]) -> list[dict]:
    text = json.dumps(cells)
    for a, b in (("f01-", "g01-"), ("f02-", "g02-"), ("FIREBREAK-F-0", "FOXFIRE-G-0"), ('"F-01"', '"G-01"'), ('"F-02"', '"G-02"')):
        text = text.replace(a, b)
    return json.loads(text)
def _no_pool(argv: list[str]) -> list[str]:
    out = []
    for a in argv:
        out.append(a)
        if a == "--no-capture" and "--no-pool" not in argv:
            out.append("--no-pool")
    return out
def _isolate(c: dict) -> dict:
    """Per-cell HOME (the engine log of this cell and no other), the proposal log, and the dump/HOME directories created before the server starts."""
    cid = c["id"]
    env = dict(c.get("env") or {})
    env["HOME"] = "${RUN}/home"
    env["XDG_CACHE_HOME"] = "${RUN}/home/.cache"
    if c["engine_key"] == "UPDF" and "--drafter" in c["argv"] and c["argv"][c["argv"].index("--drafter") + 1] == "dflash2":
        env.setdefault("BASALT_QWEN4_PROPOSAL_LOG", f"{gcf.RUNROOT}/{cid}/proposals.jsonl")
    c["env"] = env
    c["mkdirs"] = list(c.get("mkdirs") or []) + [f"{RUN}/{cid}/home/.cache"]
    c["argv"] = _no_pool(c["argv"])
    c["isolated_home"] = f"{RUN}/{cid}/home"
    out = "bench.json" if "spec_bench_client.py" in " ".join(c["argv"]) else "report.json"
    ev = [f"{gcf.RUNROOT}/{cid}/{out}", f"{RUN}/{cid}/home/.cache/basalt"] + ([env["BASALT_QWEN4_PROPOSAL_LOG"]] if "BASALT_QWEN4_PROPOSAL_LOG" in env else []) \
        + ([env["BASALT_QWEN4_DFLASH2_DUMP"]] if "BASALT_QWEN4_DFLASH2_DUMP" in env else [])
    c["preflight"] = {"output_tokens": "usage.completion_tokens", "eos": "stop_or_length", "evidence": ev,
                      "log_location": "engine_log under the isolated HOME (named by the server's `[server] engine log:` stdout line)"}
    return c
def prov_cell(server: dict, prompt_tokens: int) -> dict:
    cid = server["id"] + "-prov"
    sha = gcf.IDENT["engines"][server["engine_key"]]["bin_sha256"]
    argv = ["${FOXFIRE_PY}", "tools/wildfire/dflash2_repr_check.py", "provenance-begin", "--out", f"{RUN}/{cid}/prov.json", "--cell", server["id"], "--home", f"{RUN}/{server['id']}/home",
            "--engine-bin", "${FOXFIRE_ENGINE_ROOT" + gcf.SUFFIX[server["engine_key"]] + "}/bin/basalt", "--expected-sha256", sha, "--prompt-tokens", str(prompt_tokens)]
    c = gcf.cpu_cell(cid, server["feat"], server["plan"], argv, [f"prov.json records the engine binary's SHA-256 ({sha[:8]}...) and exits 0 only when it equals the frozen identity",
                                                                  "the start stamp is taken before the server cell starts, on the clock the engine log uses"],
                     ["tools/wildfire/dflash2_repr_check.py"], [f"{RUN}/{cid}/prov.json"], worst=60)
    return c
def check_cell(server: dict, want: str, windows: int = MIN_PROPOSAL_WINDOWS) -> dict:
    cid = server["id"] + "-repr"
    log = server["server_log"].replace("${RUN}", f"{RUN}/{server['id']}")
    argv = ["${FOXFIRE_PY}", "tools/wildfire/dflash2_repr_check.py", "serve-check", "--stdout", log + ".stdout", "--home", f"{RUN}/{server['id']}/home", "--want", want,
            "--provenance", f"{RUN}/{server['id']}-prov/prov.json", "--proposals", f"{RUN}/{server['id']}/proposals.jsonl", "--min-windows", str(windows), "--seal",
            "--json", f"{RUN}/{cid}/repr.json"]
    w = gcf.rc.WANT[want]
    return gcf.cpu_cell(cid, server["feat"], server["plan"], argv,
                        [f"`dflash2_repr_check.py serve-check --want {want}` exits 0: the engine log named on the server's own stdout is under the cell's isolated HOME, holds exactly one load line, lies inside the "
                         f"provenance window and names `requested={want} loaded={want} big={w['big']} small={w['small']}` and `dispatch big={w['big']} small={w['small']}`",
                         f"at least {windows} natural dflash2 windows in proposals.jsonl whose proposals the verifier consumed (target_rows and accepted+1 committed): initialisation or a first dispatch is not a pass"],
                        ["tools/wildfire/dflash2_repr_check.py"], [f"{RUN}/{cid}/repr.json"], worst=30)
def _is_dflash2_server(c: dict) -> bool:
    a = c["argv"]
    return c["mode"] == "serve" and c["engine_key"] == "UPDF" and "--drafter" in a and a[a.index("--drafter") + 1] == "dflash2"
def _with_checks(cells: list[dict]) -> list[dict]:
    out = []
    for c in cells:
        if c["kind"] == "cpu-check" and c["id"].endswith("-repr"):
            continue                                                       # the Campaign F stdout/stderr check is replaced by serve-check
        if _is_dflash2_server(c):
            _isolate(c)
            want = c["workload"]["dflash2_weights"]
            ptok = CO_FIZZ_PROMPT_TOKENS if c["workload"].get("task") == "co-fizz" else next(iter(c["workload"]["prompt_tokens"].values()))
            if c["kind"] == "feature-capture":
                c["diagnostic_only"] = True
                c["never_compare_with"] = NEVER_COMPARE
                c["numerics_changed_by"] = ["--no-capture (no CUDA graph capture)", "--no-pool (no CPU expert pool; every expert resident)"]
                c["controls"] = dict(c["controls"], diagnostic_mode_note=NEVER_COMPARE)
            out += [prov_cell(c, ptok), c, check_cell(c, want)]
        else:
            if c["kind"] == "engine-equality":
                _isolate(c)
            out.append(c)
    return out
def nvfp4_arm_with_proposals() -> list[dict]:
    """f01 builds a BF16 and an NVFP4 arm already; both gain the proposal log and checks through _with_checks. Returned for tests."""
    return [c for c in cells() if c["id"].startswith("g01-nvfp4")]
def cells() -> list[dict]:
    f01 = _rename(gcf.f01_cells())
    f02 = _rename(gcf.f02_cells())
    for c in f02:
        if c["id"] == "g02-dump-short-updf":
            c["workload"]["task"] = "co-fizz"
    return _with_checks(f01) + _with_checks(f02)
def validate(cs: list[dict]) -> list[str]:
    errs = [e for c in cs for e in o2_cells.validate_cell(c, set(gcf.IDENT["engines"])) if "mode 'cpu'" not in e]
    for c in cs:
        if c["mode"] == "cpu" or "--" not in c["argv"]:
            continue
        argv = c["argv"][c["argv"].index("--") + 1:]
        key = c["engine_key"]
        eng = argv[1:]
        errs += [f"{c['id']}: {e}" for e in cc.validate_argv(key, eng)]
    return errs
def main(argv=None) -> int:
    cs = cells()
    errs = validate(cs)
    for e in errs:
        print("gen_dflash2_cells_g:", e)
    print(f"{len(cs)} cells, {len(errs)} error(s)")
    for c in cs:
        print(f"  {c['id']:34s} {c['mode']:6s} {c['engine_key']:6s} worst {c['worst_s']:4d} s{'  diagnostic_only' if c.get('diagnostic_only') else ''}")
    return 1 if errs else 0
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
