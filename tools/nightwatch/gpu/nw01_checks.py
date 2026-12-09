"""Strict evidence matchers for the NW-01 smoke (importable, unit-tested in tests/nightwatch/test_nw01_checks.py).

Lessons of smoke1: a substring test for "mtp" matched the pack's file name, and the default drafter was DFlash 2. Nothing here matches a
file name or a free-text message: it reads (a) engine log lines only when they are whole lines of the exact documented shape, and (b) the
engine's per-window proposal log (BASALT_QWEN4_PROPOSAL_LOG, one JSON object per verified window, field `source` is the drafter that filled
the window and `corrupted` is set by --spec-corrupt in the generate loop).
"""
import json, re

# `basalt mtp: draft layer loaded, 276 MiB of VRAM (experts 216, dense 0), files read in 0.02 s (11414 MiB/s)`, optionally after the
# engine log's `MM-DD HH:MM:SS ` stamp. Anchored at the start of the line; the numbers must parse. `dense` is the byte offset of the plane's last
# tensor in MiB (load.cpp:359), not a count: 0 for a one-copy pack, whose draft-layer matrices live in hc_fp8, 42 for older packs. `experts` is
# n_expert * q2_blob_bytes in MiB (216 for this model) and must be positive.
MTP_LOAD = re.compile(r"^(?:\d\d-\d\d \d\d:\d\d:\d\d )?basalt mtp: draft layer loaded, (\d+) MiB of VRAM \(experts (\d+), dense (\d+)\), files read in ([\d.]+) s")
# What running DFlash 2 prints (execution, not mere section presence): its draft head and its dispatch line.
DFLASH2_EXEC = re.compile(r"^(?:\d\d-\d\d \d\d:\d\d:\d\d )?basalt (?:dflash2: draft head over \d+ listed tokens|generate: dflash2: dispatch )")


def mtp_load_lines(text):
    out = []
    for l in text.splitlines():
        m = MTP_LOAD.match(l)
        if m and int(m.group(1)) > 0 and int(m.group(2)) > 0:
            out.append(l)
    return out


def dflash2_exec_lines(text):
    return [l for l in text.splitlines() if DFLASH2_EXEC.match(l)]


def read_proposal_log(path):
    rows = []
    try:
        for l in open(path):
            l = l.strip()
            if l:
                rows.append(json.loads(l))
    except FileNotFoundError:
        pass
    return rows


def analyze_windows(rows):
    """Summary of a proposal log. A window with T > 1 carries T-1 proposals; `accepted` of them were committed with the anchor."""
    w = [r for r in rows if r.get("T", 1) > 1]
    prop = sum(r["T"] - 1 for r in w)
    acc = sum(r["accepted"] for r in w)
    src = {}
    for r in rows:
        src[r["source"]] = src.get(r["source"], 0) + 1
    cor = [r for r in w if r.get("corrupted")]
    # a corrupted window must have been cut (reject_row set) and must have committed only what the verifier's rows say
    cor_cut = [r for r in cor if r.get("reject_row") is not None]
    cor_clean_commit = [r for r in cor if r["committed"] == r["target_rows"][: r["accepted"] + 1]]
    all_commit_ok = all(r["committed"] == r["target_rows"][: r["accepted"] + 1] for r in rows)
    committed = [t for r in rows for t in r["committed"]]
    return {"windows": len(rows), "windows_with_drafts": len(w), "proposed": prop, "accepted": acc, "sources": src,
            "tokens_per_window": (len(committed) / len(rows)) if rows else 0.0, "corrupted_windows": len(cor), "corrupted_cut": len(cor_cut),
            "corrupted_commit_matches_target_rows": len(cor_clean_commit), "all_windows_commit_prefix_of_target_rows": all_commit_ok,
            "committed": committed}


# `basalt mtp: draft head over 106568 tokens (rows read from the main head)`: the MTP draft head's own start line.
MTP_HEAD = re.compile(r"^(?:\d\d-\d\d \d\d:\d\d:\d\d )?basalt mtp: draft head over (\d+) tokens")


def mtp_head_lines(text):
    return [l for l in text.splitlines() if MTP_HEAD.match(l)]


def only_mtp(summary):
    """MTP filled windows and DFlash 2 filled none. The engine's own n-gram lookup ("lookup") and the first drafter-less window are part of its
    drafting policy and are allowed; they are reported in `sources`. A teacher-forced oracle window is not a natural proposal and is refused."""
    s = summary["sources"]
    return s.get("mtp", 0) > 0 and "dflash2" not in s and "forced_oracle" not in s
