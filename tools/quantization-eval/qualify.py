"""Pack qualification (Task 12.3; Req 12.3-12.6). CPU-only, stdlib-only."""
from __future__ import annotations
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Sequence
from .seeds import DEFAULT_PLAN_PATH, PlanCriteria, parse_plan, record_criteria_change
@dataclass(frozen=True)
class PackQualification:
    pack: str
    seeds_completed: int
    seeds_required: int  # read from QUALIFICATION_PLAN.md
    promotable: bool
    metrics: dict[str, float]
    thresholds_source: Literal["frozen", "hypothesis"]
@dataclass(frozen=True)
class SeedRun:
    seed: int
    validated_tasks: int
    gpu_hours: float  # wall-clock window incl. prefill, queueing, retries
def tasks_per_gpu_hour(run: SeedRun) -> float:
    if not run.gpu_hours > 0:
        raise ValueError("gpu_hours must be > 0")
    return run.validated_tasks / run.gpu_hours
def qualify_pack(
    pack: str,
    runs: Sequence[SeedRun],
    plan_path: str | Path = DEFAULT_PLAN_PATH,
    ledger_path: str | Path | None = None,
) -> PackQualification:
    """Qualify a pack. Fewer than the plan's required seeds (distinct) means not promotable (12.5).
    Metrics: tasks_per_gpu_hour_mean, tasks_per_gpu_hour_variance (sample; 0.0 for a single seed),
    tasks_per_gpu_hour_stdev (12.4)."""
    criteria: PlanCriteria = parse_plan(plan_path)
    record_criteria_change(criteria, ledger_path)
    by_seed = {r.seed: r for r in runs}
    rates = [tasks_per_gpu_hour(r) for r in by_seed.values()]
    metrics: dict[str, float] = {}
    if rates:
        var = statistics.variance(rates) if len(rates) > 1 else 0.0
        metrics = {
            "tasks_per_gpu_hour_mean": statistics.fmean(rates),
            "tasks_per_gpu_hour_variance": var,
            "tasks_per_gpu_hour_stdev": var ** 0.5,
        }
    n = len(by_seed)
    return PackQualification(
        pack=pack,
        seeds_completed=n,
        seeds_required=criteria.seeds_required,
        promotable=n >= criteria.seeds_required,
        metrics=metrics,
        thresholds_source=criteria.thresholds_source,
    )
def report(q: PackQualification) -> str:
    status = "promotable" if q.promotable else f"NOT PROMOTABLE ({q.seeds_completed}/{q.seeds_required} seeds)"
    m = q.metrics
    line = "no completed seeds" if not m else (
        f"validated tasks/GPU-hour {m['tasks_per_gpu_hour_mean']:.3f} "
        f"(variance {m['tasks_per_gpu_hour_variance']:.4f}, stdev {m['tasks_per_gpu_hour_stdev']:.3f})")
    return f"{q.pack}: {status}; {line}; thresholds {q.thresholds_source}"
