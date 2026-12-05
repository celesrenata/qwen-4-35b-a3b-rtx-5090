#!/usr/bin/env python3
"""FIREBREAK held-out speculation workloads (CPU; nothing here runs an engine). Directive section 4.
Seven classes, each a chat conversation padded with realistic non-repeating content to a context length:
  novel_code       a new module from a written specification                        (novel)
  multi_file_edit  one change across three files, answered as replacement lines     (novel)
  debugging        a traceback and failing test, answered as diagnosis plus a test   (novel)
  tool_selection   a tool catalogue and observation logs, answered as rationale+call (novel)
  structured_json  event records, answered as one computed JSON object               (novel)
  reasoning        dated shipment records, answered as a computed step-by-step       (novel)
  repo_copy        retrieval and verbatim copy of one repository file                (the only copy-heavy class)
Contexts 8K (2 variants), 32K, 128K and 256K (novel_code and repo_copy only, generated but `scheduled: false`: baseline_harness.precheck
refuses a size not demonstrated at a smaller one). Seeds are namespaced `firebreak-heldout-v1`; the text is disjoint from prompts_v2.
Token ids come from the checkpoint's encoder (`encoding_qwen4.py`) and the pack's tokenizer, as prepare_prompts_v2.py does.
Each item has a deterministic reference completion. Its *recoverability* is the fraction of its tokens that lie inside an n-gram (4 or 8) that
also occurs in the prompt ids. It is a pre-run estimate; spec_report.py measures the real completions the same way.
Messages are rebuilt from the recipe (`messages_for`), whose SHA-256 is recorded, so the 128K and 256K prompts need no committed text. The
ids files are committed up to 32K; larger ones are regenerated with this tool (hash recorded in workloads.json).
    gen_spec_workloads.py --pack PACK --checkpoint DIR --tools third_party/basalt/tools --out results/wildfire/firebreak/workloads [--only ID ...]
"""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
NAMESPACE = "firebreak-heldout-v1"
CLASSES = ("novel_code", "multi_file_edit", "debugging", "tool_selection", "structured_json", "reasoning", "repo_copy")
COPY_HEAVY = frozenset({"repo_copy"})
CONTEXTS = {"8K": 8192, "32K": 32768, "128K": 131072, "256K": 262144}
VARIANTS = {"8K": 2, "32K": 1, "128K": 1, "256K": 1}
LABELS_256K = ("novel_code", "repo_copy")
RESERVE = 512                                   # the prompt is built to ctx - RESERVE tokens; every max_new is at most RESERVE
MAX_NEW = {"novel_code": 512, "multi_file_edit": 384, "debugging": 384, "tool_selection": 128, "structured_json": 512, "reasoning": 384, "repo_copy": 512}
TOLERANCE = 0.03                                # n_prompt_tokens within 3 % of the target
NOVEL_MAX_RECOVERABLE_4, COPY_MIN_RECOVERABLE_4 = 0.30, 0.80
FORCED_ITEMS = ("novel_code-8K-0",)             # teacher-forced fidelity input: the prompt ids followed by the first FORCED_ROWS reference-completion ids
FORCED_ROWS = 128
IDS_COMMIT_MAX = 32768                          # ids files are committed up to this context
# ---------------------------------------------------------------- deterministic randomness
class Rng:
    def __init__(self, seed: int):
        self.s = seed & 0x7FFFFFFF
    def next(self) -> int:
        self.s = (1103515245 * self.s + 12345) & 0x7FFFFFFF
        return self.s >> 8
    def pick(self, seq):
        return seq[self.next() % len(seq)]
    def int(self, lo: int, hi: int) -> int:
        return lo + self.next() % (hi - lo + 1)
def seed_of(cls: str, label: str, k: int) -> int:
    return int(hashlib.sha256(f"{NAMESPACE}:{cls}:{label}:{k}".encode()).hexdigest()[:8], 16)
# ---------------------------------------------------------------- repository padding (disjoint vocabulary from prompts_v2)
DOMAINS = ["telemetry", "routing", "tariff", "manifest", "warehouse", "lease", "payroll", "genome", "sensor", "ticketing", "forecast", "registry", "handoff", "dispatch"]
NOUNS = ["span", "voucher", "parcel", "shard", "cohort", "beacon", "ledger", "quota", "sample", "lane", "token", "bundle", "rule", "frame"]
ACTIONS = ["coalesce", "prune", "stagger", "settle", "replay", "bucket", "throttle", "stitch", "refresh", "escalate", "defer", "probe"]
EXC = ["ValueError", "KeyError", "RuntimeError", "LookupError"]
def repo_file(i: int, seed: int) -> tuple[str, str]:
    r = Rng(seed * 7919 + i * 104729 + 17)
    dom, noun, act = r.pick(DOMAINS), r.pick(NOUNS), r.pick(ACTIONS)
    act2, noun2, exc = r.pick(ACTIONS), r.pick(NOUNS), r.pick(EXC)
    lim, step, base = r.int(8, 400), r.int(2, 9), r.int(100, 9000)
    path = f"services/{dom}/{noun}_{act}_{i}.py"
    cls = f"{noun.capitalize()}{act.capitalize()}{i}"
    text = (f'"""{act.capitalize()} stage {i} of the {dom} service: applies {step} passes over each {noun} before it is handed to the {noun2} queue."""\n'
            f"from __future__ import annotations\nimport logging\nfrom collections import defaultdict\n\nLOG = logging.getLogger('{dom}.{noun}_{i}')\n"
            f"LIMIT_{i} = {lim}\nSTEP_{i} = {step}\nBASE_{i} = {base}\n\n\n"
            f"class {cls}:\n    \"\"\"Holds the {noun} counters of one {dom} shard (shard key {base + i}).\"\"\"\n\n"
            f"    def __init__(self, shard: int = {i % 13}):\n        self.shard = shard\n        self.counts: dict[str, int] = defaultdict(int)\n        self.dirty = False\n\n"
            f"    def {act}(self, key: str, amount: int = {step}) -> int:\n        if amount <= 0:\n            raise {exc}(f'{noun} {{key}} needs a positive amount, got {{amount}}')\n"
            f"        self.counts[key] += amount * STEP_{i}\n        self.dirty = True\n        if self.counts[key] > LIMIT_{i}:\n"
            f"            LOG.warning('{noun} %s over limit on shard %d', key, self.shard)\n            self.counts[key] = LIMIT_{i}\n        return self.counts[key]\n\n"
            f"    def {act2}_{noun2}(self, keys: list[str]) -> dict[str, int]:\n        out = {{k: self.counts.get(k, 0) + BASE_{i} % {step + 3} for k in keys}}\n"
            f"        self.dirty = False\n        return out\n\n\n"
            f"def {act}_all_{i}(items: list[tuple[str, int]], shard: int = {i % 13}) -> {cls}:\n    state = {cls}(shard)\n    for key, amount in items:\n"
            f"        state.{act}(key, max(1, amount))\n    return state\n")
    return path, text
