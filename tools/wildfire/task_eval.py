#!/usr/bin/env python3
"""Deterministic task-quality checks for prefill-chunk qualification (OVERDRIVE phase 2 FEAT-005). CPU validators; no model, no GPU.
Token identity between two runs is DIAGNOSTIC only (c4096 changed greedy tokens at token 5-8 on held-out prompts, yet identity is not quality);
what is graded here is whether the generated text does the task:
  structured   the text holds one JSON object that matches a small schema (types, required keys, enums)
  tool_call    the text holds one tool call {"name", "arguments"} naming an offered tool, with exactly the offered argument names and types and the expected values
  coding       the text holds a Python function; it runs in a subprocess (python -I, CPU/memory/time limits) against fixed test cases
  retrieval    a needle fact placed at a fixed depth in a deterministic haystack is reported exactly
  task_eval.py prompts [--out F]                         the task list with chat messages (retrieval haystacks are built from the seed)
  task_eval.py grade OUTPUTS.json [--out F] [--diag-ids A.json B.json]   outputs: {task_id: text}; exit 0 when graded (pass rates are reported, never a gate here)
  task_eval.py run --base-url URL --out DIR [--tasks ids] [--concurrent-decode N] [-- SERVER_COMMAND]   (with a command the server is a child: started,
                                                       waited for /health, stopped with SIGINT at the end, as server_regress.py does)  POST /v1/chat/completions (temperature 0), grade, and optionally
                                                       measure the inter-token gaps of N background streaming decodes while the tasks are prefilled (P50/P95/P99)
Every checker is a pure function of (text, task); tests/wildfire/test_task_eval.py runs them on canned good and bad outputs."""
from __future__ import annotations
import argparse
import http.client
import json
import math
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
import urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

