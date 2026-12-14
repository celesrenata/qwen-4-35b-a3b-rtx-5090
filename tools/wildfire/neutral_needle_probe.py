#!/usr/bin/env python3
"""HAWKEYE3 neutral-needle qualification probe of the FP8 indexer (serve mode). Arms: A FP32 indexer, original budget; B --indexer-fp8, BASALT_QSA_FP8_BUDGET_MULT=1; C --indexer-fp8, MULT=2.
Needles are neutral facts (`The storage bin label for shipment LOT-<k> is <six digits>.`), no secrecy framing, placed between whole filler blocks (gen_spec_workloads repository blocks, the calibrated table of
occ_load.py) at depth 10/50/90 percent. Every arm gets byte-identical prompts (sha256 in the manifest) and the same final question (the matched forced query), temperature 0.
Subcommands (all CPU side except the ones that start a server, which run only the command after `--`):
  gen        --out DIR [--contexts 65536,131072,262144] [--depths 10,50,90] [--seeds 3|1,2,3] [--max-new 32]   prompts/<case>.json + manifest.json (no server, no tokenizer)
  calibrate  --out DIR --base-url URL [--lead-tokens 3] -- SERVER_CMD     one FP32 server without the watch: the needle's token position and pooled block (idx_block 4 cells) per case, into manifest.json
  run        --out DIR --arm A|B|C --mode retrieve|watch [--contexts ..] [--depths ..] [--seeds ..] --base-url URL -- SERVER_CMD
             retrieve: one fresh server per context, all cases. watch: one fresh server PER CASE with BASALT_QSA_WATCH_BLOCK=<needle block> (the engine reads it once). `{CTX}` in SERVER_CMD becomes target+2048.
             Writes DIR/<arm>/<mode>/<case>/{result.json,server.stdout,server.stderr}; watch mode adds watch.json (parsed records and the summary).
  throughput --out DIR --arm A|B|C --target-context N --base-url URL [--agents 6] [--max-new 512] -- SERVER_CMD    one server: single-session decode, then N concurrent sessions with the
             active count ASSERTED from the client streams (every session decoding in one common interval) and the server's `done` lines; nvidia-smi samples; the engine's free-VRAM line.
  kld-prep   --out DIR --ids-dir DIR [--arm A]    teacher-forced scoring inputs: per case <ids-dir>/<case>.prompt.ids and <case>.answer.ids (engine tokenizer ids; not produced here) -> DIR/kld/<case>/{ids.txt,gen.txt}
             to feed serve_stdin.py (`GEN 1 temperature=0 score=<prompt len> score_top=256 ppl_t=1`, rows to --ppl-out).
  kld-score  --out DIR --arms A,B,C            DIR/kld/<case>/<arm>.scores.tsv vs arm A: KLD per scored position (agreement_parse.kld), dNLL, target flips -> DIR/kld.json
  parse-log  FILE... [--block N] [--expect-width W]                  parse BASALT_QSA_WATCH_BLOCK lines of a server log
  report     --out DIR           joins retrieval, watch and throughput results into DIR/report.json
Exit 0 when every request completed; a failed retrieval is a measurement, never an exit code. Assumptions to verify at the first GPU gate are listed in .agents/tasks/foxfire-hawkeye3/probe.md."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import pathlib
import re
import statistics
import subprocess
import sys
import threading
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

IDX_BLOCK = 4                                    # cells per pooled key (docs/HAWKEYE_INDEXER_INVENTORY.md)
ARMS = {"A": {"fp8": False, "mult": None, "width": 2051}, "B": {"fp8": True, "mult": "1", "width": 2051}, "C": {"fp8": True, "mult": "2", "width": 4099}}
CONTEXTS, DEPTHS = [65536, 131072, 262144], [10, 50, 90]
PORT_RE = re.compile(r"^(http://[^/:]+):(\d+)")
WATCH_RE = re.compile(r"basalt qsa watch: (?P<tag>\S+) w(?P<win>\d+) (?:(?P<pre>prefill) l(?P<l0>\d+)|l(?P<l1>\d+) r(?P<row>\d+)) pos (?P<pos>-?\d+)/(?P<nkv>-?\d+) "
                      r"rank (?P<rank>-?\d+) tie (?P<tie>-?\d+) of (?P<nbid>-?\d+) blocks, width (?P<width>-?\d+) cells, score (?P<score>\S+) cut (?P<cut>\S+), sel (?P<sel>-?\d+) \((?P<selb>-?\d+) blocks\)")
DONE_RE = re.compile(r"\[server\] s(\d+) done\s+pp=(\d+)/(\d+)c\s+([\d.]+)s(?:\s+([\d.]+)t/s)?\s+tg=(\d+)\s+([\d.]+)t/s")
FREE_RE = re.compile(r"serve: (\d+) MiB of VRAM free with everything loaded")
LOT_FMT = "The storage bin label for shipment LOT-{k} is"
NOTE_FMT = "\nINVENTORY NOTE: {head} {code}.\n"
QUESTION = "\nQuestion: according to the inventory note above, what is the storage bin label for shipment LOT-{k}? Answer with the six digits only."


# ------------------------------------------------------------------ prompts
def case_id(ctx: int, depth: int, seed: int) -> str:
    return f"c{ctx // 1024}k-d{depth}-s{seed}"


def build_case(ctx: int, depth: int, seed: int, max_new: int = 32) -> dict:
    import gen_spec_workloads as gw
    import occ_load
    n = occ_load.blocks_for(max(1024, ctx - max_new - 300))
    blocks = gw._repo_blocks(n, gw.seed_of("novel_code", f"nn{ctx // 1024}K", depth))
    h = hashlib.sha256(f"nn:{seed}:{ctx}:{depth}".encode()).hexdigest()
    code = str(int(h[:8], 16) % 900000 + 100000)
    k = int(h[8:12], 16) % 9000 + 1000
    head = LOT_FMT.format(k=k)
    at = min(len(blocks), max(0, round(len(blocks) * depth / 100)))
    before = "".join(blocks[:at])
    prefix = before + NOTE_FMT.format(head=head, code="").rstrip(" .\n")        # text up to and including "is": the digits are the next tokens
    body = before + NOTE_FMT.format(head=head, code=code) + "".join(blocks[at:])
    text = body + QUESTION.format(k=k)
    return {"id": case_id(ctx, depth, seed), "ctx": ctx, "depth": depth, "seed": seed, "blocks": n, "filler_blocks_before": at, "lot": k, "expected": code, "max_new": max_new,
            "messages": [{"role": "user", "content": text}], "prefix_messages": [{"role": "user", "content": prefix}],
            "prompt_sha256": hashlib.sha256(text.encode()).hexdigest(), "prefix_chars": len(prefix), "chars": len(text)}


def seeds_of(s: str) -> list[int]:
    return list(range(1, int(s) + 1)) if "," not in s and int(s) < 100 else [int(x) for x in s.split(",")]


def ints(s: str) -> list[int]:
    return [int(x) for x in s.split(",") if x]


def cmd_gen(a) -> int:
    out = pathlib.Path(a.out)
    (out / "prompts").mkdir(parents=True, exist_ok=True)
    cases = []
    for ctx in ints(a.contexts):
        for d in ints(a.depths):
            for s in seeds_of(a.seeds):
                c = build_case(ctx, d, s, a.max_new)
                (out / "prompts" / f"{c['id']}.json").write_text(json.dumps(c) + "\n")
                cases.append({k: v for k, v in c.items() if k not in ("messages", "prefix_messages")})
    (out / "manifest.json").write_text(json.dumps({"idx_block": IDX_BLOCK, "cases": cases}, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"cases": len(cases), "dir": str(out)}))
    return 0


def load_manifest(out: pathlib.Path) -> dict:
    return json.loads((out / "manifest.json").read_text())


def load_case(out: pathlib.Path, cid: str) -> dict:
    return json.loads((out / "prompts" / f"{cid}.json").read_text())


def select(man: dict, contexts, depths, seeds) -> list[dict]:
    return [c for c in man["cases"] if c["ctx"] in contexts and c["depth"] in depths and c["seed"] in seeds]


# ------------------------------------------------------------------ scoring and watch parsing
def score_answer(text: str, expected: str) -> dict:
    """exact: the six digits appear; wrong_digits: a six-digit run that is not the code; no_number: no six-digit run (a refusal or an evasion)."""
    runs = re.findall(r"\d{6}", re.sub(r"(?<=\d)[ ,._-](?=\d)", "", text or ""))
    kind = "exact" if expected in (text or "") or expected in runs else ("wrong_digits" if runs else "no_number")
    return {"retrieved": kind == "exact", "kind": kind, "found_runs": runs[:4]}


def parse_watch(text: str) -> list[dict]:
    recs = []
    for ln in (text or "").splitlines():
        m = WATCH_RE.search(ln)
        if not m:
            continue
        g = m.groupdict()
        num = lambda v: float(v) if v not in (None, "") else math.nan   # noqa: E731
        recs.append({"tag": g["tag"], "window": int(g["win"]), "phase": "prefill" if g["pre"] else "decode", "layer": int(g["l0"] if g["pre"] else g["l1"]), "row": None if g["pre"] else int(g["row"]),
                     "pos": int(g["pos"]), "n_kv": int(g["nkv"]), "rank": int(g["rank"]), "tie": int(g["tie"]), "n_blocks": int(g["nbid"]), "width": int(g["width"]),
                     "score": num(g["score"]), "cut": num(g["cut"]), "selected": g["sel"] == "1", "sel_blocks": int(g["selb"])})
    return recs


def _q(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))] if xs else None


def summarize_watch(recs: list[dict], expect_width: int | None = None) -> dict:
    """Membership and rank-versus-cutoff of the watched block. margin = score - cut (positive: above the selection's lowest kept block score). rank is 1-based among n_blocks, `tie` the blocks tied below it."""
    def part(rs):
        if not rs:
            return {"records": 0}
        mem = [r["selected"] for r in rs]
        mg = [r["score"] - r["cut"] for r in rs if not (math.isnan(r["score"]) or math.isnan(r["cut"]))]
        by_layer: dict[int, list[bool]] = {}
        for r in rs:
            by_layer.setdefault(r["layer"], []).append(r["selected"])
        return {"records": len(rs), "member_fraction": sum(mem) / len(mem), "layers": len(by_layer), "layers_always_selected": sum(all(v) for v in by_layer.values()),
                "layers_never_selected": sum(not any(v) for v in by_layer.values()), "missed_layers": sorted(l for l, v in by_layer.items() if not all(v)),
                "rank_median": statistics.median(r["rank"] for r in rs), "rank_p90": _q([r["rank"] for r in rs], 0.9), "rank_max": max(r["rank"] for r in rs),
                "margin_min": min(mg) if mg else None, "margin_median": statistics.median(mg) if mg else None}
    pre = [r for r in recs if r["phase"] == "prefill"]
    dec = [r for r in recs if r["phase"] == "decode"]
    widths = sorted({r["width"] for r in recs})
    s = {"prefill": part(pre), "decode": part(dec), "all": part(recs), "widths": widths, "windows": len({r["window"] for r in dec})}
    dw = sorted({r["width"] for r in dec})                  # the prefill rows keep the original budget (2051) in every arm; the arm's width applies to decode/verify rows
    s["decode_widths"] = dw
    s["width_matches_arm"] = None if expect_width is None or not dw else dw == [expect_width]
    return s


def cmd_parse_log(a) -> int:
    recs = []
    for f in a.files:
        recs += parse_watch(pathlib.Path(f).read_text(errors="replace"))
    print(json.dumps({"summary": summarize_watch(recs, a.expect_width), "block": a.block}, indent=1, default=str))
    return 0


# ------------------------------------------------------------------ servers
def check_arm(arm: str, cmd: list[str]) -> list[str]:
    fp8 = "--indexer-fp8" in cmd
    errs = []
    if ARMS[arm]["fp8"] != fp8:
        errs.append(f"arm {arm} {'needs' if ARMS[arm]['fp8'] else 'forbids'} --indexer-fp8 in the server command")
    return errs


def arm_env(arm: str, block: int | None = None, scores: bool = False) -> dict:
    env = {"BASALT_QSA_FP8_BUDGET_MULT": ARMS[arm]["mult"]} if ARMS[arm]["mult"] else {}
    if block is not None:
        env["BASALT_QSA_WATCH_BLOCK"] = str(block)
        if scores:
            env["BASALT_QSA_WATCH_SCORES"] = "1"
    return env


class Server:
    def __init__(self, cmd, base_url, prefix, env, ctx):
        import proc_scope
        self.cmd = [c.replace("{CTX}", str(ctx)) for c in cmd]
        self.env, self.srv = env, proc_scope.OwnedServer(self.cmd, base_url, prefix)
        self.prefix = prefix

    def __enter__(self):
        self.saved = {k: os.environ.get(k) for k in ("BASALT_QSA_FP8_BUDGET_MULT", "BASALT_QSA_WATCH_BLOCK", "BASALT_QSA_WATCH_SCORES")}
        for k in self.saved:
            os.environ.pop(k, None)
        os.environ.update(self.env)
        self.engine_logs = {f: f.stat().st_size for f in self._engine_log_files()}      # the watch lines go to the engine log, appended across servers
        self.ok = self.srv.start()
        return self

    def __exit__(self, *e):
        self.stop_record = self.srv.stop()
        for k, v in self.saved.items():
            os.environ.pop(k, None)
            if v is not None:
                os.environ[k] = v

    @staticmethod
    def _engine_log_files() -> list:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.join(os.environ.get("HOME", ""), ".cache")
        return sorted(pathlib.Path(base).glob("basalt/*/engine.log"))
    def engine_log_text(self) -> str:
        t = ""
        for f in self._engine_log_files():
            with open(f, "rb") as fh:
                fh.seek(getattr(self, "engine_logs", {}).get(f, 0))
                t += fh.read().decode(errors="replace")
        return t
    def logs(self) -> str:
        return self.engine_log_text() + "".join(pathlib.Path(self.prefix + s).read_text(errors="replace") if pathlib.Path(self.prefix + s).exists() else "" for s in (".stdout", ".stderr"))


def ask(base_url: str, msgs: list[dict], max_new: int) -> dict:
    import spec_bench_client as sbc
    raw = sbc.stream_chat(base_url, msgs, max_new)
    m = sbc.request_metrics(raw)
    m["text"] = raw.get("text") or ""
    m["stamps"] = raw.get("stamps")
    return m


def cmd_calibrate(a) -> int:
    out = pathlib.Path(a.out)
    man = load_manifest(out)
    cmd = a.server
    if "--indexer-fp8" in cmd:
        print("calibrate: use the FP32 (arm A) server command", file=sys.stderr)
        return 2
    cs = select(man, ints(a.contexts), ints(a.depths), seeds_of(a.seeds))
    by_ctx: dict[int, list[dict]] = {}
    for c in cs:
        by_ctx.setdefault(c["ctx"], []).append(c)
    for ctx, group in by_ctx.items():
        with Server(cmd, a.base_url, str(out / "calibrate" / f"c{ctx // 1024}k" / "server"), {}, ctx) as s:
            if not s.ok:
                print(f"calibrate: server for {ctx} did not become healthy", file=sys.stderr)
                return 1
            one = ask(a.base_url, [{"role": "user", "content": "."}], 1)
            overhead = (one["prompt_tokens"] or 0) - 1                       # lead + tail template tokens around a one-token body
            for c in group:
                cs_full = load_case(out, c["id"])
                r = ask(a.base_url, cs_full["prefix_messages"], 1)
                body = (r["prompt_tokens"] or 0) - overhead
                pos = a.lead_tokens + body                                    # cell of the first digit token
                c.update({"template_overhead_tokens": overhead, "needle_pos": pos, "needle_block": pos // IDX_BLOCK, "needle_block_end": (pos + 5) // IDX_BLOCK, "calibration_ok": bool(r["counts_valid"] or r["prompt_tokens"])})
                print(json.dumps({"case": c["id"], "pos": pos, "block": c["needle_block"]}))
    ids = {c["id"]: c for c in cs}
    man["cases"] = [ids.get(c["id"], c) for c in man["cases"]]
    man["lead_tokens"] = a.lead_tokens
    (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    return 0


def cmd_run(a) -> int:
    out = pathlib.Path(a.out)
    man = load_manifest(out)
    errs = check_arm(a.arm, a.server)
    if errs or not a.server:
        print("run: " + "; ".join(errs or ["no server command after --"]), file=sys.stderr)
        return 2
    cs = select(man, ints(a.contexts), ints(a.depths), seeds_of(a.seeds))
    if a.mode == "watch" and any("needle_block" not in c for c in cs):
        print("run: watch mode needs `calibrate` first (needle_block missing)", file=sys.stderr)
        return 2
    base = out / a.arm / a.mode
    ok = True
    groups = [[c] for c in cs] if a.mode == "watch" else [[c for c in cs if c["ctx"] == x] for x in sorted({c["ctx"] for c in cs})]
    for g in groups:
        block = (g[0]["needle_block"] + a.watch_offset) if a.mode == "watch" else None
        first = g[0]
        sdir = base / (first["id"] if a.mode == "watch" else f"c{first['ctx'] // 1024}k")
        with Server(a.server, a.base_url, str(sdir / "server"), arm_env(a.arm, block, a.watch_scores), first["ctx"] + 2048) as s:
            if not s.ok:
                print(json.dumps({"server": "did not become healthy", "case": first["id"]}))
                ok = False
                continue
            for c in g:
                full = load_case(out, c["id"])
                m = ask(a.base_url, full["messages"], c["max_new"])
                row = {"case": c["id"], "arm": a.arm, "mode": a.mode, "ctx": c["ctx"], "depth": c["depth"], "seed": c["seed"], "expected": c["expected"], "prompt_sha256": c["prompt_sha256"],
                       "prompt_tokens": m["prompt_tokens"], "completion_tokens": m["completion_tokens"], "ok": bool(m["counts_valid"]), "status": m["status"], "error": m["error"],
                       "ttft_s": m["ttft_s"], "elapsed_s": m["elapsed_s"], "finish_reason": m["finish_reason"], "text_head": m["text"][:160], **score_answer(m["text"], c["expected"])}
                ok = ok and row["ok"]
                d = base / c["id"]
                d.mkdir(parents=True, exist_ok=True)
                (d / "result.json").write_text(json.dumps(row, indent=1, sort_keys=True) + "\n")
                print(json.dumps({k: row[k] for k in ("case", "arm", "kind", "ok")}))
        if a.mode == "watch":
            recs = parse_watch(s.logs())
            summ = summarize_watch(recs, ARMS[a.arm]["width"])
            (base / first["id"] / "watch.json").write_text(json.dumps({"block": block, "needle_pos": first.get("needle_pos"), "arm": a.arm, "expected_width": ARMS[a.arm]["width"], "summary": summ, "records": recs}, indent=1, sort_keys=True, default=str) + "\n")
            if not recs:
                print(json.dumps({"warning": "no watch records in the server log", "case": first["id"]}))
        (sdir / "stop.json").write_text(json.dumps(getattr(s, "stop_record", {}), default=str) + "\n")
    return 0 if ok else 1


# ------------------------------------------------------------------ throughput, concurrency, VRAM
class Smi(threading.Thread):
    def __init__(self, period=0.5):
        super().__init__(daemon=True)
        self.period, self.rows, self.stop_ev = period, [], threading.Event()

    def run(self):
        t0 = time.monotonic()
        while not self.stop_ev.is_set():
            try:
                o = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits", "-i", "0"], capture_output=True, text=True, timeout=10).stdout.split(",")
                self.rows.append({"t_s": round(time.monotonic() - t0, 2), "used_mib": float(o[0]), "total_mib": float(o[1])})
            except Exception:    # noqa: BLE001 - a failed sample is a missing sample
                pass
            self.stop_ev.wait(self.period)


def common_window(recs: list[dict]) -> dict:
    """Active-session assertion from the client streams: every session has produced its first token before any session ends. Returns the common interval and the per-session event rate inside it."""
    firsts = [r["stamps"][0] for r in recs if r.get("stamps")]
    ends = [r["stamps"][-1] for r in recs if r.get("stamps")]
    if len(firsts) != len(recs) or not recs:
        return {"active_sessions": 0, "asserted": False, "reason": "a session produced no tokens"}
    w0, w1 = max(firsts), min(ends)
    n = len(recs)
    if w1 <= w0:
        return {"active_sessions": 0, "asserted": False, "reason": "no common decode interval", "interval_s": w1 - w0}
    ev = [sum(1 for t in r["stamps"] if w0 <= t <= w1) for r in recs]
    return {"active_sessions": n, "asserted": True, "interval_s": w1 - w0, "events_in_interval": ev, "per_session_events_per_s": [e / (w1 - w0) for e in ev]}


def run_level(base_url: str, ctx: int, n: int, max_new: int) -> dict:
    import occ_load
    reqs = [occ_load.occupied_messages(ctx, max_new, i)[1] for i in range(n)]
    res: list = [None] * n
    bar = threading.Barrier(n)

    def one(i):
        bar.wait()
        res[i] = ask(base_url, reqs[i], max_new)
    ts = [threading.Thread(target=one, args=(i,)) for i in range(n)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    return {"level": n, "common": common_window(res), "sessions": [{**{k: r.get(k) for k in ("prompt_tokens", "completion_tokens", "ttft_s", "elapsed_s", "decode_tok_s", "error")}, "ok": bool(r.get("counts_valid"))} for r in res]}


def cmd_throughput(a) -> int:
    out = pathlib.Path(a.out) / a.arm / "throughput" / f"c{a.target_context // 1024}k"
    out.mkdir(parents=True, exist_ok=True)
    errs = check_arm(a.arm, a.server)
    if errs or not a.server:
        print("throughput: " + "; ".join(errs or ["no server command after --"]), file=sys.stderr)
        return 2
    mr = a.server[a.server.index("--max-running") + 1] if "--max-running" in a.server else "1"
    if int(mr) < a.agents:
        print(f"throughput: the server needs --max-running >= {a.agents} (has {mr})", file=sys.stderr)
        return 2
    smi = Smi()
    smi.start()
    time.sleep(1.5)
    baseline = smi.rows[-1]["used_mib"] if smi.rows else None
    levels = []
    with Server(a.server, a.base_url, str(out / "server"), arm_env(a.arm), a.target_context + 2048) as s:
        if not s.ok:
            smi.stop_ev.set()
            print(json.dumps({"server": "did not become healthy"}))
            return 1
        time.sleep(2)
        loaded = smi.rows[-1]["used_mib"] if smi.rows else None
        for n in (1, a.agents):
            lv = run_level(a.base_url, a.target_context, n, a.max_new)
            levels.append(lv)
            print(json.dumps({"level": n, "asserted": lv["common"]["asserted"], "active": lv["common"]["active_sessions"]}))
    smi.stop_ev.set()
    smi.join(5)
    logs = s.logs()
    done = [{"session": int(m[1]), "prompt": int(m[2]), "cached": int(m[3]), "total_s": float(m[4]), "tg": int(m[6]), "decode_tok_s": float(m[7])} for m in DONE_RE.finditer(logs)]
    free = [int(x) for x in FREE_RE.findall(logs)]
    peak = max((r["used_mib"] for r in smi.rows), default=None)
    rec = {"arm": a.arm, "target_context": a.target_context, "agents": a.agents, "max_running": int(mr), "levels": levels, "server_done": done,
           "engine_free_mib_after_load": free[-1] if free else None, "vram": {"baseline_used_mib": baseline, "loaded_used_mib": loaded, "peak_used_mib": peak, "samples": len(smi.rows),
           "peak_minus_loaded_mib": (peak - loaded) if peak is not None and loaded is not None else None},
           "assertion": {"active_sessions_single": levels[0]["common"]["active_sessions"], "active_sessions_multi": levels[1]["common"]["active_sessions"], "multi_asserted": levels[1]["common"]["asserted"]},
           "note": "per-session workspace = (loaded_used_mib at max-running N - at max-running 1) / (N-1) across runs; `report` computes it from the throughput records of the same arm"}
    (out / "throughput.json").write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    (out / "gpu.jsonl").write_text("".join(json.dumps(r) + "\n" for r in smi.rows))
    return 0 if rec["assertion"]["multi_asserted"] else 1


# ------------------------------------------------------------------ teacher-forced KLD
def cmd_kld_prep(a) -> int:
    out, ids = pathlib.Path(a.out), pathlib.Path(a.ids_dir)
    n = 0
    for c in load_manifest(out)["cases"]:
        p, q = ids / f"{c['id']}.prompt.ids", ids / f"{c['id']}.answer.ids"
        if not (p.exists() and q.exists()):
            continue
        pi, qi = p.read_text().split(), q.read_text().split()
        d = out / "kld" / c["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "ids.txt").write_text(" ".join(pi + qi) + "\n")
        (d / "gen.txt").write_text(f"GEN 1 temperature=0 score={max(1, len(pi) - a.score_tail)} score_top=256 ppl_t=1\n")
        n += 1
    print(json.dumps({"prepared": n}))
    return 0 if n else 1


def kld_case(ref_text: str, new_text: str) -> dict:
    import agreement_parse as ap
    r, n = ap.parse_score_tsv(ref_text), ap.parse_score_tsv(new_text)
    common = sorted(set(r) & set(n))
    if not common:
        return {"positions": 0}
    k = [ap.kld(r[p]["alts"], n[p]["alts"]) for p in common]
    d = [n[p]["nll"] - r[p]["nll"] for p in common]
    return {"positions": len(common), "kld_mean": sum(k) / len(k), "kld_max": max(k), "dnll_mean": sum(d) / len(d), "dnll_max_abs": max(abs(x) for x in d),
            "target_flips": sum(r[p]["target"] != n[p]["target"] for p in common)}


def cmd_kld_score(a) -> int:
    out = pathlib.Path(a.out)
    arms = a.arms.split(",")
    res: dict = {}
    for d in sorted((out / "kld").glob("*/")):
        ref = d / f"{arms[0]}.scores.tsv"
        if not ref.exists():
            continue
        for arm in arms[1:]:
            f = d / f"{arm}.scores.tsv"
            if f.exists():
                res.setdefault(arm, {})[d.name] = kld_case(ref.read_text(), f.read_text())
    (out / "kld.json").write_text(json.dumps({"reference": arms[0], "arms": res}, indent=1, sort_keys=True) + "\n")
    print(json.dumps({arm: len(v) for arm, v in res.items()}))
    return 0


# ------------------------------------------------------------------ report
def cmd_report(a) -> int:
    out = pathlib.Path(a.out)
    rep: dict = {"retrieval": {}, "watch": {}, "throughput": {}, "workspace": {}}
    for arm in ARMS:
        rows = [json.loads(p.read_text()) for p in sorted((out / arm).glob("*/c*-d*-s*/result.json"))]
        for mode in ("retrieve", "watch"):
            rs = [r for r in rows if r["mode"] == mode]
            if rs:
                by: dict = {}
                for r in rs:
                    by.setdefault(f"{r['ctx'] // 1024}K/d{r['depth']}", []).append(r["retrieved"])
                rep["retrieval"].setdefault(arm, {})[mode] = {"exact": sum(r["retrieved"] for r in rs), "n": len(rs), "kinds": {k: sum(r["kind"] == k for r in rs) for k in ("exact", "wrong_digits", "no_number")},
                                                               "by_context_depth": {k: f"{sum(v)}/{len(v)}" for k, v in sorted(by.items())}}
        ws = [json.loads(p.read_text()) for p in sorted((out / arm / "watch").glob("*/watch.json"))]
        if ws:
            sm = [w["summary"]["decode"] for w in ws if w["summary"]["decode"]["records"]]
            rep["watch"][arm] = {"cases": len(ws), "decode_member_fraction_mean": statistics.fmean(s["member_fraction"] for s in sm) if sm else None,
                                 "cases_with_a_missed_layer": sum(bool(s["missed_layers"]) for s in sm), "width_matches_arm": [w["summary"]["width_matches_arm"] for w in ws].count(True), "min_margin": min((s["margin_min"] for s in sm if s["margin_min"] is not None), default=None)}
        for p in sorted((out / arm / "throughput").glob("*/throughput.json")):
            t = json.loads(p.read_text())
            rep["throughput"].setdefault(arm, {})[f"{t['target_context'] // 1024}K"] = {"max_running": t["max_running"], "single_server_tok_s": [x["decode_tok_s"] for x in t["server_done"]][:1], "active_multi": t["assertion"]["active_sessions_multi"],
                                                                                    "asserted": t["assertion"]["multi_asserted"], "loaded_used_mib": t["vram"]["loaded_used_mib"], "peak_used_mib": t["vram"]["peak_used_mib"], "engine_free_mib": t["engine_free_mib_after_load"]}
    for arm, per in rep["throughput"].items():
        for ctx, t in per.items():
            rep["workspace"].setdefault(arm, {})[ctx] = {"max_running": t["max_running"], "loaded_used_mib": t["loaded_used_mib"]}
    (out / "report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    print(json.dumps(rep["retrieval"]))
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    server = argv[argv.index("--") + 1:] if "--" in argv else []
    head = argv[:argv.index("--")] if "--" in argv else argv
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sp = ap.add_subparsers(dest="cmd", required=True)

    def common(p, ctx=True):
        p.add_argument("--out", required=True)
        if ctx:
            p.add_argument("--contexts", default=",".join(map(str, CONTEXTS)))
            p.add_argument("--depths", default=",".join(map(str, DEPTHS)))
            p.add_argument("--seeds", default="3")
    g = sp.add_parser("gen"); common(g); g.add_argument("--max-new", type=int, default=32); g.set_defaults(f=cmd_gen)
    c = sp.add_parser("calibrate"); common(c); c.add_argument("--base-url", required=True); c.add_argument("--lead-tokens", type=int, default=3); c.set_defaults(f=cmd_calibrate)
    r = sp.add_parser("run"); common(r); r.add_argument("--arm", choices=sorted(ARMS), required=True); r.add_argument("--mode", choices=["retrieve", "watch"], required=True)
    r.add_argument("--base-url", required=True); r.add_argument("--watch-offset", type=int, default=0, help="blocks added to the calibrated needle block"); r.add_argument("--watch-scores", action="store_true", help="BASALT_QSA_WATCH_SCORES=1: every window row")
    r.set_defaults(f=cmd_run)
    t = sp.add_parser("throughput"); common(t, False); t.add_argument("--arm", choices=sorted(ARMS), required=True); t.add_argument("--target-context", type=int, required=True)
    t.add_argument("--base-url", required=True); t.add_argument("--agents", type=int, default=6); t.add_argument("--max-new", type=int, default=512); t.set_defaults(f=cmd_throughput)
    k = sp.add_parser("kld-prep"); common(k, False); k.add_argument("--ids-dir", required=True); k.add_argument("--score-tail", type=int, default=0, help="also score this many positions before the answer (the question text)"); k.set_defaults(f=cmd_kld_prep)
    ks = sp.add_parser("kld-score"); common(ks, False); ks.add_argument("--arms", default="A,B,C"); ks.set_defaults(f=cmd_kld_score)
    pl = sp.add_parser("parse-log"); pl.add_argument("files", nargs="+"); pl.add_argument("--block", type=int); pl.add_argument("--expect-width", type=int); pl.set_defaults(f=cmd_parse_log)
    rp = sp.add_parser("report"); common(rp, False); rp.set_defaults(f=cmd_report)
    a = ap.parse_args(head)
    a.server = server
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