def repo_text(n: int, seed: int, skip: set[int] = frozenset()) -> str:
    return "".join(f"# file: {p}\n{t}\n" for p, t in (repo_file(i, seed) for i in range(n) if i not in skip))
# ---------------------------------------------------------------- the four-file themes shared by the code classes
THEMES = [dict(pkg="billing", noun="entry", field="amount", unit="cents", cls="LedgerEntry", mod="ledger", fn="sum_entries", fn2="render_invoice", fn3="entries_to_csv", cur="EUR"),
          dict(pkg="stockroom", noun="lot", field="weight", unit="grams", cls="StockLot", mod="lots", fn="total_lots", fn2="render_pick_list", fn3="lots_to_csv", cur="kg")]
def theme_files(t: dict) -> list[tuple[str, str]]:
    p, c = t["pkg"], t["cls"]
    ledger = (f"from dataclasses import dataclass\n\n\n@dataclass\nclass {c}:\n    ref: str\n    {t['field']}: float\n    note: str = ''\n\n\n"
              f"def {t['fn']}(rows: list[{c}]) -> float:\n    return round(sum(r.{t['field']} for r in rows), 2)\n")
    invoice = (f"from {p}.{t['mod']} import {c}, {t['fn']}\n\n\ndef {t['fn2']}(rows: list[{c}]) -> str:\n    lines = [f'{{r.ref}}: {{r.{t['field']}:.2f}} {t['cur']}' for r in rows]\n"
               f"    lines.append(f'total: {{{t['fn']}(rows):.2f}} {t['cur']}')\n    return '\\n'.join(lines)\n")
    export = (f"from {p}.{t['mod']} import {c}\n\n\ndef {t['fn3']}(rows: list[{c}]) -> str:\n    out = ['ref,{t['field']},note']\n    for r in rows:\n"
              f"        out.append(f'{{r.ref}},{{r.{t['field']}:.2f}},{{r.note}}')\n    return '\\n'.join(out)\n")
    return [(f"{p}/{t['mod']}.py", ledger), (f"{p}/invoice.py", invoice), (f"{p}/export.py", export)]
# ---------------------------------------------------------------- class builders: (messages, reference completion)
def _put(body_blocks: list[str], at: int, special: str) -> str:
    body_blocks = list(body_blocks)
    body_blocks.insert(min(len(body_blocks), at), special)
    return "".join(body_blocks)
def _repo_blocks(n: int, seed: int, skip=frozenset()) -> list[str]:
    return [f"# file: {p}\n{t}\n" for p, t in (repo_file(i, seed) for i in range(n) if i not in skip)]
