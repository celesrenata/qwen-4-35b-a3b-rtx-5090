#!/usr/bin/env python3
"""Source_Registry: verify every external source named in Requirement 1.4 against the HF and GitHub APIs.

Emits one SourceRecord per source (exists | missing | differs, canonical URL, revision SHA, discrepancy)
to recon/foxfire/source_registry.json, appends new pins to pins/PINS.md, and appends a run record to the
Execution_Ledger. A failure on one source becomes a data row; the batch always continues (1.3).
HTTP conventions (urllib, 60 s timeout, bounded retry) follow tools/recon/fetch_headers.py.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Literal

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
import foxfire_env  # noqa: F401,E402  (registers foxfire_* aliases)
from foxfire_quantize import ledger as _ledger  # noqa: E402
from foxfire_quantize import pins as _pins  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT_PATH = ROOT / "recon" / "foxfire" / "source_registry.json"
TIMEOUT = 60
RETRIES = 3
BACKOFF = 2.0
HF = "https://huggingface.co"
GH_API = "https://api.github.com"


@dataclass(frozen=True)
class SourceRecord:
    name: str
    status: Literal["exists", "missing", "differs"]
    canonical_url: str
    revision: str | None
    discrepancy: str | None


class NotFound(Exception):
    pass


def get_json(url: str, retries: int = RETRIES, sleep: Callable[[float], None] = time.sleep) -> Any:
    """GET JSON with bounded backoff. 404 -> NotFound (no retry); other failures retried then raised."""
    headers = {"User-Agent": "foxfire-source-registry", "Accept": "application/json"}
    tok = None
    if url.startswith(HF):
        tok = os.environ.get("HF_TOKEN")
    elif url.startswith(GH_API):
        tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
        headers["Accept"] = "application/vnd.github+json"
    if tok:
        headers["Authorization"] = f"Bearer {tok}"
    last: Exception | None = None
    for attempt in range(retries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 404):  # HF returns 401 for nonexistent/gated repos
                raise NotFound(f"HTTP {e.code} for {url}") from e
            last = e
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last = e
        if attempt < retries - 1:
            sleep(BACKOFF * (attempt + 1))
    raise RuntimeError(f"{url}: {type(last).__name__}: {last}")


# ---- source table (Requirement 1.4) -------------------------------------------------------------
# kind: gh_repo | gh_pr | hf_model | hf_search.  expect: lowercase tokens that must appear in the
# source's identifying metadata (id, tags, description), else the source "differs" from the description.
# pin_name: row in pins/PINS.md whose SHA must match the live revision, else "differs".
@dataclass(frozen=True)
class SourceSpec:
    name: str
    kind: str
    ident: str
    description: str
    expect: tuple[str, ...] = ()
    expect_state: str | None = None  # gh_pr: "open" | "merged"
    pin_name: str | None = None
    fallback: tuple[str, str] | None = None  # (kind, ident) tried when the primary is missing
    query: str | None = None  # hf_search


SOURCES: tuple[SourceSpec, ...] = (
    SourceSpec("NVIDIA/Model-Optimizer", "gh_repo", "NVIDIA/Model-Optimizer", "NVIDIA Model-Optimizer (ModelOpt)", ("quant",)),
    SourceSpec("ModelCloud/GPTQModel", "gh_repo", "ModelCloud/GPTQModel", "GPTQ quantization toolkit", ("gptq",)),
    SourceSpec("vllm-project/llm-compressor", "gh_repo", "vllm-project/llm-compressor", "LLM compression library", ("compress",)),
    SourceSpec("jesdga95/basalt", "gh_repo", "jesdga95/basalt", "Basalt inference engine", pin_name="jesdga95/basalt `main`"),
    SourceSpec("jesdga95/basalt PR #1242", "gh_pr", "jesdga95/basalt#1242", "basalt PR 1242", expect_state="merged"),
    SourceSpec("jesdga95/basalt PR #1257", "gh_pr", "jesdga95/basalt#1257", "F32 PLE scale", ("ple",), "open", "basalt PR #1257"),
    SourceSpec("jesdga95/basalt PR #1258", "gh_pr", "jesdga95/basalt#1258", "qwen4exp GGUF", ("gguf",), "open", "basalt PR #1258"),
    SourceSpec("li-yifei/gguf-to-nvfp4", "gh_repo", "li-yifei/gguf-to-nvfp4", "GGUF to NVFP4 converter", ("nvfp4",), fallback=("hf_model", "li-yifei/gguf-to-nvfp4")),
    SourceSpec("IteraCompute/qwen4-27b-nvfp4", "hf_model", "IteraCompute/qwen4-27b-nvfp4", "Qwen4 27B NVFP4 checkpoint", ("nvfp4",), fallback=("gh_repo", "IteraCompute/qwen4-27b-nvfp4")),
    SourceSpec("Qwen/Qwen4-35B-A3B", "hf_model", "Qwen/Qwen4-35B-A3B", "Qwen4 35B-A3B base", ("qwen4",), pin_name="Qwen/Qwen4-35B-A3B"),
    SourceSpec("Qwen/Qwen4-35B-A3B-FP8", "hf_model", "Qwen/Qwen4-35B-A3B-FP8", "Qwen4 35B-A3B FP8", ("fp8",)),
    SourceSpec("RadixArk/Qwen4-35B-A3B-NVFP4", "hf_model", "RadixArk/Qwen4-35B-A3B-NVFP4", "Qwen4 35B-A3B NVFP4 (ModelOpt)", ("nvfp4",), pin_name="RadixArk/Qwen4-35B-A3B-NVFP4"),
    SourceSpec("local-inference-lab/Qwen4-35B-A3B-NVFP4", "hf_model", "local-inference-lab/Qwen4-35B-A3B-NVFP4", "Qwen4 35B-A3B NVFP4", ("nvfp4",), pin_name="local-inference-lab/Qwen4-35B-A3B-NVFP4"),
    SourceSpec("nvidia/Qwen3.8-Flash-Next-NVFP4", "hf_model", "nvidia/Qwen3.8-Flash-Next-NVFP4", "NVIDIA Qwen3.8 Flash Next NVFP4", ("nvfp4",)),
    SourceSpec("nvidia/Qwen3.8-Flash-Next-NVFP4-QAD", "hf_model", "nvidia/Qwen3.8-Flash-Next-NVFP4-QAD", "NVIDIA Qwen3.8 Flash Next NVFP4 QAD", ("nvfp4", "qad")),
    SourceSpec("NVIDIA Qwen3.6-35B-A3B W4A4 QAD experiments", "hf_search", "nvidia/Qwen3.6-35B-A3B", "NVIDIA Qwen3.6-35B-A3B W4A4 QAD experiments (no repo id given)", ("qad",), query="Qwen3.6-35B-A3B"),
)


# ---- per-kind lookups ---------------------------------------------------------------------------
def _hf_model(spec: SourceSpec, repo: str) -> tuple[str, str | None, str]:
    """Return (url, sha, haystack). Raises NotFound."""
    d = get_json(f"{HF}/api/models/{repo}")
    parts = [str(d.get("id", repo)), " ".join(d.get("tags", []) or []), str(d.get("library_name", "")), str(d.get("pipeline_tag", ""))]
    card = d.get("cardData") or {}
    parts.append(json.dumps(card)[:2000])
    cfg = d.get("config") or {}
    parts.append(json.dumps(cfg.get("quantization_config", ""))[:500])
    parts.extend(s.get("rfilename", "") for s in (d.get("siblings") or [])[:200])
    return f"{HF}/{repo}", d.get("sha"), " ".join(parts).lower()


def _gh_repo(spec: SourceSpec, repo: str) -> tuple[str, str | None, str]:
    d = get_json(f"{GH_API}/repos/{repo}")
    branch = d.get("default_branch") or "main"
    c = get_json(f"{GH_API}/repos/{repo}/commits/{urllib.parse.quote(branch)}")
    hay = " ".join([str(d.get("full_name", "")), str(d.get("description") or ""), " ".join(d.get("topics", []) or [])]).lower()
    return d.get("html_url", f"https://github.com/{repo}"), c.get("sha"), hay


def _gh_pr(spec: SourceSpec, ident: str) -> tuple[str, str | None, str, str]:
    repo, num = ident.split("#")
    d = get_json(f"{GH_API}/repos/{repo}/pulls/{num}")
    state = "merged" if d.get("merged") else d.get("state", "unknown")
    sha = d.get("merge_commit_sha") if state == "merged" else (d.get("head") or {}).get("sha")
    hay = f"{d.get('title', '')} {d.get('body') or ''}".lower()
    return d.get("html_url", f"https://github.com/{repo}/pull/{num}"), sha, hay, state


def _hf_search(spec: SourceSpec) -> tuple[str, str | None, str, str]:
    q = urllib.parse.quote(spec.query or spec.ident)
    hits = get_json(f"{HF}/api/models?author=nvidia&search={q}&limit=50")
    if not hits:
        raise NotFound(f"no nvidia models match {spec.query!r}")
    ids = [h.get("id", "") for h in hits]
    qad = [i for i in ids if "qad" in i.lower()]
    pick = (qad or ids)[0]
    url, sha, hay = _hf_model(spec, pick)
    return url, sha, hay, f"matched {len(ids)} nvidia model(s) for {spec.query!r}; using {pick}"


def _lookup(spec: SourceSpec, kind: str, ident: str) -> SourceRecord:
    note = ""
    state = None
    if kind == "hf_model":
        url, sha, hay = _hf_model(spec, ident)
    elif kind == "gh_repo":
        url, sha, hay = _gh_repo(spec, ident)
    elif kind == "gh_pr":
        url, sha, hay, state = _gh_pr(spec, ident)
    elif kind == "hf_search":
        url, sha, hay, note = _hf_search(spec)
    else:
        raise ValueError(f"unknown kind {kind}")
    problems = []
    missing_tokens = [t for t in spec.expect if t not in hay]
    if missing_tokens:
        problems.append(f"description expects {missing_tokens} but source metadata does not mention them")
    if spec.expect_state and state and state != spec.expect_state:
        problems.append(f"PR state is {state!r}, description/pin says {spec.expect_state!r}")
    if spec.pin_name and sha:
        pinned = _pins.read_pinned_sha(spec.pin_name)
        if pinned and not (sha.lower().startswith(pinned.lower()) or pinned.lower().startswith(sha.lower())):
            problems.append(f"live revision {sha} differs from pinned {pinned} (upstream moved)")
    if kind == "hf_search" and not [t for t in ("qad",) if t in hay]:
        problems.append("no nvidia Qwen3.6-35B-A3B QAD repo found; closest match differs from description")
    if note:
        problems.append(note) if problems else None
    status = "differs" if problems else "exists"
    disc = "; ".join(problems) if problems else (note or None)
    return SourceRecord(spec.name, status, url, sha, disc)


def default_url(spec: SourceSpec) -> str:
    if spec.kind == "hf_model":
        return f"{HF}/{spec.ident}"
    if spec.kind == "gh_repo":
        return f"https://github.com/{spec.ident}"
    if spec.kind == "gh_pr":
        repo, num = spec.ident.split("#")
        return f"https://github.com/{repo}/pull/{num}"
    return f"{HF}/models?search={urllib.parse.quote(spec.query or spec.ident)}&author=nvidia"


def verify_source(spec: SourceSpec) -> SourceRecord:
    """Never raises: every failure becomes a record (1.3)."""
    tried = [(spec.kind, spec.ident)] + ([spec.fallback] if spec.fallback else [])
    notes = []
    for kind, ident in tried:
        try:
            rec = _lookup(spec, kind, ident)
            if notes:  # found only via the fallback host
                d = "; ".join(notes + [f"found via {kind}"] + ([rec.discrepancy] if rec.discrepancy else []))
                rec = SourceRecord(rec.name, "differs", rec.canonical_url, rec.revision, d)
            return rec
        except NotFound as e:
            notes.append(f"{kind} {ident}: not found ({e})")
        except Exception as e:  # network/API failure: data row, batch continues
            return SourceRecord(spec.name, "missing", default_url(spec), None, f"lookup failed: {type(e).__name__}: {e}")
    return SourceRecord(spec.name, "missing", default_url(spec), None, "; ".join(notes))


# ---- pins ---------------------------------------------------------------------------------------
def append_new_pins(records: list[SourceRecord], pins_path: str | pathlib.Path | None = None) -> list[str]:
    """Append pins for records with a revision unless that SHA is already in PINS.md (1.5)."""
    path = pathlib.Path(pins_path) if pins_path else _pins.PINS_PATH
    added = []
    for r in records:
        if not r.revision or r.status == "missing":
            continue
        if r.revision.lower()[:12] in path.read_text().lower():
            continue
        status = f"Source_Registry {time.strftime('%Y-%m-%d', time.gmtime())}: {r.status}"
        if r.discrepancy:
            status += f" ({r.discrepancy[:120].replace('|', '/')})"
        if _pins.append_pin(r.name, r.revision, status, pins_path=path):
            added.append(r.name)
    return added


def build_registry(specs=SOURCES) -> list[SourceRecord]:
    return [verify_source(s) for s in specs]


def main(argv: list[str] | None = None) -> int:
    out = pathlib.Path((argv or sys.argv[1:] or [str(OUT_PATH)])[0])
    t0 = time.time()
    records = build_registry()
    added = append_new_pins(records)
    _ledger.guard_write_path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with _ledger.open_for_write(out, "w", encoding="utf-8") as fh:
        json.dump([asdict(r) for r in records], fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    counts = {s: sum(r.status == s for r in records) for s in ("exists", "missing", "differs")}
    try:
        _ledger.append_run(
            command="python tools/checkpoint-inspect/source_registry.py",
            inputs=[s.name for s in SOURCES],
            revisions={r.name: r.revision for r in records if r.revision},
            outputs={"registry": str(out), "pins_added": added, "counts": counts},
            duration_s=round(time.time() - t0, 2),
            outcome="ok" if counts["missing"] == 0 else f"completed with {counts['missing']} missing",
        )
    except Exception as e:  # ledger is best-effort here
        print(f"warning: ledger append failed: {e}", file=sys.stderr)
    for r in records:
        print(f"{r.status:8} {r.name}  {r.revision or '-'}" + (f"  [{r.discrepancy}]" if r.discrepancy else ""))
    print(f"wrote {out}; pins added: {added}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
