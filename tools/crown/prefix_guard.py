"""CROWN CR-08 divergence guard (owner directive, 2026-12-11).

A resumed conversation runs its last rows through the decode path; a cold read runs them through the prompt path, and the two round
differently (AFTERSHOCK as01-state2, a06-eqstate: every engine, c072w included). So a warm (reuse-on) reply may differ from the cold
(reuse-off) reply. What must not happen is corruption. For every warm reply that differs from the cold one, the guard finds the first
divergent position and accepts the divergence only when
  (a) it is a near-tie under the cold run's own logits: the gap between the cold run's top-2 log probabilities at the cold token that
      holds the first differing byte is below `NEAR_TIE_NATS`, or
  (b) the warm text equals the pre-CR-08 engine's warm text for the same workload and checkpoint points.
A divergence that is neither fails. `cold_lp` is OpenAI's logprobs.content list of the cold reply (token bytes, logprob, top_logprobs)."""

NEAR_TIE_NATS = 0.5


def first_byte_diff(a: bytes, b: bytes):
    """the first byte index where a and b differ (min length when one is a prefix of the other), None when equal"""
    if a == b:
        return None
    n = min(len(a), len(b))
    for i in range(n):
        if a[i] != b[i]:
            return i
    return n


def first_divergence(cold_text: str, warm_text: str, cold_lp):
    """where the warm reply leaves the cold one: byte offset, the cold token index holding it, the cold top-2 gap there (nats; None when the
    cold run has no entry there, e.g. it stopped), and the cold runner-up's bytes"""
    cb, wb = cold_text.encode(), warm_text.encode()
    at = first_byte_diff(cb, wb)
    if at is None:
        return None
    out = {"byte": at, "token": None, "gap_nats": None, "cold_token": None, "runner_up": None, "warm_takes_runner_up": None}
    if not cold_lp:
        return out
    pos = 0
    for i, e in enumerate(cold_lp):
        raw = bytes(e.get("bytes") or e.get("token", "").encode())
        if pos + len(raw) > at or (i == len(cold_lp) - 1 and pos + len(raw) >= at):
            alts = sorted((x.get("logprob") for x in (e.get("top_logprobs") or []) if x.get("logprob") is not None), reverse=True)
            top = max([e.get("logprob")] + alts[:1]) if e.get("logprob") is not None else (alts[0] if alts else None)
            second = None
            if len(alts) >= 2:
                second = alts[1] if alts[0] == top else alts[0]
            out.update(token=i, cold_token=raw.decode(errors="replace"))
            if top is not None and second is not None:
                out["gap_nats"] = round(top - second, 4)
            ru = [x for x in (e.get("top_logprobs") or []) if bytes(x.get("bytes") or x.get("token", "").encode()) != raw]
            if ru:
                rb = bytes(ru[0].get("bytes") or ru[0].get("token", "").encode())
                out["runner_up"] = rb.decode(errors="replace")
                out["warm_takes_runner_up"] = wb[pos:pos + len(rb)] == rb
            return out
        pos += len(raw)
    return out


def judge(cold_text, warm_text, cold_lp, ref_warm_text=None, near_tie=NEAR_TIE_NATS):
    """{'diverges', 'near_tie', 'matches_pre_cr08', 'ok', 'at'}"""
    d = first_divergence(cold_text, warm_text, cold_lp)
    if d is None:
        return {"diverges": False, "ok": True, "at": None, "near_tie": None, "matches_pre_cr08": None}
    tie = d["gap_nats"] is not None and d["gap_nats"] < near_tie
    ref = ref_warm_text is not None and ref_warm_text == warm_text
    return {"diverges": True, "at": d, "near_tie": tie, "matches_pre_cr08": ref, "ok": bool(tie or ref)}
