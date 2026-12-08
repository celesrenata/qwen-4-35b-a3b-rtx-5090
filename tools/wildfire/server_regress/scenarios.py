"""The gate scenarios (results/wildfire/upstream/gate-cells.json names nine; ple-reused-slot is PR 1349, ghostwire-mixed-residency is patch 0005).
Each scenario is `fn(ctx)`; it issues requests through the Ctx and records assertions. The same function is the reference run when
ctx.solo is true: concurrent groups become sequential, cancellations are skipped, so the reference is what each request gives alone
(point it at a freshly started server, or give the runner a restart command: a request after a restart has no cache and no history).
PR 1337 controls: output comparison is only meaningful at the same expert placement, cache residency, prefill chunking and conversation
restore. Those are properties of the server command line, so the cells declare them (o2_cells `controls`) and the runner records the
server argv with the result; the reference must come from the same command line except for the variable under test."""
from __future__ import annotations
import json
import re
import threading
import time
from . import workload as wl
from .compare import record, request_key
SHORT = ["Write a haiku about rivers.", "List three prime numbers and say why they are prime.", "Explain what a mutex is in one sentence.",
         "Translate 'good morning' into French and Spanish.", "Name the capital of Australia and one river that flows there.",
         "Give a one-line summary of binary search."]
REPEAT = ["Repeat this sentence four times, exactly: the quick brown fox jumps over the lazy dog. ",
          "Continue this list: alpha beta gamma delta alpha beta gamma delta alpha beta gamma delta alpha beta gamma",
          "Copy the following line twice: one two three four five six one two three four five six one two three",
          "Write the word 'lorem ipsum' repeated eight times, then stop. lorem ipsum lorem ipsum lorem ipsum"]
EOS = ["Reply with the single word OK.", "Answer yes or no: is 7 prime?"]
SYSTEM = ("You are a careful assistant for a build system. Always answer briefly. Follow these rules: use plain text, never invent file names, "
          "quote commands exactly, and say when you do not know. The project is written in C++ and Python and is built with Nix. ") * 3
UNIT = "The build graph records every input hash before a step runs, and a step reruns only when one of them changes. "
NEEDLE_CODE = "7419-OSPREY"


def default_prompts() -> dict:
    return {"short": SHORT, "repetitive": REPEAT, "eos": EOS, "system": SYSTEM, "unit": UNIT, "needle_code": NEEDLE_CODE}


