"""Token-exact comparison against a solo fresh-server reference, and the SHA-256 manifest of an output directory.
A request is identified by `request_key(prompt, max_tokens)`; its output is the generated text, the completion token count, the finish
reason and, when the server returns them, the token ids. Equality of all of them is the check (the server API returns text, so text plus
count is the token-exact proxy when no ids are returned; recorded in each result as `compared`)."""
from __future__ import annotations
import hashlib
import json
import pathlib
def request_key(prompt: str, max_tokens: int) -> str:
    return hashlib.sha256(f"{max_tokens}\n{prompt}".encode()).hexdigest()
def text_sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()
def first_diff(a, b):
    n = min(len(a), len(b))
    return next((i for i in range(n) if a[i] != b[i]), None if len(a) == len(b) else n)
def record(name: str, prompt: str, max_tokens: int, reply: dict, extra: dict | None = None) -> dict:
    return {"name": name, "key": request_key(prompt, max_tokens), "prompt_sha256": text_sha(prompt), "prompt_chars": len(prompt), "max_tokens": max_tokens,
            "text": reply.get("text", ""), "text_sha256": text_sha(reply.get("text", "")), "completion_tokens": reply.get("completion_tokens"),
            "prompt_tokens": reply.get("prompt_tokens"), "cached_tokens": reply.get("cached_tokens"), "finish_reason": reply.get("finish_reason"),
            "token_ids": reply.get("token_ids"), "status": reply.get("status"), "error": reply.get("error"), **(extra or {})}
def compare_record(rec: dict, ref: dict | None) -> list[str]:
    if rec.get("error") or rec.get("status") != 200:
        return [f"{rec['name']}: request failed (status {rec.get('status')}, {rec.get('error')})"]
    if ref is None:
        return [f"{rec['name']}: no reference for key {rec['key'][:12]}"]
    out = []
    if rec["text"] != ref["text"]:
        d = first_diff(rec["text"], ref["text"])
        out.append(f"{rec['name']}: text differs from the reference at char {d} (got {len(rec['text'])} chars, reference {len(ref['text'])})")
    if rec["completion_tokens"] != ref["completion_tokens"]:
        out.append(f"{rec['name']}: completion_tokens {rec['completion_tokens']} vs reference {ref['completion_tokens']}")
    if rec["finish_reason"] != ref["finish_reason"]:
        out.append(f"{rec['name']}: finish_reason {rec['finish_reason']!r} vs reference {ref['finish_reason']!r}")
    if rec.get("token_ids") is not None and ref.get("token_ids") is not None and rec["token_ids"] != ref["token_ids"]:
        out.append(f"{rec['name']}: token ids differ at index {first_diff(rec['token_ids'], ref['token_ids'])}")
    return out
def compare_all(records: list[dict], reference: dict) -> dict:
    """reference: {key: record}. Returns {mismatches, compared, n}."""
    mism = []
    for r in records:
        mism += compare_record(r, reference.get(r["key"]))
    has_ids = bool(records) and all(r.get("token_ids") is not None for r in records)
    return {"n": len(records), "mismatches": mism, "compared": "token ids, text, count and finish reason" if has_ids else "text, completion count and finish reason (server returned no token ids)"}
def write_manifest(directory) -> dict:
    d = pathlib.Path(directory)
    files = sorted(p for p in d.rglob("*") if p.is_file() and p.name != "MANIFEST.sha256")
    lines = {str(p.relative_to(d)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    (d / "MANIFEST.sha256").write_text("".join(f"{h}  {n}\n" for n, h in lines.items()))
    return lines
def verify_manifest(directory) -> list[str]:
    d = pathlib.Path(directory)
    bad = []
    for line in (d / "MANIFEST.sha256").read_text().splitlines():
        h, n = line.split("  ", 1)
        if not (d / n).is_file() or hashlib.sha256((d / n).read_bytes()).hexdigest() != h:
            bad.append(n)
    return bad
