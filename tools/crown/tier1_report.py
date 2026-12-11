#!/usr/bin/env python3
"""CROWN Tier 1 report: KLD / top-1 / delta NLL against the BF16 reference for every job directory, paired against a baseline.

Reads what mk_tier1_jobs.py's jobs leave in DIR: result.json, logs/quality_rows.txt (basalt-bench's per-row output), logs/engine-quality.log,
verdict. The per-row scores are recomputed here from the rows and the reference file with the estimator of
src/program/quality_suite.cpp (reference top-K ids against the engine's top-K, an id the engine did not list takes that row's lowest
listed log-probability, the leftover bucket as a Bernoulli-style term), so that any subset of conversations can be scored and two
jobs compared row for row. Cross-check: the full-set numbers equal result.json's `quality` block (checked, and the report fails
when they differ by more than 1e-5 in KLD or 1e-3 in top-1 percent: a grader that cannot fail is worse than none).

Comparisons are paired: the same conversations in both arms, conversation-level bootstrap (2000 resamples, numpy seed 0) of the
difference candidate - baseline in KLD (negative is better), top-1 (positive is better) and delta NLL of the reference's own target token
(per row mean, negative is better). Nothing is summed across candidates.

  tier1_report.py DIR [DIR ...] [--baseline DIR] [--reference FILE] [--subset FILE.json | --exclude FILE.json] [--smoke] [--json OUT] [--no-crosscheck]
  tier1_report.py --write-subset OUT.json --baseline DIR [--n-high 16] [--n-fill 16] [--seed 0]     (Tier 1 conversation ids, see below)

`--smoke` scores the bench's fixed slice (every 20th conversation under 5000 tokens) of the rows, whichever set the job ran.
`--subset` is {"conversations": [ids in the reference file's order]}; the Tier 1 set is the baseline's n-high highest-KLD conversations
plus n-fill more drawn with a fixed seed from the rest. A job's verdict must read exactly `pass` for its row to count: any other
verdict is printed and the candidate is excluded from the comparison.
Needs numpy. Exit status 1 when a cross-check or an alignment check fails."""
import argparse
import json
import math
import struct
import sys
from pathlib import Path
import numpy as np

REF = "/var/lib/foxfire/quality/qwen4-35b-a3b/ref_qwen4_35b_assistant.safetensors"
BOOT = 2000
MAX_CONTEXT = 5120


class ReportError(Exception):
    pass


def load_reference(path) -> dict:
    with open(path, "rb") as f:
        n = struct.unpack("<Q", f.read(8))[0]
        head = json.loads(f.read(n))
        base = 8 + n
        dt = {"I64": "<i8", "I32": "<i4", "U8": "u1", "F32": "<f4"}
        out = {}
        for k in ("conv_off", "row_off", "tokens", "roles", "topk_ids", "topk_lp", "leftover"):
            e = head[k]
            f.seek(base + e["data_offsets"][0])
            out[k] = np.frombuffer(f.read(e["data_offsets"][1] - e["data_offsets"][0]), dt[e["dtype"]])
    r = out
    if r["conv_off"][0] != 0 or r["conv_off"][-1] != len(r["tokens"]) or len(r["row_off"]) != len(r["tokens"]) + 1:
        raise ReportError(f"{path}: the reference's offsets do not fit its tokens")
    return r


def select_convs(ref, smoke: bool, max_context: int = MAX_CONTEXT) -> list[int]:
    """The engine's selection (quality_suite.cpp select_conversations)."""
    out = []
    for c in range(len(ref["conv_off"]) - 1):
        n = int(ref["conv_off"][c + 1] - ref["conv_off"][c])
        if smoke and (c % 20 != 0 or n >= 5000):
            continue
        if n > max_context:
            continue
        out.append(c)
    return out


def has_rows(ref, c: int) -> bool:
    a, b = int(ref["conv_off"][c]), int(ref["conv_off"][c + 1])
    ro, roles = ref["row_off"], ref["roles"]
    return any(ro[i + 1] > ro[i] and i + 1 < len(roles) and roles[i + 1] == 1 for i in range(a, b))


