#!/usr/bin/env python3
"""SPECTRE counters derived from what the control engine already prints. CPU only; reads files, runs nothing.

Inputs
  generate-mode stdout   `speculation`, `window sizes`, `suffix drafts`, `accepted per round`, `verify window`, `mtp`, `output  :`
                         lines (src/models/qwen4exp/cli/report.cpp print_speculation, load/decode.cpp); with patch 0004 also `spectre counters`
  server /metrics text   basalt_draft_tokens_total, basalt_draft_tokens_accepted_total, basalt_generation_tokens_total (serve/prometheus.py:202-205)
  server --draft-log     `W <T> <accepted> <from_lookup> <pre_ms> <window_ms> <post_ms> [confidences]` (program/serve/session_engine.cpp:1016-1020)
  server `DONE` lines    `DONE <generated> <prompt> <prompt ms> <decode ms> <finish> <accepted> <offered> <reused> [hits] [lookups] [ram blobs]
                         [file blobs] [file MB] [read] [offloaded] [windows]` (program/serve/request_finish.cpp:115; `windows` is the last field,
                         absent on an older server). finish is stop for an EOS end and length for a --max-tokens end.
Definitions (all from load/decode.cpp, read in docs/SPECTRE_COUNTERS.md)
  a window of width T carries T-1 drafts; the verifier always yields one more token (the bonus), so a window commits a+1 tokens;
  engine committed = drafts_accepted + rounds; delivered = the `output  :` ids; the difference is the tokens of the last window
  that were not delivered because the run stopped inside it (EOS or --max-new).
    python3 tools/wildfire/spec_counters.py STDOUT [--metrics FILE] [--draft-log FILE] [--done-log FILE] [--json]
"""
from __future__ import annotations
import argparse
import json
import re
import sys

NUM = r"(-?\d+(?:\.\d+)?)"


def _hist(line: str, prefix: str) -> dict[int, int]:
    return {int(k): int(v) for k, v in re.findall(prefix + r"(\d+):(\d+)", line)}


def parse_report(text: str) -> dict:
    """Parse a generate-mode stdout. Lines that are absent give absent keys, never zeros."""
    r: dict = {}
    for line in text.splitlines():
        if line.startswith("speculation "):
            m = re.search(r"(\d+) rounds of (\d+), drafts accepted (\d+) of (\d+) \(" + NUM + r"\), " + NUM + r" tokens per round", line)
            if m:
                r.update(rounds=int(m[1]), verify_width_cap=int(m[2]), drafts_accepted=int(m[3]), drafts_offered=int(m[4]),
                         accept_rate=float(m[5]), tokens_per_round_engine=float(m[6]))
        elif line.startswith("window sizes"):
            r["window_hist"] = _hist(line, r"T")
        elif line.startswith("suffix drafts"):
            m = re.search(r"(\d+) windows, drafts accepted (\d+) of (\d+)", line)
            if m:
                r.update(lookup_windows=int(m[1]), lookup_accepted=int(m[2]), lookup_offered=int(m[3]))
        elif line.startswith("accepted per round"):
            r["accepted_hist"] = _hist(line, r"(?<=\s)")
        elif line.startswith("verify window"):
            m = re.search(r"wait for rings " + NUM + r"\s+pool " + NUM + r"\s+host " + NUM + r"\s+commit " + NUM + r" ms/round", line)
            if m:
                r["verify_ms_per_round"] = {"wait": float(m[1]), "pool": float(m[2]), "host": float(m[3]), "commit": float(m[4])}
        elif line.startswith("mtp "):
            m = re.search(NUM + r" ms/round drafting \((\d+) rounds\)", line)
            if m:
                r.update(draft_ms_per_round=float(m[1]), draft_rounds=int(m[2]))
        elif line.startswith("spectre counters"):
            m = re.search(r"non-lookup windows (\d+) \(T>1\), drafts accepted (\d+) of (\d+); lookup windows (\d+), drafts accepted (\d+) of (\d+); "
                          r"windows cut short by EOS (\d+) \((\d+) tokens not delivered\), tokens cut by --max-new (\d+)", line)
            if m:
                r["spectre"] = dict(zip(("nonlookup_windows", "nonlookup_accepted", "nonlookup_offered", "lookup_windows", "lookup_accepted",
                                         "lookup_offered", "eos_windows", "eos_tokens_cut", "maxnew_tokens_cut"), map(int, m.groups())))
        elif line.startswith("output  :"):
            r["output_ids"] = [int(x) for x in line.split(":", 1)[1].split()]
        elif line.startswith("decode "):
            m = re.search(r"(\d+) tokens in " + NUM + r" ms", line)
            if m:
                r.update(decode_tokens=int(m[1]), decode_ms=float(m[2]))
    return r


