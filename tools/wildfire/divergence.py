#!/usr/bin/env python3
"""First-divergence analysis of two `basalt generate` runs from their stdout (and optionally stderr). CPU only.
  divergence.py EVIDENCE_DIR [--out results/wildfire/overdrive2/divergence-existing.json]
      EVIDENCE_DIR holds corr_{ctrl,up}_8K_c256.stdout, corr_ctrl_8K_c1024.stdout, corr_gw_8K_c1024.stdout (+ .stderr)
Evidence classes: the token ids and the first differing index are `measured numerical correctness` (engine output);
window sizes, accepted-per-round histogram and dispatch strings are `engine-log claim`; the round bounds for the divergent index are
`source-derived` arithmetic on the histogram (the stdout carries no per-round order, only the histogram)."""
import argparse
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]


def _ints(s):
    return [int(x) for x in s.split()]


def parse_stdout(text):
    """The summary lines and the prompt/output id lines of one `basalt generate` stdout."""
    r = {}
    m = re.search(r"^speculation\s+(\d+) rounds of (\d+), drafts accepted (\d+) of (\d+) \(([\d.]+)\), ([\d.]+) tokens per round", text, re.M)
    if m:
        r["rounds"], r["max_window"], r["drafts_accepted"], r["drafts_proposed"] = (int(m.group(i)) for i in (1, 2, 3, 4))
        r["acceptance"], r["tokens_per_round"] = float(m.group(5)), float(m.group(6))
    m = re.search(r"^window sizes\s+(.*?)\s+\(", text, re.M)
    if m:
        r["window_sizes"] = {int(k): int(v) for k, v in re.findall(r"T(\d+):(\d+)", m.group(1))}
    m = re.search(r"^suffix drafts\s+(\d+) windows, drafts accepted (\d+) of (\d+)", text, re.M)
    if m:
        r["lookup_windows"], r["lookup_drafts_accepted"], r["lookup_drafts_proposed"] = (int(m.group(i)) for i in (1, 2, 3))
    m = re.search(r"^accepted per round\s+(.*)$", text, re.M)
    if m:
        r["accepted_per_round"] = {int(k): int(v) for k, v in re.findall(r"(\d+):(\d+)", m.group(1))}
    m = re.search(r"^spectre counters\s+non-lookup windows (\d+).*?tokens cut by --max-new (\d+)", text, re.M)
    if m:
        r["non_lookup_windows"], r["cut_by_max_new"] = int(m.group(1)), int(m.group(2))
    m = re.search(r"^prompt\s*:\s*(.*)$", text, re.M)
    if m:
        r["prompt_ids"] = _ints(m.group(1))
    m = re.search(r"^output\s*:\s*(.*)$", text, re.M)
    if m:
        r["output_ids"] = _ints(m.group(1))
    m = re.search(r"^decode\s+(\d+) tokens in ([\d.]+) ms\s+->\s+([\d.]+) tok/s", text, re.M)
    if m:
        r["decode_tokens"], r["decode_ms"], r["decode_tok_s"] = int(m.group(1)), float(m.group(2)), float(m.group(3))
    m = re.search(r"^prefill\s+(\d+) tokens in ([\d.]+) ms", text, re.M)
    if m:
        r["prefill_tokens"], r["prefill_ms"] = int(m.group(1)), float(m.group(2))
    return r


def parse_stderr(text):
    """Dispatch and placement strings from stderr (engine-log claims)."""
    r = {}
    m = re.search(r"^basalt generate: experts (\S+), layers (\S+): decode (.*?), prefill (.*?), CPU tier", text, re.M)
    if m:
        r["expert_formats"], r["layers"], r["decode_path"], r["prefill_path"] = m.groups()
    m = re.search(r"prefill (\d+) tokens in (\d+) chunks.*?resident (\d+), on the CPU (\d+) \(share ([\d.]+)\)", text)
    if m:
        r["prefill_chunks"], r["experts_resident_uses"], r["experts_on_cpu"] = int(m.group(2)), int(m.group(3)), int(m.group(4))
    m = re.search(r"expert cache (\d+) slots", text)
    if m:
        r["expert_cache_slots"] = int(m.group(1))
    m = re.search(r"token graph hit path: (\d+) resident experts", text)
    if m:
        r["resident_experts"] = int(m.group(1))
    m = re.search(r"verify: warning: the device-planned MoE tail is off: (.*)$", text, re.M)
    r["device_planned_tail_off"] = m.group(1) if m else None
    launches = {int(t): int(n) for t, n in re.findall(r"captured the (\d+)-token window .*?, (\d+) programmatic dependent launches", text)}
    if launches:
        r["window_launches"] = launches
    return r


def first_divergence(a, b):
    """Index of the first differing token (None when one is a prefix of the other and lengths are equal)."""
    for i, (x, y) in enumerate(zip(a, b)):
        if x != y:
            return i
    return None if len(a) == len(b) else min(len(a), len(b))


def tokens_per_round(accepted_per_round):
    """Delivered tokens of a round = accepted drafts + 1 (the verified token)."""
    return {k + 1: v for k, v in accepted_per_round.items()}


def round_bounds(accepted_per_round, index):
    """Earliest and latest 1-based round that can deliver output token `index`, from the histogram alone (no per-round order is logged):
    earliest = rounds ordered by tokens descending, latest = ascending. Returns None when the histogram delivers fewer tokens."""
    sizes = []
    for t, n in sorted(tokens_per_round(accepted_per_round).items()):
        sizes += [t] * n
    if sum(sizes) <= index:
        return None
    def first_round_reaching(order):
        total = 0
        for i, s in enumerate(order, 1):
            total += s
            if total > index:
                return i
    return {"earliest_round": first_round_reaching(sorted(sizes, reverse=True)),
            "latest_round": first_round_reaching(sorted(sizes)), "rounds_total": len(sizes), "tokens_from_rounds": sum(sizes)}


