#!/usr/bin/env python3
"""CPU-only stand-in for the Basalt engine binary (`basalt serve ...`), for plan certification (FOXFIRE FLIGHTCHECK). Python standard library only. Never evidence.

It replaces ONLY the hardware-dependent engine: the GPU, the weights and the kernels. It keeps the process structure of the real server, which is what the harness
failures of WILDFIRE II were about:
  supervisor   the process the plan starts (`<engine> serve PACK ...`). It owns the listening port, prints the real `[server]` lines (banner, `s1 done` lines, `live |`
               lines, `stopped`), serves /health and an OpenAI-style streaming /v1/chat/completions, and spawns the engine child. When the child dies for any reason
               (SIGINT, SIGTERM, SIGKILL) the supervisor starts a new one and keeps the port: the exact WILDFIRE II B1 failure. SIGINT or SIGTERM sent to the supervisor
               itself stops it cleanly (child first, then `[server] stopped`, exit 0).
  engine child the same executable with `--stub-child`, its argv[0] is the engine path (so a process listing shows the engine's name on the child only, as on esnixi
               where the launcher is not the process the profiler wrapper finds). It simulates concurrent requests, a thinking phase (never streamed, counted in
               completion_tokens), a thinking budget with wrap-up token injection, EOS and output-budget truncation, DFlash2 proposal windows with the engine's
               pass lifecycle (one logical pass = a prefill mini-pass with batch=false plus a decode pass with batch=true, sharing the pass id), the proposal log
               (BASALT_QWEN4_PROPOSAL_LOG, identities with BASALT_QWEN4_PROPOSAL_IDS=1), the reasons log, the scheduler event log, the draft log, per-request `done` lines,
               the engine log under $HOME/.cache/basalt/<id>/engine.log, and a synthetic GPU state file read by the nvidia-smi shim.
Configuration is a JSON file `stub-config.json` in the engine root (the parent of `bin/`), because the plans run with a hermetic environment: no stub switch can come from
the environment. The flags are the real server flags; an unknown flag exits 2. Hardware-dependent substitutions are listed in plan_runner.SUBSTITUTIONS."""
from __future__ import annotations
import hashlib
import json
import os
import pathlib
import random
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FLAGS_VALUE = {"--python", "--port", "--max-context", "--spec", "--prefill", "--max-running", "--gpu", "--vram-reserve-mib", "--expert-profile", "--kv", "--drafter",
               "--suffix-draft", "--dflash2-weights", "--draft-log",
               "--eos-ids", "--max-new", "--mtp-max-t"}            # PHOENIX Stage 1 (U7) serve flags: accepted, recorded in the effective command line, not simulated
FLAGS_BOOL: set[str] = {"--greedy"}
DEFAULTS = {"restart": True, "restart_delay_s": 0.2, "tok_s": 20000.0, "prefill_tok_s": 400000.0, "load_s": 1.0, "coalesce": 0, "think_budget": 240, "wrapup_tokens": 16,
            "output_cap": 512, "accept_p": 0.9, "fallback_p": 0.05, "ignore_sigint": False, "shutdown_delay_s": 0.0, "gpu_state": None, "call_log": None,
            "gpu_total_mib": 32607, "gpu_base_mib": 600, "gpu_engine_mib": 24000, "tools_dir": None, "live_period_s": 0.5, "vram_free_report_mib": 9800,
            "stubborn_helper": False,
            "contention": 0.0,              # per-session slowdown with n active sequences: speed / (1 + contention x (n - 1)); 0.43 gives the measured 230 tok/s per session at 2 sessions for 330 at 1 (A1)
            "run_to_cap": False,            # an unhinted prompt with no canned answer generates until the output budget (like the Campaign G/H decode prompts: every request ends `length`, 512 tokens)
            "collapse": None}               # {"kv": "nvfp4", "ctx": 16384, "factor": 0.2}: SYNTHETIC fixture for the A3 reading: with that configuration and two or more active sequences every session decodes at `factor` x the speed
                                            # (a stand-in for a configuration-dependent collapse; it is a fixture of the analysis path, never evidence about the real engine)
# `stubborn_helper` (negative tests): a descendant that ignores SIGINT and SIGTERM (only SIGKILL of the group ends it)
EOS = 248046
_WORDS = ("alpha", "bravo", "cedar", "delta", "ember", "fjord", "grove", "harbor", "iris", "jade", "kelp", "lumen", "mosaic", "nectar", "onyx", "prism")


def load_config(engine_path: str) -> dict:
    cfg = dict(DEFAULTS)
    p = pathlib.Path(engine_path).resolve().parent.parent / "stub-config.json"
    if p.is_file():
        cfg.update(json.loads(p.read_text()))
    return cfg


def parse_flags(argv: list[str]) -> tuple[dict, str | None]:
    """(flags, error). argv: after `serve PACK`."""
    out, i = {}, 0
    while i < len(argv):
        a = argv[i]
        if a in FLAGS_VALUE:
            if i + 1 >= len(argv):
                return out, f"flag {a} needs a value"
            out[a] = argv[i + 1]
            i += 2
        elif a in FLAGS_BOOL:
            out[a] = True
            i += 1
        else:
            return out, f"unknown flag {a}"
    return out, None


