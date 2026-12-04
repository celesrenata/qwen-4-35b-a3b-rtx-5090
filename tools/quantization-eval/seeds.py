"""Qualification criteria parsed from docs/QUALIFICATION_PLAN.md (Task 12.3; Req 12.3, 12.6).
Nothing is hardcoded: seed count and thresholds come from the plan text. Changes versus the last
recorded criteria are appended to the Execution_Ledger via tools/quantize/ledger.py.
"""
from __future__ import annotations
import hashlib
import re
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal
REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PLAN_PATH = REPO_ROOT / "docs" / "QUALIFICATION_PLAN.md"
CRITERIA_COMMAND = "qualification-criteria"
_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
_SEEDS = re.compile(r"seeds\s*\(at least\s+(\w+)|at least\s+(\w+)\s+seeds", re.I)
_KLD = re.compile(r"mean\s+KLD\s+no worse than\s+([0-9]*\.?[0-9]+)", re.I)
_NEEDLE = re.compile(r"needle\s+within\s+(\w+)\s+of\s+BF16", re.I)
_PROPOSAL = re.compile(r"Thresholds are proposals\s*\[H\]", re.I)
@dataclass(frozen=True)
class PlanCriteria:
    seeds_required: int
    kld_margin: float
    needle_margin: int
    thresholds_source: Literal["frozen", "hypothesis"]
    plan_sha256: str
def _num(token: str) -> int:
    t = token.lower()
    if t in _WORDS:
        return _WORDS[t]
    if t.isdigit():
        return int(t)
    raise ValueError(f"cannot parse count {token!r} in qualification plan")
def parse_plan(plan_path: str | Path = DEFAULT_PLAN_PATH) -> PlanCriteria:
    text = Path(plan_path).read_text(encoding="utf-8")
    m_seed, m_kld, m_needle = _SEEDS.search(text), _KLD.search(text), _NEEDLE.search(text)
    missing = [n for n, m in (("seed count", m_seed), ("KLD threshold", m_kld), ("needle threshold", m_needle)) if not m]
    if missing:
        raise ValueError(f"qualification plan is missing: {', '.join(missing)}")
    return PlanCriteria(
        seeds_required=_num(m_seed.group(1) or m_seed.group(2)),
        kld_margin=float(m_kld.group(1)),
        needle_margin=_num(m_needle.group(1)),
        thresholds_source="hypothesis" if _PROPOSAL.search(text) else "frozen",
        plan_sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )
def record_criteria_change(criteria: PlanCriteria, ledger_path: str | Path | None = None) -> dict[str, Any] | None:
    """Append a ledger entry if criteria differ from the last recorded ones; return it, else None (Req 12.6)."""
    from foxfire_quantize import ledger
    path = ledger_path if ledger_path is not None else ledger.DEFAULT_LEDGER_PATH
    current = asdict(criteria)
    previous = None
    for e in ledger.read_entries(path):
        if e.get("kind") == "run" and e.get("command") == CRITERIA_COMMAND:
            previous = e.get("outputs")
    if previous == current:
        return None
    return ledger.append_run(
        command=CRITERIA_COMMAND,
        inputs={"plan": "docs/QUALIFICATION_PLAN.md", "previous": previous},
        revisions={"plan_sha256": criteria.plan_sha256},
        outputs=current,
        duration_s=0.0,
        outcome="criteria changed" if previous else "criteria recorded (initial)",
        ledger_path=path,
    )