SOURCES = ("mtp", "dflash2", "lookup", "forced_oracle", "placeholder")   # placeholder: a window slot no drafter filled (token 0), never a proposal
NATURAL = ("mtp", "dflash2", "lookup")
def parse_proposal_log(text: str) -> list[dict]:
    """`BASALT_QWEN4_PROPOSAL_LOG` (patch 0013): one JSON object per verified window,
    {window, session, pos, T, source, corrupted, anchor, proposals[T-1], target_rows[T], sampled[T], accepted, reject_row, committed[accepted+1], verify_rows[T]}.
    target_rows[j] is the verifier's argmax at row j (its prediction for window offset j+1), sampled[j] the token the verifier's sampler drew there;
    proposal i (window offset i+1) is checked against row i. Blank lines are skipped; a line that is not an object is an error, never ignored."""
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        rec = json.loads(line)
        if not isinstance(rec, dict):
            raise ValueError(f"proposal log line {n}: not an object")
        out.append(rec)
    return out
def check_proposal_record(r: dict) -> list[str]:
    """Internal consistency of one window record; returns the violations (empty = consistent)."""
    v = []
    P, T = r["proposals"], r["T"]
    if r["source"] not in SOURCES:
        v.append(f"window {r.get('window')}: unknown source {r['source']!r}")
    if len(P) != T - 1:
        v.append(f"window {r['window']}: {len(P)} proposals for T={T}")
    for k in ("target_rows", "sampled", "verify_rows"):
        if len(r[k]) != T:
            v.append(f"window {r['window']}: {k} has {len(r[k])} entries for T={T}")
    if v:
        return v
    a = 0
    while a < len(P) and P[a] == r["sampled"][a]:
        a += 1
    if r["accepted"] != a:
        v.append(f"window {r['window']}: accepted {r['accepted']} but the proposals match the sampled ids for {a} rows")
    if r["reject_row"] != (a if a < len(P) else None):
        v.append(f"window {r['window']}: reject_row {r['reject_row']} != {a if a < len(P) else None}")
    if r["committed"] != P[:r["accepted"]] + [r["sampled"][r["accepted"]]]:
        v.append(f"window {r['window']}: committed tokens are not the accepted proposals plus the verifier's token")
    return v
def source_counters(records: list[dict]) -> dict:
    """Proposals, accepted and windows kept apart per source (mtp, dflash2, lookup, forced_oracle). A window with corrupted=true (--spec-corrupt)
    or source forced_oracle (--spec-oracle) is counted under its own key and is never part of `natural`, so a forced teacher token is not
    natural acceptance. `false_rejections`: a proposal equal to the verifier's argmax that the verifier did not accept (sampled differs);
    under greedy decoding that is a verification defect, under sampling it is the sampler. Position and rejection histograms are for natural windows."""
    per = {s: {"windows": 0, "offered": 0, "accepted": 0} for s in SOURCES}
    forced_corrupt = {"windows": 0, "offered": 0, "accepted": 0}
    nat = {"windows": 0, "offered": 0, "accepted": 0, "false_rejections": 0, "first_proposal_windows": 0, "first_proposal_accepted": 0,
           "accepted_by_position": {}, "offered_by_position": {}, "reject_row_hist": {}, "committed_tokens": 0}
    for r in records:
        s = r["source"]
        per[s]["windows"] += 1
        per[s]["offered"] += len(r["proposals"])
        per[s]["accepted"] += r["accepted"]
        if r.get("corrupted"):
            for k, x in (("windows", 1), ("offered", len(r["proposals"])), ("accepted", r["accepted"])):
                forced_corrupt[k] += x
        if s not in NATURAL or r.get("corrupted"):
            continue
        nat["windows"] += 1
        nat["offered"] += len(r["proposals"])
        nat["accepted"] += r["accepted"]
        nat["committed_tokens"] += len(r["committed"])
        for i in range(len(r["proposals"])):
            nat["offered_by_position"][i] = nat["offered_by_position"].get(i, 0) + 1
            if i < r["accepted"]:
                nat["accepted_by_position"][i] = nat["accepted_by_position"].get(i, 0) + 1
        if r["proposals"]:
            nat["first_proposal_windows"] += 1
            nat["first_proposal_accepted"] += int(r["accepted"] > 0)
        if r["reject_row"] is not None:
            k = r["reject_row"]
            nat["reject_row_hist"][k] = nat["reject_row_hist"].get(k, 0) + 1
            if r["proposals"][k] == r["target_rows"][k] and r["proposals"][k] != r["sampled"][k]:
                nat["false_rejections"] += 1
    nat["accept_rate"] = nat["accepted"] / nat["offered"] if nat["offered"] else None
    return {"per_source": per, "corrupted": forced_corrupt, "natural": nat,
            "violations": [x for r in records for x in check_proposal_record(r)]}
