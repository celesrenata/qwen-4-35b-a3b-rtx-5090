#!/usr/bin/env python3
"""Proposal errors versus verification errors, from a BASALT_QWEN4_PROPOSAL_LOG (patch 0013). CPU only; reads files.
  proposal_analysis.py LOG [--source dflash2] [--oracle JSON] [--json OUT]
Only natural windows of the chosen source are analysed (corrupted windows and forced_oracle windows never count: a forced teacher token
is not natural acceptance). Per position: acceptance, rejection row, committed tokens; then the shift scan and the classification.
Classification, applied in this order (thresholds are constants below, written down so the rule is not tuned after the fact):
  verification_defect    a proposal EQUAL to the verifier's argmax was rejected although the sampler also drew it (greedy: any such window), or
                         the engine's first proposal equals the oracle's and the target row but was rejected: correct proposals are being rejected
  alignment_defect       the best shift k != 0 agrees at least SHIFT_RATIO (3x) as often as the aligned shift 0 and at least SHIFT_MIN_RATE:
                         the proposals are right for another position (anchor, position or feature-row offset)
  implementation_defect  with an oracle: the oracle's first proposal equals the target row but the engine's does not: the engine computes
                         something the independent reference does not (the oracle is the arbiter of the drafter's arithmetic)
  proposal_defect        aligned agreement below LOW_AGREEMENT and (with an oracle) the oracle's first proposal also differs from the target row:
                         the drafter itself, on these features, does not predict the target: features, weights or training distribution
  sound                  otherwise
The oracle JSON maps window number -> the oracle's first proposed token id for that window (dflash2_oracle.py replay on that window's dump)."""
import argparse
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import spec_counters as sc  # noqa: E402

LOW_AGREEMENT = 0.5
SHIFT_RATIO = 3.0
SHIFT_MIN_RATE = 0.10
SHIFTS = range(-3, 4)


def natural(records, source):
    return [r for r in records if r["source"] == source and r["source"] in sc.NATURAL and not r.get("corrupted")]


def shift_rates(records):
    """Aggregate over windows: proposal i against target_rows[i + k]; returns {k: {pairs, agree, rate}}."""
    out = {}
    for k in SHIFTS:
        pairs = agree = 0
        for r in records:
            T = r["target_rows"]
            for i, p in enumerate(r["proposals"]):
                if 0 <= i + k < len(T):
                    pairs += 1
                    agree += int(p == T[i + k])
        out[k] = {"pairs": pairs, "agree": agree, "rate": agree / pairs if pairs else 0.0}
    return out


def classify(records, oracle_first=None):
    """Returns (class, evidence dict). `records` are natural windows of one source."""
    if not records:
        return "no_windows", {}
    ev = {"windows": len(records)}
    nat = sc.source_counters(records)["natural"]
    shifts = shift_rates(records)
    ev["shift_rates"] = {k: v["rate"] for k, v in shifts.items()}
    aligned = shifts[0]["rate"]
    ev["aligned_agreement"] = aligned
    ev["false_rejections"] = nat["false_rejections"]
    first = [r for r in records if r["proposals"]]
    ev["first_proposal_accept_rate"] = nat["first_proposal_accepted"] / nat["first_proposal_windows"] if nat["first_proposal_windows"] else None
    if nat["false_rejections"]:
        return "verification_defect", ev
    best = max(SHIFTS, key=lambda k: shifts[k]["rate"])
    if best != 0 and shifts[best]["rate"] >= SHIFT_MIN_RATE and shifts[best]["rate"] >= SHIFT_RATIO * aligned:
        ev["best_shift"] = best
        return "alignment_defect", ev
    if oracle_first:
        known = [(r, oracle_first[str(r["window"])]) for r in first if str(r["window"]) in oracle_first]
        ev["oracle_windows"] = len(known)
        o_match = sum(1 for r, o in known if o == r["target_rows"][0])
        e_match = sum(1 for r, o in known if r["proposals"][0] == r["target_rows"][0])
        e_eq_o = sum(1 for r, o in known if r["proposals"][0] == o)
        ev.update(oracle_first_matches_target=o_match, engine_first_matches_target=e_match, engine_first_equals_oracle_first=e_eq_o)
        if known:
            if any(o == r["target_rows"][0] and r["proposals"][0] == o and r["accepted"] == 0 for r, o in known):
                return "verification_defect", ev
            if o_match > e_match and e_eq_o < len(known):
                return "implementation_defect", ev
            if aligned < LOW_AGREEMENT and o_match <= e_match:
                return "proposal_defect", ev
            return "sound", ev
    if aligned < LOW_AGREEMENT:
        ev["note"] = "aligned agreement is low and no oracle was supplied: proposal_defect is the default reading, not proven"
        return "proposal_defect", ev
    return "sound", ev


def analyse(records, source="dflash2", oracle_first=None):
    recs = natural(records, source)
    counters = sc.source_counters(records)
    cls, ev = classify(recs, oracle_first)
    return {"source": source, "classification": cls, "evidence": ev, "counters": counters,
            "committed_tokens_natural": sum(len(r["committed"]) for r in recs),
            "excluded": {"forced_oracle_windows": counters["per_source"]["forced_oracle"]["windows"],
                         "corrupted_windows": counters["corrupted"]["windows"]}}


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("log")
    ap.add_argument("--source", default="dflash2", choices=sc.NATURAL)
    ap.add_argument("--oracle")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    recs = sc.parse_proposal_log(pathlib.Path(a.log).read_text())
    oracle = json.loads(pathlib.Path(a.oracle).read_text()) if a.oracle else None
    rep = analyse(recs, a.source, oracle)
    print(f"proposal_analysis: {rep['source']} windows={rep['evidence'].get('windows', 0)} class={rep['classification']}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    return 1 if rep["counters"]["violations"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