def _h(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def tok_id(seed: int, i: int) -> int:
    return 1000 + _h(seed, i) % 150000


def count_tokens(text: str) -> int:
    return max(1, len(text) // 4)


# ---------------------------------------------------------------------------------------------------------------------------------- canned answers (quality tasks)
CODE = {
    "fizzbuzz": "def fizzbuzz(n):\n    return ['FizzBuzz' if i % 15 == 0 else 'Fizz' if i % 3 == 0 else 'Buzz' if i % 5 == 0 else str(i) for i in range(1, n + 1)]\n",
    "merge_intervals": ("def merge_intervals(intervals):\n    out = []\n    for s, e in sorted(intervals):\n        if out and s <= out[-1][1]:\n            out[-1][1] = max(out[-1][1], e)\n"
                        "        else:\n            out.append([s, e])\n    return out\n"),
    "to_roman": ("def to_roman(n):\n    t = [(1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'), (100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'), (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')]\n"
                 "    r = ''\n    for v, s in t:\n        while n >= v:\n            r += s\n            n -= v\n    return r\n"),
    "top_words": ("import re\ndef top_words(text, k):\n    c = {}\n    for w in re.findall('[a-z]+', text.lower()):\n        c[w] = c.get(w, 0) + 1\n"
                  "    return [[w, n] for w, n in sorted(c.items(), key=lambda x: (-x[1], x[0]))[:k]]\n"),
}


# Prompt lengths the real tokenizer gave these task_eval prompts (Plan C evidence results/wildfire2-c-r1: report.json usage.prompt_tokens). The stub has no tokenizer; every other prompt
# is estimated as len/4. The plan's provenance step checks the first request's length against the done line, so these three must match the real counts.
KNOWN_PROMPT_TOKENS = {"co-fizz": 84, "co-merge": 85, "co-wordfreq": 78}
# ASCENSION E2: the actual Qwen4 encoder counts of the retrieval prompts (preflight.Encoder over the R0 pack tokenizer and the checkpoint's encoding_qwen4.py; re-derived by
# tests/wildfire/test_preflight_task_cells.py when the encoder is present). v1 are the FLIGHTCHECK E-A prompts that returned HTTP 400 at --max-context 40960.
RETRIEVAL_PROMPT_TOKENS = {"rt-8k-d25": 15733, "rt-8k-d75": 15702, "rt-32k-d25": 64781, "rt-32k-d75": 64815, "rt-8k-d25-v2": 8113, "rt-8k-d75-v2": 8115,
                           "rt-32k-d25-v2": 32679, "rt-32k-d75-v2": 32684, "rt-128k-d25-v3": 130732, "rt-128k-d75-v3": 130720}
CTX_SLACK = 8                    # the serve admission reserve of request_image.cpp (results/wildfire/gridlock/ctx-slack.json)
def retrieval_id_of(messages: list[dict], tools_dir: str | None) -> str | None:
    """The retrieval task whose exact prompt this is (by the rendered messages), else None."""
    if not tools_dir:
        return None
    sys.path.insert(0, tools_dir)
    import task_eval as te  # noqa: E402
    text = "\n".join(str(m.get("content")) for m in messages)
    if "what is the vault code for station" not in text:
        return None
    for t in te.retrieval_tasks() + te.retrieval_tasks_v2() + (te.retrieval_tasks_v3() if hasattr(te, "retrieval_tasks_v3") else []):
        if te.messages(t)[0]["content"] == text:
            return t["id"]
    return None


_DECLARED: dict = {}
def declared_prompt_tokens(messages: list[dict], tools_dir: str | None) -> int | None:
    """The tokenizer's prompt length of a benchmark workload item, looked up by the item's own `messages_sha256` in the committed workload index (the stub has no tokenizer: the
    index is the real tokenizer's count recorded when the workload was generated). None for any prompt that is not a workload item."""
    if not tools_dir:
        return None
    if not _DECLARED:
        sys.path.insert(0, tools_dir)
        import gen_spec_workloads as gw  # noqa: E402
        root = pathlib.Path(tools_dir).resolve().parents[1]
        for rel in ("results/wildfire/gridlock/workloads-v2", "results/wildfire/firebreak/workloads"):
            f = root / rel / "workloads.json"
            if f.is_file():
                for e in (json.loads(f.read_text()).get("items") or {}).values():
                    if e.get("messages_sha256") and e.get("n_prompt_tokens"):
                        _DECLARED[e["messages_sha256"]] = int(e["n_prompt_tokens"])
        _DECLARED["_fn"] = gw.messages_sha256
    return _DECLARED.get(_DECLARED["_fn"](messages))
def task_id_of(messages: list[dict], tools_dir: str | None) -> str | None:
    if not tools_dir:
        return None
    text = "\n".join(str(m.get("content")) for m in messages)
    sys.path.insert(0, tools_dir)
    import task_eval as te  # noqa: E402
    for t in te.CODING + te.TOOL_CALLS + te.STRUCTURED:
        if t["prompt"] in text:
            return t["id"]
    return None


def canned_answer(messages: list[dict], tools_dir: str | None) -> str | None:
    """The correct reply to a task_eval task (identified by its prompt text), else None. The stub never solves anything else."""
    text = "\n".join(str(m.get("content")) for m in messages)
    m = re.search(r"what is the vault code for station (\S+?)\?", text)
    if m:
        c = re.search(r"The vault code for station " + re.escape(m.group(1)) + r" is ([A-Z]{2}-\d{4})\.", text)
        return c.group(1) if c else None
    if not tools_dir:
        return None
    sys.path.insert(0, tools_dir)
    import task_eval as te  # noqa: E402
    for t in te.CODING:
        if t["prompt"] in text:
            return "```python\n" + CODE[t["entry"]] + "```"
    for t in te.TOOL_CALLS:
        if t["prompt"] in text:
            return json.dumps({"name": t["expect_name"], "arguments": t["expect_args"]})
    for t in te.STRUCTURED:
        if t["prompt"] in text:
            obj = dict(t.get("expect", {}))
            for k, spec in t["schema"].items():
                if k in obj:
                    continue
                if isinstance(spec, dict) and "enum" in spec:
                    obj[k] = spec["enum"][-1]
                elif isinstance(spec, dict) and spec.get("type") == "list":
                    obj[k] = ["item"]
                else:
                    obj[k] = {"str": "x", "int": 1, "number": 1.0, "bool": True}.get(spec, "x")
            return json.dumps(obj)
    return None


# ---------------------------------------------------------------------------------------------------------------------------------- synthetic GPU
class GpuState:
    """A JSON file read by the nvidia-smi shim: {total_mib, base_mib, procs: {pid: mib}}. A pid that is no longer alive holds nothing (the shim checks)."""
    def __init__(self, path: str | None, cfg: dict):
        self.path, self.cfg, self.lock = path, cfg, threading.Lock()

    def _rw(self, fn) -> None:
        if not self.path:
            return
        with self.lock:
            p = pathlib.Path(self.path)
            try:
                d = json.loads(p.read_text())
            except (OSError, ValueError):
                d = {"total_mib": self.cfg["gpu_total_mib"], "base_mib": self.cfg["gpu_base_mib"], "procs": {}}
            fn(d)
            tmp = p.with_name(p.name + f".{os.getpid()}.tmp")
            tmp.write_text(json.dumps(d))
            os.replace(tmp, p)

    def set(self, pid: int, mib: int) -> None:
        self._rw(lambda d: d["procs"].__setitem__(str(pid), mib))

    def drop(self, pid: int) -> None:
        self._rw(lambda d: d["procs"].pop(str(pid), None))


# ---------------------------------------------------------------------------------------------------------------------------------- engine child
class Child:
    """The engine: runs inside the `--stub-child` process. Reads one JSON line per command on stdin, writes JSON event lines on stdout."""
    def __init__(self, flags: dict, cfg: dict):
        self.f, self.cfg = flags, cfg
        self.spec = int(flags.get("--spec", 0))
        self.drafter = flags.get("--drafter")
        self.max_running = int(flags.get("--max-running", 1))
        self.chunk = int(flags.get("--prefill", 256))
        self.ctx = int(flags.get("--max-context", 8192))
        self.out_lock, self.rec_lock = threading.Lock(), threading.Lock()
        self.slots = threading.Semaphore(self.max_running)
        self.free_slots = list(range(1, self.max_running + 1))
        self.slot_lock = threading.Lock()
        self.req_no = 0
        self.window_no = 0
        self.iter_no = 0
        self.gpu = GpuState(cfg.get("gpu_state"), cfg)
        env = os.environ
        self.proposal_log = env.get("BASALT_QWEN4_PROPOSAL_LOG")
        self.ids_on = env.get("BASALT_QWEN4_PROPOSAL_IDS") == "1"
        self.reasons_log = env.get("BASALT_QWEN4_DFLASH2_REASONS")
        self.sched_log = env.get("BASALT_QWEN4_SCHED_EVENTS")
        self.draft_log = flags.get("--draft-log")
        self.live: dict[int, dict] = {}
        self.dispatch_logged = False

    # -- output to the supervisor
    def emit(self, **ev) -> None:
        with self.out_lock:
            sys.stdout.write(json.dumps(ev) + "\n")
            sys.stdout.flush()

    def _append(self, path: str | None, rec: dict | str) -> None:
        if not path:
            return
        with self.rec_lock:
            with open(path, "a") as f:
                f.write((rec if isinstance(rec, str) else json.dumps(rec, separators=(",", ":"))) + "\n")

    def load(self) -> None:
        pid = os.getpid()
        steps = 8
        for i in range(1, steps + 1):                              # the card fills in steps while the weights load
            self.gpu.set(pid, int(self.cfg["gpu_engine_mib"] * i / steps))
            time.sleep(self.cfg["load_s"] / steps)
        self.emit(ev="ready", pid=pid)

    # -- one request
    def _take_slot(self) -> int:
        self.slots.acquire()
        with self.slot_lock:
            return self.free_slots.pop(0)

    def _give_slot(self, s: int) -> None:
        with self.slot_lock:
            self.free_slots.append(s)
            self.free_slots.sort()
        self.slots.release()

    def script(self, req: dict, prompt_tokens: int, canned: str | None) -> tuple[list[int], int, int]:
        """-> (visible token ids ending in EOS, thinking length, seed). Thinking tokens are decoded and counted but never streamed."""
        text = req["prompt"]
        seed = _h(text[:200], len(text))
        m = re.search(r"\[stub:think=(\d+)\]", text)
        think = int(m.group(1)) if m else 120 + (seed % 7) * 40
        m = re.search(r"\[stub:visible=(\d+)\]", text)
        words = canned.split(" ") if canned is not None else None
        n_vis = int(m.group(1)) if m else (len(words) if words is not None else (4096 if self.cfg.get("run_to_cap") else 40 + seed % 160))
        return [tok_id(seed, 100000 + i) for i in range(n_vis)] + [EOS], think, seed

    def run_request(self, req: dict) -> None:
        rid = req["id"]
        slot = self._take_slot()
        try:
            self._run(req, slot)
        except Exception as e:                                     # noqa: BLE001 - a broken simulation must fail the request visibly
            self.emit(ev="error", id=rid, error=f"{type(e).__name__}: {e}")
        finally:
            self.live.pop(slot, None)
            self._give_slot(slot)

    def _window_v1(self, w: dict) -> dict:
        keep = ("window", "session", "pos", "T", "source", "corrupted", "anchor", "proposals", "target_rows", "sampled", "accepted", "reject_row", "committed", "verify_rows")
        return {k: w[k] for k in keep}

    def _log_window(self, w: dict) -> None:
        self._append(self.proposal_log, w if self.ids_on else self._window_v1(w))

    def _next_window_id(self) -> tuple[int, int]:
        with self.rec_lock:
            self.window_no += 1
            self.iter_no += 1
            return self.window_no - 1, self.iter_no

    def _run(self, req: dict, slot: int) -> None:
        cfg, rid = self.cfg, req["id"]
        with self.slot_lock:
            self.req_no += 1
            rq = self.req_no - 1
        tid = task_id_of(req["messages"], cfg.get("tools_dir"))
        n0 = KNOWN_PROMPT_TOKENS.get(tid) or RETRIEVAL_PROMPT_TOKENS.get(retrieval_id_of(req["messages"], cfg.get("tools_dir")) or "") \
            or declared_prompt_tokens(req["messages"], cfg.get("tools_dir")) or count_tokens(req["prompt"])
        want = int(req["max_tokens"]) if req.get("max_tokens") else cfg["output_cap"]
        if n0 > self.ctx - CTX_SLACK or want > self.ctx - CTX_SLACK - n0:      # the serve admission check (request_image.cpp): the engine answers HTTP 400
            self.emit(ev="log", line=f"[server] s{slot} done  pp={n0}/0c  tg=0  end=error")
            self.emit(ev="error", id=rid, code=400, error=f"prompt {n0} tokens + max_tokens {want} do not fit the context {self.ctx} (reserve {CTX_SLACK})")
            return
        canned = canned_answer(req["messages"], cfg.get("tools_dir")) if cfg.get("tools_dir") else None
        vis, think, seed = self.script(req, n0, canned)
        cap = max(1, min(int(req["max_tokens"]), cfg["output_cap"]) if req.get("max_tokens") else cfg["output_cap"])
        t_start = time.monotonic()
        self.emit(ev="log", line=f"[server] thinking budget {cfg['think_budget']} tokens, output cap {cap} (answer-room auto)")
        self.emit(ev="log", line=f"[server] s{slot} read  pp={n0} {int(time.monotonic() - t_start)}s")
        time.sleep(n0 / cfg["prefill_tok_s"])
        speculative = self.spec >= 2 and self.drafter in ("dflash2", "mtp")
        max_t = max(1, self.spec if self.drafter == "dflash2" else self.spec + 1) if speculative else 1
        rng = random.Random(seed)
        thinking = [tok_id(seed, i) for i in range(think)]
        budget_hit = think > cfg["think_budget"]
        # the logical passes of the request: a thinking budget ends pass 0 after `think_budget` tokens, the server injects its wrap-up tokens (prefilled, not decoded),
        # pass 1 continues with the reply. `visible_from` is the stream index of the first reply token in a pass.
        passes = [(thinking[:cfg["think_budget"]], None), (vis, 0)] if budget_hit else [(thinking + vis, think)]
        delivered = injected_total = emitted_visible = windows_all = offered_all = accepted_all = 0
        pending: list[int] = []
        pos_end = n0 - 1
        finish, first_t, last_tok = "stop", None, tok_id(seed, -1)             # last_tok: the last prompt token
        for pn, (toks, visible_from) in enumerate(passes):
            last_pass = pn == len(passes) - 1
            if pn:
                self.emit(ev="log", line=f"[server] thinking budget reached ({cfg['think_budget']} tokens), wrapping up")
                injected_total += cfg["wrapup_tokens"]
                delivered += cfg["wrapup_tokens"]
                pos_end += cfg["wrapup_tokens"]
            fold_p0 = pos_end if pn else n0 - 1
            if self.ids_on:
                self._append(self.proposal_log, {"ev": "pass_begin", "req": rq, "seq": slot - 1, "pass": pn, "session": 0, "t_ns": time.monotonic_ns(), "batch": False,
                                                 "n": fold_p0 + 1, "fold_p0": fold_p0, "reply_from": -1 if pn == 0 else n0})
            idx, pos, win_index, produced, d_windows, d_offered, d_accepted = 0, fold_p0, 0, 0, 0, 0, 0
            pass_end_cause = None                                                # "exhausted" (stream end or thinking budget) or "cap"
            while True:
                prefill, entry2 = win_index == 0, win_index == 1
                fallback = bool(not prefill and not entry2 and speculative and rng.random() < cfg["fallback_p"])
                T = 1 if (prefill or entry2 or fallback or not speculative) else max_t
                rows = [(toks[idx + k] if idx + k < len(toks) else tok_id(seed, 200000 + pn * 1000 + idx + k)) for k in range(T)]   # the target's greedy rows, junk past the end
                props, acc = [], 0
                if T > 1:
                    props = [rows[k] if rng.random() < cfg["accept_p"] else tok_id(seed, 300000 + idx + k) for k in range(T - 1)]
                    while acc < len(props) and props[acc] == rows[acc]:
                        acc += 1
                committed = rows[:acc + 1]
                room = cap - delivered
                kept = min(len(committed), len(toks) - idx, room)
                if len(toks) - idx <= len(committed) and len(toks) - idx <= room:
                    pass_end_cause = "exhausted"
                elif kept >= room:
                    pass_end_cause = "cap"
                ends = prefill or pass_end_cause is not None
                wid, it = self._next_window_id()
                w = {"window": wid, "session": 0, "pos": pos, "T": T, "source": "dflash2", "corrupted": False, "anchor": last_tok, "proposals": props, "target_rows": rows,
                     "sampled": rows, "accepted": acc, "reject_row": (acc if acc < T - 1 else None), "committed": committed, "verify_rows": list(range(T)), "v": 2, "req": rq,
                     "seq": slot - 1, "pass": pn, "iter": it, "t_ns": time.monotonic_ns(), "kept": kept, "emitted": kept, "ends": ends, "entry": prefill or entry2, "fallback": fallback}
                self._log_window(w)
                if not prefill and props and not self.dispatch_logged and self.drafter == "dflash2":
                    self.dispatch_logged = True
                    wq = self.f.get("--dflash2-weights", "bf16" if self.cfg.get("dflash2_stored") else "nvfp4")
                    self._append(os.environ.get("STUB_ENGINE_LOG"), f"{time.strftime('%m-%d %H:%M:%S')} basalt generate: dflash2: dispatch big={wq} small={'bf16' if wq == 'bf16' else 'q8'} selector={wq}")
                if not prefill:
                    self._append(self.reasons_log, {"ev": "window_decision", "t_ns": time.monotonic_ns(), "slot": slot - 1, "pos": pos, "T": T, "submitted": len(props),
                                                    "lookup": False, "reason": "drafted" if props else "no_draft_available"})
                    if not entry2:
                        self._append(self.reasons_log, {"ev": "draft_call", "t_ns": time.monotonic_ns(), "slot": slot - 1, "anchor": last_tok, "pos": pos})
                        self._append(self.reasons_log, {"ev": "drafts", "t_ns": time.monotonic_ns(), "slot": slot - 1, "n": len(props), "offered": len(props)})
                    self._append(self.draft_log, f"W {T} {acc} 0 0.1 {1000 * max(kept, 1) / cfg['tok_s']:.3f} 0.1")
                    self._append(self.sched_log, {"ev": "iter", "t_ns": time.monotonic_ns(), "iter": it, "rows": T, "active": max(1, len(self.live)), "graph": True})
                    d_windows += 1
                    d_offered += len(props)
                    d_accepted += acc
                produced += kept
                delivered += kept
                shown = [t for j, t in enumerate(committed[:kept]) if visible_from is not None and idx + j >= visible_from and t != EOS]
                if shown:
                    first_t = first_t or time.monotonic()
                    pending += shown
                    n_ev = int(cfg["coalesce"])
                    while pending and (n_ev == 0 or len(pending) >= n_ev):      # 0: one event per window; n: events of n tokens, whatever the window width
                        take = pending if n_ev == 0 else pending[:n_ev]
                        pending = pending[len(take):]
                        self._emit_text(rid, take, canned, emitted_visible)
                        emitted_visible += len(take)
                slow = 1.0 / (1.0 + float(cfg.get("contention") or 0.0) * max(len(self.live) - 1, 0))
                col = cfg.get("collapse")
                if col and self.f.get("--kv", "fp16") == col["kv"] and self.ctx == int(col["ctx"]) and len(self.live) >= 2:
                    slow *= float(col["factor"])
                self.live[slot] = {"tg": delivered, "cap": cap, "rate": cfg["tok_s"] * slow}
                time.sleep(max(kept, 1) / (cfg["tok_s"] * slow))
                idx, pos, win_index = idx + kept, pos + kept, win_index + 1
                last_tok = committed[kept - 1] if kept else last_tok
                request_over = pass_end_cause == "cap" or (pass_end_cause == "exhausted" and last_pass)
                if prefill:
                    if self.ids_on:
                        self._append(self.proposal_log, {"ev": "pass_end", "req": rq, "seq": slot - 1, "pass": pn, "session": 0, "t_ns": time.monotonic_ns(), "batch": False,
                                                         "end_p": pos, "produced": kept, "windows": 1, "offered": 0, "accepted": 0,
                                                         "finish": ("stop" if pass_end_cause == "exhausted" and last_pass else "length")})
                    if pass_end_cause is not None:
                        break
                    continue
                if pass_end_cause is not None:
                    break
            if self.ids_on and win_index > 1:                                     # the decode pass_end counts the whole logical pass (`produced`) and only its decode windows
                self._append(self.proposal_log, {"ev": "pass_end", "req": rq, "seq": slot - 1, "pass": pn, "session": 0, "t_ns": time.monotonic_ns(), "batch": True, "end_p": pos,
                                                 "produced": produced, "windows": d_windows, "offered": d_offered, "accepted": d_accepted,
                                                 "finish": ("stop" if pass_end_cause == "exhausted" and last_pass else "length")})
            pos_end = pos
            windows_all, offered_all, accepted_all = windows_all + d_windows, offered_all + d_offered, accepted_all + d_accepted
            if pass_end_cause == "cap":
                finish = "length"
                break
        if pending:
            self._emit_text(rid, pending, canned, emitted_visible)
        dur = time.monotonic() - t_start
        ttft = (first_t - t_start) if first_t else dur
        rate = delivered / max(dur - n0 / cfg["prefill_tok_s"], 1e-6)
        acc_pct = int(round(100 * accepted_all / offered_all)) if offered_all else None
        dl = (delivered / windows_all) if windows_all else None
        self.emit(ev="done", id=rid, finish=finish, prompt_tokens=n0, completion_tokens=delivered, injected=injected_total, slot=slot, ttft=ttft,
                  line=(f"[server] s{slot} done  pp={n0}/0c {max(ttft, 0.001):.1f}s  tg={delivered} {rate:.1f}t/s" + (f" acc={acc_pct}%" if acc_pct is not None else "")
                        + (f" dl={dl:.1f}" if dl else "") + f"  ttft={ttft:.1f}s  end={finish}"))

    def _emit_text(self, rid: int, toks: list[int], words_src: str | None, offset: int) -> None:
        """One stream event carrying `toks` (visible tokens; a canned answer is delivered word by word)."""
        words = words_src.split(" ") if words_src is not None else None
        if words is not None:
            text = "".join(words[offset + j] + (" " if offset + j < len(words) - 1 else "") for j in range(len(toks)) if offset + j < len(words))
        else:
            text = "".join(f"{_WORDS[t % 16]} " for t in toks)
        if text:
            self.emit(ev="tokens", id=rid, n=len(toks), text=text)

    # -- main loop
    def serve(self) -> int:
        stop = threading.Event()

        def bye(*_a):
            self.gpu.drop(os.getpid())
            os._exit(130)
        signal.signal(signal.SIGINT, bye)
        signal.signal(signal.SIGTERM, bye)
        self.load()

        def live_events():
            while not stop.is_set():
                time.sleep(self.cfg["live_period_s"])
                self.emit(ev="live", slots={str(k): v for k, v in dict(self.live).items()})
        threading.Thread(target=live_events, daemon=True).start()
        for line in sys.stdin:
            try:
                cmd = json.loads(line)
            except ValueError:
                continue
            if cmd.get("cmd") == "req":
                threading.Thread(target=self.run_request, args=(cmd,), daemon=True).start()
            elif cmd.get("cmd") == "quit":
                break
        stop.set()
        self.gpu.drop(os.getpid())
        return 0


# ---------------------------------------------------------------------------------------------------------------------------------- supervisor
class QuietServer(ThreadingHTTPServer):
    allow_reuse_address = True                                   # as http.server and the real serve package: TIME_WAIT never blocks a restart, a live listener does

    def handle_error(self, request, client_address):          # a client that went away (a health probe, a killed benchmark) is not a server error
        pass


class Supervisor:
    def __init__(self, engine_path: str, flags: dict, cfg: dict):
        self.engine, self.f, self.cfg = engine_path, flags, cfg
        self.seen_prompts: list[str] = []
        self.port = int(flags["--port"])
        self.cell_id = os.environ.get("FOXFIRE_CELL_ID")
        self.child: subprocess.Popen | None = None
        self.child_pid = None
        self.child_starts = 0
        self.ready = threading.Event()
        self.child_ready = threading.Event()
        self.stopping = False
        self.lock = threading.Lock()
        self.pending: dict[int, "queue_t"] = {}
        self.next_id = 0
        self.out_lock = threading.Lock()
        self.live_thread = None
        self.live: dict[int, dict] = {}

    def say(self, line: str) -> None:
        with self.out_lock:
            print(line, flush=True)

    def spawn_child(self) -> None:
        import queue  # noqa: F401
        self.child_starts += 1
        self.child_ready.clear()
        # argv[0] is the engine path, the interpreter is explicit: the child shows the engine's name in a process listing, the supervisor (a script run by its interpreter) does not
        argv = [self.engine, os.path.abspath(sys.argv[0]), "--stub-child"] + sys.argv[1:]
        self.child = subprocess.Popen(argv, executable=sys.executable, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=sys.stderr, text=True, bufsize=1)
        self.child_pid = self.child.pid
        threading.Thread(target=self.read_child, args=(self.child,), daemon=True).start()

    def read_child(self, child: subprocess.Popen) -> None:
        for line in child.stdout:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            k = ev.get("ev")
            if k == "ready":
                self.child_ready.set()
            elif k == "log":
                self.say(ev["line"])
            elif k == "live":
                self.live = {int(a): b for a, b in ev["slots"].items()}
            elif k in ("tokens", "done", "error"):
                if k == "done":
                    self.say(ev["line"])
                q = self.pending.get(ev.get("id"))
                if q is not None:
                    q.put(ev)
        rc = child.wait()
        with self.lock:
            dead = child is self.child
        if dead and not self.stopping:
            self.child_ready.clear()
            for q in list(self.pending.values()):
                q.put({"ev": "error", "error": f"engine process exited rc={rc}"})
            if self.cfg["restart"]:
                self.say(f"[server] engine process {child.pid} exited rc={rc}; restarting it (the server keeps port {self.port})")
                time.sleep(self.cfg["restart_delay_s"])
                if not self.stopping:
                    self.spawn_child()
            else:
                self.say(f"[server] engine process {child.pid} exited rc={rc}; not restarting")

    def engine_log_path(self) -> str:
        home = os.environ.get("HOME", "/tmp")
        ident = hashlib.sha256(f"{os.getpid()}{time.time()}".encode()).hexdigest()[:16]
        d = pathlib.Path(home) / ".cache" / "basalt" / ident
        d.mkdir(parents=True, exist_ok=True)
        return str(d / "engine.log")

    def write_engine_log(self, path: str) -> None:
        f, cfg = self.f, self.cfg
        spec, chunk, ctx = int(f.get("--spec", 0)), int(f.get("--prefill", 256)), int(f.get("--max-context", 8192))
        lines = ["basalt: system: STUB (no GPU), CPU-only stand-in", "basalt generate: GPU 0: NVIDIA GeForce RTX 5090 (SYNTHETIC), compute capability 12.0",
                 f"basalt generate: experts NVFP4/NVFP4, layers 0-39: prefill {'native FP4 gemm' if chunk >= 1024 else 'MMQ'}",
                 f"basalt load: kv slot cuda0 175320576 {ctx} 259206656",
                 f"basalt generate: {f.get('--max-running', 1)} slots: 0.06 GiB of KV cache and state per slot ({ctx} tokens)",
                 f"basalt generate: expert cache auto: 26.46 GiB free, {f.get('--vram-reserve-mib', 1024)} MiB reserved -> 10240 slots",
                 f"basalt generate: prompt path borrows {max(1, chunk // 8)} cache slots ({chunk * 0.00025:.2f} GiB) for chunk {chunk}",
                 f"serve: {cfg['vram_free_report_mib']} MiB of VRAM free with everything loaded"]
        if f.get("--drafter") == "dflash2":
            w = f.get("--dflash2-weights", "nvfp4")
            small = "bf16" if w == "bf16" else "q8"
            tens = "bf16=81 q8=0 nvfp4=0" if w == "bf16" else "bf16=0 q8=46 nvfp4=35"
            if cfg.get("dflash2_stored") and "--dflash2-weights" not in f:       # U7 (UP07-R0D): no --dflash2-weights; the R0D drafter is stored BF16 and loaded as stored
                lines += ["basalt generate: dflash2: weights requested=stored loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0 section_bytes=790326352 device_weight_bytes=790757456"]
            else:
                lines += [f"basalt generate: dflash2: weights requested={w} loaded={w} big={w} small={small} tensors {tens} section_bytes=790326352 device_weight_bytes=790757456"]
        stamp = time.strftime("%m-%d %H:%M:%S")
        pathlib.Path(path).write_text("".join(f"{stamp} {x}\n" for x in lines))
        os.environ["STUB_ENGINE_LOG"] = path                         # inherited by the engine child (the supervisor's own environment, never the plan's)

    def start(self) -> int:
        import queue
        self.queue_cls = queue.Queue
        try:
            httpd = QuietServer(("127.0.0.1", self.port), make_handler(self))
        except OSError as e:
            self.say(f"[server] error: cannot listen on 127.0.0.1:{self.port}: {e}")
            return 1
        httpd.daemon_threads = True
        self.httpd = httpd
        f = self.f
        self.say("[server] legend   pp=prompt read  tg=generation  c=cached  acc=drafts accepted  dl=tokens per window")
        log_path = self.engine_log_path()
        self.write_engine_log(log_path)
        self.say(f"[server] engine log: {log_path}")
        self.say(f"[server] stub-engine ctx={f.get('--max-context', 8192)} prefill={f.get('--prefill', 256)} reserve={f.get('--vram-reserve-mib', 1024)}MiB kv={f.get('--kv', 'fp16')} "
                 f"max-running={f.get('--max-running', 1)} spec={f.get('--spec', 0)} drafter={f.get('--drafter', 'none')} pid={os.getpid()}" + (f" cell={self.cell_id}" if self.cell_id else ""))
        self.spawn_child()
        if self.cfg.get("stubborn_helper"):
            subprocess.Popen([sys.executable, "-c", "import signal, time; signal.signal(signal.SIGINT, signal.SIG_IGN); signal.signal(signal.SIGTERM, signal.SIG_IGN); time.sleep(300)",
                              "stub-stubborn-helper", self.engine])
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        if not self.child_ready.wait(60):
            self.say("[server] error: the engine did not become ready")
            return 1
        mx = f.get("--max-running", 1)
        kv_gib = 0.5 * int(f.get("--max-context", 8192)) / 8192 * (0.28 if f.get("--kv", "fp16") == "nvfp4" else 1.0)       # the allocation scales with the configured context and the KV precision
        self.say(f"[server] kv       {kv_gib:.1f}/{kv_gib * 3.4:.1f}GiB cuda0 elastic slots={mx}")
        self.say(f"[server] slots    slots {mx} \u00d7 up to {f.get('--max-context', 8192)} ctx, others queue")
        self.say("[server] weights  loaded, ctx={} images=off".format(f.get("--max-context", 8192)))
        self.ready.set()
        self.say(f"[server] ready    http://127.0.0.1:{self.port}/v1  openai+anthropic  stats http://127.0.0.1:{self.port}/")
        self.live_thread = threading.Thread(target=self.live_loop, daemon=True)
        self.live_thread.start()
        return 0

    def live_loop(self) -> None:
        while not self.stopping:
            time.sleep(self.cfg["live_period_s"])
            act = dict(self.live)
            if act:
                total = sum(v["rate"] for v in act.values())
                self.say("[server] live | " + " | ".join(f"s{s} tg={v['tg']}/{v['cap']} {v['rate']:.0f} t/s" for s, v in sorted(act.items())) + f" | total {total:.0f}t/s")

    def stop(self) -> None:
        if self.stopping:
            return
        self.stopping = True
        self.say("[server] stopping (Ctrl+C again to force)")
        time.sleep(self.cfg["shutdown_delay_s"])
        c = self.child
        if c is not None and c.poll() is None:
            try:
                c.stdin.write(json.dumps({"cmd": "quit"}) + "\n")
                c.stdin.flush()
            except (OSError, ValueError):
                pass
            try:
                c.wait(timeout=3)
            except subprocess.TimeoutExpired:
                c.terminate()
                try:
                    c.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    c.kill()
        try:
            self.httpd.shutdown()
            self.httpd.server_close()
        except Exception:                                          # noqa: BLE001
            pass
        self.say("[server] stopped")


def make_handler(sup: Supervisor):
    import queue

    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, *a):
            pass

        def _json(self, code: int, doc: dict) -> None:
            b = json.dumps(doc).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if self.path == "/health":
                ok = sup.ready.is_set() and sup.child_ready.is_set()
                return self._json(200 if ok else 503, {"status": "ok" if ok else "loading"})
            if self.path == "/stub/identity":                      # test-only introspection; no harness code reads it
                return self._json(200, {"pid": os.getpid(), "child_pid": sup.child_pid, "child_starts": sup.child_starts, "cell_id": sup.cell_id, "port": sup.port,
                                        "engine": sup.engine, "flags": sup.f})
            if self.path == "/metrics":                            # PHOENIX Stage 1 (serve_regress client): an empty Prometheus page
                b = b"# stub engine: no metrics\n"
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
                return
            self._json(404, {"error": "not found"})

        def do_POST(self):
            if self.path not in ("/v1/chat/completions", "/v1/completions", "/tokenize"):
                return self._json(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            if self.path == "/tokenize":                           # PHOENIX Stage 1: the same length rule the stub uses for prompt tokens (count_tokens)
                return self._json(200, {"tokens": list(range(count_tokens(str(body.get("content", "")))))})
            plain = self.path == "/v1/completions"                 # PHOENIX Stage 1: the plain completions API of the serve_regress client (string prompt)
            if not (sup.ready.is_set() and sup.child_ready.wait(30)):
                return self._json(503, {"error": "engine not ready"})
            msgs = [{"role": "user", "content": str(body.get("prompt", ""))}] if plain else (body.get("messages") or [])
            prompt = "\n".join(str(m.get("content")) for m in msgs)
            with sup.lock:
                sup.next_id += 1
                rid = sup.next_id
            q = queue.Queue()
            sup.pending[rid] = q
            stream = bool(body.get("stream"))
            try:
                c = sup.child
                c.stdin.write(json.dumps({"cmd": "req", "id": rid, "prompt": prompt, "messages": msgs, "max_tokens": body.get("max_tokens")}) + "\n")
                c.stdin.flush()
            except (OSError, ValueError, AttributeError):
                sup.pending.pop(rid, None)
                return self._json(503, {"error": "engine unavailable"})
            if stream:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Connection", "close")
                self.end_headers()
                self.close_connection = True
            text_parts: list[str] = []
            try:
                while True:
                    ev = q.get(timeout=300)
                    if ev["ev"] == "tokens":
                        text_parts.append(ev["text"])
                        if stream:
                            chunk = {"choices": [{"text": ev["text"]}]} if plain else {"choices": [{"delta": {"content": ev["text"]}}]}
                            self.wfile.write(("data: " + json.dumps(chunk) + "\n\n").encode())
                            self.wfile.flush()
                    elif ev["ev"] == "done":
                        cached = 0
                        if sup.cfg.get("prefix_cache"):                 # PHOENIX Stage 1 (config only): a conversation cache hit is the common prefix with an earlier prompt (len/4 rule)
                            with sup.lock:
                                best = max((len(os.path.commonprefix([prompt, p0])) for p0 in sup.seen_prompts), default=0)
                                sup.seen_prompts.append(prompt)
                            cached = min(best // 4, max(int(ev["prompt_tokens"]) - 1, 0))
                        usage = {"prompt_tokens": ev["prompt_tokens"], "completion_tokens": ev["completion_tokens"], "prompt_tokens_details": {"cached_tokens": cached}}
                        if stream:
                            self.wfile.write(("data: " + json.dumps({"choices": [{"text": "", "finish_reason": ev["finish"]}] if plain else [{"delta": {}, "finish_reason": ev["finish"]}]}) + "\n\n").encode())
                            self.wfile.write(("data: " + json.dumps({"choices": [], "usage": usage}) + "\n\n").encode())
                            self.wfile.write(b"data: [DONE]\n\n")
                            self.wfile.flush()
                        else:
                            msg = {"text": "".join(text_parts)} if plain else {"message": {"role": "assistant", "content": "".join(text_parts)}}
                            self._json(200, {"choices": [{**msg, "finish_reason": ev["finish"]}], "usage": usage})
                        return
                    else:
                        if not stream:
                            return self._json(int(ev.get("code") or 500), {"error": ev.get("error")})
                        return
            except (BrokenPipeError, ConnectionResetError, queue.Empty):
                return
            finally:
                sup.pending.pop(rid, None)

    return H


def serve_main(argv: list[str]) -> int:
    engine = argv[0]
    cfg = load_config(engine)
    rest = argv[3:]                                                # serve PACK flags...
    flags, err = parse_flags(rest)
    if err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    if "--port" not in flags:
        print("error: --port is required", file=sys.stderr)
        return 2
    sup = Supervisor(engine, flags, cfg)
    done = threading.Event()
    sigs = {"n": 0}

    def on_sig(signum, _f):
        sigs["n"] += 1
        if cfg.get("ignore_sigint") and signum == signal.SIGINT and sigs["n"] < 3:
            return
        done.set()
    signal.signal(signal.SIGINT, on_sig)
    signal.signal(signal.SIGTERM, on_sig)
    rc = sup.start()
    if rc:
        sup.stopping = True
        c = sup.child
        if c is not None and c.poll() is None:
            c.kill()
        return rc
    while not done.is_set():
        done.wait(0.1)
    sup.stop()
    # exit as a native server does: no interpreter finalization (joining the HTTP and reader threads at shutdown could stall the exit under load; the stop above already ended the child)
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(0)


def child_main(argv: list[str]) -> int:
    engine = argv[0]
    cfg = load_config(engine)
    i = argv.index("serve")
    flags, err = parse_flags(argv[i + 2:])
    if err:
        print(err, file=sys.stderr)
        return 2
    rc = Child(flags, cfg).serve()
    sys.stdout.flush()
    os._exit(rc)



# ---------------------------------------------------------------------------------------------------------------------------------- generate mode (PHOENIX Stage 1, additive)
# `<engine> --model PACK --tokens-file IDS <flags>`: one prompt, one completion, the real output format (prompt/output id lines, speculation and window lines, load lines on stderr).
# Never evidence. The completion ids depend only on (the ids file, --max-context): they do not change with --spec, --prefill, --drafter, --mtp-max-t or --kv, which is the property the
# token-identity cells test. Faults come only from stub-config.json ("gen_faults"), never from the environment, and are keyed by the cell directory of the ids file (<run root>/<cell>/...).
GEN_VALUE = {"--model", "--tokens-file", "--gpu", "--vram-reserve-mib", "--eos-ids", "--spec", "--prefill", "--kv", "--max-new", "--max-context", "--diag-logits", "--ppl-out",
             "--spec-corrupt", "--mtp-max-t", "--drafter", "--dflash2-weights", "--expert-profile", "--max-running", "--draft-log"}
GEN_BOOL = {"--greedy", "--no-pool", "--no-capture"}
N_VOCAB = 248320
def gen_flags(argv: list[str]) -> tuple[dict, str | None]:
    out, i = {}, 0
    while i < len(argv):
        a = argv[i]
        if a in GEN_VALUE:
            if i + 1 >= len(argv):
                return out, f"flag {a} needs a value"
            out[a] = argv[i + 1]
            i += 2
        elif a in GEN_BOOL:
            out[a] = True
            i += 1
        else:
            return out, f"unknown flag {a}"
    return out, None
def gen_call_no(cfg: dict, key: str) -> int:
    """How many generate calls the sandbox has served for `key` (the cell directory), this one included: a counter file beside the synthetic GPU state (never inside the engine
    root, which the plan freeze hashes)."""
    base = pathlib.Path(cfg["gpu_state"]).resolve().parent if cfg.get("gpu_state") else pathlib.Path(os.environ.get("TMPDIR", "/tmp"))
    p = base / "gen-calls" / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', key)}.count"
    p.parent.mkdir(parents=True, exist_ok=True)
    n = int(p.read_text()) + 1 if p.is_file() else 1
    p.write_text(str(n))
    return n
def gen_fault(cfg: dict, key: str, call: int, name: str):
    f = (cfg.get("gen_faults") or {}).get(name)
    if f and f.get("cell") == key and call >= int(f.get("from_call", 2)):
        return f
    return None
def generate_main(argv: list[str]) -> int:
    from array import array
    engine = argv[0]
    cfg = load_config(engine)
    flags, err = gen_flags(argv[1:])
    if err:
        print(f"error: {err}", file=sys.stderr)
        return 2
    for need in ("--model", "--tokens-file"):
        if need not in flags:
            print(f"error: {need} is required", file=sys.stderr)
            return 2
    if not pathlib.Path(flags["--model"]).is_file():
        print(f"error: cannot open pack {flags['--model']}", file=sys.stderr)
        return 1
    try:
        raw = pathlib.Path(flags["--tokens-file"]).read_text()
    except OSError as e:
        print(f"error: cannot read {flags['--tokens-file']}: {e.strerror}", file=sys.stderr)
        return 1
    ids = [int(x) for x in re.findall(r"-?\d+", raw)]
    if not ids:
        print("error: empty prompt", file=sys.stderr)
        return 1
    n_new = int(flags.get("--max-new", 64))
    ctx = int(flags.get("--max-context", 4096))
    if len(ids) + n_new + CTX_SLACK > ctx:
        print(f"error: prompt {len(ids)} + max-new {n_new} + {CTX_SLACK} does not fit --max-context {ctx}", file=sys.stderr)
        return 1
    if int(flags.get("--spec", 0)) == 1:
        print("error: --spec must be 0 or at least 2 in generate mode", file=sys.stderr)
        return 2
    eos = {int(x) for x in flags.get("--eos-ids", "").split(",") if x}
    key = pathlib.Path(flags["--tokens-file"]).resolve().parent.name
    call = gen_call_no(cfg, key)
    digest = hashlib.sha256((" ".join(map(str, ids)) + f"|{ctx}").encode()).digest()
    out_ids = [1000 + int.from_bytes(hashlib.sha256(digest + k.to_bytes(4, "big")).digest()[:4], "big") % 200000 for k in range(n_new)]
    div = gen_fault(cfg, key, call, "diverge_at")
    if div:
        k = min(int(div.get("index", 3)), n_new - 1)
        out_ids[k] = out_ids[k] + 1
    gpu = GpuState(cfg.get("gpu_state"), cfg)
    extra = int((gen_fault(cfg, key, call, "extra_gpu_mib") or {}).get("mib", 0))
    t0 = time.time()
    time.sleep(float(cfg.get("gen_preload_s", 0.4)))         # the process is up, the card still holds only the base (the first GPU sample of the step must see the pre-load state)
    for i in range(1, 5):                                     # the weights load in steps
        gpu.set(os.getpid(), int((int(cfg["gpu_engine_mib"]) + extra) * i / 4))
        time.sleep(float(cfg.get("gen_load_s", 0.2)) / 4)
    ctx_kv = int(175320576 * max(ctx, 1) / 8192)
    err_lines = ["basalt: system: STUB (no GPU), CPU-only stand-in", "basalt generate: GPU 0: NVIDIA GeForce RTX 5090 (SYNTHETIC), compute capability 12.0",
                 f"basalt generate: experts NVFP4/NVFP4, layers 0-39: decode fused flat NVFP4, prefill {'native FP4 gemm' if int(flags.get('--prefill', 256)) >= 1024 else 'MMQ'}, CPU tier none",
                 f"basalt load: kv cuda0 {ctx_kv} {ctx} {ctx_kv + 1048576}",
                 "basalt generate: expert cache auto: 26.46 GiB free, 1024 MiB reserved -> 10240 slots",
                 "basalt generate: expert cache 10240 slots, 26.46 GiB of VRAM",
                 "basalt generate: every expert is resident (no CPU tier)", "basalt generate: experts live in VRAM, session is up, prompt experts from the pool",
                 f"basalt generate: prompt cut={len(ids)}"]
    if flags.get("--drafter") == "dflash2":
        err_lines.append("basalt generate: dflash2: weights requested=stored loaded=bf16 big=bf16 small=bf16 tensors bf16=81 q8=0 nvfp4=0 section_bytes=790326352 device_weight_bytes=790757456")
    sys.stderr.write("\n".join(err_lines) + "\n")
    sys.stderr.flush()
    if flags.get("--diag-logits"):
        base = array("f", [((i * 2654435761) % 1000) / 1000.0 for i in range(N_VOCAB)])
        dn = gen_fault(cfg, key, call, "dnll")
        shift = float((dn or {}).get("value", 0.0))
        noise_key = "|".join(f"{k}={flags.get(k)}" for k in ("--spec", "--prefill", "--mtp-max-t", "--drafter", "--kv"))
        noise = (int.from_bytes(hashlib.sha256(noise_key.encode()).digest()[:2], "big") % 1000) / 1000.0 * float(cfg.get("gen_noise_logit", 0.01))
        with open(flags["--diag-logits"], "wb") as fh:
            for r, tok in enumerate(out_ids):
                row = array("f", base)
                row[tok % N_VOCAB] = 12.0 + noise + shift
                row.tofile(fh)
    if flags.get("--ppl-out"):
        with open(flags["--ppl-out"], "w") as fh:
            fh.write("row\ttoken\tnll\n")
            for r, tok in enumerate(out_ids):
                fh.write(f"{r}\t{tok}\t{0.5 + (r % 7) * 0.01:.4f}\n")
    time.sleep(float(cfg.get("gen_hold_s", 0.3)))
    rounds = max(1, n_new // 2)
    print(f"prompt : {' '.join(map(str, ids))}")
    print(f"output : {' '.join(map(str, out_ids))}")
    if int(flags.get("--spec", 0)) >= 2:
        print(f"speculation {rounds} rounds of {flags['--spec']}, drafts accepted {n_new // 2} of {n_new} (0.50), 2.00 tokens per round")
        print(f"window sizes T1:{rounds // 2} T2:{rounds - rounds // 2} (rounds)")
    ms = max((time.time() - t0) * 1000.0, 1.0)
    print(f"prefill {len(ids)} tokens in {ms / 4:.1f} ms")
    print(f"decode {n_new} tokens in {ms:.1f} ms -> {n_new / ms * 1000.0:.1f} tok/s")
    sys.stdout.flush()
    gpu.drop(os.getpid())
    orphan = gen_fault(cfg, key, call, "orphan_gpu")
    if orphan:                                                # a detached process (its own session) that keeps holding GPU memory after the engine exits: a failed release
        o = subprocess.Popen([sys.executable, "-c", "import sys, time; time.sleep(float(sys.argv[1]))", str(orphan.get("hold_s", 60)), str(pathlib.Path(engine).resolve())],
                             start_new_session=True, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        gpu.set(o.pid, int(orphan.get("mib", 2000)))
    return 0
def main(argv: list[str]) -> int:
    """argv[0] is the engine path. `--version`, `serve PACK flags...`, or the internal `--stub-child serve PACK flags...`."""
    if len(argv) >= 2 and argv[1] == "--version":
        print("basalt 0.6.2 (STUB engine for plan certification; no GPU)")
        return 0
    if len(argv) >= 2 and argv[1] == "--stub-child":
        return child_main([argv[0]] + argv[2:])
    if len(argv) >= 3 and argv[1] == "serve":
        return serve_main(argv)
    if len(argv) >= 2 and argv[1].startswith("--"):
        return generate_main(argv)                       # `--model PACK --tokens-file IDS ...` (generate mode)
    print("error: the stub engine implements `serve`, `--version` and `--model PACK --tokens-file IDS ...` (generate)", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main([os.path.abspath(sys.argv[0])] + sys.argv[1:]))
