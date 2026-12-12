#!/usr/bin/env python3
"""Completion guard for greedy-identity graders (CROWN up3, #2378 audit).
Two equal hashes prove nothing when both requests failed the same way (cancelled, no KV room, an error status, zero tokens): the text is empty or
truncated identically.  complete(rec) is true only for a request that ran to a normal end.  A record is a dict as the probes store it:
  finish_reason  in {stop, length, tool_calls}   (a missing value is incomplete unless require_finish=False, for records stored before the field existed)
  completion_tokens  an int > 0
  no "error" key, no HTTP status >= 400
why(rec) returns the first reason a record is incomplete, or None."""
OK_FINISH = ("stop", "length", "tool_calls")
def why(rec, require_finish=True):
    if not isinstance(rec, dict): return "not a record"
    if rec.get("error"): return f"error: {str(rec.get('error'))[:60]}" if rec.get("error") is not True else f"error status {rec.get('status')}"
    st = rec.get("status")
    if isinstance(st, int) and st >= 400: return f"status {st}"
    fr = rec.get("finish_reason")
    if fr is None:
        if require_finish: return "no finish_reason"
    elif fr not in OK_FINISH: return f"finish_reason {fr}"
    ct = rec.get("completion_tokens")
    if not isinstance(ct, int) or isinstance(ct, bool) or ct <= 0: return f"completion_tokens {ct}"
    return None
def complete(rec, require_finish=True): return why(rec, require_finish) is None
def identical(a, b, require_finish=True):
    """True only when both records are complete and their sha (and token counts, when both report them) are equal"""
    if not (complete(a, require_finish) and complete(b, require_finish)): return False
    if not a.get("sha") or a.get("sha") != b.get("sha"): return False
    return a.get("completion_tokens") == b.get("completion_tokens")