def parse_metrics(text: str) -> dict:
    """The speculation counters of a Prometheus text exposition (one model label); the other series are ignored."""
    want = {"basalt_draft_tokens_total": "drafts_offered", "basalt_draft_tokens_accepted_total": "drafts_accepted",
            "basalt_generation_tokens_total": "generation_tokens", "basalt_prompt_tokens_total": "prompt_tokens"}
    out: dict = {}
    for line in text.splitlines():
        if line.startswith("#") or not line.strip():
            continue
        m = re.match(r"([a-zA-Z_:][a-zA-Z0-9_:]*)(\{[^}]*\})?\s+(\S+)\s*$", line)
        if m and m[1] in want:
            out[want[m[1]]] = out.get(want[m[1]], 0) + float(m[3])
    return {k: int(v) for k, v in out.items()}


def parse_draft_log(text: str) -> dict:
    """`--draft-log` of the server: one `W` line per window. Splits windows and drafts by source and times the three phases of a round.
    pre = round start to window launch (lookup and draft preparation), window = verifier run and accept, post = commit and next draft."""
    w = []
    for line in text.splitlines():
        p = line.split()
        if len(p) >= 7 and p[0] == "W":
            w.append({"T": int(p[1]), "a": int(p[2]), "lookup": p[3] == "1", "pre_ms": float(p[4]), "window_ms": float(p[5]), "post_ms": float(p[6])})
    out: dict = {"windows": len(w)}
    for name, sel in (("lookup", [x for x in w if x["lookup"]]), ("drafter", [x for x in w if not x["lookup"]])):
        out[name] = {"windows": len(sel), "drafts_offered": sum(x["T"] - 1 for x in sel), "drafts_accepted": sum(x["a"] for x in sel)}
    n = max(1, len(w))
    out["mean_ms"] = {k: sum(x[k] for x in w) / n for k in ("pre_ms", "window_ms", "post_ms")}
    out["width_hist"] = {t: sum(1 for x in w if x["T"] == t) for t in sorted({x["T"] for x in w})}
    return out


DONE_FIELDS = ("generated", "prompt", "prompt_ms", "decode_ms", "finish", "drafts_accepted", "drafts_offered", "reused", "hits", "lookups",
               "ram_blobs", "file_blobs", "file_mb", "read", "offloaded", "windows")
SERVER_DONE_RE = re.compile(r"^\[server\] s(\d+) done\s+pp=(\d+)/(\d+)c\s+([\d.]+)s(?:\s+([\d.]+)t/s)?\s+tg=(\d+)\s+([\d.]+)t/s"
                            r"(?:\s+acc=(\d+)%)?(?:\s+dl=([\d.]+))?\s+ttft=([\d.]+)s\s+end=(\w+)")   # same shape as agent_load.SERVER_DONE_RE
def parse_server_done_line(line: str) -> dict | None:
    """One `[server] sN done  pp=P/Cc S.Ss [R t/s]  tg=G R t/s [acc=A%] [dl=D] ttft=T s end=E` line (the real server's per-request line), else None.
    `decode_ms_derived` is generated / printed decode rate: the server prints no decode milliseconds, so it is derived and named so."""
    m = SERVER_DONE_RE.match(line.strip())
    if not m:
        return None
    g = m.groups()
    rec = {"format": "server", "slot": int(g[0]), "prompt": int(g[1]), "cached": int(g[2]), "prefill_s": float(g[3]), "generated": int(g[5]),
           "decode_tok_s": float(g[6]), "ttft_s": float(g[9]), "finish": g[10]}
    if g[4]:
        rec["prefill_tok_s"] = float(g[4])
    if g[7]:
        rec["acc_pct"] = int(g[7])
    if g[8]:
        rec["tokens_per_window"] = float(g[8])
    if rec["decode_tok_s"] > 0:
        rec["decode_ms_derived"] = rec["generated"] / rec["decode_tok_s"] * 1000.0
    return rec