def compare(a, b, a_err=None, b_err=None):
    """Compare run a (reference) with run b on the first divergence, the windows and the acceptance."""
    out = {}
    ia = first_divergence(a["output_ids"], b["output_ids"])
    out["lengths"] = [len(a["output_ids"]), len(b["output_ids"])]
    out["prompt_identical"] = a.get("prompt_ids") == b.get("prompt_ids")
    out["first_divergence_index"] = ia
    if ia is not None:
        out["tokens_at_divergence"] = [a["output_ids"][ia], b["output_ids"][ia]]
        out["context_before"] = a["output_ids"][max(0, ia - 3):ia]
        n = min(len(a["output_ids"]), len(b["output_ids"]))
        out["positions_equal_after_divergence"] = sum(1 for i in range(ia + 1, n) if a["output_ids"][i] == b["output_ids"][i])
        out["positions_after_divergence"] = n - ia - 1
        out["rounds_containing_index"] = {"a": round_bounds(a["accepted_per_round"], ia) if "accepted_per_round" in a else None,
                                         "b": round_bounds(b["accepted_per_round"], ia) if "accepted_per_round" in b else None}
        ws = b.get("window_sizes", {})
        out["window_b_t1_rounds_possible"] = ws.get(1)
        out["window_b_lookup_windows"] = b.get("lookup_windows")
        out["index_in_T_gt_1_window"] = ("not excluded for T1 (%s of %s rounds are T1 in b); per-round order is not in stdout"
                                         % (ws.get(1), b.get("rounds")))
    for k in ("rounds", "drafts_accepted", "drafts_proposed", "acceptance", "tokens_per_round", "window_sizes", "accepted_per_round",
              "lookup_windows", "lookup_drafts_accepted", "lookup_drafts_proposed", "decode_tok_s"):
        out[k] = [a.get(k), b.get(k)]
    if "acceptance" in a and "acceptance" in b:
        out["acceptance_delta"] = round(b["acceptance"] - a["acceptance"], 3)
    out["acceptance_like_for_like"] = ia is None
    out["acceptance_note"] = ("the two runs deliver different text after index %s, so draft acceptance over the whole run compares different continuations; "
                              "only a per-round draft log of the first %s identical tokens separates a numeric effect from a content effect" % (ia, ia)
                              if ia is not None else "identical outputs: acceptance is like-for-like")
    if a_err is not None and b_err is not None:
        out["dispatch"] = {k: [a_err.get(k), b_err.get(k)] for k in ("decode_path", "prefill_path", "prefill_chunks", "expert_cache_slots",
                                                                       "resident_experts", "experts_on_cpu", "device_planned_tail_off", "window_launches")}
        out["placement_equal"] = all(a_err.get(k) == b_err.get(k) for k in ("prefill_chunks", "expert_cache_slots", "resident_experts", "experts_on_cpu"))
        out["decode_path_equal"] = a_err.get("decode_path") == b_err.get("decode_path")
    return out


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def load_run(directory, name):
    d = pathlib.Path(directory)
    stdout, stderr = d / f"{name}.stdout", d / f"{name}.stderr"
    run = parse_stdout(stdout.read_text())
    err = parse_stderr(stderr.read_text()) if stderr.exists() else None
    return run, err, {"stdout": name + ".stdout", "stdout_sha256": sha256(stdout)}


PAIRS = (("corr_ctrl_8K_c256", "corr_up_8K_c256", "control A (53aa09a6) vs UP (bd262913 + 0004), 8K prompt, c256, spec on (MTP)"),
         ("corr_ctrl_8K_c1024", "corr_gw_8K_c1024", "control A vs GW (patch 0005), 8K prompt, c1024, first 32 tokens"))


def forced_stream(directory, name="corr_ctrl_8K_c256"):
    """The teacher-forcing input of the correctness cells: the run's prompt ids followed by its generated ids (comma separated, as the
    engine's --tokens-file and the vendored tools read them), and the score position N (the prompt's last index)."""
    run, _, _ = load_run(directory, name)
    ids = run["prompt_ids"] + run["output_ids"]
    return ",".join(str(i) for i in ids), len(run["prompt_ids"]) - 1, len(run["output_ids"])


def analyze(directory):
    res = {"schema": 1, "evidence": str(directory), "classes": {
        "first_divergence_index": "measured numerical correctness", "windows": "engine-log claim", "round_bounds": "source-derived"}, "pairs": []}
    for a_name, b_name, label in PAIRS:
        a, a_err, a_src = load_run(directory, a_name)
        b, b_err, b_src = load_run(directory, b_name)
        res["pairs"].append({"label": label, "a": a_src, "b": b_src, **compare(a, b, a_err, b_err)})
    return res


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("evidence_dir")
    ap.add_argument("--out", default=str(ROOT / "results" / "wildfire" / "overdrive2" / "divergence-existing.json"))
    ap.add_argument("--write-forced", help="write the teacher-forcing ids (control c256 prompt + its 128 generated ids) to this file and print their SHA-256")
    a = ap.parse_args(argv)
    if a.write_forced:
        text, score_from, n_new = forced_stream(a.evidence_dir)
        pathlib.Path(a.write_forced).write_text(text + "\n")
        print(json.dumps({"file": a.write_forced, "sha256": sha256(a.write_forced), "score_from": score_from, "generated_ids": n_new}))
        return 0
    res = analyze(a.evidence_dir)
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps({p["label"]: p["first_divergence_index"] for p in res["pairs"]}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
