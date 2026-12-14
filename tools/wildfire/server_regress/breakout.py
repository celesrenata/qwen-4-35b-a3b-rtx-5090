"""FOXFIRE BREAKOUT additions to the server_regress harness, kept out of client.py and scenarios.py: those files are bound inputs of earlier frozen plans and stay unchanged.
ChatClient adds the /v1/chat/completions request; prefix_reuse_4k/8k are the S1-11 retest scenarios (PR 1327, issue 1402); SCENARIOS is the base table plus these two.
Only runner_breakout.py (tools/wildfire/server_regress_breakout.py) uses this table."""
from __future__ import annotations
import http.client
import json
import time
from .client import Client, Reply
from .compare import record, request_key
from .scenarios import SCENARIOS as BASE_SCENARIOS
class ChatClient(Client):
    def chat(self, messages: list[dict], max_tokens: int, effort: str = "none", seed: int = 1) -> Reply:
        """/v1/chat/completions (non-streaming), temperature 0, fixed reasoning_effort: the path whose encoder puts the effort instruction in its own system turn (PR 1327)."""
        t0 = time.time()
        rep = Reply(status=0)
        c = self._conn()
        try:
            body = {"messages": messages, "max_tokens": max_tokens, "temperature": 0, "seed": seed, "stream": False, "reasoning_effort": effort}
            c.request("POST", "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
            r = c.getresponse()
            rep.status = r.status
            if r.status != 200:
                rep.error = r.read()[:300].decode(errors="replace")
            else:
                d = json.loads(r.read())
                ch = d["choices"][0]
                rep.text = (ch.get("message") or {}).get("content") or ""
                self._fill(rep, ch, d.get("usage"))
        except (OSError, ValueError, KeyError, http.client.HTTPException) as e:
            rep.error = repr(e)[:300]
        finally:
            c.close()
        rep.elapsed_s = round(time.time() - t0, 3)
        return rep
def chat_req(ctx, name, system, user, history=(), max_tokens=None) -> dict:
    """One chat request (system + earlier (user, assistant) turns + user), fixed reasoning_effort none; recorded like Ctx.req."""
    mt = max_tokens or ctx.max_tokens
    msgs = [{"role": "system", "content": system}]
    for u, a in history:
        msgs += [{"role": "user", "content": u}, {"role": "assistant", "content": a}]
    msgs.append({"role": "user", "content": user})
    key_text = json.dumps(msgs, sort_keys=True)
    key = request_key(key_text, mt)
    if ctx.solo and key in ctx.seen:
        rec = dict(ctx.seen[key], name=name)
        ctx.records.append(rec)
        return rec
    rep = ctx.client.chat(msgs, mt)
    rec = record(name, key_text, mt, rep.as_dict(), {"api": "chat", "reasoning_effort": "none"})
    with ctx._lock:
        ctx.records.append(rec)
        if ctx.solo:
            ctx.seen[key] = rec
    return rec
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
    a1 = chat_req(ctx, f"a-turn1-{n}", sysmsg, q[0])
    a2 = chat_req(ctx, f"a-turn2-continuation-{n}", sysmsg, q[2], history=[(q[0], a1["text"])])
    b = chat_req(ctx, f"b-new-chat-same-prefix-{n}", sysmsg, q[1])
    c = chat_req(ctx, f"c-new-chat-same-prefix-{n}", sysmsg, q[3])
    if not ctx.solo:
        time.sleep(PARK_IDLE_S)
    a3 = chat_req(ctx, f"a-turn3-after-idle-{n}", sysmsg, q[4], history=[(q[0], a1["text"]), (q[2], a2["text"])])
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
SCENARIOS = dict(BASE_SCENARIOS)
SCENARIOS.update({
    "prefix-reuse-4k": (prefix_reuse_4k, "S1-11 retest: identical 4K system prefix, different questions; continuation, cross-conversation, parked restoration, API cached_tokens kept apart"),
    "prefix-reuse-8k": (prefix_reuse_8k, "S1-11 retest: identical 8K system prefix, different questions; same four quantities"),
})