NOVEL_SPECS = [
    ("quota_window.py", "QuotaWindow",
     "a sliding-window quota: `QuotaWindow(limit: int, span_s: float)`, `try_take(tenant: str, units: int, now: float) -> bool` that refuses (returns False, changes nothing) when the tenant would exceed `limit` units "
     "inside the last `span_s` seconds, `left(tenant, now) -> int`, and `report() -> dict[str, int]` of units currently held per tenant. Reject non-positive limit, span or units with ValueError.",
     "from collections import deque\n\n\nclass QuotaWindow:\n    def __init__(self, limit: int, span_s: float):\n        if limit <= 0 or span_s <= 0:\n            raise ValueError('limit and span_s must be positive')\n"
     "        self.limit = limit\n        self.span_s = span_s\n        self._events: dict[str, deque] = {}\n\n    def _trim(self, tenant: str, now: float) -> int:\n"
     "        q = self._events.setdefault(tenant, deque())\n        while q and q[0][0] <= now - self.span_s:\n            q.popleft()\n        return sum(u for _, u in q)\n\n"
     "    def try_take(self, tenant: str, units: int, now: float) -> bool:\n        if units <= 0:\n            raise ValueError('units must be positive')\n"
     "        if self._trim(tenant, now) + units > self.limit:\n            return False\n        self._events[tenant].append((now, units))\n        return True\n\n"
     "    def left(self, tenant: str, now: float) -> int:\n        return self.limit - self._trim(tenant, now)\n\n    def report(self) -> dict[str, int]:\n"
     "        return {t: sum(u for _, u in q) for t, q in self._events.items() if q}\n\n\n"
     "def test_refuses_over_limit():\n    w = QuotaWindow(5, 10.0)\n    assert w.try_take('a', 3, 0.0)\n    assert not w.try_take('a', 3, 1.0)\n    assert w.left('a', 1.0) == 2\n\n\n"
     "def test_window_expires():\n    w = QuotaWindow(5, 10.0)\n    w.try_take('a', 5, 0.0)\n    assert w.try_take('a', 5, 10.5)\n    assert w.report() == {'a': 5}\n"),
    ("retry_planner.py", "RetryPlanner",
     "a deterministic retry planner: `RetryPlanner(base_s: float, cap_s: float, seed: int)`, `delay(attempt: int) -> float` that is exponential in the attempt number, never above `cap_s`, with a jitter of up to 25 percent "
     "drawn from `random.Random(seed + attempt)`, `schedule(n: int) -> list[float]`, and `should_retry(status: int) -> bool` that is true for 429 and every 5xx status. Reject negative attempts with ValueError.",
     "import random\n\n\nclass RetryPlanner:\n    def __init__(self, base_s: float, cap_s: float, seed: int):\n        self.base_s = base_s\n        self.cap_s = cap_s\n        self.seed = seed\n\n"
     "    def delay(self, attempt: int) -> float:\n        if attempt < 0:\n            raise ValueError('attempt must not be negative')\n        raw = min(self.cap_s, self.base_s * (2 ** attempt))\n"
     "        jitter = random.Random(self.seed + attempt).uniform(0.0, 0.25)\n        return min(self.cap_s, raw * (1.0 + jitter))\n\n"
     "    def schedule(self, n: int) -> list[float]:\n        return [self.delay(a) for a in range(n)]\n\n    @staticmethod\n    def should_retry(status: int) -> bool:\n        return status == 429 or 500 <= status <= 599\n\n\n"
     "def test_delay_is_capped():\n    p = RetryPlanner(1.0, 8.0, 3)\n    assert all(d <= 8.0 for d in p.schedule(10))\n\n\n"
     "def test_same_seed_same_schedule():\n    assert RetryPlanner(0.5, 30.0, 9).schedule(6) == RetryPlanner(0.5, 30.0, 9).schedule(6)\n\n\n"
     "def test_status_policy():\n    assert RetryPlanner.should_retry(503) and RetryPlanner.should_retry(429) and not RetryPlanner.should_retry(404)\n")]
def build_novel_code(n: int, seed: int, k: int):
    fname, cname, spec, ref = NOVEL_SPECS[k % 2]
    body = "".join(_repo_blocks(n, seed))
    q = (f"{body}\nWrite a new module `{fname}` for this repository. It defines {spec} Put the module and three pytest tests in one python block. "
         "Do not modify any existing file.")
    return [{"role": "system", "content": "You maintain this repository as a staff developer. Answer with source code and nothing else."}, {"role": "user", "content": q}], f"```python\n{ref}```\n"