def parse_done_lines(text: str) -> list[dict]:
    """The server's per-request lines in file order, one dict per request, tagged `format`: batch-mode `DONE ...` lines (stdout of the batch server) and
    server-mode `[server] sN done ...` lines. Trailing optional fields that are absent are absent keys, never zeros."""
    out = []
    for line in text.splitlines():
        srv = parse_server_done_line(line)
        if srv is not None:
            out.append(srv)
            continue
        p = line.split()
        if len(p) < 7 or p[0] != "DONE":
            continue
        rec: dict = {"format": "batch"}
        for name, tok in zip(DONE_FIELDS, p[1:]):
            rec[name] = tok if name == "finish" else (float(tok) if name in ("prompt_ms", "decode_ms", "file_mb") else int(tok))
        out.append(rec)
    return out
def derive_done(recs: list[dict], verify_width_cap: int | None = None) -> dict:
    """Server-mode committed/delivered accounting from DONE lines. committed = drafts accepted + windows (every window commits accepted + 1);
    the surplus over `generated` is what the last window of a request committed past EOS or past --max-tokens. A request without a `windows`
    field cannot be reconciled and is listed in `unreconciled`, never guessed."""
    out: dict = {"requests": 0, "server_format_lines": sum(1 for r in recs if r.get("format") == "server"), "per_request": [], "unreconciled": []}
    recs = [r for r in recs if r.get("format", "batch") == "batch"]   # server-mode lines print no accepted/offered/windows columns: nothing to reconcile
    out["requests"] = len(recs)
    v: list[str] = []
    tot = {"generated": 0, "committed": 0, "windows": 0, "accepted": 0, "offered": 0}
    for i, r in enumerate(recs):
        row = {"generated": r["generated"], "finish": r["finish"], "drafts_accepted": r["drafts_accepted"], "drafts_offered": r["drafts_offered"], "windows": r.get("windows")}
        if r["drafts_accepted"] > r["drafts_offered"]:
            v.append(f"request {i}: accepted {r['drafts_accepted']} > offered {r['drafts_offered']}")
        if r.get("windows") is None:
            out["unreconciled"].append(i)
        else:
            row["committed"] = r["drafts_accepted"] + r["windows"]
            row["undelivered"] = row["committed"] - r["generated"]
            if row["undelivered"] < 0:
                v.append(f"request {i}: generated {r['generated']} exceeds committed {row['committed']} (accepted {r['drafts_accepted']} + windows {r['windows']})")
            elif verify_width_cap is not None and row["undelivered"] > verify_width_cap - 1:
                v.append(f"request {i}: {row['undelivered']} undelivered tokens exceed the {verify_width_cap - 1} a window can cut")
            if r["windows"] > 0 and r["drafts_offered"] > r["windows"] * ((verify_width_cap or 8) - 1):
                v.append(f"request {i}: {r['drafts_offered']} drafts offered in {r['windows']} windows is wider than the verifier")
            if r["finish"] not in ("stop", "length"):
                v.append(f"request {i}: finish {r['finish']!r} is neither stop nor length")
            for k, key in (("generated", "generated"), ("committed", "committed"), ("windows", "windows"), ("accepted", "drafts_accepted"), ("offered", "drafts_offered")):
                tot[k] += row[k] if k == "committed" else r[key]
        out["per_request"].append(row)
    out["totals"] = tot
    out["by_finish"] = {f: sum(1 for r in recs if r["finish"] == f) for f in sorted({r["finish"] for r in recs})}
    out["violations"] = v
    return out
