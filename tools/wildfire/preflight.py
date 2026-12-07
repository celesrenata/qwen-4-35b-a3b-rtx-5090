#!/usr/bin/env python3
"""FOXFIRE pre-freeze flight certification (CPU only; reads sources, cells and workloads; never starts an engine, a server or ssh).
Every frozen experiment passes this gate before its plan identity exists. A plan with a deterministically discoverable defect is refused.
  preflight.py slack                                   derive CTX_SLACK from the pinned engine sources (file:line, SHA-256) and compare it with the record
  preflight.py workloads DIR [DIR ...]                 every item of each workloads.json, re-encoded: prompt + max_new + CTX_SLACK <= max_context
  preflight.py tasks FILE --context N                  a task subset (task_ids) at server context N
  preflight.py cells FILE [FILE ...]                   every cell of each cells document (JSON with "cells"), or of a regression fixture (JSON with "cell"/"cells")
  preflight.py                                         the corrected FOXFIRE inputs: corrected workloads, corrected task subset, GRIDLOCK cells, corrected DFlash2 cells
Exit 0 certified, 1 refused (every reason printed), 2 usage or an input that cannot be checked (a missing encoder or source is never a pass).
Checks:
  context    the authoritative Qwen4 encoder (checkpoint encoding_qwen4.py over the pack tokenizer, the chat template with the generation prompt, system/tool text,
             history: exactly what the server's patch 0002 encoder renders for /v1/chat/completions) re-tokenizes every request of every arm; then
             actual_prompt_tokens + max_new_tokens + CTX_SLACK <= configured context (--max-context of the cell's own argv). A declared prompt-token count that differs
             from the re-encoded one, or a size label (8K, 32K, ...) smaller than the real count, is a defect.
  CTX_SLACK  derived, never assumed: src/program/serve/request_image.cpp `if (ctx < N || n > ctx - N || want > ctx - N - n)` of the revision the engine is built from
             (pin 53aa09a6 = third_party/basalt for A/B/GW, upstream bd262913 = work/upstream/basalt for every UP* engine) and prefix_anchor.hpp agreeing.
  runtime    cli_conformance.validate_argv (flags, arity, generate refuses --spec < 2, serve --max-running 1..64) plus rules the option tables cannot see:
             --no-capture needs --no-pool (load/token_path.cpp: the engine refuses), a no-speculation reference is `serve --spec 0`, concurrency is --max-running and
             at least the number of agents, a DFlash2 cell names --dflash2-weights.
  evidence   serve-mode DFlash2 evidence comes from the engine log under the cell's own HOME (`dflash2_repr_check.py serve-check`), never server stdout/stderr;
             a serve-mode decode rate comes from the server's `[server] sN done ... t/s` lines, never client event spacing; output tokens are counted by usage or
             the done line; EOS/truncation semantics are declared; evidence files lie in the cell's run directory; the parser named can read what the cell writes.
  plans      exact plan-to-window assignment (each plan in one window, no window over its cap with the 210 s restoration reserve), single-use authorization per plan,
             restoration budget present (check_manifest).
GPU_ONLY_CONTRACTS lists what no CPU check can establish, each with the short diagnostic gate cell that establishes it first on the GPU."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import cli_conformance as cc  # noqa: E402
SLACK_RECORD = ROOT / "results" / "wildfire" / "gridlock" / "ctx-slack.json"
SLACK_FILE = "src/program/serve/request_image.cpp"
SLACK_ANCHOR_FILE = "src/program/serve/prefix_anchor.hpp"
SLACK_RE = re.compile(r"if \(ctx < (\d+) \|\| n > ctx - (\d+) \|\| want > ctx - (\d+) - n\)")
ANCHOR_RE = re.compile(r"ctx >= (\d+) && grown <= ctx - (\d+) && want <= ctx - (\d+) - grown")
SOURCES = {"pin": {"root": ROOT / "third_party" / "basalt", "rev": None, "label": "pin 53aa09a6 (third_party/basalt)"},
           "upstream": {"root": ROOT / "work" / "upstream" / "basalt", "rev": "bd262913", "label": "upstream bd262913 (work/upstream/basalt)"}}
NO_CAPTURE_SOURCE = "src/models/qwen4exp/load/token_path.cpp:129 `if (o.no_capture && !o.no_pool)` -> error, return 2 (pin and upstream)"
DEFAULT_PACK = ROOT / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt"
DEFAULT_CHECKPOINT = ROOT / "work" / "models" / "radixark-nvfp4"
DEFAULT_TOOLS = ROOT / "third_party" / "basalt" / "tools"
LABEL_TOKENS = {"8K": 8192, "16K": 16384, "32K": 32768, "64K": 65536, "128K": 131072, "256K": 262144}
STORED_REPR_ENGINES = ("U7",)                       # engines whose DFlash2 drafter weights are the pack's stored BF16 (PHOENIX UP07-R0D): no --dflash2-weights flag
SERVER_RATE_KINDS = ("spec-benchmark", "agent-load", "gridlock-decode", "gridlock-arrival", "gridlock-f06", "gridlock-trace", "gridlock-concurrency")
OUTPUT_COUNTING = ("usage.completion_tokens", "server_done_tg")
EOS_SEMANTICS = ("stop_or_length", "length", "stop")
RESERVE_S = 210
# ASCENSION E2. The generation headroom a chat request needs beyond its prompt: the server's thinking budget ends a pass at 240 tokens (`[server] thinking budget 240 tokens`), appends 16 wrap-up tokens to
# the prompt of a second pass (docs/WILDFIRE2_PROPOSAL_ACCOUNTING.md) and one EOS closes the reply. A cell that declares `preflight.context_headroom` is checked against prompt + max_new + CTX_SLACK +
# these three; a declaration below these constants is itself a defect. Template overhead is inside the prompt count (the encoder renders the chat template with the generation prompt).
CONTEXT_HEADROOM = {"reasoning_budget": 240, "wrapup": 16, "eos": 1}
TASK_CLIENTS = ("task_eval.py", "spec_bench_client.py")      # clients that issue requests: a cell that runs one must resolve to requests, never to none
GPU_ONLY_CONTRACTS = [
    {"id": "engine-log-lines", "contract": "a serve-mode UPDF engine writes `dflash2: weights requested=...` and `dflash2: dispatch ...` to HOME/.cache/basalt/<id>/engine.log and names that file on stdout",
     "cpu_evidence": "Campaign F window 1 engine log (tests/wildfire/fixtures/dflash2_serve); the format can change only with a new engine identity",
     "gate_cell": "g01-bf16-updf-repr (serve-check) runs right after the first server cell; its failure stops the plan before any other DFlash2 cell"},
    {"id": "proposal-log-in-serve", "contract": "BASALT_QWEN4_PROPOSAL_LOG is written by the serve engine for dflash2 windows (patch 0013)",
     "cpu_evidence": "patch source only; Campaign F's F-02 never reached a draft", "gate_cell": "g01-bf16-updf-repr demands >= 3 consumed dflash2 windows"},
    {"id": "no-pool-residency", "contract": "--no-capture --no-pool runs with every expert resident and no CPU pool (diagnostic numerics, not production)",
     "cpu_evidence": "token_path.cpp comment and refusal", "gate_cell": "g02-dump-short-updf: the server log must show `every expert is resident`; the cell is diagnostic_only"},
    {"id": "server-done-line", "contract": "`[server] sN done pp=P/Cc ... tg=N R t/s` appears once per request with the delivered token count",
     "cpu_evidence": "Campaign F raw stdout of every F-05 cell", "gate_cell": "the first request of each GRIDLOCK cell; agent_load server_rates() refuses a request without its done line"},
    {"id": "ctx-allocation", "contract": "the KV and state allocation of the configured context succeeds on the 5090 next to the expert cache",
     "cpu_evidence": "Campaign F 128K NVFP4 KV ran; KV model 73.6 MB + 7,310 B/position", "gate_cell": "the s0 arm of each context runs first and stops the plan on failure"},
    {"id": "nsys-overhead", "contract": "Nsight Systems tracing keeps inter-token time within 10 % of the untraced cell",
     "cpu_evidence": "none", "gate_cell": "gl-trace-*: the untraced gl-a cell of the same concurrency is the reference"},
]
class PreflightError(RuntimeError):
    pass
# ---------------------------------------------------------------- CTX_SLACK
def _source_text(root: pathlib.Path, rev: str | None, rel: str) -> str | None:
    if rev:
        if not (root / ".git").exists():
            return None
        r = subprocess.run(["git", "-C", str(root), "show", f"{rev}:{rel}"], capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None
    p = root / rel
    return p.read_text(errors="replace") if p.is_file() else None
def derive_ctx_slack(name: str = "upstream", sources: dict | None = None) -> dict:
    """{value, file, line, sha256, rev, anchor_line}: the reserve the serve admission check of that revision subtracts. Raises PreflightError when the source
    or the line is absent, or the two checks disagree."""
    s = (sources or SOURCES)[name]
    text = _source_text(pathlib.Path(s["root"]), s["rev"], SLACK_FILE)
    if text is None:
        raise PreflightError(f"CTX_SLACK: {s['label']}: {SLACK_FILE} is not readable; the reserve cannot be derived")
    hits = [(i + 1, m) for i, ln in enumerate(text.splitlines()) for m in [SLACK_RE.search(ln)] if m]
    if len(hits) != 1:
        raise PreflightError(f"CTX_SLACK: {s['label']}: {len(hits)} admission checks `if (ctx < N || n > ctx - N || want > ctx - N - n)` in {SLACK_FILE}, expected 1")
    line, m = hits[0]
    vals = {int(x) for x in m.groups()}
    if len(vals) != 1:
        raise PreflightError(f"CTX_SLACK: {SLACK_FILE}:{line} uses different reserves {sorted(vals)}")
    value = vals.pop()
    anchor = _source_text(pathlib.Path(s["root"]), s["rev"], SLACK_ANCHOR_FILE) or ""
    ah = [(i + 1, {int(x) for x in a.groups()}) for i, ln in enumerate(anchor.splitlines()) for a in [ANCHOR_RE.search(ln)] if a]
    if not ah or any(v != {value} for _, v in ah):
        raise PreflightError(f"CTX_SLACK: {SLACK_ANCHOR_FILE} does not agree with {SLACK_FILE}:{line} reserve {value}")
    return {"value": value, "source": s["label"], "file": SLACK_FILE, "line": line, "rev": s["rev"], "sha256": hashlib.sha256(text.encode()).hexdigest(),
            "anchor": f"{SLACK_ANCHOR_FILE}:{ah[0][0]}", "text": text.splitlines()[line - 1].strip()}
def engine_source(key: str) -> str:
    return "pin" if key in cc.PIN_KEYS else "upstream"
def load_slack_record(path: pathlib.Path = SLACK_RECORD) -> dict:
    if not path.is_file():
        raise PreflightError(f"no CTX_SLACK record at {path}: run `preflight.py slack --write`")
    return json.loads(path.read_text())
def ctx_slack(key: str = "UP", record: dict | None = None, live: bool = True) -> int:
    """CTX_SLACK for engine `key`: derived from the source when it is present (and it must equal the record), else the committed derivation record."""
    rec = record or load_slack_record()
    name = engine_source(key)
    if live:
        try:
            d = derive_ctx_slack(name)
        except PreflightError:
            d = None
        if d is not None:
            r = rec["derivations"][name]
            if d["value"] != r["value"] or d["sha256"] != r["sha256"]:
                raise PreflightError(f"CTX_SLACK: {d['source']} gives {d['value']} (sha {d['sha256'][:8]}), the record says {r['value']} (sha {r['sha256'][:8]}): re-derive")
            return d["value"]
    return int(rec["derivations"][name]["value"])
# ---------------------------------------------------------------- the authoritative encoder
class Encoder:
    """The checkpoint's Qwen4ChatEncoder over the pack's tokenizer (gen_spec_workloads.make_encoder, as prepare_prompts_v2.py and the server's patch 0002 do)."""
    def __init__(self, pack=None, checkpoint=None, tools=None):
        import gen_spec_workloads as gw
        pack = pathlib.Path(pack or os.environ.get("FOXFIRE_PREFLIGHT_PACK") or DEFAULT_PACK)
        checkpoint = pathlib.Path(checkpoint or os.environ.get("FOXFIRE_PREFLIGHT_CHECKPOINT") or DEFAULT_CHECKPOINT)
        tools = pathlib.Path(tools or DEFAULT_TOOLS)
        for p in (pack, checkpoint / "encoding_qwen4.py", tools):
            if not p.exists():
                raise PreflightError(f"authoritative encoder input {p} is absent: prompt tokens cannot be counted (never assumed)")
        self.tok, self.enc, self.meta = gw.make_encoder(pack, checkpoint, tools)
        self.identity = {"pack": pack.name, "encoder_sha256": hashlib.sha256((checkpoint / "encoding_qwen4.py").read_bytes()).hexdigest()}
    def count(self, messages: list[dict], tools=None) -> int:
        return len(self.enc.render_tokens(messages, tools, add_generation_prompt=True))
_ENCODER: Encoder | None = None
def default_encoder() -> Encoder:
    global _ENCODER
    if _ENCODER is None:
        _ENCODER = Encoder()
    return _ENCODER
def encoder_available() -> bool:
    return DEFAULT_PACK.exists() and (DEFAULT_CHECKPOINT / "encoding_qwen4.py").exists() and DEFAULT_TOOLS.exists()
# ---------------------------------------------------------------- requests of a cell
def _flag(argv: list[str], flag: str) -> str | None:
    v = None
    for i, a in enumerate(argv):
        if a == flag and i + 1 < len(argv):
            v = argv[i + 1]
    return v
def engine_argv(cell: dict) -> tuple[list[str] | None, str]:
    """(argv after the binary, 'serve'|'generate') of the engine the cell starts, or (None, '') when it starts none."""
    a = cell.get("argv") or []
    if a and a[0].startswith("--"):
        return list(a), "serve" if "--serve" in a else "generate"
    idx = next((i for i, x in enumerate(a) if isinstance(x, str) and cc.BIN_RE.match(x) and not cc.names_a_binary_only(a, i)), None)
    if idx is None:
        return None, ""
    rest = a[idx + 1:]
    return rest, "serve" if rest[:1] == ["serve"] or "--serve" in rest else "generate"
def _resolve(p: str) -> pathlib.Path:
    return ROOT / p.replace("${FOXFIRE_REPO_ROOT}/", "")
def _workloads_dir(cell: dict) -> pathlib.Path:
    import gen_f_cells as gf
    w = _flag(cell.get("argv") or [], "--workloads") or (cell.get("workload") or {}).get("workloads") or gf.WL
    return _resolve(w)
def _index(wdir: pathlib.Path) -> dict:
    p = wdir / "workloads.json"
    if not p.is_file():
        raise PreflightError(f"workloads index {p} is absent")
    return json.loads(p.read_text())["items"]
def _task(tid: str) -> dict:
    import task_eval as te
    t = te.task_by_id(tid) if hasattr(te, "task_by_id") else next((x for x in te.all_tasks() if x["id"] == tid), None)
    if t is None:
        raise PreflightError(f"task {tid} does not exist in task_eval.py")
    return t
def task_request(tid: str) -> dict:
    import task_eval as te
    t = _task(tid)
    label = None
    m = re.match(r"rt-(\d+)k", tid)
    if m:
        label = f"{m.group(1)}K"
    return {"id": tid, "messages": te.messages(t), "max_new": te.MAX_NEW[t["kind"]], "label": label, "declared": None}
def item_request(iid: str, idx: dict) -> dict:
    import gen_spec_workloads as gw
    if iid not in idx:
        raise PreflightError(f"workload item {iid} is not in the workloads index")
    e = idx[iid]
    msgs = gw.messages_for(e["recipe"])
    return {"id": iid, "messages": msgs, "max_new": e["max_new"], "label": e.get("label"), "declared": e.get("n_prompt_tokens"), "messages_sha256": e.get("messages_sha256")}
MIX_KINDS = ("agent-load", "gridlock-decode", "gridlock-arrival", "gridlock-trace")
def cell_requests(cell: dict) -> list[dict]:
    """Every request the cell sends, with its messages (or ids) and max_new. In an agent or burst mix the size labels of task ids are not results labels
    (the mix is reported as one workload), so only the context rule applies; everywhere else a false label is a defect."""
    reqs = _cell_requests(cell)
    if cell.get("kind") in MIX_KINDS:
        for r in reqs:
            r["label"] = None
    return reqs
def task_eval_ids(cell: dict) -> list[str] | None:
    """The tasks a `task_eval.py run` cell sends: its --tasks (before the `--` that starts the server command), else every graded task; None for a cell that runs no task_eval. A top-level `tasks`
    declaration of the cell must name the same tasks (the frozen E-A cells carried the list there and in the argv, where the context check never looked)."""
    a = cell.get("argv") or []
    i = next((i for i, x in enumerate(a) if isinstance(x, str) and x.endswith("task_eval.py")), None)
    if i is None or a[i + 1:i + 2] != ["run"]:
        return None
    import task_eval as te
    head = a[:a.index("--")] if "--" in a else a
    flag = _flag(head, "--tasks")
    ids = flag.split(",") if flag else [t["id"] for t in te.all_tasks()]
    declared = cell.get("tasks")
    if isinstance(declared, list) and declared != ids:
        raise PreflightError(f"{cell.get('id')}: declares tasks {declared} but its task_eval argv runs {ids}")
    return ids
def _cell_requests(cell: dict) -> list[dict]:
    w = cell.get("workload") or {}
    argv, mode = engine_argv(cell)
    if argv and "--tokens-file" in argv:
        ids = [x for x in _resolve(_flag(argv, "--tokens-file")).read_text().replace(",", " ").split() if x]
        return [{"id": _flag(argv, "--tokens-file"), "n_ids": len(ids), "max_new": int(_flag(argv, "--max-new") or 0), "label": None, "declared": w.get("prompt_tokens")}]
    if cell.get("teacher_forced_input"):
        tf = cell["teacher_forced_input"]
        ids = [x for x in _resolve(tf["file"]).read_text().replace(",", " ").split() if x]
        return [{"id": tf["file"], "n_ids": len(ids), "max_new": 0, "label": None, "declared": None}]
    out = []
    if isinstance(w.get("requests"), list) and w["requests"]:
        idx = _index(_workloads_dir(cell))
        for r in w["requests"]:
            rq = item_request(r, idx) if r in idx else task_request(r)
            if isinstance(w.get("max_tokens"), dict) and r in w["max_tokens"]:
                rq["max_new"] = w["max_tokens"][r]
            if isinstance(w.get("prompt_tokens"), dict) and r in w["prompt_tokens"]:
                rq["declared"] = w["prompt_tokens"][r]
            out.append(rq)
        return out
    if isinstance(w.get("inline_requests"), list):
        out += [{"id": r["id"], "messages": r["messages"], "max_new": r["max_new"], "label": None, "declared": None} for r in w["inline_requests"]]
    tasks = w.get("tasks") or ([w["task"]] if w.get("task") else [])
    if isinstance(w.get("task_ids"), list):
        tasks = w["task_ids"]
    if cell.get("kind") == "agent-load" and not tasks:
        import agent_load as al
        idx = _index(_workloads_dir(cell))
        return [task_request(t) for t in al.graded_ids()] + [item_request(i, idx) for i in al.NOVEL_ITEMS]
    if isinstance(w.get("agent_items"), list):
        idx = _index(_workloads_dir(cell))
        out += [item_request(i, idx) if i in idx else task_request(i) for i in w["agent_items"]]
    if not tasks:
        tasks = task_eval_ids(cell) or []
    return out + [task_request(t) for t in tasks]
def cell_context(cell: dict) -> int | None:
    argv, _ = engine_argv(cell)
    v = _flag(argv or [], "--max-context")
    return int(v) if v is not None else (cell.get("workload") or {}).get("max_context")
# ---------------------------------------------------------------- checks
def context_errors(req: dict, ctx: int, slack: int, encoder, headroom: dict | None = None) -> list[str]:
    errs = []
    if "n_ids" in req:
        n = req["n_ids"]
    else:
        n = encoder.count(req["messages"], req.get("tools"))
    req["actual_prompt_tokens"] = n
    total = n + req["max_new"] + slack
    if total > ctx:
        errs.append(f"{req['id']}: over context: {n} prompt tokens + {req['max_new']} max_new + CTX_SLACK {slack} = {total} > {ctx} (by {total - ctx})")
    elif headroom is not None:
        extra = int(headroom["reasoning_budget"]) + int(headroom["wrapup"]) + int(headroom["eos"])
        if total + extra > ctx:
            errs.append(f"{req['id']}: no generation headroom: {n} prompt tokens + {req['max_new']} max_new + CTX_SLACK {slack} + reasoning budget {headroom['reasoning_budget']} + wrap-up {headroom['wrapup']} "
                        f"+ EOS {headroom['eos']} = {total + extra} > {ctx} (by {total + extra - ctx})")
    d = req.get("declared")
    if isinstance(d, int) and d != n:
        errs.append(f"{req['id']}: declared prompt tokens {d}, the authoritative encoder gives {n}")
    lab = req.get("label")
    if lab in LABEL_TOKENS and n > LABEL_TOKENS[lab]:
        errs.append(f"{req['id']}: labelled {lab} but the prompt is {n} tokens (> {LABEL_TOKENS[lab]}): a false context label")
    return errs
NCU_RE = re.compile(r"(^|/)ncu$|FOXFIRE_NCU")
def argv_rule_errors(where: str, key: str | None, argv: list[str], mode: str) -> list[str]:
    """The runtime-dependency rules on one engine or server argv (after the binary), beyond cli_conformance's flag tables."""
    errs = []
    if "--no-capture" in argv and "--no-pool" not in argv:
        errs.append(f"{where}: --no-capture without --no-pool: the engine refuses ({NO_CAPTURE_SOURCE})")
    if _flag(argv, "--drafter") == "dflash2" and key in STORED_REPR_ENGINES:
        if "--dflash2-weights" in argv:                      # U7 (patch 0020): the loaded representation is read from the pack (requested=stored); the flag no longer exists
            errs.append(f"{where}: engine {key} has no --dflash2-weights (requested=stored): a cell must not pass it (dflash2_repr_check.py argv --want stored)")
    elif _flag(argv, "--drafter") == "dflash2":
        if _flag(argv, "--dflash2-weights") not in ("bf16", "nvfp4"):
            errs.append(f"{where}: a DFlash2 cell must name --dflash2-weights bf16|nvfp4 (the engine default is nvfp4: Campaign Q v2's 'BF16' arm ran NVFP4)")
        if mode == "generate":
            errs.append(f"{where}: generate mode never drafts with DFlash2 (load/decode.cpp drives speculation with the MTP head only and fills block-drafter slots with 0; Campaign Q2): use serve")
    return errs
def invocation_errors(inv: dict) -> list[str]:
    """A plan command (cli_conformance.engine_invocations record: key, argv, driver): flags, the serve_stdin output guard and the runtime rules."""
    where = f"{inv.get('plan', '?')}/{inv.get('step', '?')}"
    argv = inv["argv"]
    mode = "serve" if argv[:1] == ["serve"] or "--serve" in argv else "generate"
    errs = []
    try:
        errs += [f"{where}: {e}" for e in cc.validate_argv(inv["key"], argv)]
    except cc.ConformanceError as e:
        errs.append(f"{where}: {e}")
    errs += [f"{inv.get('plan', '?')}/{e}" for e in cc.driver_errors(inv.get("step", "?"), inv)]
    return errs + argv_rule_errors(where, inv["key"], argv, mode)
def runtime_errors(cell: dict) -> list[str]:
    cid = cell.get("id", "?")
    if any(isinstance(x, str) and NCU_RE.search(x) for x in (cell.get("wrapper") or []) + (cell.get("argv") or [])):
        return [f"{cid}: Nsight Compute step: Campaign O's ncu_probe and ncu_decode were killed at their 80 s and 170 s limits without the planned profiles; "
                f"GRIDLOCK traces with Nsight Systems only"]
    argv, mode = engine_argv(cell)
    if argv is None:
        return []
    errs = []
    key = cell.get("engine_key")
    try:
        errs += [f"{cid}: {e}" for e in cc.validate_argv(key, argv)]
    except cc.ConformanceError as e:
        errs.append(f"{cid}: {e}")
    errs += argv_rule_errors(cid, key, argv, mode)
    w = cell.get("workload") or {}
    spec = _flag(argv, "--spec")
    if cell.get("arm") == "s0" or w.get("spec") == 0:
        if mode != "serve" or spec != "0":
            errs.append(f"{cid}: a no-speculation reference is `serve --spec 0` (generate mode refuses --spec < 2), got mode {mode} --spec {spec}")
    agents = w.get("agents") or w.get("concurrency")
    if agents and mode == "serve":
        mr = _flag(argv, "--max-running")
        if mr is None or int(mr) < int(agents):
            errs.append(f"{cid}: {agents} concurrent clients need --max-running >= {agents} (server concurrency is --max-running), got {mr}")
    return errs
def _is_dflash2_serve(cell: dict) -> bool:
    argv, mode = engine_argv(cell)
    return bool(argv) and mode == "serve" and _flag(argv, "--drafter") == "dflash2"
def evidence_errors(cells: list[dict]) -> list[str]:
    errs = []
    by = {c.get("id"): c for c in cells}
    checks = [c for c in cells if any(isinstance(x, str) and x.endswith("dflash2_repr_check.py") for x in (c.get("argv") or []))]
    for c in cells:
        cid = c.get("id", "?")
        if _is_dflash2_serve(c):
            home = (c.get("env") or {}).get("HOME", "")
            if not home or not ("${RUN}" in home or cid in home):
                errs.append(f"{cid}: serve-mode DFlash2 without an isolated per-cell HOME: its engine.log would be shared with other servers (stale-log risk)")
            mine = [k for k in checks if any(cid in str(x) for x in k["argv"])]
            if not mine:
                errs.append(f"{cid}: no representation check step reads this cell's evidence")
            for k in mine:
                a = k["argv"]
                verb = a[a.index(next(x for x in a if x.endswith('dflash2_repr_check.py'))) + 1]
                if verb == "check":
                    errs.append(f"{k['id']}: parser `dflash2_repr_check.py check` reads server stdout/stderr, but a serve-mode engine logs only to HOME/.cache/basalt/*/engine.log "
                                f"(Campaign F window 1): use serve-check --home")
                elif verb == "serve-check" and cid not in a[a.index("--home") + 1]:
                    errs.append(f"{k['id']}: serve-check --home is not {cid}'s isolated HOME")
                if verb == "serve-check" and "--proposals" not in a:
                    errs.append(f"{k['id']}: serve-check without --proposals accepts initialisation and a first dispatch as proof: real DFlash2 proposals consumed by the verifier are required")
        kind = c.get("kind")
        decl = c.get("preflight") or {}
        if kind in SERVER_RATE_KINDS:
            src = decl.get("decode_rate_source") or (c.get("measure") or {}).get("decode_rate_source")
            if src != "server_done_lines":
                errs.append(f"{cid}: decode rate source {src or (c.get('measure') or {}).get('decode')!r}: a serve-mode rate must come from the server's `[server] sN done ... t/s` "
                            f"lines (client event spacing reads about 2x high, Campaign F)")
        if kind in SERVER_RATE_KINDS or c.get("mode") == "serve" and cell_has_requests(c):
            if decl.get("output_tokens") not in OUTPUT_COUNTING:
                errs.append(f"{cid}: output token counting not declared as one of {OUTPUT_COUNTING}")
            if decl.get("eos") not in EOS_SEMANTICS:
                errs.append(f"{cid}: EOS/truncation semantics not declared as one of {EOS_SEMANTICS}")
            ev = decl.get("evidence") or []
            if not ev:
                errs.append(f"{cid}: no required evidence files declared")
            for p in ev:
                if not (f"/{cid}/" in p or p.startswith("${RUN}/")):
                    errs.append(f"{cid}: evidence file {p} is outside the cell's run directory")
        if kind == "feature-capture" and not c.get("diagnostic_only"):
            errs.append(f"{cid}: a --no-capture --no-pool capture cell must be diagnostic_only (its numerics, residency and scheduling are not the captured path's)")
    return errs
def cell_has_requests(c: dict) -> bool:
    w = c.get("workload") or {}
    return bool(w.get("requests") or w.get("tasks") or w.get("task") or w.get("agent_items") or w.get("inline_requests")) or c.get("kind") == "agent-load"
def check_cells(cells: list[dict], encoder=None, slack: int | None = None, record: dict | None = None) -> list[str]:
    """Every reason a set of cells (one plan or one document) must not freeze. `encoder` must have .count(messages, tools); default: the authoritative one."""
    errs = []
    for c in cells:
        errs += runtime_errors(c)
        ctx = cell_context(c)
        try:
            reqs = cell_requests(c)
        except PreflightError as e:
            errs.append(f"{c.get('id')}: {e}")
            continue
        if not reqs and any(isinstance(x, str) and x.endswith(TASK_CLIENTS) for x in (c.get("argv") or [])):
            errs.append(f"{c.get('id')}: runs a request client ({', '.join(TASK_CLIENTS)}) but no request could be resolved: the context check would pass vacuously")
            continue
        hr = (c.get("preflight") or {}).get("context_headroom")
        if hr is not None and any(int(hr.get(k, 0)) < v for k, v in CONTEXT_HEADROOM.items()):
            errs.append(f"{c.get('id')}: context_headroom {hr} is below the server constants {CONTEXT_HEADROOM}")
            continue
        if reqs and ctx is None:
            errs.append(f"{c.get('id')}: requests but no configured context (--max-context)")
            continue
        s = slack if slack is not None else (ctx_slack(c.get("engine_key") or "UP", record) if reqs else 0)
        for r in reqs:
            errs += [f"{c.get('id')}: {e}" for e in context_errors(r, ctx, s, encoder or default_encoder(), hr)]
    errs += evidence_errors(cells)
    errs += campaign_h_errors(cells)
    return errs
# ---------------------------------------------------------------- Campaign H rules (engine UPGL; cells of the earlier campaigns carry none of these markers)
INSTRUMENTATION_ENV = ("BASALT_QWEN4_SCHED_EVENTS", "BASALT_QWEN4_SCHED_CATEGORIES", "BASALT_QWEN4_DFLASH2_REASONS")
INSTRUMENTED_ENGINES = ("UPGL", "UPW2")             # UPW2 = UPGL + patch 0019 (log-only proposal identities): it keeps every UPGL variable
KV_CONFIG_AXES = {"campaign-g-configuration": "nvfp4"}   # a concurrency cell may leave fp16 only when it declares this axis (WILDFIRE II B2: Campaign G's nvfp4/16384), paired with an identical control
FORCED_PROPOSAL_FLAGS = ("--spec-oracle", "--spec-corrupt")
FORCED_PROPOSAL_ENV_RE = re.compile(r"ORACLE|CORRUPT|FORCE", re.I)
MIN_NATURAL_WINDOWS = 3
OVERLAP_MIN = 0.80
NSYS_RATIO_MIN = 0.80
def campaign_h_errors(cells: list[dict]) -> list[str]:
    """Rules that let Campaign H's plans freeze only if they are the experiments the directive asks for: instrumentation variables only on the UPGL engine; no forced, oracle or corrupted
    proposal in a DFlash 2 cell and at least three natural windows required; the first-draft capture cell explicit about --expert-cache and free of --no-capture/--no-pool;
    concurrency cells matched per sequence with decode-active overlap required; every profiled cell paired with an identical unprofiled cell and the 0.80 limit."""
    import runtime_gates as rg                          # sibling module (same directory)
    errs: list[str] = []
    by = {c.get("id"): c for c in cells}
    for c in cells:
        cid = c.get("id", "?")
        env = c.get("env") or {}
        argv, mode = engine_argv(c)
        w = c.get("workload") or {}
        if any(k in env for k in INSTRUMENTATION_ENV) and c.get("engine_key") not in INSTRUMENTED_ENGINES:
            errs.append(f"{cid}: scheduler-event / reasons variables are set on engine {c.get('engine_key')}: only the UPGL engine implements them (UPW2 is UPGL + patch 0019)")
        if _is_dflash2_serve(c) and c.get("engine_key") in INSTRUMENTED_ENGINES:
            bad = [f for f in FORCED_PROPOSAL_FLAGS if f in (argv or [])] + [k for k in env if FORCED_PROPOSAL_ENV_RE.search(k)]
            if bad:
                errs.append(f"{cid}: forced or corrupted proposals ({', '.join(bad)}) are not evidence of natural drafting")
            if w.get("forced_proposals"):
                errs.append(f"{cid}: workload declares forced proposals")
            if int(w.get("natural_windows_required") or 0) < MIN_NATURAL_WINDOWS:
                errs.append(f"{cid}: a Campaign H DFlash 2 cell must require >= {MIN_NATURAL_WINDOWS} natural windows (declared {w.get('natural_windows_required')})")
            if _flag(argv, "--suffix-draft") != "0":
                errs.append(f"{cid}: prompt lookup must be off (--suffix-draft 0): a lookup window is not a natural DFlash 2 window")
            for k in checks_of(cells, cid):
                a = k["argv"]
                mw = _flag(a, "--min-windows")
                if mw is None or int(mw) < MIN_NATURAL_WINDOWS:
                    errs.append(f"{k['id']}: serve-check --min-windows {mw} < {MIN_NATURAL_WINDOWS}")
        if c.get("kind") == "first-draft-capture":
            errs += [f"{cid}: {e}" for e in rg.check_diagnostic_flags(argv or [])]
            ec = _flag(argv or [], "--expert-cache")
            if ec is None or not ec.isdigit() or int(ec) <= 0:
                errs.append(f"{cid}: --expert-cache must be an explicit slot count (the VRAM budget's number), got {ec!r}: `auto` hides the budget")
            elif w.get("expert_cache") != int(ec):
                errs.append(f"{cid}: workload expert_cache {w.get('expert_cache')} differs from argv {ec}")
            if "--no-capture" in (argv or []) or "--no-pool" in (argv or []):
                errs.append(f"{cid}: the corrected first-draft capture runs with capture and the CPU pool on (the verifier needs its profile-filled VRAM tier)")
            if not str(c.get("id", "")).startswith(rg.RESIDENCY_LINES_CELL_PREFIXES):
                errs.append(f"{cid}: a first-draft capture cell must carry the residency-lines gate prefix {rg.RESIDENCY_LINES_CELL_PREFIXES}")
        if w.get("pattern") == "conc":
            levels = w.get("levels") or []
            mr = int(_flag(argv or [], "--max-running") or 0)
            if mr < max(levels or [0]):
                errs.append(f"{cid}: --max-running {mr} < the highest level {max(levels or [0])}: sessions would queue, not overlap")
            if float(w.get("overlap_min") or 0) < OVERLAP_MIN:
                errs.append(f"{cid}: decode-active overlap requirement {w.get('overlap_min')} < {OVERLAP_MIN}")
            if w.get("kv") != "fp16" and c.get("plan") not in ("H-08",) and KV_CONFIG_AXES.get(w.get("config_axis")) != w.get("kv"):
                errs.append(f"{cid}: matched concurrency cells use fp16 KV (declared {w.get('kv')})")
        if str(c.get("plan", "")).startswith("H-") and "--cuda-graph-trace=node" in (c.get("argv") or []) and (c.get("profiling_role") or {}).get("declared_label") != "diagnostic_only":
            errs.append(f"{cid}: a node-level graph trace is a separate enumeration pass and must be declared diagnostic_only before it runs (profiling_plan RECIPE graph_trace)")
        role = c.get("profiling_role")
        if role:
            pair = by.get(role.get("pair"))
            if pair is None:
                errs.append(f"{cid}: profiling pair {role.get('pair')} is not among the cells")
            else:
                keys = ("pattern", "levels", "repeats", "seed", "spec", "kv", "max_context", "max_running")
                pw = pair.get("workload") or {}
                diff = [k for k in keys if w.get(k) != pw.get(k)]
                if diff:
                    errs.append(f"{cid}: profiled and unprofiled cells differ in {diff}: the overhead comparison needs the identical workload")
                if role.get("role") == "profiled" and float(role.get("overhead_limit_ratio") or 0) < NSYS_RATIO_MIN:
                    errs.append(f"{cid}: profiling overhead limit ratio {role.get('overhead_limit_ratio')} < {NSYS_RATIO_MIN}")
    errs += h_gate_errors(cells)
    return errs
def _uses(cell: dict, script: str, *words: str) -> bool:
    a = cell.get("argv") or []
    return cell.get("mode") == "cpu" and any(isinstance(x, str) and x.endswith(script) for x in a) and all(w in a for w in words)
def h_gate_errors(cells: list[dict]) -> list[str]:
    """H-01's verdict must be written by a step of H-01, and every later plan with an instrumented cell must read it (h_evidence.py classify, or h08-compare for H-08), so an H-01 failure
    cannot leave instrumented throughput unlabelled."""
    errs: list[str] = []
    plans = {c.get("plan") for c in cells}
    if "H-01" in plans and not any(c.get("plan") == "H-01" and _uses(c, "h_evidence.py", "h01-verdict") for c in cells):
        errs.append("H-01 has no h01-verdict step: an instrumentation failure would not reach the later plans")
    verdict = next((c["argv"][c["argv"].index("--out") + 1] for c in cells if _uses(c, "h_evidence.py", "h01-verdict")), None)
    for plan in sorted(p for p in plans if p and p != "H-01"):
        inst = [c["id"] for c in cells if c.get("plan") == plan and any(k in (c.get("env") or {}) for k in ("BASALT_QWEN4_SCHED_EVENTS", "BASALT_QWEN4_SCHED_CATEGORIES"))]
        if not inst:
            continue
        readers = [c for c in cells if c.get("plan") == plan and (_uses(c, "h_evidence.py", "classify") or _uses(c, "h_evidence.py", "h08-compare"))]
        if not readers:
            errs.append(f"{plan}: instrumented cells {inst} have no h_evidence.py classify / h08-compare step: an H-01 failure would not label them diagnostic_only")
        for r in readers:
            if "--verdict" not in r["argv"] or (verdict and r["argv"][r["argv"].index("--verdict") + 1] != verdict):
                errs.append(f"{r['id']}: does not read H-01's verdict file {verdict}")
        named = {x.split(":")[0] for r in readers for x in r["argv"] if isinstance(x, str) and ":" in x and x.startswith(plan.lower().replace("-", ""))}
        if _uses(readers[0], "h_evidence.py", "classify") if readers else False:
            missing = [i for i in inst if i not in named]
            if missing:
                errs.append(f"{readers[0]['id']}: instrumented cells {missing} are not classified")
    return errs
def checks_of(cells: list[dict], cid: str) -> list[dict]:
    return [k for k in cells if any(isinstance(x, str) and x.endswith("dflash2_repr_check.py") for x in (k.get("argv") or [])) and "serve-check" in k["argv"] and any(cid in str(x) for x in k["argv"])]
def check_workloads(wdir: pathlib.Path, encoder=None, slack: int | None = None, scheduled_only: bool = False) -> list[str]:
    import gen_spec_workloads as gw
    idx = _index(pathlib.Path(wdir))
    s = slack if slack is not None else ctx_slack("UP")
    errs = []
    for iid, e in sorted(idx.items()):
        if scheduled_only and not e.get("scheduled"):
            continue
        r = item_request(iid, idx)
        if gw.messages_sha256(r["messages"]) != e["messages_sha256"]:
            errs.append(f"{iid}: messages hash differs from workloads.json (the generator changed)")
        errs += context_errors(r, e["max_context"], s, encoder or default_encoder())
    return errs
def check_tasks(task_ids: list[str], context: int, encoder=None, slack: int | None = None) -> list[str]:
    s = slack if slack is not None else ctx_slack("UP")
    errs = []
    for t in task_ids:
        try:
            errs += context_errors(task_request(t), context, s, encoder or default_encoder())
        except PreflightError as e:
            errs.append(str(e))
    return errs
def check_manifest(m: dict, reserve_s: float = RESERVE_S) -> list[str]:
    """Plan-to-window assignment, single-use authorization and restoration budget of a frozen manifest (campaign-f frozen-plans.json schema)."""
    errs = []
    plans = {p.get("id") or p["experiment_id"]: p for p in m.get("plans", [])}
    seen: dict[str, list[int]] = {}
    for w in m.get("windows", []):
        tot = 0.0
        for pid in w.get("plans", []):
            seen.setdefault(pid, []).append(w["index"])
            if pid not in plans:
                errs.append(f"window {w['index']}: plan {pid} is not in the manifest")
                continue
            if plans[pid].get("window") != w["index"]:
                errs.append(f"plan {pid}: says window {plans[pid].get('window')}, listed in window {w['index']}")
            tot += float(plans[pid].get("admission_total_s") or 0)
        cap = w.get("cap_s") or (m.get("cap") or {}).get("used_s")
        if cap is None:
            errs.append(f"window {w['index']}: no cap")
        elif tot + reserve_s > cap:
            errs.append(f"window {w['index']}: admission {tot:.0f} s + restoration reserve {reserve_s} s > cap {cap} s")
    for pid, p in plans.items():
        if len(seen.get(pid, [])) != 1:
            errs.append(f"plan {pid}: assigned to {len(seen.get(pid, []))} windows, exactly 1 required")
        if p.get("authorization_step") != f"gpu:{pid}":
            errs.append(f"plan {pid}: authorization_step {p.get('authorization_step')!r} is not the single-use gpu:{pid}")
    b = m.get("budgets") or {}
    if not (isinstance(b.get("restore_s"), (int, float)) and b["restore_s"] > 0):
        errs.append("budgets.restore_s missing: the restoration helper's budget is not accounted")
    return errs
RESTORE_CHECKS = {"service active": r"systemctl is-active[^\n]*inkling2-rtx\.service", "GPU lease held by the main PID": r"5090\.lock",
                  "GPU query exit code": r"--query-compute-apps", "only production's GPU process": r"inkling2-rtx\.service /proc/\$p/cgroup",
                  "/v1/models answers": r"/v1/models", "a chat completion works": r"/v1/chat/completions", "no experimental process": r"pgrep|PROCS_PY",
                  "no armed window": r"/run/qwen4-window/armed"}
PROD_IDENTITY = "d1d79869788401f4"
def check_restoration_helper(text: str, identity: str = PROD_IDENTITY) -> list[str]:
    """The window helper's lifecycle: wait for LAUNCHED, then for the window to end, then verify production independently, asserting every owner check
    including the ExecStart identity. Campaign F window 1 ran its check before launch (the helper did not wait for LAUNCHED)."""
    errs = []
    launch = re.search(r"grep -q \"\^LAUNCHED\"", text)
    ended = re.search(r"while \[ -e /run/qwen4-window/armed \]", text)
    first_check = re.search(r"# independent restoration", text)
    if not launch:
        errs.append("restoration helper does not wait for the window's LAUNCHED line: its checks can run before the window starts (Campaign F window 1)")
    if not ended:
        errs.append("restoration helper does not wait for the window to end (armed file removed) before verifying")
    if first_check is None:
        errs.append("restoration helper has no independent restoration section")
    elif (launch and launch.start() > first_check.start()) or (ended and ended.start() > first_check.start()):
        errs.append("restoration checks come before the launch/end waits")
    body = text[first_check.start():] if first_check else text
    for name, rx in RESTORE_CHECKS.items():
        if not re.search(rx, body):
            errs.append(f"restoration helper does not check: {name}")
    if not re.search(r"(=|==|grep -q[^\n]*)\s*\"?" + identity, body):
        errs.append(f"restoration helper does not assert the production ExecStart identity {identity} (it may only print it)")
    # arming lifecycle (directive section 9): arm before production is stopped, check-armed for the window gate, a machine-readable verdict
    arm = re.search(r"^\s*arm\)", text, re.M)
    if not arm:
        errs.append("restoration helper has no `arm` mode: the verifier cannot be started before production is stopped (Campaign G)")
    else:
        a = text[arm.start():]
        snap, loop, rec = (a.find(x) for x in ('snapshot "$SNAPOUT"', "arm-loop", "arm-record"))
        if min(snap, loop, rec) < 0 or not snap < loop < rec:
            errs.append("restoration helper `arm` must take the snapshot, start the watch loop, and only then write the arm record")
    if not re.search(r"^\s*check-armed\)", text, re.M):
        errs.append("restoration helper has no `check-armed` mode: the window cannot refuse to start while the verifier is not armed")
    for v in ("VERIFIED", "RESTORE_FAILED", "REFUSED_NO_EVIDENCE", "DISARMED"):
        if v not in text:
            errs.append(f"restoration helper cannot write the machine-readable verdict {v}")
    if not re.search(r"\bverdict --out\b", text):
        errs.append("restoration helper does not write a machine-readable verdict file")
    return errs
GATE_BEGIN, GATE_END = "# --- verifier arm gate begin", "# --- verifier arm gate end"
def check_window_template_gate(text: str) -> list[str]:
    """A staged window/authorize template must run `check-armed` (after binding the helper's hash) before it stops or records anything: the gate block exists,
    fails the script when the verifier has not armed, and sits after the last identity check and before the final exec."""
    errs = []
    b, e = text.find(GATE_BEGIN), text.find(GATE_END)
    if b < 0 or e < b:
        return ["stage template has no verifier arm gate block"]
    gate = text[b:e]
    if not re.search(r"foxfire-restoration-verify\.sh\s+check-armed\s+\"\$ARM_RECORD\"\s+\"\$M\"\s+\"\$W\"\s+\|\|\s+fail ", gate):
        errs.append("arm gate does not call check-armed ARM_RECORD MANIFEST WINDOW and fail on refusal")
    if not re.search(r"VERIFIER_SHA", gate) or not re.search(r"EVIDENCE_SHA", gate):
        errs.append("arm gate does not bind the verifier helper and evidence module hashes")
    last_exec = max(text.rfind("\nexec "), 0)
    if not (b < e < last_exec):
        errs.append("arm gate is not before the template's final exec")
    if re.search(r"systemctl\s+(stop|start|restart)|restore-prod|qwen4-window\.sh\s+(close|open)", gate):
        errs.append("arm gate must not stop or restore anything")
    return errs
def certify(cells: list[dict], encoder=None, slack: int | None = None) -> dict:
    errs = check_cells(cells, encoder, slack)
    if errs:
        raise PreflightError("preflight refused, the plan is not frozen:\n  " + "\n  ".join(errs))
    return {"cells": len(cells), "requests": sum(len(cell_requests(c)) for c in cells), "gpu_only_contracts": [g["id"] for g in GPU_ONLY_CONTRACTS]}
# ---------------------------------------------------------------- command line
CORRECTED = {"workloads": ROOT / "results" / "wildfire" / "gridlock" / "workloads-v2", "tasks": ROOT / "results" / "wildfire" / "gridlock" / "task-subset-v2.json",
             "cells": [ROOT / "results" / "wildfire" / "gridlock" / "gridlock-cells.json", ROOT / "results" / "wildfire" / "gridlock" / "dflash2-cells-g.json"]}
def _cells_of(path: pathlib.Path) -> list[dict]:
    d = json.loads(path.read_text())
    return d["cells"] if "cells" in d else [d["cell"]]
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd")
    s = sub.add_parser("slack")
    s.add_argument("--write", action="store_true")
    w = sub.add_parser("workloads")
    w.add_argument("dirs", nargs="+")
    t = sub.add_parser("tasks")
    t.add_argument("file")
    t.add_argument("--context", type=int)
    c = sub.add_parser("cells")
    c.add_argument("files", nargs="+")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "slack":
            d = {n: derive_ctx_slack(n) for n in SOURCES}
            vals = {v["value"] for v in d.values()}
            for n, v in d.items():
                print(f"preflight: CTX_SLACK {v['value']} from {v['source']} {v['file']}:{v['line']} sha256 {v['sha256'][:12]} ({v['text']})")
            if a.write:
                SLACK_RECORD.parent.mkdir(parents=True, exist_ok=True)
                SLACK_RECORD.write_text(json.dumps({"schema": "foxfire-ctx-slack-v1", "derivations": d, "rule": "prompt + max_new + CTX_SLACK <= configured context"}, indent=1, sort_keys=True) + "\n")
            else:
                rec = load_slack_record()
                bad = [n for n in d if d[n]["value"] != rec["derivations"][n]["value"] or d[n]["sha256"] != rec["derivations"][n]["sha256"]]
                if bad:
                    print(f"preflight: the CTX_SLACK record differs for {bad}")
                    return 1
            return 0 if len(vals) == 1 else 1
        errs: list[str] = []
        if a.cmd == "workloads":
            for d in a.dirs:
                errs += check_workloads(pathlib.Path(d))
        elif a.cmd == "tasks":
            doc = json.loads(pathlib.Path(a.file).read_text())
            errs += check_tasks(doc["task_ids"], a.context or doc["max_context"])
        elif a.cmd == "cells":
            for f in a.files:
                errs += check_cells(_cells_of(pathlib.Path(f)))
        else:
            errs += check_workloads(CORRECTED["workloads"])
            doc = json.loads(CORRECTED["tasks"].read_text())
            errs += check_tasks(doc["task_ids"], doc["max_context"])
            for f in CORRECTED["cells"]:
                errs += check_cells(_cells_of(f))
    except PreflightError as e:
        print(f"preflight: cannot certify: {e}")
        return 2
    for e in errs:
        print("preflight:", e)
    print(f"preflight: {'CERTIFIED' if not errs else 'REFUSED'} ({len(errs)} defect(s))")
    return 0 if not errs else 1
if __name__ == "__main__":
    sys.exit(main())
