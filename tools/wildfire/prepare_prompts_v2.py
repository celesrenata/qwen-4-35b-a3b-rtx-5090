#!/usr/bin/env python3
"""WILDFIRE prompt set v2 (CPU). tools/firstlight/prepare_prompts.py (v1) is untouched and its FIRST LIGHT ids stay the reference.
Four workloads that look like the real uses, each padded by realistic, non-repeating content to a context length:
  coding      a Python repository (modules, functions, docstrings, tests) and a request to add a feature with tests
  reasoning   a long set of dated facts about a small organisation and a multi-step question over them
  structured  a pile of support-ticket records and a request for one JSON object that follows a given schema
  tool_call   a toolset of several functions, earlier tool results as history, and a request that needs two tool calls
Token ids come from the checkpoint's authoritative encoder (`encoding_qwen4.py`) and the pack's own tokenizer, as in v1.
`ctx` is the engine's --max-context. The prompt is built to `ctx - reserve(ctx)` tokens so that up to reserve(ctx) tokens can be generated.
The blocks are numbered and vary in content so the text is not one repeated sentence (a repeated filler would hand the prompt-lookup
drafter an artificial 100 % acceptance); real text still repeats names and phrases, as it does in practice.
    prepare_prompts_v2.py --pack PACK --checkpoint DIR --tools third_party/basalt/tools --out results/wildfire/prompts_v2.json --ids results/wildfire/ids
"""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
import prepare_prompts as v1  # noqa: E402  (load_encoder, pack_tokenizer)

CONTEXTS = {"1K": 1024, "8K": 8192, "16K": 16384, "32K": 32768, "128K": 131072, "256K": 262144}
RESERVE = 512