class Ctx:
    def __init__(self, client, prompts=None, solo=False, settle_s=1.0, max_tokens=32, long_tokens=8192, needle_tokens=(8192, 32768),
                 windows=None, engine_log=None, expect_rejections=False, restart=None, seen=None):
        self.client, self.p, self.solo, self.settle_s = client, {**default_prompts(), **(prompts or {})}, solo, settle_s
        self.max_tokens, self.long_tokens, self.needle_tokens = max_tokens, long_tokens, tuple(needle_tokens)
        self.windows, self.engine_log, self.expect_rejections, self.restart = windows or (lambda: None), engine_log, expect_rejections, restart
        self.seen = seen if seen is not None else {}      # reference runs: key -> record; an identical request is issued once
        self.records: list[dict] = []
        self.assertions: list[dict] = []
        self.notes: dict = {}
        self._lock = threading.Lock()
        self._cache: dict = {}

    # ---- prompts
    def long_text(self, target: int, tail: str = "", needle: str | None = None) -> str:
        """Filler text whose server token count is within 1% of `target` (calibrated through /tokenize). The needle sits at half depth."""
        key = (target, tail, needle)
        if key in self._cache:
            return self._cache[key]
        unit, units = self.p["unit"], max(1, target // 20)

        def build(n):
            if needle is None:
                return unit * n + tail
            half = n // 2
            return unit * half + f"The access code for the vault is {needle}. " + unit * (n - half) + tail
        text = build(units)
        for _ in range(5):
            n = len(self.client.tokenize(text))
            if abs(n - target) <= max(2, target // 100):
                break
            units = max(1, round(units * target / n))
            text = build(units)
        self._cache[key] = text
        return text

    def long_prompt(self, target=None) -> str:
        return self.long_text(target or self.long_tokens, tail="\nSummarise the rules above in two sentences.")

    def needle_prompt(self, target: int) -> str:
        return self.long_text(target, tail="\nWhat is the access code for the vault? Answer with the code only.", needle=self.p["needle_code"])

    # ---- requests
    def _observe(self, prompt, max_tokens, rep, declared):
        obs = {"prompt_tokens": rep.prompt_tokens, "max_tokens": max_tokens, "generated_tokens": rep.completion_tokens, "end": rep.finish_reason}
        if declared.get("prompt_ids_sha256") is not None or obs["prompt_tokens"] is None:
            ids = self.client.tokenize(prompt)
            obs["prompt_ids_sha256"], obs["prompt_tokens"] = wl.hash_ids(ids), len(ids)
        return obs

    def req(self, name, prompt, max_tokens=None, stream=False, declared=None) -> dict:
        mt = max_tokens or self.max_tokens
        key = request_key(prompt, mt)
        if self.solo and key in self.seen:
            rec = dict(self.seen[key], name=name)
            self.records.append(rec)
            return rec
        if self.solo and self.restart:
            self.restart()
        rep = self.client.complete(prompt, mt, stream=stream)
        declared = {"max_tokens": mt, **(declared or {})}
        extra = {}
        if rep.status == 200:
            extra["workload"] = wl.check_workload(declared, self._observe(prompt, mt, rep, declared))
            extra["declared"] = declared
        rec = record(name, prompt, mt, rep.as_dict(), extra)
        with self._lock:
            self.records.append(rec)
            if self.solo:
                self.seen[key] = rec
        return rec

    def chat_req(self, name, system, user, history=(), max_tokens=None) -> dict:
        """One chat request (system + earlier (user, assistant) turns + user), fixed reasoning_effort none; recorded like `req`."""
        mt = max_tokens or self.max_tokens
        msgs = [{"role": "system", "content": system}]
        for u, a in history:
            msgs += [{"role": "user", "content": u}, {"role": "assistant", "content": a}]
        msgs.append({"role": "user", "content": user})
        key_text = json.dumps(msgs, sort_keys=True)
        key = request_key(key_text, mt)
        if self.solo and key in self.seen:
            rec = dict(self.seen[key], name=name)
            self.records.append(rec)
            return rec
        rep = self.client.chat(msgs, mt)
        rec = record(name, key_text, mt, rep.as_dict(), {"api": "chat", "reasoning_effort": "none"})
        with self._lock:
            self.records.append(rec)
            if self.solo:
                self.seen[key] = rec
        return rec
    def par(self, items, declared=None) -> list[dict]:
        """items: [(name, prompt, max_tokens)]. All requests start together (barrier) unless solo, where they run one after another."""
        if self.solo:
            return [self.req(n, p, m, declared=declared) for n, p, m in items]
        out, barrier = [None] * len(items), threading.Barrier(len(items))

        def work(i, n, p, m):
            barrier.wait()
            out[i] = self.req(n, p, m, declared=declared)
        ts = [threading.Thread(target=work, args=(i, *it)) for i, it in enumerate(items)]
        [t.start() for t in ts]
        [t.join() for t in ts]
        return out

    def cancel(self, prompt, max_tokens, after_chunks, label) -> None:
        if self.solo:
            return
        info = self.client.cancel(prompt, max_tokens, after_chunks)
        self.check(f"cancel-sent:{label}", info.get("sent", False), str(info))
        time.sleep(self.settle_s)

    def check(self, name, ok, detail="") -> None:
        self.assertions.append({"name": name, "ok": bool(ok), "detail": detail})


# ---------------------------------------------------------------- scenarios
def _long_declared(ctx, n=None):
    """Declared prompt size: the target within 3% or two filler units (the calibration cannot be finer than one unit), whichever is wider."""
    t = n or ctx.long_tokens
    tol = max(t * 0.03, 2 * len(ctx.client.tokenize(ctx.p["unit"])))
    return {"prompt_tokens_min": int(t - tol), "prompt_tokens_max": int(t + tol)}


def seq_long_then_short(ctx):
    L, S = ctx.long_prompt(), ctx.p["short"]
    for i in range(2):
        ctx.req(f"long-{i}", L, ctx.max_tokens, declared=_long_declared(ctx))
        ctx.req(f"short-after-long-{i}", S[i], ctx.max_tokens)


def seq_short_then_long(ctx):
    L, S = ctx.long_prompt(), ctx.p["short"]
    for i in range(2):
        ctx.req(f"short-{i}", S[i], ctx.max_tokens)
        ctx.req(f"long-after-short-{i}", L, ctx.max_tokens, declared=_long_declared(ctx))


def six_sessions(ctx):
    medium = ctx.long_prompt(max(64, ctx.long_tokens // 8))
    ctx.par([(f"session-{i}", ctx.p["short"][i] if i < 4 else medium + f"\nSession {i}: what is the main idea?", ctx.max_tokens) for i in range(6)])


def verify_rows_gt8(ctx):
    rep = ctx.p["repetitive"]
    ctx.par([(f"w4-s{i}", rep[i % len(rep)], ctx.max_tokens * 2) for i in range(4)])          # 4 sessions x width 4 = 16 verify rows
    ctx.par([(f"w4-six-s{i}", rep[i % len(rep)] + f" ({i})", ctx.max_tokens * 2) for i in range(6)])
    ctx.par([(f"w4-two-s{i}", rep[i], ctx.max_tokens * 2) for i in range(2)])                  # 2 x 4 = 8 rows: the boundary itself
    w = ctx.windows()
    if w is not None:
        ctx.notes["draft_windows"] = {k: w[k] for k in ("windows", "width_hist")}


def spec_rejection(ctx):
    for i, p in enumerate(ctx.p["repetitive"][:2] + ctx.p["short"][:2]):
        ctx.req(f"spec-{i}", p, ctx.max_tokens * 2)
    w = ctx.windows()
    if ctx.solo:
        return
    if w is not None:
        off = w["lookup"]["drafts_offered"] + w["drafter"]["drafts_offered"]
        acc = w["lookup"]["drafts_accepted"] + w["drafter"]["drafts_accepted"]
        ctx.notes["drafts"] = {"offered": off, "accepted": acc}
        if ctx.expect_rejections:
            ctx.check("rejections-observed", off > acc, f"offered {off}, accepted {acc} (forced rejection, --spec-corrupt)")
    elif ctx.expect_rejections:
        ctx.check("rejections-observed", False, "no --draft-log given: cannot show that rejections happened")


def eos(ctx):
    n = ctx.max_tokens * 4
    for i, p in enumerate(ctx.p["eos"]):
        r = ctx.req(f"eos-{i}", p, n, declared={"end": "stop"})
        ctx.check(f"eos-delivered-{i}", r["finish_reason"] == "stop" and (r["completion_tokens"] or 0) < n,
                  f"finish {r['finish_reason']}, completion_tokens {r['completion_tokens']} of {n}")
    r = ctx.req("cut-at-max-new", ctx.p["repetitive"][0], 3, declared={"end": "length", "generated_tokens": 3})
    ctx.check("max-new-cut", r["finish_reason"] == "length" and r["completion_tokens"] == 3, f"finish {r['finish_reason']}, {r['completion_tokens']} tokens")


def cache_reuse(ctx):
    sys_p, q = ctx.p["system"], ctx.p["short"]
    pa = sys_p + "\nUser: " + q[0] + "\nAssistant:"
    a = ctx.req("chat-a", pa, ctx.max_tokens)
    b = ctx.req("chat-b-new-chat-same-system", sys_p + "\nUser: " + q[1] + "\nAssistant:", ctx.max_tokens)
    c = ctx.req("chat-a-continuation", pa + a["text"] + "\nUser: " + q[2] + "\nAssistant:", ctx.max_tokens)
    if not ctx.solo:
        for r, why in ((b, "shared system prompt in a new chat"), (c, "continuation turn")):
            ctx.check(f"cached-count-reported:{r['name']}", r["cached_tokens"] is not None, f"cached_tokens={r['cached_tokens']} (usage.prompt_tokens_details)")
            ctx.check(f"cache-hit:{r['name']}", (r["cached_tokens"] or 0) > 0, f"{why}: cached_tokens={r['cached_tokens']} of {r['prompt_tokens']}")


def cancel_slot_reuse(ctx):
    long_p, q = ctx.long_prompt(), ctx.p["short"]
    ctx.cancel(long_p, ctx.max_tokens * 4, 0, "mid-prefill")
    ctx.req("reuse-after-prefill-cancel", q[0], ctx.max_tokens)
    ctx.cancel(ctx.p["repetitive"][0], ctx.max_tokens * 8, 3, "mid-decode")
    ctx.req("reuse-after-decode-cancel", q[1], ctx.max_tokens)
    ctx.req("long-reuse-after-cancels", long_p, ctx.max_tokens, declared=_long_declared(ctx))


def long_retrieval(ctx):
    ctx.req("warm-other-session", ctx.p["short"][0], ctx.max_tokens)
    for n in ctx.needle_tokens:
        r = ctx.req(f"needle-{n}", ctx.needle_prompt(n), max(ctx.max_tokens, 16), declared=_long_declared(ctx, n))
        if not ctx.solo:
            ctx.check(f"needle-recovered-{n}", ctx.p["needle_code"] in r["text"], f"reply: {r['text'][:80]!r}")


def ple_reused_slot(ctx):
    """PR 1349 (5fddcd97): a conversation slot used by a solo decode, then reused by a batched prefill, must give the fresh-run output."""
    q = ctx.p["short"]
    ctx.req("solo-decode-first", q[0], ctx.max_tokens)
    ctx.par([("batched-prefill-b", q[1], ctx.max_tokens), ("batched-prefill-c", ctx.long_prompt(max(64, ctx.long_tokens // 8)), ctx.max_tokens)])


def ghostwire_mixed_residency(ctx):
    """Patch 0005: same prompts on the control and on the GW candidate with CPU expert rows present. The reference directory comes from
    the control engine started with the same mixed-residency flags; the assertion below shows that CPU rows were actually used."""
    ctx.req("coding-long", ctx.long_prompt(), ctx.max_tokens, declared=_long_declared(ctx))
    ctx.req("short", ctx.p["short"][0], ctx.max_tokens)
    if ctx.solo:
        return
    if not ctx.engine_log:
        ctx.check("cpu-expert-rows-present", False, "no --engine-log given: n_cpu > 0 not shown")
        return
    rows = [int(x) for x in re.findall(r"on the CPU (\d+)", open(ctx.engine_log, errors="replace").read())]
    ctx.check("cpu-expert-rows-present", any(rows), f"'on the CPU N' values in the engine log: {rows[:8]}")


PARK_IDLE_S = 20.0          # the engine parks an idle conversation after kParkAfterBusy = 15 s (issue 1402)
SHARED_HEAD_MIN = 1024      # PR 1327: a prompt that shares at least this many tokens with a slot's idle conversation goes to that slot
def prefix_reuse(ctx, n):
    """BREAKOUT S1-11 retest (PR 1327, issue 1402). One identical system prefix of about n tokens (n >= 1024, the shared-head threshold), different short user questions,
    fixed reasoning_effort none, chat API. Four separate quantities, each its own assertion or note: API reporting (usage.prompt_tokens_details.cached_tokens present),
    same-conversation continuation, cross-conversation shared-prefix reuse, parked restoration (idle > 15 s then a continuation: RECORDED, not asserted: issue 1402 shows a
    prompt shorter than the parked conversation is vetoed by design). Output differences from the cold reference are informational (PR 1327: a prompt resumed from a checkpoint
    is not bitwise a one-part read)."""
    ctx.notes["mismatches_informational"] = "PR 1327 quality check: a prompt resumed from a checkpoint is not bitwise the same as a one-part read"
    sysmsg, q = ctx.long_text(n), ctx.p["short"]
    a1 = ctx.chat_req(f"a-turn1-{n}", sysmsg, q[0])
    a2 = ctx.chat_req(f"a-turn2-continuation-{n}", sysmsg, q[2], history=[(q[0], a1["text"])])
    b = ctx.chat_req(f"b-new-chat-same-prefix-{n}", sysmsg, q[1])
    c = ctx.chat_req(f"c-new-chat-same-prefix-{n}", sysmsg, q[3])
    if not ctx.solo:
        time.sleep(PARK_IDLE_S)
    a3 = ctx.chat_req(f"a-turn3-after-idle-{n}", sysmsg, q[4], history=[(q[0], a1["text"]), (q[2], a2["text"])])
    if ctx.solo:
        return
    allr = (a1, a2, b, c, a3)
    ctx.check(f"api-cached-tokens-reported-{n}", all(r["cached_tokens"] is not None for r in allr), f"cached_tokens: {[r['cached_tokens'] for r in allr]}")
    ctx.check(f"prefix-is-long-enough-{n}", (b["prompt_tokens"] or 0) >= SHARED_HEAD_MIN, f"prompt_tokens {b['prompt_tokens']} (the 1,024-token shared-head threshold of PR 1327)")
    ctx.check(f"same-conversation-continuation-{n}", (a2["cached_tokens"] or 0) >= SHARED_HEAD_MIN, f"continuation cached {a2['cached_tokens']} of {a2['prompt_tokens']}")
    ctx.check(f"cross-conversation-shared-prefix-{n}", all((r["cached_tokens"] or 0) >= SHARED_HEAD_MIN for r in (b, c)),
              f"new chats cached {b['cached_tokens']} and {c['cached_tokens']} of {b['prompt_tokens']} (shared head about {n} tokens)")
    ctx.notes[f"parked_restoration_{n}"] = {"idle_s": PARK_IDLE_S, "cached_tokens": a3["cached_tokens"], "prompt_tokens": a3["prompt_tokens"], "previous_conversation_prompt_tokens": a2["prompt_tokens"],
                                            "reading": "recorded, not asserted (issue 1402: a parked conversation is adopted only when it is a strict prefix of the new prompt; the engine parks idle slots after 15 s)"}
def prefix_reuse_4k(ctx):
    prefix_reuse(ctx, 4096)
def prefix_reuse_8k(ctx):
    prefix_reuse(ctx, 8192)
SCENARIOS = {
    "seq-long-then-short": (seq_long_then_short, "long context then short, same slot, each compared to a fresh-server run"),
    "seq-short-then-long": (seq_short_then_long, "short then long, differing lengths, same slot"),
    "spec-rejection": (spec_rejection, "speculative rejection (natural, or forced by --spec-corrupt on the server): output equals non-speculative greedy"),
    "eos": (eos, "EOS inside a speculative window and a --max-new cut"),
    "prefix-reuse-4k": (prefix_reuse_4k, "S1-11 retest: identical 4K system prefix, different questions; continuation, cross-conversation, parked restoration, API cached_tokens kept apart"),
    "prefix-reuse-8k": (prefix_reuse_8k, "S1-11 retest: identical 8K system prefix, different questions; same four quantities"),
    "cache-reuse": (cache_reuse, "shared system prompt in a new chat, then a continuation turn; cached token count read from the server"),
    "cancel-slot-reuse": (cancel_slot_reuse, "cancel mid-prefill and mid-decode by disconnect, then reuse the slot"),
    "long-retrieval": (long_retrieval, "needle at 8K and 32K after another session ran"),
    "six-sessions": (six_sessions, "six simultaneous sessions, each compared to its solo run"),
    "verify-rows-gt8": (verify_rows_gt8, "4 sessions x width 4 (16 rows), 6 sessions, and the 8-row boundary"),
    "ple-reused-slot": (ple_reused_slot, "PR 1349: slot reused by a batched prefill after a solo decode"),
    "ghostwire-mixed-residency": (ghostwire_mixed_residency, "patch 0005 with CPU expert rows present (reduced expert cache)"),
}
