"""Workload-identity assertions (amendment 3). A cell that declares one workload and measures another is `invalid_workload` and is excluded
from every performance number. check_workload is a pure function (no I/O): the server regression harness, tools/wildfire/spectre_reconcile.py
and the campaign generators call it with the declared workload and what the run observed.
Declared keys (all optional; a declared key that is not observed is a mismatch, never a pass):
  prompt_ids_sha256        SHA-256 of the prompt token ids file (hash_ids)
  prompt_tokens | prompt_tokens_min | prompt_tokens_max   actual prompt token count (server /tokenize or usage.prompt_tokens)
  max_tokens               requested maximum new tokens
  generated_tokens | generated_min   actual generated count
  end                      termination reason: "stop" (EOS) or "length" (max tokens)
  spec, suffix_draft, mtp_max_t, drafter   speculation configuration (from the server command line, spec_config_from_argv)
  prompt_lookup            bool; observed from --suffix-draft (absent flag: on)
  max_verify_width         effective verification width (largest draft-log W line must equal it; with spec 0 it must be 1)
Observed uses the same names; observed `width_hist` is spec_counters.parse_draft_log()['width_hist']; `finish_reason` is accepted for `end`."""
from __future__ import annotations
import hashlib
INVALID = "invalid_workload"
VALID = "valid"
SPEC_FLAGS = (("spec", "--spec"), ("suffix_draft", "--suffix-draft"), ("mtp_max_t", "--mtp-max-t"), ("drafter", "--drafter"))
def hash_ids(ids) -> str:
    """SHA-256 of the ids as the decimal, space separated text of the ids file."""
    return hashlib.sha256((" ".join(str(int(i)) for i in ids)).encode()).hexdigest()
def spec_config_from_argv(argv: list[str]) -> dict:
    """Speculation configuration from a server or engine command line; a flag that is absent is None (engine default, not assumed)."""
    out: dict = {}
    for key, flag in SPEC_FLAGS:
        v = None
        for i, a in enumerate(argv):
            if a == flag and i + 1 < len(argv):
                v = argv[i + 1]
            elif a.startswith(flag + "="):
                v = a.split("=", 1)[1]
        out[key] = (int(v) if v is not None and v.lstrip("-").isdigit() else v)
    out["prompt_lookup"] = out["suffix_draft"] != 0 if out["suffix_draft"] is not None else True
    return out
def effective_width(width_hist: dict | None) -> int | None:
    if not width_hist:
        return None
    return max(int(k) for k in width_hist)
def check_workload(declared: dict, observed: dict) -> dict:
    """{status: valid|invalid_workload, valid, mismatches: [..], checked: [..]}."""
    bad, checked = [], []
    def exact(key, obs_key=None):
        if declared.get(key) is None:
            return
        checked.append(key)
        ok = obs_key or key
        if ok in observed and observed[ok] is not None:
            if observed[ok] != declared[key]:
                bad.append(f"{key}: declared {declared[key]!r}, observed {observed[ok]!r}")
        else:
            bad.append(f"{key}: declared {declared[key]!r}, not observed")
    for k in ("prompt_ids_sha256", "prompt_tokens", "max_tokens", "generated_tokens", "spec", "suffix_draft", "mtp_max_t", "drafter", "prompt_lookup"):
        exact(k)
    for bound, key, op in (("prompt_tokens_min", "prompt_tokens", lambda o, d: o >= d), ("prompt_tokens_max", "prompt_tokens", lambda o, d: o <= d),
                           ("generated_min", "generated_tokens", lambda o, d: o >= d)):
        if declared.get(bound) is not None:
            checked.append(bound)
            if observed.get(key) is None:
                bad.append(f"{bound}: declared {declared[bound]!r}, {key} not observed")
            elif not op(observed[key], declared[bound]):
                bad.append(f"{bound}: declared {declared[bound]!r}, {key} observed {observed[key]!r}")
    if declared.get("end") is not None:
        checked.append("end")
        got = observed.get("end", observed.get("finish_reason"))
        if got is None:
            bad.append(f"end: declared {declared['end']!r}, not observed")
        elif got != declared["end"]:
            bad.append(f"end: declared {declared['end']!r}, observed {got!r}")
    if declared.get("max_verify_width") is not None:
        checked.append("max_verify_width")
        got = effective_width(observed.get("width_hist"))
        if got is None:
            bad.append(f"max_verify_width: declared {declared['max_verify_width']!r}, no draft-log W lines observed")
        elif got != declared["max_verify_width"]:
            bad.append(f"max_verify_width: declared {declared['max_verify_width']!r}, observed {got!r}")
    if declared.get("spec") == 0 and observed.get("width_hist") and effective_width(observed["width_hist"]) != 1:
        bad.append(f"spec 0 declared but verification windows wider than 1 were observed: {observed['width_hist']}")
    return {"status": INVALID if bad else VALID, "valid": not bad, "mismatches": bad, "checked": checked}