def reserve(ctx: int) -> int:
    return min(RESERVE, ctx // 4)       # 256 at 1K: the tool definitions alone take about 400 tokens


# which (workload, context) pairs exist: coding at every length, the others up to 32K (the long ids files are the large part of the repository)
MATRIX = {"coding": tuple(CONTEXTS), "reasoning": ("1K", "8K", "16K", "32K"), "structured": ("1K", "8K", "16K", "32K"),
          "tool_call": ("1K", "8K", "16K", "32K")}
NAMES = ["orders", "billing", "inventory", "shipping", "auth", "search", "reports", "scheduler", "metrics", "notify", "ledger", "catalog"]
VERBS = ["normalize", "validate", "merge", "split", "rank", "index", "export", "retry", "audit", "reconcile", "summarize", "compact"]
PEOPLE = ["Ada", "Boris", "Chen", "Dalia", "Emeka", "Farah", "Goran", "Hana", "Ivo", "Jun", "Kofi", "Lena"]
TEAMS = ["platform", "payments", "growth", "data", "mobile", "security"]
TOOLS = [("get_weather", "Current weather for a city", {"city": "string"}), ("search_flights", "Search flights between two airports on a date", {"origin": "string", "destination": "string", "date": "string"}),
         ("get_stock_price", "Latest price of a ticker symbol", {"ticker": "string"}), ("convert_currency", "Convert an amount between currencies", {"amount": "number", "from": "string", "to": "string"}),
         ("create_event", "Create a calendar event", {"title": "string", "start": "string", "minutes": "integer"})]


def code_block(i: int) -> str:
    n, v = NAMES[i % len(NAMES)], VERBS[(i * 5 + 1) % len(VERBS)]
    return (f"# file: src/{n}/{v}_{i}.py\n\"\"\"{v.capitalize()} helper {i} of the {n} service: keeps the {n} records consistent after a batch of {i % 7 + 2} updates.\"\"\"\n"
            f"from dataclasses import dataclass\n\n\n@dataclass\nclass {n.capitalize()}Row{i}:\n    key: str\n    amount: int\n    version: int = {i % 5}\n\n\n"
            f"def {v}_{n}_{i}(rows: list[{n.capitalize()}Row{i}], limit: int = {16 + i % 48}) -> list[{n.capitalize()}Row{i}]:\n"
            f"    \"\"\"Return at most `limit` rows after {v}; rows with a negative amount are dropped and ties keep their order.\"\"\"\n"
            f"    kept = [r for r in rows if r.amount >= {i % 3}]\n    kept.sort(key=lambda r: (-r.amount, r.key))\n    return kept[:limit]\n\n\n"
            f"def test_{v}_{n}_{i}():\n    rows = [{n.capitalize()}Row{i}('a', {i % 9}), {n.capitalize()}Row{i}('b', {i % 9 + 1})]\n    assert {v}_{n}_{i}(rows, 1)[0].key == 'b'\n\n")


def fact_block(i: int) -> str:
    a, b = PEOPLE[i % len(PEOPLE)], PEOPLE[(i * 7 + 3) % len(PEOPLE)]
    t = TEAMS[(i * 5) % len(TEAMS)]
    return (f"Record {i}: on day {100 + i} {a} joined the {t} team, which had {3 + i % 9} people, and was asked to hand over project P{i % 23} to {b}. "
            f"The handover took {2 + i % 6} days and cost {1000 + (i * 37) % 900} units of budget. {b} reported the status as "
            f"{['green', 'amber', 'red'][i % 3]} on day {104 + i}.\n")


def ticket_block(i: int) -> str:
    p = PEOPLE[i % len(PEOPLE)]
    return (f"TICKET-{1000 + i} | opened by {p} | team {TEAMS[i % len(TEAMS)]} | priority {['low', 'medium', 'high', 'urgent'][i % 4]} | "
            f"summary: {VERBS[i % len(VERBS)]} step fails for account {7000 + (i * 13) % 997} after {1 + i % 5} retries; customer waited {10 + (i * 7) % 240} minutes; "
            f"refund {'issued' if i % 3 == 0 else 'not needed'}.\n")


def history_block(i: int) -> list[dict]:
    t = TOOLS[i % len(TOOLS)]
    return [{"role": "user", "content": f"Request {i}: please use {t[0]} for item {i}."},
            {"role": "assistant", "content": f"Calling {t[0]} for item {i}."},
            {"role": "user", "content": f"Tool result for item {i}: ok, value {100 + (i * 17) % 899}, source {NAMES[i % len(NAMES)]}."}]


def build_messages(workload: str, n: int):
    """The conversation for `n` padding blocks and the tools argument."""
    if workload == "coding":
        body = "".join(code_block(i) for i in range(n))
        return [{"role": "system", "content": "You are a careful senior engineer. Reply with code and a short explanation."},
                {"role": "user", "content": body + "Add a function `dedupe_orders(rows)` to the orders module that removes rows with the same key, keeps the highest version and "
                 "returns them sorted by key. Write the function and three pytest tests."}], None
    if workload == "reasoning":
        body = "".join(fact_block(i) for i in range(n))
        return [{"role": "user", "content": body + "Using only the records above: which person was handed the most projects in total, how many days of handover did their "
                 "projects take altogether, and what was the budget cost? Think step by step, then give the three numbers."}], None
    if workload == "structured":
        body = "".join(ticket_block(i) for i in range(n))
        return [{"role": "system", "content": "Reply with a single JSON object and nothing else."},
                {"role": "user", "content": body + 'Return {"urgent_tickets": [ids], "teams": {team: count}, "refunds_issued": count, "longest_wait_minutes": number} for the tickets above.'}], None
    if workload == "tool_call":
        msgs = [m for i in range(n) for m in history_block(i)]
        msgs.append({"role": "user", "content": "What is the weather in Paris right now, and what does a flight from CDG to JFK cost on 2026-03-01? Use the tools."})
        tools = [{"type": "function", "function": {"name": nm, "description": d, "parameters": {"type": "object", "properties": {k: {"type": t} for k, t in props.items()},
                                                                                                   "required": list(props)}}} for nm, d, props in TOOLS]
        return msgs, tools
    raise ValueError(workload)


def render(enc, workload: str, n: int):
    msgs, tools = build_messages(workload, n)
    return enc.render_tokens(msgs, tools, add_generation_prompt=True)


def fit_blocks(enc, workload: str, target: int, max_iter: int = 8):
    """Smallest padding that reaches [target - tol, target] tokens, by proportional steps (a few tokenizer calls even at 256K)."""
    tol = max(32, target // 200)
    n = max(1, target // 150)
    best = None
    for _ in range(max_iter):
        ids = render(enc, workload, n)
        if len(ids) <= target and (best is None or len(ids) > len(best[1])):
            best = (n, ids)
        if target - tol <= len(ids) <= target:
            return n, ids
        n = max(1, int(n * (target - 20) / max(1, len(ids))))
    if best is None:
        raise RuntimeError(f"{workload}: no padding length fits {target} tokens")
    while True:                                  # one block at a time while the next still fits
        ids = render(enc, workload, best[0] + 1)
        if len(ids) > target:
            return best
        best = (best[0] + 1, ids)


def build(pack, checkpoint, tools_dir, only: set[str] | None = None) -> tuple[dict, dict]:
    tok, meta = v1.pack_tokenizer(pack, tools_dir)
    enc_mod = v1.load_encoder(checkpoint)

    class Seg:
        def tokenize_segment(self, text, allow_special=False):
            return tok.encode(text, parse_special=allow_special)

    enc = enc_mod.Qwen4ChatEncoder(Seg())
    index, ids_out = {}, {}
    for workload, labels in MATRIX.items():
        for label in labels:
            name = f"{workload}_{label}"
            if only and name not in only:
                continue
            target = CONTEXTS[label] - reserve(CONTEXTS[label])
            n, ids = fit_blocks(enc, workload, target)
            ids_out[name] = ids
            index[name] = {"workload": workload, "context_label": label, "max_context": CONTEXTS[label], "target_tokens": target, "n_tokens": len(ids),
                           "padding_blocks": n, "sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest()}
    return {"pack_name": meta["name"], "encoder": "checkpoint encoding_qwen4.py (as prompts.json)", "reserve_tokens": {k: reserve(v) for k, v in CONTEXTS.items()}, "prompts": index}, ids_out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--tools", default=str(ROOT / "third_party" / "basalt" / "tools"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--ids", required=True)
    ap.add_argument("--only", nargs="*")
    a = ap.parse_args()
    meta, ids = build(pathlib.Path(a.pack), pathlib.Path(a.checkpoint), pathlib.Path(a.tools), set(a.only) if a.only else None)
    d = pathlib.Path(a.ids)
    d.mkdir(parents=True, exist_ok=True)
    for k, v in ids.items():
        (d / f"{k}.txt").write_text(",".join(map(str, v)) + "\n")
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(meta, indent=1, sort_keys=True) + "\n")
    for k, v in meta["prompts"].items():
        print(k, v["n_tokens"], "of", v["target_tokens"])