def build_multi_file_edit(n: int, seed: int, k: int):
    t = THEMES[k % 2]
    files = theme_files(t)
    block = "".join(f"# file: {p}\n{x}\n" for p, x in files)
    body = _put(_repo_blocks(n, seed), n // 3, block)
    f, c = t["field"], t["cls"]
    q = (f"{body}\nThe three files under `{t['pkg']}/` listed above (`{t['mod']}.py`, `invoice.py`, `export.py`) must support a second unit. Add, without changing any existing function: "
         f"in `{t['mod']}.py` a function `convert_rows(rows, rate)` returning new `{c}` rows whose `{f}` is multiplied by `rate` and rounded to 2 places, `largest_row(rows)` returning the row with the "
         f"largest `{f}` (ties: the first) or None, and `spread(rows)` returning the difference between the largest and smallest `{f}` as a float (0.0 for fewer than two rows), and `bucketize(rows, width)` returning a dict from `int({f} // width)` to the number of rows in that bucket, in ascending key order; in `invoice.py` a function `render_converted(rows, rate, label)` that renders the converted rows with `label` instead of the currency; "
         f"in `export.py` a function `rows_to_json(rows)` returning a JSON array string of objects with the keys ref, {f} and note. Reply with the new functions only, one `FILE <path>` header per file, "
         "no type hints, no unchanged code and no explanation.")
    ref = (f"FILE {t['pkg']}/{t['mod']}.py\ndef convert_rows(rows, rate):\n    return [{c}(r.ref, round(r.{f} * rate, 2), r.note) for r in rows]\n\n\n"
           f"def largest_row(rows):\n    best = None\n    for r in rows:\n        if best is None or r.{f} > best.{f}:\n            best = r\n    return best\n\n\n"
           f"def spread(rows):\n    if len(rows) < 2:\n        return 0.0\n    lo = hi = rows[0].{f}\n    for r in rows[1:]:\n        lo = min(lo, r.{f})\n        hi = max(hi, r.{f})\n    return float(hi - lo)\n\n\n"
           f"def bucketize(rows, width):\n    counts = {{}}\n    for r in rows:\n        slot = int(r.{f} // width)\n        counts[slot] = counts.get(slot, 0) + 1\n    return {{key: counts[key] for key in sorted(counts)}}\n\n"
           f"FILE {t['pkg']}/invoice.py\nfrom {t['pkg']}.{t['mod']} import convert_rows\n\n\ndef render_converted(rows, rate, label):\n"
           f"    moved = convert_rows(rows, rate)\n    parts = [f'{{m.ref}} -> {{m.{f}:.2f}} {{label}}' for m in moved]\n    parts.append(f'{{len(moved)}} rows in {{label}}')\n    return '; '.join(parts)\n\n"
           f"FILE {t['pkg']}/export.py\nimport json\n\n\ndef rows_to_json(rows):\n    payload = [{{'ref': r.ref, '{f}': r.{f}, 'note': r.note}} for r in rows]\n"
           f"    return json.dumps(payload, sort_keys=True)\n")
    return [{"role": "user", "content": q}], ref
DEBUG_CASES = [
    dict(path="metering/rollup.py", fn="rollup_hourly", mod="rollup",
         code="def rollup_hourly(samples, hours):\n    out = [0] * hours\n    for ts, value in samples:\n        out[ts // 3600] += value\n    return out\n",
         test="def test_rollup_keeps_last_hour():\n    assert rollup_hourly([(0, 2), (3599, 3), (7200, 4)], 3) == [5, 0, 4]\n\n\ndef test_rollup_drops_late_sample():\n    assert rollup_hourly([(10800, 9)], 3) == [0, 0, 0]\n",
         err="IndexError: list assignment index out of range", line="    out[ts // 3600] += value",
         why="A sample whose timestamp falls at or after `hours * 3600` indexes past the end of the list, so `rollup_hourly` raises IndexError instead of ignoring the late sample as the second test expects. The loop never checks the bucket against `hours`, and a negative timestamp would silently wrap to the end of the list in the same way, which is a second hazard in the same line.",
         fix="    bucket = ts // 3600\n    if 0 <= bucket < hours:\n        out[bucket] += value\n"),
    dict(path="relay/merge.py", fn="merge_windows", mod="merge",
         code="def merge_windows(spans, seen=[]):\n    for a, b in spans:\n        if (a, b) not in seen:\n            seen.append((a, b))\n    return sorted(seen)\n",
         test="def test_merge_is_independent_per_call():\n    assert merge_windows([(1, 2)]) == [(1, 2)]\n    assert merge_windows([(5, 6)]) == [(5, 6)]\n",
         err="AssertionError: assert [(1, 2), (5, 6)] == [(5, 6)]", line="    assert merge_windows([(5, 6)]) == [(5, 6)]",
         why="The default argument `seen=[]` is created once, when the function is defined, so every call without an explicit list appends to the same shared list and the second call returns the first call's spans as well. A fresh list per call restores independent results, and callers that really want to share state can still pass their own list.",
         fix="def merge_windows(spans, seen=None):\n    seen = [] if seen is None else seen\n")]
def build_debugging(n: int, seed: int, k: int):
    d = DEBUG_CASES[k % 2]
    special = f"# file: {d['path']}\n{d['code']}\n# file: tests/test_{d['mod']}.py\nfrom {d['path'][:-3].replace('/', '.')} import {d['fn']}\n\n\n{d['test']}\n"
    body = _put(_repo_blocks(n, seed), n // 2, special)
    tb = (f"Traceback (most recent call last):\n  File \"tests/test_{d['mod']}.py\", line 6, in test\n    ...\n  File \"{d['path']}\", line 4, in {d['fn']}\n{d['line']}\n{d['err']}\n")
    q = (f"{body}\nThe test run for `{d['path']}` fails:\n{tb}\nExplain the root cause in two or three sentences, then give the smallest fix as the lines that change, "
         "then add one new regression test in a python block that fails before the fix and passes after it.")
    reg = ("```python\ndef test_regression_" + d["mod"] + "_boundary():\n    first = " + d["fn"] + ("([(10799, 1), (10800, 1)], 3)\n    assert first == [0, 0, 1]\n    assert sum(first) == 1\n    again = " + d["fn"] + "([], 3)\n    assert again == [0, 0, 0]" if k % 2 == 0 else "([(7, 8)], None)\n    assert first == [(7, 8)]") + "\n```\n")
    return [{"role": "user", "content": q}], f"{d['why']}\n\nFix:\n```python\n{d['fix']}```\n\nRegression test:\n{reg}"
CATALOGS = [("ledger_lookup", "find a posted entry by reference", "ref"), ("ledger_post", "post a new entry", "ref, units"), ("shard_status", "report health of a shard", "shard"),
            ("shard_drain", "stop new work on a shard", "shard, grace_s"), ("queue_peek", "show the oldest queued items", "queue, count"), ("queue_purge", "delete queued items older than a time", "queue, before"),
            ("quota_raise", "raise a tenant quota", "tenant, units"), ("quota_report", "list tenant quotas", "tenant"), ("deploy_pause", "pause a rollout", "service"),
            ("deploy_resume", "resume a paused rollout", "service"), ("audit_export", "export audit events for a period", "from, to"), ("pager_notify", "page the on-call engineer", "team, text")]
TOOL_GOALS = [("quota_report", "Which quotas does tenant 'orchid' have right now? I only need to read them.", "tenant 'orchid'"),
              ("shard_drain", "Shard 14 is misbehaving: stop it taking new work but give running jobs 90 seconds.", "shard 14 with 90 seconds")]
def observation(i: int, r: Rng) -> str:
    return (f"[obs {i}] {r.pick(DOMAINS)}-{r.int(1, 40)} reported {r.int(2, 900)} {r.pick(NOUNS)}s in {r.int(3, 90)} s, queue depth {r.int(0, 300)}, last action {r.pick(ACTIONS)} "
            f"at tick {r.int(1000, 99999)}.\n")
def build_tool_selection(n: int, seed: int, k: int):
    name, goal, argdesc = TOOL_GOALS[k % 2]
    r = Rng(seed)
    cat = "\n".join(f"- {nm}({a}): {d}" for nm, d, a in CATALOGS)
    body = "".join(observation(i, r) for i in range(n * 3))
    sysmsg = f"You operate a platform through exactly one tool call per reply. Tools:\n{cat}\nReply with one sentence of reasoning, then one JSON object {{\"name\": ..., \"arguments\": {{...}}}}."
    desc = next(d for nm, d, _ in CATALOGS if nm == name)
    args = '{"tenant": "orchid"}' if name == "quota_report" else '{"shard": 14, "grace_s": 90}'
    ref = f"The request is about {argdesc} and needs the tool that will {desc}; the other tools either change state or concern a different object.\n{{\"name\": \"{name}\", \"arguments\": {args}}}\n"
    return [{"role": "system", "content": sysmsg}, {"role": "user", "content": f"Recent observations:\n{body}\nRequest: {goal}"}], ref
def event_row(i: int, r: Rng) -> dict:
    return {"id": 4000 + i, "node": f"node-{r.pick('abcdefgh')}{r.int(1, 4)}", "kind": r.pick(["resync", "snapshot", "compaction", "election", "handshake"]),
            "ms": r.int(3, 4000), "status": r.pick(["ok", "ok", "ok", "degraded", "failed"])}
def build_structured_json(n: int, seed: int, k: int):
    r = Rng(seed)
    rows = [event_row(i, r) for i in range(n * 4)]
    body = "".join(f"EVT-{e['id']} | {e['node']} | {e['kind']} | {e['ms']} ms | {e['status']}\n" for e in rows)
    failed: dict[str, int] = {}
    for e in rows:
        if e["status"] == "failed":
            failed[e["node"]] = failed.get(e["node"], 0) + 1
    worst = max(rows, key=lambda e: (e["ms"], -e["id"]))
    ans = {"failed_by_node": dict(sorted(failed.items())), "slowest_event": f"EVT-{worst['id']}", "slowest_ms": worst["ms"],
           "degraded_total": sum(e["status"] == "degraded" for e in rows), "kinds": sorted({e["kind"] for e in rows}),
           "verdict": f"{sum(e['status'] != 'ok' for e in rows)} of {len(rows)} events were not ok; the slowest took {worst['ms']} ms on {worst['node']}."}
    q = (f"Event log:\n{body}\nSummarise the log as one JSON object with the keys failed_by_node (node name to number of failed events), slowest_event (id), slowest_ms, degraded_total, "
         "kinds (sorted list of the kinds seen) and verdict (one sentence). Reply with only the JSON.")
    return [{"role": "system", "content": "Answer with exactly one JSON value and no other text."}, {"role": "user", "content": q}], json.dumps(ans, indent=1) + "\n"
def build_reasoning(n: int, seed: int, k: int):
    r = Rng(seed)
    recs = [dict(i=i, a=r.pick(DOMAINS), b=r.pick(DOMAINS), kg=r.int(40, 960), day=r.int(1, 365)) for i in range(n * 3)]
    body = "".join(f"Move {m['i']}: on day {m['day']} crate K{m['i']} went from the {m['a']} depot to the {m['b']} depot weighing {m['kg']} kg.\n" for m in recs)
    pick = [recs[(len(recs) * j) // 5 + 3] for j in range(1, 5)]
    ids = ", ".join(f"K{m['i']}" for m in pick)
    kgs = [m["kg"] for m in pick]
    tot = sum(kgs)
    mean = tot / 4
    tonnes = [f"{x / 1000:.3f}" for x in kgs]
    dev = [round((x - mean) ** 2, 2) for x in kgs]
    spread = round(sum(dev) / 4, 2)
    fee = round(tot * 0.07, 2)
    srt = sorted(kgs)
    gaps = [b - a for a, b in zip(srt, srt[1:])]
    q = (f"{body}\nUsing only the moves above: find the weights of crates {ids}. Convert each weight to tonnes with 3 decimals, add up the kilograms, compute the mean weight, the squared "
         "deviation of each crate from the mean (2 decimals), their average, and a 7 percent handling fee on the total. Then sort the weights from light to heavy and list the gaps between neighbours with their median. Show each step, then give the final line `Answer:`.")
    ref = ("Step 1, the four weights in order: " + ", ".join(map(str, kgs)) + " kg.\nStep 2, in tonnes: " + ", ".join(tonnes) + ".\nStep 3, the total is " + " + ".join(map(str, kgs))
           + f" = {tot} and the mean is {tot} / 4 = {mean}.\nStep 4, squared deviations: " + ", ".join(map(str, dev)) + f"; their average is {spread}.\nStep 5, the fee is {tot} x 0.07 = {fee}, which is about {round(fee / tot * 100, 1)} percent of the load.\nStep 6, as a check, the largest crate is {round(max(kgs) / tot * 100, 1)} percent of the total and the smallest is {round(min(kgs) / tot * 100, 1)} percent.\nStep 7, sorted from light to heavy the weights are {srt} and the gaps between neighbours are {gaps}, so the biggest gap is {max(gaps)} and the median is {(srt[1] + srt[2]) / 2}.\n"
           f"Answer: total {tot}, mean {mean}, spread {spread}, fee {fee}.\n")
    return [{"role": "user", "content": q}], ref
def build_repo_copy(n: int, seed: int, k: int):
    r = Rng(seed)
    target = n // 2 + k
    path, text = repo_file(target, seed)
    q = f"{repo_text(n, seed)}\nReproduce the file `{path}` exactly as it appears above, character for character, in one python block. Do not add anything else."
    return [{"role": "user", "content": q}], f"```python\n{text}```\n"
BUILDERS = {"novel_code": build_novel_code, "multi_file_edit": build_multi_file_edit, "debugging": build_debugging, "tool_selection": build_tool_selection,
            "structured_json": build_structured_json, "reasoning": build_reasoning, "repo_copy": build_repo_copy}
def fine_filler(m: int, seed: int) -> str:
    r = Rng(seed ^ 0x5A5A)
    return "".join(f"# changelog {j}: {r.pick(ACTIONS)} {r.pick(NOUNS)} {r.int(10, 9999)}\n" for j in range(m))
def build_item(cls: str, label: str, k: int, n: int, m: int = 0):
    """(messages, reference completion) of a class at `n` padding blocks and `m` fine filler lines in front of the first user turn; a pure function of its arguments."""
    seed = seed_of(cls, label, k)
    msgs, ref = BUILDERS[cls](n, seed, k)
    if m:
        i = next(j for j, x in enumerate(msgs) if x["role"] == "user")
        msgs = [dict(x) for x in msgs]
        msgs[i]["content"] = fine_filler(m, seed) + msgs[i]["content"]
    return msgs, ref
def messages_for(recipe: dict) -> list[dict]:
    return build_item(recipe["cls"], recipe["label"], recipe["k"], recipe["n_blocks"], recipe.get("n_fine", 0))[0]
def reference_for(recipe: dict) -> str:
    return build_item(recipe["cls"], recipe["label"], recipe["k"], recipe["n_blocks"], recipe.get("n_fine", 0))[1]
def messages_sha256(msgs: list[dict]) -> str:
    return hashlib.sha256(json.dumps(msgs, sort_keys=True).encode()).hexdigest()
# ---------------------------------------------------------------- recoverability
def ngram_set(ids: list[int], n: int) -> set[tuple]:
    return {tuple(ids[i:i + n]) for i in range(len(ids) - n + 1)}
def alpha_test(tok):
    """`is_alpha(token_id)` for recoverability: true when the token's text holds a letter (cached)."""
    cache: dict[int, bool] = {}
    def is_alpha(t: int) -> bool:
        if t not in cache:
            cache[t] = any(ch.isalpha() for ch in tok.decode([t]))
        return cache[t]
    return is_alpha
def recoverability(prompt_ids: list[int], completion_ids: list[int], n: int, prompt_grams: set | None = None, is_alpha=None) -> float | None:
    """Fraction of completion tokens that lie inside some n-gram of the completion that also occurs in the prompt. None for a completion shorter than n.
    With `is_alpha`, an n-gram counts only when one of its tokens holds a letter: digits are single tokens, so a 4-gram of digits and spaces occurs by chance in
    a long prompt (the chance grows with the prompt) and would read as copying; the 8-gram is robust to that and is reported without the filter."""
    if len(completion_ids) < n:
        return None
    grams = prompt_grams if prompt_grams is not None else ngram_set(prompt_ids, n)
    covered = [False] * len(completion_ids)
    for i in range(len(completion_ids) - n + 1):
        if tuple(completion_ids[i:i + n]) in grams and (is_alpha is None or any(is_alpha(t) for t in completion_ids[i:i + n])):
            for j in range(i, i + n):
                covered[j] = True
    return sum(covered) / len(covered)
# ---------------------------------------------------------------- item list and build
def item_list(slack: int = 0) -> list[dict]:
    """slack: the server's CTX_SLACK (tools/wildfire/preflight.py derives it from the engine source). 0 reproduces the FIREBREAK v1 targets (ctx - RESERVE), which left
    no room for the server's reserve; the corrected v2 items use ctx - RESERVE - slack so that prompt + max_new + slack <= ctx."""
    items = []
    for label in CONTEXTS:
        for cls in CLASSES:
            if label == "256K" and cls not in LABELS_256K:
                continue
            for k in range(VARIANTS[label]):
                items.append({"id": f"{cls}-{label}-{k}", "cls": cls, "label": label, "k": k, "max_context": CONTEXTS[label], "copy_heavy": cls in COPY_HEAVY,
                              "scheduled": label != "256K", "max_new": MAX_NEW[cls], "target_tokens": CONTEXTS[label] - RESERVE - slack})
    return items
def fit_blocks(render, target: int, max_iter: int = 10) -> tuple[int, list[int]]:
    """Largest padding n whose prompt has at most `target` tokens, within 0.5 % where the block size allows (proportional steps, then single steps)."""
    tol = max(32, target // 200)
    n = max(2, target // 150)
    best = None
    for _ in range(max_iter):
        ids = render(n)
        if len(ids) <= target and (best is None or len(ids) > len(best[1])):
            best = (n, ids)
        if target - tol <= len(ids) <= target:
            return n, ids
        n = max(2, int(n * (target - 20) / max(1, len(ids))))
    if best is None:
        raise RuntimeError(f"no padding length fits {target} tokens")
    while True:
        ids = render(best[0] + 1)
        if len(ids) > target:
            return best
        best = (best[0] + 1, ids)
def fit_fine(render, ids: list[int], target: int) -> tuple[int, list[int]]:
    """Add one-line changelog filler (about 12 tokens a line) until the prompt is within 0.5 % below `target`."""
    base = len(ids)
    m = max(0, (target - base) // 13)
    best = (0, ids)
    for _ in range(6):
        cand = render(m) if m else ids
        if len(cand) <= target:
            if len(cand) > len(best[1]):
                best = (m, cand)
            room = target - len(cand)
            if room <= max(4, target // 400):
                break
            m += max(1, room // 14)
        else:
            m = max(0, m - max(1, (len(cand) - target) // 10 + 1))
    return best
def make_encoder(pack, checkpoint, tools_dir):
    sys.path.insert(0, str(ROOT / "tools" / "firstlight"))
    import prepare_prompts as v1
    tok, meta = v1.pack_tokenizer(pack, tools_dir)
    enc_mod = v1.load_encoder(checkpoint)
    class Seg:
        def tokenize_segment(self, text, allow_special=False):
            return tok.encode(text, parse_special=allow_special)
    return tok, enc_mod.Qwen4ChatEncoder(Seg()), meta
def build_all(pack, checkpoint, tools_dir, only=None, slack=0, encoder=None):
    tok, enc, meta = encoder or make_encoder(pack, checkpoint, tools_dir)
    index, ids_out, docs, forced_out = {}, {}, {}, {}
    for it in item_list(slack):
        if only and it["id"] not in only:
            continue
        cls, label, k = it["cls"], it["label"], it["k"]
        def render(n, m=0, cls=cls, label=label, k=k):
            return enc.render_tokens(build_item(cls, label, k, n, m)[0], None, add_generation_prompt=True)
        n, ids = fit_blocks(render, it["target_tokens"])
        m, ids = fit_fine(lambda m: render(n, m), ids, it["target_tokens"])
        recipe = {"cls": cls, "label": label, "k": k, "n_blocks": n, "n_fine": m, "seed": seed_of(cls, label, k), "namespace": NAMESPACE}
        msgs, ref = build_item(cls, label, k, n, m)
        ref_ids = tok.encode(ref, parse_special=False)
        g4, g8 = ngram_set(ids, 4), ngram_set(ids, 8)
        is_alpha = alpha_test(tok)
        entry = {**it, "recipe": recipe, "n_prompt_tokens": len(ids), "deviation_from_target": round((len(ids) - it["target_tokens"]) / it["target_tokens"], 5),
                 "ids_sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest(), "ids_committed": it["max_context"] <= IDS_COMMIT_MAX,
                 "messages_sha256": messages_sha256(msgs), "reference_tokens": len(ref_ids), "reference_sha256": hashlib.sha256(ref.encode()).hexdigest(),
                 "recoverability_4gram": recoverability(ids, ref_ids, 4, g4, is_alpha), "recoverability_8gram": recoverability(ids, ref_ids, 8, g8)}
        if it["id"] in FORCED_ITEMS:
            forced = ids + ref_ids[:FORCED_ROWS]
            entry["forced"] = {"file": f"{it['id']}.forced.ids", "sha256": hashlib.sha256(json.dumps(forced).encode()).hexdigest(), "n_ids": len(forced),
                               "score_from": len(ids) - 1, "rows": min(FORCED_ROWS, len(ref_ids)),
                               "source": "the item's prompt ids + the first reference-completion tokens (a deterministic text, not the model's own output): scoring it measures the verify path on that text"}
            forced_out[it["id"]] = forced
        index[it["id"]] = entry
        ids_out[it["id"]] = ids
        docs[it["id"]] = {"id": it["id"], "recipe": recipe, "max_new": it["max_new"], "reference_completion": ref, "n_prompt_tokens": len(ids),
                          "messages_sha256": entry["messages_sha256"], "note": "messages are rebuilt with gen_spec_workloads.messages_for(recipe)"}
    top = {"namespace": NAMESPACE, "pack_name": meta["name"], "encoder": "checkpoint encoding_qwen4.py", "reserve_tokens": RESERVE, "classes": list(CLASSES),
           "copy_heavy_classes": sorted(COPY_HEAVY), "gates": {"novel_max_recoverability_4gram": NOVEL_MAX_RECOVERABLE_4, "copy_min_recoverability_4gram": COPY_MIN_RECOVERABLE_4},
           "recoverability_definition": "fraction of reference-completion tokens inside a 4-gram (or 8-gram) that also occurs in the prompt ids; a 4-gram counts only when it holds a token with a letter (digit-only 4-grams collide by chance in long prompts); a pre-run estimate, spec_report.py measures the real completions",
           "items": index}
    return top, ids_out, docs, forced_out
def write_all(top, ids_out, docs, forced_out, out: pathlib.Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for iid, doc in docs.items():
        (out / f"{iid}.json").write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        if top["items"][iid]["ids_committed"]:
            (out / f"{iid}.ids").write_text(",".join(map(str, ids_out[iid])) + "\n")
    for iid, forced in forced_out.items():
        (out / top["items"][iid]["forced"]["file"]).write_text(",".join(map(str, forced)) + "\n")
    (out / "workloads.json").write_text(json.dumps(top, indent=1, sort_keys=True) + "\n")
def over_context(top: dict, slack: int) -> list[str]:
    """Items whose prompt + max_new + slack exceed their context (the Campaign F F-05a/F-05c failures)."""
    return sorted(i for i, e in top["items"].items() if e["n_prompt_tokens"] + e["max_new"] + slack > e["max_context"])
def correct(src: pathlib.Path, out: pathlib.Path, slack: int, pack, checkpoint, tools_dir, encoder=None) -> dict:
    """The corrected v2 set: every item that does not fit prompt + max_new + slack <= ctx is rebuilt from the same recipe seed and class (same task objective,
    same reference completion generator) with the slack-aware target; every other item is copied byte-identical. The v1 directory is never written."""
    import shutil
    src, out = pathlib.Path(src), pathlib.Path(out)
    v1 = json.loads((src / "workloads.json").read_text())
    bad = over_context(v1, slack)
    top, ids_out, docs, forced_out = build_all(pack, checkpoint, tools_dir, set(bad), slack, encoder) if bad else ({"items": {}}, {}, {}, {})
    out.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.iterdir()):
        stem = f.name.split(".", 1)[0]
        if f.name != "workloads.json" and stem not in bad and f.is_file():
            shutil.copyfile(f, out / f.name)
    index = dict(v1["items"])
    for iid in bad:
        old = v1["items"][iid]
        new = dict(top["items"][iid], corrected_from={"n_prompt_tokens": old["n_prompt_tokens"], "ids_sha256": old["ids_sha256"], "target_tokens": old["target_tokens"],
                                                       "over_context_by": old["n_prompt_tokens"] + old["max_new"] + slack - old["max_context"]})
        index[iid] = new
    v2 = dict(v1, items=index, version=2, ctx_slack=slack, corrected=bad, source_v1=str(src.relative_to(ROOT)) if src.is_absolute() and ROOT in src.parents else str(src),
              correction_rule="items over prompt + max_new + CTX_SLACK <= max_context are rebuilt with target ctx - reserve - CTX_SLACK from the same recipe seed; every other item is the v1 file unchanged")
    write_all(v2, ids_out, docs, forced_out, out)
    return v2
def render_table(top: dict) -> str:
    """Markdown table of the committed index: one row per class and context, the variants folded into ranges."""
    rows = ["| class | group | context | requests | prompt tokens | max new | reference tokens | pre-run recoverability (4-gram) | 8-gram | scheduled |", "|---|---|---|---|---|---|---|---|---|---|"]
    for cls in CLASSES:
        for label in CONTEXTS:
            es = [e for e in top["items"].values() if e["cls"] == cls and e["label"] == label]
            if not es:
                continue
            def rng(f, fmt="d"):
                lo, hi = (format(min(f(e) for e in es), fmt), format(max(f(e) for e in es), fmt))
                return lo if lo == hi else f"{lo} to {hi}"
            rows.append(f"| {cls} | {'copy-heavy' if cls in COPY_HEAVY else 'novel'} | {label} | {len(es)} | {rng(lambda e: e['n_prompt_tokens'])} | {es[0]['max_new']} | "
                        f"{rng(lambda e: e['reference_tokens'])} | {rng(lambda e: e['recoverability_4gram'], '.2f')} | {rng(lambda e: e['recoverability_8gram'], '.2f')} | "
                        f"{'yes' if es[0]['scheduled'] else 'no (generated only)'} |")
    return "\n".join(rows)
def gate_errors(top: dict) -> list[str]:
    g, errs = top["gates"], []
    for iid, e in top["items"].items():
        r4 = e["recoverability_4gram"]
        if e["copy_heavy"] and not (r4 is not None and r4 >= g["copy_min_recoverability_4gram"]):
            errs.append(f"{iid}: copy-heavy recoverability {r4} below {g['copy_min_recoverability_4gram']}")
        if not e["copy_heavy"] and not (r4 is not None and r4 <= g["novel_max_recoverability_4gram"]):
            errs.append(f"{iid}: novel recoverability {r4} above {g['novel_max_recoverability_4gram']}")
        if abs(e["deviation_from_target"]) > TOLERANCE:
            errs.append(f"{iid}: prompt tokens {e['n_prompt_tokens']} off target by {e['deviation_from_target']:.3f}")
    return errs
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pack", required=True)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--tools", default=str(ROOT / "third_party" / "basalt" / "tools"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--correct-from", help="write the corrected v2 set to --out from this v1 directory (only the over-context items are rebuilt)")
    ap.add_argument("--ctx-slack", type=int, default=0, help="the server's CTX_SLACK (preflight.py slack); 0 is the v1 behaviour")
    a = ap.parse_args(argv)
    if a.correct_from:
        v2 = correct(pathlib.Path(a.correct_from), pathlib.Path(a.out), a.ctx_slack, pathlib.Path(a.pack), pathlib.Path(a.checkpoint), pathlib.Path(a.tools))
        for iid in v2["corrected"]:
            e = v2["items"][iid]
            print(f"{iid:26s} {e['corrected_from']['n_prompt_tokens']:7d} -> {e['n_prompt_tokens']:7d} (max_new {e['max_new']}, ctx {e['max_context']})")
        errs = gate_errors(v2) + [f"{i}: still over context" for i in over_context(v2, a.ctx_slack)]
        for e in errs:
            print("GATE:", e)
        return 1 if errs else 0
    top, ids_out, docs, forced_out = build_all(pathlib.Path(a.pack), pathlib.Path(a.checkpoint), pathlib.Path(a.tools), set(a.only) if a.only else None)
    write_all(top, ids_out, docs, forced_out, pathlib.Path(a.out))
    print(f"{'id':26s} {'prompt':>7s} {'ref':>5s} {'rec4':>6s} {'rec8':>6s} copy sched")
    for iid, e in top["items"].items():
        print(f"{iid:26s} {e['n_prompt_tokens']:7d} {e['reference_tokens']:5d} {e['recoverability_4gram']:6.3f} {e['recoverability_8gram']:6.3f} {str(e['copy_heavy'])[0]}    {str(e['scheduled'])[0]}")
    errs = gate_errors(top)
    for e in errs:
        print("GATE:", e)
    return 1 if errs else 0
if __name__ == "__main__":
    sys.exit(main())