def derive(r: dict) -> dict:
    """The twelve requested counters (docs/SPECTRE_COUNTERS.md) from a parsed report, with every inconsistency listed in `violations`."""
    c: dict = {}
    v: list[str] = []
    rounds = r.get("rounds")
    c["verification_calls"] = rounds
    c["proposals_total"] = r.get("drafts_offered")
    sp = r.get("spectre")
    c["proposals_lookup"] = r.get("lookup_offered")
    c["accepted_lookup"] = r.get("lookup_accepted")
    if r.get("drafts_offered") is not None and r.get("lookup_offered") is not None:
        c["proposals_drafter"] = r["drafts_offered"] - r["lookup_offered"]
        c["accepted_drafter"] = r["drafts_accepted"] - r["lookup_accepted"]
    c["accepted_total"] = r.get("drafts_accepted")
    if c["proposals_total"] is not None:
        c["rejected"] = c["proposals_total"] - c["accepted_total"]
    c["bonus_tokens"] = rounds                                    # one verifier token per window (decode.cpp: window commits a+1)
    if rounds is not None:
        c["committed_engine"] = r["drafts_accepted"] + rounds
        if r.get("tokens_per_round_engine") is not None and abs(c["committed_engine"] / rounds - r["tokens_per_round_engine"]) > 0.005:
            v.append(f"tokens per round {r['tokens_per_round_engine']} != (accepted+rounds)/rounds = {c['committed_engine'] / rounds:.4f}")
    if "output_ids" in r and "committed_engine" in c:
        c["delivered"] = len(r["output_ids"])
        c["eos_truncated_tokens"] = c["committed_engine"] - c["delivered"]
        c["tokens_per_round_delivered"] = c["delivered"] / rounds
        if c["eos_truncated_tokens"] < 0:
            v.append(f"delivered {c['delivered']} exceeds committed {c['committed_engine']}")
    if sp is not None:
        c["eos_truncated_windows"] = sp["eos_windows"]
        if "eos_truncated_tokens" in c and c["eos_truncated_tokens"] != sp["eos_tokens_cut"] + sp["maxnew_tokens_cut"]:
            v.append("spectre counters cut tokens differ from committed - delivered")
    wh = r.get("window_hist")
    if wh and rounds is not None:
        n = sum(wh.values())
        c["verify_width_mean"] = sum(t * k for t, k in wh.items()) / n
        c["verify_width_hist"] = wh
        if n != rounds:
            v.append(f"window sizes sum to {n}, rounds {rounds}")
        if r.get("drafts_offered") is not None and sum((t - 1) * k for t, k in wh.items()) != r["drafts_offered"]:
            v.append("sum over windows of (T-1) differs from drafts offered")
    ah = r.get("accepted_hist")
    if ah and rounds is not None:
        if sum(ah.values()) != rounds:
            v.append(f"accepted per round sums to {sum(ah.values())}, rounds {rounds}")
        if sum(a * k for a, k in ah.items()) != r["drafts_accepted"]:
            v.append("sum of accepted-per-round differs from drafts accepted")
    if r.get("verify_width_cap") is not None and wh and max(wh) > r["verify_width_cap"]:
        v.append("a window is wider than the verifier width")
    if "draft_ms_per_round" in r:
        c["draft_ms_per_round"] = r["draft_ms_per_round"]
        c["draft_rounds"] = r["draft_rounds"]
        if rounds is not None and r["draft_rounds"] != rounds:
            c["draft_rounds_note"] = (f"the drafter ran {r['draft_rounds']} times for {rounds} windows: it does not run after the window that ends the "
                                      "run (load/decode.cpp: `break` before mtp.draft) and its time is per drafter call")
    vm = r.get("verify_ms_per_round")
    if vm:
        c["verify_ms_per_round"] = vm
        c["commit_ms_per_round"] = vm["commit"]       # the commit is the only round part the engine times as commit/rollback; rollback has no counter
    c["violations"] = v
    return c


def derive_metrics(m: dict) -> dict:
    """Server counters, which count offered and accepted drafts of both sources together and have no window or EOS counter."""
    out = dict(m)
    if m.get("drafts_offered"):
        out["accept_rate"] = m["drafts_accepted"] / m["drafts_offered"]
    out["violations"] = [f"accepted {m['drafts_accepted']} > offered {m['drafts_offered']}"] if m.get("drafts_accepted", 0) > m.get("drafts_offered", 0) else []
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("stdout")
    ap.add_argument("--metrics")
    ap.add_argument("--draft-log")
    ap.add_argument("--proposal-log", help="BASALT_QWEN4_PROPOSAL_LOG file (patch 0013): per-source counters")
    ap.add_argument("--done-log", help="server stdout with `DONE` lines (request accounting with the windows column)")
    a = ap.parse_args(argv)
    res = {"report": derive(parse_report(open(a.stdout).read()))}
    if a.metrics:
        res["metrics"] = derive_metrics(parse_metrics(open(a.metrics).read()))
    if a.draft_log:
        res["draft_log"] = parse_draft_log(open(a.draft_log).read())
    if a.proposal_log:
        res["proposals"] = source_counters(parse_proposal_log(open(a.proposal_log).read()))
    if a.done_log:
        res["done"] = derive_done(parse_done_lines(open(a.done_log).read()))
    print(json.dumps(res, indent=1, sort_keys=True))
    return 1 if any(x.get("violations") for x in res.values() if isinstance(x, dict)) else 0


if __name__ == "__main__":
    sys.exit(main())