CODE_TIMEOUT_S = 10
MAX_NEW = {"structured": 256, "tool_call": 192, "coding": 512, "retrieval": 64}
# ---------------------------------------------------------------- extraction
_FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_+-]*)[ \t]*\n(.*?)```", re.S)
def strip_think(text: str) -> str:
    """Drop a leading <think>...</think> block (an unterminated one leaves nothing to grade)."""
    if "</think>" in text:
        return text.split("</think>", 1)[1]
    return "" if text.lstrip().startswith("<think>") else text
def first_json_object(text: str):
    """(object, error): the first JSON object in the text, scanning every '{' (code fences and prose around it are ignored)."""
    dec = json.JSONDecoder()
    err = "no JSON object found"
    for m in re.finditer(r"\{", text):
        try:
            obj, _ = dec.raw_decode(text[m.start():])
        except ValueError as e:
            err = f"invalid JSON: {e}"
            continue
        if isinstance(obj, dict):
            return obj, None
    return None, err
def code_block(text: str) -> str:
    """The first python (or unlabelled) fenced block; the whole text when it has no fence."""
    for lang, body in _FENCE.findall(text):
        if lang.lower() in ("", "python", "py", "python3"):
            return body
    return text
# ---------------------------------------------------------------- structured output
def _type_ok(value, spec) -> bool:
    if isinstance(spec, dict):
        if "enum" in spec:
            return value in spec["enum"]
        if spec.get("type") == "list":
            return isinstance(value, list) and all(_type_ok(v, spec["items"]) for v in value) and spec.get("min", 0) <= len(value) <= spec.get("max", 10 ** 9)
        if spec.get("type") == "object":
            return isinstance(value, dict) and not _schema_errors(value, spec["schema"])
        if spec.get("type") == "int" and "min" in spec:
            return _type_ok(value, "int") and spec["min"] <= value <= spec.get("max", 10 ** 18)
        return False
    if spec == "str":
        return isinstance(value, str) and bool(value.strip())
    if spec == "int":
        return isinstance(value, int) and not isinstance(value, bool)
    if spec == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if spec == "bool":
        return isinstance(value, bool)
    return False
def _schema_errors(obj: dict, schema: dict) -> list[str]:
    errs = [f"missing key {k!r}" for k in schema if k not in obj]
    errs += [f"unexpected key {k!r}" for k in obj if k not in schema]
    errs += [f"key {k!r} fails {schema[k]!r}" for k in schema if k in obj and not _type_ok(obj[k], schema[k])]
    return errs
def check_structured(text: str, task: dict) -> dict:
    obj, err = first_json_object(strip_think(text))
    if obj is None:
        return {"valid_json": False, "pass": False, "errors": [err]}
    errs = _schema_errors(obj, task["schema"])
    for k, v in task.get("expect", {}).items():
        if obj.get(k) != v:
            errs.append(f"key {k!r} is {obj.get(k)!r}, expected {v!r}")
    return {"valid_json": True, "pass": not errs, "errors": errs}
# ---------------------------------------------------------------- tool calls
def parse_tool_call(text: str):
    """(name, arguments, error) from {"name", "arguments"} (also {"tool"/"function"...} wrapped in <tool_call> tags or fences)."""
    obj, err = first_json_object(strip_think(text))
    if obj is None:
        return None, None, err
    if isinstance(obj.get("function"), dict):
        obj = obj["function"]
    name, args = obj.get("name"), obj.get("arguments", obj.get("parameters"))
    if isinstance(args, str):
        try:
            args = json.loads(args)
        except ValueError:
            return name, None, "arguments is a string that is not JSON"
    if not isinstance(name, str) or not isinstance(args, dict):
        return None, None, "needs a string name and an object arguments"
    return name, args, None
def check_tool_call(text: str, task: dict) -> dict:
    name, args, err = parse_tool_call(text)
    if err:
        return {"valid_json": False, "pass": False, "errors": [err]}
    tools = {t["name"]: t for t in task["tools"]}
    errs = []
    if name not in tools:
        return {"valid_json": True, "pass": False, "errors": [f"tool {name!r} is not offered ({sorted(tools)})"]}
    if name != task["expect_name"]:
        errs.append(f"tool {name!r}, expected {task['expect_name']!r}")
    tool = tools[name]
    errs += [f"missing argument {k!r}" for k in tool["required"] if k not in args]
    errs += [f"unexpected argument {k!r}" for k in args if k not in tool["params"]]
    errs += [f"argument {k!r} fails {tool['params'][k]!r}" for k in args if k in tool["params"] and not _type_ok(args[k], tool["params"][k])]
    for k, v in task["expect_args"].items():
        if args.get(k) != v:
            errs.append(f"argument {k!r} is {args.get(k)!r}, expected {v!r}")
    return {"valid_json": True, "pass": not errs, "errors": errs, "tool": name}
# ---------------------------------------------------------------- coding
_HARNESS = r"""
import json, sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_CPU, (%d, %d)); resource.setrlimit(resource.RLIMIT_AS, (1 << 29, 1 << 29))
except Exception:
    pass
spec = json.loads(sys.stdin.read())
ns = {"__name__": "candidate"}
try:
    exec(compile(spec["code"], "candidate.py", "exec"), ns)
    fn = ns[spec["entry"]]
except BaseException as e:
    print(json.dumps({"load_error": type(e).__name__ + ": " + str(e)[:200]})); sys.exit(0)
res = []
for args, want in spec["cases"]:
    try:
        got = fn(*args)
        res.append(got == want or (isinstance(want, list) and isinstance(got, tuple) and list(got) == want))
    except BaseException as e:
        res.append(False)
print(json.dumps({"results": res}))
""" % (CODE_TIMEOUT_S, CODE_TIMEOUT_S + 1)
def check_coding(text: str, task: dict) -> dict:
    code = code_block(strip_think(text))
    if f"def {task['entry']}" not in code:
        return {"pass": False, "errors": [f"no definition of {task['entry']}"], "cases_passed": 0, "cases": len(task["cases"])}
    payload = json.dumps({"code": code, "entry": task["entry"], "cases": task["cases"]})
    try:
        r = subprocess.run([sys.executable, "-I", "-c", _HARNESS], input=payload, capture_output=True, text=True, timeout=CODE_TIMEOUT_S + 5, cwd="/")
    except subprocess.TimeoutExpired:
        return {"pass": False, "errors": ["timeout"], "cases_passed": 0, "cases": len(task["cases"])}
    try:
        out = json.loads(r.stdout.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return {"pass": False, "errors": [f"harness exit {r.returncode}: {r.stderr.strip()[-200:]}"], "cases_passed": 0, "cases": len(task["cases"])}
    if "load_error" in out:
        return {"pass": False, "errors": [out["load_error"]], "cases_passed": 0, "cases": len(task["cases"])}
    ok = sum(1 for x in out["results"] if x)
    return {"pass": ok == len(task["cases"]), "errors": [] if ok == len(task["cases"]) else [f"{len(task['cases']) - ok} case(s) failed"], "cases_passed": ok, "cases": len(task["cases"])}
# ---------------------------------------------------------------- retrieval
_WORDS = ("amber", "basin", "canyon", "delta", "ember", "fjord", "glacier", "harbor", "island", "jungle", "kettle", "lagoon", "meadow", "narrows", "orchard", "prairie")
def _lcg(seed: int):
    s = seed & 0x7FFFFFFF
    while True:
        s = (1103515245 * s + 12345) & 0x7FFFFFFF
        yield s >> 8
def haystack(approx_tokens: int, depth: float, needle: str, seed: int, sentences: int | None = None) -> str:
    """Deterministic filler sentences with the needle sentence inserted at `depth` (0..1) of the sentence list. v1 assumed about 12 tokens a sentence
    (`approx_tokens // 12` sentences); the real encoder gives about 24, so v1's "32K" prompts are 64.8K tokens. `sentences` (the v2 tasks) is the count fitted with the
    authoritative encoder (fit_sentences); the filler of the first n sentences is the same for any n with one seed."""
    n = sentences if sentences is not None else max(1, approx_tokens // 12)
    g = _lcg(seed)
    sents = [f"Note {i}: the {_WORDS[next(g) % 16]} {_WORDS[next(g) % 16]} log recorded {next(g) % 900 + 100} readings near the {_WORDS[next(g) % 16]} station." for i in range(n)]
    sents.insert(min(n, int(n * depth)), needle)
    return "\n".join(sents)
def check_retrieval(text: str, task: dict) -> dict:
    ans = strip_think(text)
    found = re.findall(r"(?<![A-Za-z0-9])" + re.escape(task["answer"]) + r"(?![A-Za-z0-9])", ans)
    wrong = [d for d in re.findall(r"(?<![A-Za-z0-9-])[A-Z]{2}-\d{4}(?![A-Za-z0-9])", ans) if d != task["answer"]]
    return {"pass": bool(found) and not wrong, "errors": ([] if found else ["needle value not reported"]) + ([f"other codes reported: {wrong}"] if wrong else [])}
# ---------------------------------------------------------------- task definitions
def _tool(name, params, required=None, doc=""):
    return {"name": name, "params": params, "required": required if required is not None else list(params), "doc": doc}
TOOLS = {
    "weather": _tool("get_weather", {"city": "str", "unit": {"enum": ["celsius", "fahrenheit"]}}, ["city"], "Current weather for a city."),
    "stock": _tool("get_stock_price", {"ticker": "str"}, doc="Latest price for a stock ticker."),
    "event": _tool("create_event", {"title": "str", "date": "str", "attendees": {"type": "list", "items": "str", "min": 1}}, doc="Create a calendar event; date is YYYY-MM-DD."),
    "search": _tool("search_docs", {"query": "str", "limit": {"type": "int", "min": 1, "max": 50}}, ["query"], "Search the documentation."),
}
STRUCTURED = [
    {"id": "st-person", "kind": "structured", "prompt": "Extract the data from this text as one JSON object with exactly the keys name (string), age (integer), city (string), married (boolean). Reply with only the JSON.\n\nText: Marta Kowalski, 41, lives in Gdansk and has been married for ten years.",
     "schema": {"name": "str", "age": "int", "city": "str", "married": "bool"}, "expect": {"name": "Marta Kowalski", "age": 41, "city": "Gdansk", "married": True}},
    {"id": "st-invoice", "kind": "structured", "prompt": "Turn this invoice into one JSON object with exactly the keys invoice_id (string), total (number), currency (string), items (list of 1 to 5 strings). Reply with only the JSON.\n\nInvoice INV-2041: a keyboard, a monitor stand and a USB hub, 187.50 EUR in total.",
     "schema": {"invoice_id": "str", "total": "number", "currency": "str", "items": {"type": "list", "items": "str", "min": 1, "max": 5}}, "expect": {"invoice_id": "INV-2041", "total": 187.5, "currency": "EUR"}},
    {"id": "st-ticket", "kind": "structured", "prompt": "Classify this support message. Reply with only one JSON object with exactly the keys severity (one of \"low\", \"medium\", \"high\"), category (one of \"billing\", \"bug\", \"feature\"), needs_human (boolean).\n\nMessage: The checkout page crashes every time I pay and I lose my cart. This is the third day.",
     "schema": {"severity": {"enum": ["low", "medium", "high"]}, "category": {"enum": ["billing", "bug", "feature"]}, "needs_human": "bool"}, "expect": {"category": "bug"}},
]
def _tool_task(tid, prompt, tool_keys, name, args):
    return {"id": tid, "kind": "tool_call", "prompt": prompt, "tools": [TOOLS[k] for k in tool_keys], "expect_name": name, "expect_args": args}
TOOL_CALLS = [
    _tool_task("tc-weather", "What is the weather in Oslo right now? Use celsius.", ("weather", "stock", "search"), "get_weather", {"city": "Oslo", "unit": "celsius"}),
    _tool_task("tc-stock", "What is the latest price of the stock with ticker NVDA?", ("stock", "weather", "event"), "get_stock_price", {"ticker": "NVDA"}),
    _tool_task("tc-event", "Schedule an event called Design review on 2027-03-14 with Ana and Bo.", ("event", "search", "weather"), "create_event", {"title": "Design review", "date": "2027-03-14", "attendees": ["Ana", "Bo"]}),
]
CODING = [
    {"id": "co-fizz", "kind": "coding", "entry": "fizzbuzz", "prompt": "Write a Python function fizzbuzz(n) that returns a list of strings for 1..n: 'Fizz' for multiples of 3, 'Buzz' for multiples of 5, 'FizzBuzz' for both, otherwise the number as a string. Reply with only the code in one python block.",
     "cases": [[[5], ["1", "2", "Fizz", "4", "Buzz"]], [[15], ["1", "2", "Fizz", "4", "Buzz", "Fizz", "7", "8", "Fizz", "Buzz", "11", "Fizz", "13", "14", "FizzBuzz"]], [[0], []]]},
    {"id": "co-merge", "kind": "coding", "entry": "merge_intervals", "prompt": "Write a Python function merge_intervals(intervals) that takes a list of [start, end] pairs and returns the merged, sorted list of [start, end] lists (touching intervals such as [1,2] and [2,3] merge). Reply with only the code in one python block.",
     "cases": [[[[[1, 3], [2, 6], [8, 10], [15, 18]]], [[1, 6], [8, 10], [15, 18]]], [[[[1, 2], [2, 3]]], [[1, 3]]], [[[]], []], [[[[5, 7], [1, 2]]], [[1, 2], [5, 7]]]]},
    {"id": "co-roman", "kind": "coding", "entry": "to_roman", "prompt": "Write a Python function to_roman(n) that converts an integer from 1 to 3999 to a Roman numeral string. Reply with only the code in one python block.",
     "cases": [[[4], "IV"], [[9], "IX"], [[58], "LVIII"], [[1994], "MCMXCIV"], [[3999], "MMMCMXCIX"]]},
    {"id": "co-wordfreq", "kind": "coding", "entry": "top_words", "prompt": "Write a Python function top_words(text, k) that returns the k most frequent lowercase words (letters only, split on anything else) as a list of [word, count] lists, ordered by count descending then word ascending. Reply with only the code in one python block.",
     "cases": [[["the cat and the hat and the bat", 2], [["the", 3], ["and", 2]]], [["A a b! B? c", 3], [["a", 2], ["b", 2], ["c", 1]]], [["", 3], []]]},
]
RETRIEVAL_SPECS = [("rt-8k-d25", 8192, 0.25, 1), ("rt-8k-d75", 8192, 0.75, 2), ("rt-32k-d25", 32768, 0.25, 3), ("rt-32k-d75", 32768, 0.75, 4)]
def retrieval_tasks() -> list[dict]:
    out = []
    for tid, toks, depth, seed in RETRIEVAL_SPECS:
        station = _WORDS[seed % 16].capitalize() + f"-{seed + 6}"
        code = f"{'QRSTV'[seed % 5]}{'XYZWK'[seed % 5]}-{(seed * 7919) % 9000 + 1000}"
        needle = f"The vault code for station {station} is {code}."
        out.append({"id": tid, "kind": "retrieval", "approx_prompt_tokens": toks, "depth": depth, "seed": seed, "answer": code,
                    "haystack_sha256_input": f"{toks}:{depth}:{seed}", "needle": needle, "station": station})
    return out
# FOXFIRE v2 retrieval: the same needles, answers and depths as v1 (seed, depth), with the haystack fitted so the label is the true encoded prompt size:
# (id, label tokens, depth, seed, sentences); sentences = fit_sentences(authoritative encoder count, label - MAX_NEW["retrieval"] - CTX_SLACK 8) for that seed and depth.
# tests/wildfire/test_task_eval.py re-derives the counts with the encoder; tools/wildfire/preflight.py checks every request of every cell that uses them.
RETRIEVAL_SPECS_V2 = [("rt-8k-d25-v2", 8192, 0.25, 1, 352), ("rt-8k-d75-v2", 8192, 0.75, 2, 354), ("rt-32k-d25-v2", 32768, 0.25, 3, 1399), ("rt-32k-d75-v2", 32768, 0.75, 4, 1398)]
RETRIEVAL_V2_RESERVE = 64 + 8          # MAX_NEW["retrieval"] + CTX_SLACK: the prompt leaves room for the answer and the server's reserve inside the label
# ASCENSION E2 (v3): 128K retrieval, fitted with the actual Qwen4 encoder to the FULL generation headroom of a request, not only max_new and CTX_SLACK:
# reserve = MAX_NEW["retrieval"] 64 + CTX_SLACK 8 + thinking budget 240 + wrap-up 16 + EOS 1 = 329 tokens (preflight.CONTEXT_HEADROOM). New needles (seeds 5 and 6, distinct from v1/v2 seeds 1 to 4).
# tests/wildfire/test_preflight_task_cells.py re-derives the counts with the encoder; the prompts are 130,732 and 130,720 tokens at the label 131,072.
RETRIEVAL_SPECS_V3 = [("rt-128k-d25-v3", 131072, 0.25, 5, 5463), ("rt-128k-d75-v3", 131072, 0.75, 6, 5462)]
RETRIEVAL_V3_RESERVE = 64 + 8 + 240 + 16 + 1
def _retrieval_task(tid, toks, depth, seed, sentences=None):
    station = _WORDS[seed % 16].capitalize() + f"-{seed + 6}"
    code = f"{'QRSTV'[seed % 5]}{'XYZWK'[seed % 5]}-{(seed * 7919) % 9000 + 1000}"
    needle = f"The vault code for station {station} is {code}."
    t = {"id": tid, "kind": "retrieval", "approx_prompt_tokens": toks, "depth": depth, "seed": seed, "answer": code,
         "haystack_sha256_input": f"{toks}:{depth}:{seed}" + (f":{sentences}" if sentences is not None else ""), "needle": needle, "station": station}
    if sentences is not None:
        t["sentences"] = sentences
        t["label_tokens"] = toks
    return t
def retrieval_tasks_v2() -> list[dict]:
    return [_retrieval_task(*spec) for spec in RETRIEVAL_SPECS_V2]
def retrieval_tasks_v3() -> list[dict]:
    return [_retrieval_task(*spec) for spec in RETRIEVAL_SPECS_V3]
def fit_sentences(count, tid: str, toks: int, depth: float, seed: int, reserve: int = RETRIEVAL_V2_RESERVE) -> tuple[int, int]:
    """(sentences, prompt tokens): the largest haystack whose rendered chat prompt (count(messages) with the authoritative encoder) is at most toks - reserve."""
    target = toks - reserve
    def n_tok(n):
        return count(messages(_retrieval_task(tid, toks, depth, seed, n)))
    lo, hi = 1, max(2, target // 8)
    while n_tok(hi) <= target:
        hi *= 2
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if n_tok(mid) <= target:
            lo = mid
        else:
            hi = mid - 1
    return lo, n_tok(lo)
def all_tasks() -> list[dict]:
    """The 14 graded tasks of FIREBREAK (F-06's agent mix and F-07b are defined over exactly these; never extended)."""
    return STRUCTURED + TOOL_CALLS + CODING + retrieval_tasks()
def task_by_id(tid: str) -> dict | None:
    """Any task: v1, the corrected v2 retrieval tasks, or the v3 128K retrieval tasks."""
    return next((t for t in all_tasks() + retrieval_tasks_v2() + retrieval_tasks_v3() if t["id"] == tid), None)
def messages(task: dict) -> list[dict]:
    if task["kind"] == "retrieval":
        body = haystack(task["approx_prompt_tokens"], task["depth"], task["needle"], task["seed"], task.get("sentences"))
        q = f"Answer with only the code.\n\n{body}\n\nQuestion: what is the vault code for station {task['station']}?"
        return [{"role": "user", "content": q}]
    if task["kind"] == "tool_call":
        spec = "\n".join(f"- {t['name']}({', '.join(t['params'])}): {t['doc']} Required: {', '.join(t['required'])}. Types: {json.dumps(t['params'])}" for t in task["tools"])
        sysmsg = ("You can call exactly one tool. Reply with only one JSON object {\"name\": <tool name>, \"arguments\": {...}} and nothing else.\nTools:\n" + spec)
        return [{"role": "system", "content": sysmsg}, {"role": "user", "content": task["prompt"]}]
    return [{"role": "user", "content": task["prompt"]}]
CHECKERS = {"structured": check_structured, "tool_call": check_tool_call, "coding": check_coding, "retrieval": check_retrieval}
def grade(outputs: dict, tasks: list[dict] | None = None) -> dict:
    """Per task result plus pass rates by kind. A missing output is a failed task (reported as missing, never skipped)."""
    tasks = tasks or all_tasks()
    per, kinds = {}, {}
    for t in tasks:
        text = outputs.get(t["id"])
        r = {"pass": False, "errors": ["missing output"]} if text is None else CHECKERS[t["kind"]](text, t)
        per[t["id"]] = {"kind": t["kind"], **r}
        k = kinds.setdefault(t["kind"], {"n": 0, "passed": 0})
        k["n"] += 1
        k["passed"] += 1 if r["pass"] else 0
    for k in kinds.values():
        k["rate"] = k["passed"] / k["n"]
    return {"tasks": per, "kinds": kinds, "passed": sum(k["passed"] for k in kinds.values()), "n": sum(k["n"] for k in kinds.values())}
# ---------------------------------------------------------------- diagnostic token identity
def token_identity(a: list, b: list) -> dict:
    """Diagnostic only: first differing position of two id lists. Never a quality verdict."""
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return {"identical": False, "first_difference": i, "diagnostic_only": True}
    return {"identical": len(a) == len(b), "first_difference": None if len(a) == len(b) else min(len(a), len(b)), "diagnostic_only": True}
# ---------------------------------------------------------------- latency
def percentile(values: list[float], q: float) -> float | None:
    """Nearest-rank percentile (q in 0..100); None for an empty list."""
    if not values:
        return None
    s = sorted(values)
    return s[max(0, math.ceil(q / 100.0 * len(s)) - 1)]
def gaps(stamps: list[float]) -> list[float]:
    return [b - a for a, b in zip(stamps, stamps[1:])]
def latency_stats(gap_s: list[float]) -> dict:
    ms = [g * 1000.0 for g in gap_s]
    return {"n": len(ms), "p50_ms": percentile(ms, 50), "p95_ms": percentile(ms, 95), "p99_ms": percentile(ms, 99), "max_ms": max(ms) if ms else None}
def sse_stamps(lines) -> list[float]:
    """Arrival times of the content-bearing data events of an SSE stream; `lines` yields (monotonic_time, line)."""
    out = []
    for t, line in lines:
        if not line.startswith("data:") or line.strip() == "data: [DONE]":
            continue
        try:
            ch = json.loads(line[5:])["choices"][0]
        except (ValueError, KeyError, IndexError):
            continue
        if (ch.get("delta") or {}).get("content") or ch.get("text"):
            out.append(t)
    return out
# ---------------------------------------------------------------- server client (stdlib)
def _post(base_url: str, body: dict, timeout: float = 900.0):
    u = urllib.parse.urlparse(base_url)
    c = http.client.HTTPConnection(u.hostname or "127.0.0.1", u.port or 80, timeout=timeout)
    c.request("POST", "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
    return c, c.getresponse()
def chat(base_url: str, msgs: list[dict], max_tokens: int) -> dict:
    t0 = time.monotonic()
    c, r = _post(base_url, {"messages": msgs, "max_tokens": max_tokens, "temperature": 0, "stream": False})
    try:
        raw = r.read()
        doc = json.loads(raw) if r.status == 200 else {}
        ch = (doc.get("choices") or [{}])[0]
        return {"status": r.status, "text": (ch.get("message") or {}).get("content") or "", "finish_reason": ch.get("finish_reason"),
                "usage": doc.get("usage"), "elapsed_s": time.monotonic() - t0}
    finally:
        c.close()
def stream_gaps(base_url: str, msgs: list[dict], max_tokens: int, stop: threading.Event | None = None) -> dict:
    c, r = _post(base_url, {"messages": msgs, "max_tokens": max_tokens, "temperature": 0, "stream": True})
    def lines():
        while not (stop and stop.is_set()):
            ln = r.readline()
            if not ln:
                return
            yield time.monotonic(), ln.decode("utf-8", "replace").strip()
    try:
        st = sse_stamps(lines())
    finally:
        c.close()
    return {"events": len(st), "stamps": st, **latency_stats(gaps(st))}
def run(base_url: str, out: pathlib.Path, ids: list[str] | None, concurrent: int, settle_s: float = 5.0) -> dict:
    tasks = [t for t in all_tasks() if not ids or t["id"] in ids] + [t for t in retrieval_tasks_v2() + retrieval_tasks_v3() if ids and t["id"] in ids]
    unknown = [i for i in ids or [] if i not in {t["id"] for t in tasks}]
    if unknown:                                      # ASCENSION E2: a task id the plan names is never dropped silently
        raise ValueError(f"unknown task id(s) {unknown}")
    out.mkdir(parents=True, exist_ok=True)
    stop, results, bg = threading.Event(), [], []
    for i in range(concurrent):
        def decoder(i=i):
            results.append(stream_gaps(base_url, [{"role": "user", "content": f"Write a long story about harbour {i} in at least 600 words."}], 1024, stop))
        th = threading.Thread(target=decoder, daemon=True)
        th.start()
        bg.append(th)
    if concurrent:
        time.sleep(settle_s)   # the background decodes are streaming before the first task is prefilled
    outputs, meta = {}, {}
    for t in tasks:
        r = chat(base_url, messages(t), MAX_NEW[t["kind"]])
        outputs[t["id"]] = r["text"]
        meta[t["id"]] = {k: r[k] for k in ("status", "finish_reason", "usage", "elapsed_s")}
    stop.set()
    for th in bg:
        th.join(timeout=30)
    rep = {"grade": grade(outputs, tasks), "requests": meta, "refused_requests": [k for k, v in meta.items() if v["status"] != 200],
           "concurrent_decode": {"streams": concurrent, "latency_ms": [{k: v for k, v in s.items() if k != "stamps"} for s in results]}}
    (out / "outputs.json").write_text(json.dumps(outputs, indent=1, sort_keys=True))
    (out / "report.json").write_text(json.dumps(rep, indent=1, sort_keys=True))
    return rep
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prompts"); p.add_argument("--out")
    g = sub.add_parser("grade"); g.add_argument("outputs"); g.add_argument("--out"); g.add_argument("--diag-ids", nargs=2)
    r = sub.add_parser("run"); r.add_argument("--base-url", required=True); r.add_argument("--out", required=True); r.add_argument("--tasks"); r.add_argument("--concurrent-decode", type=int, default=0)
    argv = list(sys.argv[1:] if argv is None else argv)
    server_cmd = []
    if "--" in argv:
        i = argv.index("--")
        argv, server_cmd = argv[:i], argv[i + 1:]
    a = ap.parse_args(argv)
    if a.cmd == "prompts":
        doc = [{"id": t["id"], "kind": t["kind"], "messages": messages(t), "max_tokens": MAX_NEW[t["kind"]]} for t in all_tasks()]
        text = json.dumps(doc, indent=1)
        pathlib.Path(a.out).write_text(text) if a.out else print(text)
        return 0
    if a.cmd == "grade":
        rep = grade(json.loads(pathlib.Path(a.outputs).read_text()))
        if a.diag_ids:
            ids = [json.loads(pathlib.Path(p).read_text()) for p in a.diag_ids]
            rep["token_identity_diagnostic"] = token_identity(*ids)
        text = json.dumps(rep, indent=1, sort_keys=True)
        pathlib.Path(a.out).write_text(text) if a.out else print(text)
        return 0
    proc = None
    if server_cmd:
        import proc_scope                           # FOXFIRE FLIGHTCHECK: owned process group, verified identity of the listener, bounded stop with scoped escalation
        proc = proc_scope.OwnedServer(server_cmd, a.base_url, str(pathlib.Path(a.out) / "server"))
        if not proc.start():
            print(json.dumps({"server": "did not become healthy", "stop": proc.stop()}))
            return 1
    try:
        rep = run(a.base_url, pathlib.Path(a.out), a.tasks.split(",") if a.tasks else None, a.concurrent_decode)
    finally:
        stop = proc.stop() if proc else None
    if stop is not None:
        rep["server_stop"] = stop
        (pathlib.Path(a.out) / "report.json").write_text(json.dumps(rep, indent=1, sort_keys=True))
    print(json.dumps(rep["grade"]["kinds"], sort_keys=True))
    if rep["refused_requests"]:                      # ASCENSION E2: an HTTP 400 (e.g. a prompt over the context) is a failed cell, never a graded failure of the model
        print(f"task_eval: {len(rep['refused_requests'])} request(s) not answered with 200: {rep['refused_requests']}", file=sys.stderr)
        return 1
    return 0
if __name__ == "__main__":
    sys.exit(main())
