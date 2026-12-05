#!/usr/bin/env python3
"""CPU parsers and comparison of the engine output formats read by the vendored PR 1292 tools (tools/wildfire/upstream_tools/).
  score TSV  (`--ppl-out`, `score=N score_top=K`):  pos<TAB>target<TAB>nll<TAB>lse<TAB>id:logprob...   (forced_score_agreement.py)
  serve lines (`GEN n temperature=0 logprobs=K ids`):  `P <tok> <lp> id:lp ...` then `T <tok> ...` per token      (distribution_agreement.py)
The comparison reproduces forced_score_agreement's metrics (max |dNLL|, max |dlogprob|, target flips, verdict at 0.05 / 1.0 nats) on parsed
rows, so the GPU cells' outputs can be judged on the CPU. The KLD below is computed on probabilities exp(logprob); the vendored
distribution_agreement.py accumulates a KLD term only when both values are > 0, which is never true if the P line carries logprobs
(<= 0): its KLD would read 0 whatever the distributions are. Cells therefore record the units of the P line and use kld() here."""
import math

NOISE_NATS = 0.05
CORRUPTION_NATS = 1.0


def parse_score_tsv(text):
    """{pos: {"target", "nll", "lse", "alts": {id: logprob}}}; lines with fewer than 4 fields are skipped (as the vendored tool does)."""
    rows = {}
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 4:
            continue
        alts = {}
        for f in parts[4:]:
            if ":" in f:
                tid, _, val = f.partition(":")
                alts[int(tid)] = float(val)
        rows[int(parts[0])] = {"target": int(parts[1]), "nll": float(parts[2]), "lse": float(parts[3]), "alts": alts}
    return rows


def parse_serve_lines(lines):
    """[{"token", "logprob", "alts"}] from `P ...` / `T ...` pairs; stops at DONE, raises on ERR."""
    rows, pending = [], None
    for line in lines:
        line = line.strip()
        if line.startswith("P "):
            fields = line.split()[1:]
            alts = {}
            if len(fields) >= 2:
                alts[int(fields[0])] = float(fields[1])
            for f in fields[2:]:
                if ":" in f:
                    tid, _, val = f.partition(":")
                    alts[int(tid)] = float(val)
            pending = alts
        elif line.startswith("T "):
            tok = int(line.split()[1])
            alts = dict(pending or {})
            rows.append({"token": tok, "logprob": alts.get(tok, float("nan")), "alts": alts})
            pending = None
        elif line.startswith("ERR"):
            raise ValueError(line)
        elif line.startswith("DONE"):
            break
    return rows


def verdict(max_nll):
    return "OK (numeric noise)" if max_nll < NOISE_NATS else ("SUSPECT" if max_nll < CORRUPTION_NATS else "CORRUPTION")


def forced_score_compare(ref, new):
    """ref/new: parse_score_tsv results. Mirrors forced_score_agreement.main()'s comparison."""
    common = sorted(set(ref) & set(new))
    if not common:
        raise ValueError("no common position")
    max_nll, at_max, max_lp, flips = 0.0, None, 0.0, []
    for pos in common:
        r, n = ref[pos], new[pos]
        d = abs(r["nll"] - n["nll"])
        if d > max_nll:
            max_nll, at_max = d, pos
        for tid in set(r["alts"]) & set(n["alts"]):
            max_lp = max(max_lp, abs(r["alts"][tid] - n["alts"][tid]))
        rt, nt = r["alts"].get(r["target"]), n["alts"].get(n["target"])
        if rt is not None and nt is not None:
            max_lp = max(max_lp, abs(rt - nt))
        if r["target"] != n["target"]:
            flips.append(pos)
    return {"positions": len(common), "max_dnll": max_nll, "at_position": at_max, "max_dlogprob": max_lp,
            "flips": len(flips), "flip_positions": flips[:8], "verdict": verdict(max_nll)}


def kld(p_logprobs, q_logprobs):
    """KL(p || q) in nats over the tokens both rows list, from logprobs (renormalised over the shared tokens)."""
    shared = sorted(set(p_logprobs) & set(q_logprobs))
    if not shared:
        return float("nan")
    zp = sum(math.exp(p_logprobs[t]) for t in shared)
    zq = sum(math.exp(q_logprobs[t]) for t in shared)
    total = 0.0
    for t in shared:
        p, q = math.exp(p_logprobs[t]) / zp, math.exp(q_logprobs[t]) / zq
        if p > 0:
            total += p * math.log(p / q)
    return total


def distribution_compare(ref, new):
    """ref/new: parse_serve_lines results of equal length. First argmax difference, its tie margins, KLD per step."""
    if len(ref) != len(new):
        raise ValueError(f"lengths differ: {len(ref)} and {len(new)}")
    first, klds, same = None, [], 0
    for i, (r, n) in enumerate(zip(ref, new)):
        if r["token"] == n["token"]:
            same += 1
        elif first is None:
            def gap(row):
                v = sorted(row["alts"].values(), reverse=True)
                return v[0] - v[1] if len(v) > 1 else float("nan")
            first = {"step": i, "ref_token": r["token"], "new_token": n["token"], "ref_gap": gap(r), "new_gap": gap(n)}
        klds.append(kld(r["alts"], n["alts"]))
    return {"steps": len(ref), "same_argmax": same, "first_difference": first,
            "kld_mean": sum(klds) / len(klds) if klds else float("nan"), "kld_max": max(klds) if klds else float("nan")}