def parse_rows(path) -> list[list[tuple]]:
    """The rows file as conversations (a position that does not follow the one before starts one: the engine writes every position of a
    conversation from its first scored one; the target tokens are checked against the reference in score()): (pos, target, lp_target, ids, lps) per row,
    ids / lps sorted by id, `top1` the first of the highest log-probability, `min_lp` the lowest."""
    convs, cur, last = [], None, -1
    with open(path) as f:
        for line in f:
            p = line.split()
            if not p:
                continue
            pos = int(p[0])
            if cur is None or pos != last + 1:
                cur = []
                convs.append(cur)
            last = pos
            kv = np.array(" ".join(p[4:]).replace(":", " ").split(), dtype=np.float64)   # id, lp, id, lp ... (ids < 2^53: exact)
            ids, lps = kv[0::2].astype(np.int64), kv[1::2].astype(np.float32)
            top1 = int(ids[int(np.argmax(lps))])         # np.argmax takes the first maximum, as the engine's strict >
            order = np.argsort(ids, kind="stable")
            cur.append((pos, int(p[1]), np.float32(float(p[2])), ids[order], lps[order], top1, np.float32(lps.min())))
    return convs


def score(ref, convs_rows: list, selected: list[int]) -> dict:
    """Per-conversation sums and per-row KLD of the assistant rows. `convs_rows` are parse_rows' conversations in the order of the
    selected conversations that have assistant rows."""
    with_rows = [c for c in selected if has_rows(ref, c)]
    if len(with_rows) != len(convs_rows):
        raise ReportError(f"the rows file has {len(convs_rows)} conversations, the selection {len(with_rows)}: not the same set")
    tok, ro, roles = ref["tokens"], ref["row_off"], ref["roles"]
    ids_all, lp_all, left = ref["topk_ids"], ref["topk_lp"], ref["leftover"]
    shift = None
    ids_out, sums, kld_rows = [], [], []
    for c, rows in zip(with_rows, convs_rows):
        a, b = int(ref["conv_off"][c]), int(ref["conv_off"][c + 1])
        by_pos = {r[0]: r for r in rows}
        if shift is None:
            r0 = rows[int(np.argmin([r[0] for r in rows]))]
            if a + r0[0] + 1 < len(tok) and tok[a + r0[0] + 1] == r0[1]:
                shift = 1
            elif tok[a + r0[0]] == r0[1]:
                shift = 0
            else:
                raise ReportError(f"conversation {c}: the rows' target does not align with the reference tokens")
        acc = np.zeros(9)    # kl same dp dp2 has dn nq nb one
        for i in range(a, b):
            r0_, r1_ = int(ro[i]), int(ro[i + 1])
            if r1_ <= r0_ or not (i + 1 < len(roles) and roles[i + 1] == 1):
                continue
            row = by_pos.get(i - a if shift else i - a + 1)
            if row is None:
                raise ReportError(f"conversation {c}: no row at position {i - a if shift else i - a + 1}")
            _, target, lp_t, ids, lps, top1, min_lp = row
            r_ids, r_lp = ids_all[r0_:r1_], lp_all[r0_:r1_].astype(np.float64)
            at = np.minimum(np.searchsorted(ids, r_ids), len(ids) - 1)
            found = ids[at] == r_ids
            q = np.where(found, lps[at], min_lp).astype(np.float32)
            q[(~found) & (r_ids == target)] = lp_t
            qd = q.astype(np.float64)
            kl = float(np.sum(np.exp(r_lp) * (r_lp - qd)))
            left_q = float(np.float32(max(0.0, 1.0 - float(np.sum(np.exp(qd))))))
            lp_ = float(left[i])
            if lp_ > 0.0:
                kl += lp_ * math.log(lp_ / max(left_q, 1e-12))
            dp = math.exp(qd[0]) - math.exp(r_lp[0])
            acc[0] += kl
            acc[1] += float(r_ids[0] == top1)
            acc[2] += dp
            acc[3] += dp * dp
            acc[8] += 1
            kld_rows.append(kl)
            if i + 1 < len(tok):
                hit = np.nonzero(r_ids == tok[i + 1])[0]
                if len(hit):
                    j = int(hit[0])
                    acc[4] += 1
                    acc[5] += -qd[j] + r_lp[j]
                    acc[6] += -qd[j]
                    acc[7] += -r_lp[j]
        ids_out.append(c)
        sums.append(acc)
    return {"convs": ids_out, "sums": np.array(sums), "kld_rows": np.array(kld_rows)}


def boot_idx(m: int, boot: int = BOOT) -> np.ndarray:
    return np.random.default_rng(0).integers(0, m, size=(boot, m))


def summary(s: dict, idx=None) -> dict:
    S = s["sums"]
    t = S.sum(0)
    out = {"conversations": len(S), "rows": int(t[8]), "kld": t[0] / t[8], "top1_pct": 100 * t[1] / t[8], "dnll": t[5] / t[4] if t[4] else math.nan}
    if idx is not None and len(S) > 1:
        B = S[idx].sum(1)
        out["kld_se"] = float(np.std(B[:, 0] / B[:, 8], ddof=1))
        out["top1_se"] = float(np.std(100 * B[:, 1] / B[:, 8], ddof=1))
    return out


def paired(base: dict, cand: dict, idx) -> dict:
    """candidate - baseline over the same conversations, with the percentile interval of the conversation bootstrap."""
    if base["convs"] != cand["convs"]:
        common = sorted(set(base["convs"]) & set(cand["convs"]))
        if not common:
            raise ReportError("the two jobs share no conversation")
        base = {"convs": common, "sums": base["sums"][[base["convs"].index(c) for c in common]]}
        cand = {"convs": common, "sums": cand["sums"][[cand["convs"].index(c) for c in common]]}
    A, B = base["sums"], cand["sums"]
    if idx is None or idx.shape[1] != len(A):
        idx = boot_idx(len(A))
    base_n, cand_n = A[idx].sum(1), B[idx].sum(1)
    def one(col, scale=1.0, den=8):
        d = scale * (B[:, col].sum() / B[:, den].sum() - A[:, col].sum() / A[:, den].sum())
        bs = scale * (cand_n[:, col] / cand_n[:, den] - base_n[:, col] / base_n[:, den])
        return {"diff": float(d), "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]}
    return {"conversations": len(A), "kld": one(0), "top1_pct": one(1, 100.0), "dnll": one(5, 1.0, 4)}


def telemetry(d: Path) -> dict:
    out = {}
    try:
        q = json.loads((d / "result.json").read_text())
        out["load_s"], out["run_s"] = q["quality"].get("load_s"), q["quality"].get("run_s")
        e = q.get("engine_info", {})
        out["expert_slots"], out["vram_free_mib"] = e.get("expert_slots"), e.get("vram_free_mib")
    except (OSError, ValueError, KeyError):
        pass
    rates = []
    try:
        import re
        for m in re.finditer(r"generated in [0-9.]+ ms \(([0-9.]+) tok/s\)", (d / "logs" / "engine-quality.log").read_text(errors="replace")):
            rates.append(float(m.group(1)))
    except OSError:
        pass
    if rates:
        out["decode_tok_s_median"] = float(np.median(rates))
        out["decode_windows"] = len(rates)
    return out


def verdict(d: Path) -> str:
    try:
        return (d / "verdict").read_text().strip()
    except OSError:
        return "missing"


def load_job(d: Path, ref, selected, crosscheck: bool) -> dict:
    rows = parse_rows(d / "logs" / "quality_rows.txt")
    sc = score(ref, rows, selected)
    if crosscheck:
        q = json.loads((d / "result.json").read_text())["quality"]
        s = summary(sc)
        if q.get("rows") != s["rows"]:
            raise ReportError(f"{d}: {s['rows']} rows recomputed, the engine's result has {q.get('rows')}")
        if abs(q["kld_mean"] - s["kld"]) > 1e-5 or abs(q["top1_pct"] - s["top1_pct"]) > 1e-3:
            raise ReportError(f"{d}: recomputed KLD {s['kld']:.6f} / top-1 {s['top1_pct']:.4f} differ from the engine's "
                              f"{q['kld_mean']:.6f} / {q['top1_pct']:.4f}")
    return sc


def restrict(sc: dict, keep) -> dict:
    keep = set(keep)
    sel = [i for i, c in enumerate(sc["convs"]) if c in keep]
    return {"convs": [sc["convs"][i] for i in sel], "sums": sc["sums"][sel]}


def write_subset(base: dict, out: Path, n_high: int, n_fill: int, seed: int) -> None:
    S = base["sums"]
    kld = S[:, 0] / S[:, 8]
    order = np.argsort(-kld, kind="stable")
    high = [int(base["convs"][i]) for i in order[:n_high]]
    rest = [int(c) for c in base["convs"] if c not in set(high)]
    fill = sorted(int(x) for x in np.random.default_rng(seed).choice(rest, size=min(n_fill, len(rest)), replace=False))
    out.write_text(json.dumps({"conversations": sorted(high + fill), "highest_kld": sorted(high), "fixed_seed_fill": fill, "seed": seed,
                               "baseline_kld_of_highest": [float(kld[base["convs"].index(c)]) for c in sorted(high)]}, indent=1) + "\n")


def without(keep, every: list[int], excluded_file: str) -> list[int]:
    """The conversations of `keep` (all of `every` when None) that are not in the excluded file's {"conversations": [...]}: the
    Tier 3 E3 remainder is every conversation minus the Tier 1 (c) ids."""
    gone = set(json.loads(Path(excluded_file).read_text())["conversations"])
    return [c for c in (every if keep is None else keep) if c not in gone]
def table(rows: list[dict]) -> str:
    cols = ["candidate", "verdict", "convs", "rows", "KLD", "dKLD [95% CI]", "top-1 %", "dtop-1 [95% CI]", "dNLL [95% CI]", "decode tok/s", "run s", "slots"]
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        lines.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join(lines)


def ci(p: dict, d=6) -> str:
    return f"{p['diff']:+.{d}f} [{p['ci95'][0]:+.{d}f}, {p['ci95'][1]:+.{d}f}]"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("dirs", nargs="*")
    ap.add_argument("--baseline")
    ap.add_argument("--reference", default=REF)
    ap.add_argument("--subset")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--exclude", metavar="FILE.json", help="score every conversation except those of this {\"conversations\": [...]} file (Tier 3 E3 remainder)")
    ap.add_argument("--json")
    ap.add_argument("--no-crosscheck", action="store_true")
    ap.add_argument("--write-subset")
    ap.add_argument("--n-high", type=int, default=16)
    ap.add_argument("--n-fill", type=int, default=16)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    try:
        ref = load_reference(a.reference)
        every = select_convs(ref, False)
        selected = select_convs(ref, a.smoke)
        names = ([a.baseline] if a.baseline else []) + [d for d in a.dirs if d != a.baseline]
        if not names:
            ap.error("give job directories")
        jobs, results = {}, []
        for n in names:
            d = Path(n)
            v = verdict(d)
            if v != "pass":
                results.append({"candidate": d.name, "verdict": v + " (excluded)"})
                continue
            # the rows file holds the conversations the job ran: its own set (full or smoke), whatever the report's `selected`
            ran = every if json.loads((d / "result.json").read_text())["quality"].get("smoke") is not True else select_convs(ref, True)
            jobs[n] = load_job(d, ref, ran, not a.no_crosscheck)
        subset = None
        if a.subset:
            subset = json.loads(Path(a.subset).read_text())["conversations"]
        elif a.smoke:
            subset = selected
        if a.exclude:
            subset = without(subset, every, a.exclude)
        base = None
        if a.baseline:
            if a.baseline not in jobs:
                raise ReportError(f"the baseline {a.baseline} has no passing verdict")
            base = jobs[a.baseline]
            if a.write_subset:
                write_subset(base, Path(a.write_subset), a.n_high, a.n_fill, a.seed)
                print(f"wrote {a.write_subset}")
                return 0
        elif a.write_subset:
            ap.error("--write-subset needs --baseline")
        for n, sc in jobs.items():
            use = restrict(sc, subset) if subset is not None else sc
            idx = boot_idx(len(use["sums"])) if len(use["sums"]) > 1 else None
            s = summary(use, idx)
            t = telemetry(Path(n))
            row = {"candidate": Path(n).name, "verdict": "pass", "convs": s["conversations"], "rows": s["rows"],
                   "KLD": f"{s['kld']:.6f}" + (f" ± {s['kld_se']:.6f}" if "kld_se" in s else ""),
                   "top-1 %": f"{s['top1_pct']:.4f}" + (f" ± {s['top1_se']:.4f}" if "top1_se" in s else ""),
                   "decode tok/s": t.get("decode_tok_s_median", ""), "run s": t.get("run_s", ""), "slots": t.get("expert_slots", ""), "raw": s}
            if base is not None and n != a.baseline:
                b = restrict(base, subset) if subset is not None else base
                p = paired(b, use, idx)
                row.update({"dKLD [95% CI]": ci(p["kld"]), "dtop-1 [95% CI]": ci(p["top1_pct"], 4), "dNLL [95% CI]": ci(p["dnll"]), "paired": p})
            results.append(row)
    except (ReportError, OSError, ValueError, KeyError) as e:
        print(f"tier1_report: {e}", file=sys.stderr)
        return 1
    print(table(results))
    if a.json:
        Path(a.json).write_text(json.dumps(results, indent=1, default=float) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
