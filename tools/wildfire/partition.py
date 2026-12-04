#!/usr/bin/env python3
"""Window partition for the WILDFIRE campaign (pure functions, no I/O).
A window is one bounded production outage: `qwen4-window run <W>`. Its length W must cover
    sum(plan estimates) + stop + GPU release + SIGINT-to-SIGKILL grace + restore-and-verify
(the budgets of tools/deploy/qwen4-window.sh and docs/FIRST_LIGHT_GATE.md). A plan is one authorization and runs whole in one window, so a plan
never straddles two windows. Plans run in the campaign order: the partition is the smallest number of CONSECUTIVE groups whose totals fit the
cap (greedy from the front is optimal for consecutive groups of positive sizes). The cap is a parameter. Its default is the largest window
FIRST LIGHT budgeted (1,580 s; achieved outages 12, 54 and 67 s) and the owner may change it. A plan that cannot fit the cap even alone gets a
window of its own, flagged `exceeds_cap` with the cap it would need, and is never hidden or shrunk.
"""
from __future__ import annotations
from dataclasses import dataclass, field

DEFAULT_CAP_S = 1580                    # largest window FIRST LIGHT budgeted; owner may change
STOP_BUDGET_S = 60                      # qwen4-window.sh STOP_BUDGET
GPU_FREE_BUDGET_S = 60                  # GPU_FREE_BUDGET
KILL_GRACE_S = 30                       # FL_GRACE_STOP (SIGINT first, SIGKILL after)
RESTORE_BUDGET_S = 180                  # RESTORE_BUDGET (restore and verify)
MIN_RUN_S = 300                         # MIN_RUN
MAX_WINDOW_S = 7200                     # MAX_WINDOW of qwen4-window.sh
FREEZE_S = 150                          # executor re-freeze hashes the 44 GB pack (FL-01: 1 to 3 minutes)
PLAN_RELEASE_S = 30                     # engine release check between plans (port free, no GPU compute app)


@dataclass(frozen=True)
class Budgets:
    stop_s: int = STOP_BUDGET_S
    gpu_free_s: int = GPU_FREE_BUDGET_S
    kill_grace_s: int = KILL_GRACE_S
    restore_s: int = RESTORE_BUDGET_S

    @property
    def overhead_s(self) -> int:
        return self.stop_s + self.gpu_free_s + self.kill_grace_s + self.restore_s


@dataclass
class Window:
    index: int
    plans: list = field(default_factory=list)       # plan ids in order
    plan_s: int = 0
    overhead_s: int = 0
    cap_s: int = DEFAULT_CAP_S

    @property
    def total_s(self) -> int:
        return self.plan_s + self.overhead_s

    @property
    def exceeds_cap(self) -> bool:
        return self.total_s > self.cap_s

    @property
    def exceeds_max_window(self) -> bool:
        return self.total_s > MAX_WINDOW_S

    def to_dict(self) -> dict:
        return {"index": self.index, "plans": list(self.plans), "plan_s": self.plan_s, "overhead_s": self.overhead_s, "total_s": self.total_s,
                "cap_s": self.cap_s, "exceeds_cap": self.exceeds_cap, "required_cap_s": self.total_s if self.exceeds_cap else None,
                "exceeds_max_window": self.exceeds_max_window, "max_outage_s": self.total_s}


def plan_estimate_s(step_timeouts: list[int], freeze_s: int = FREEZE_S, release_s: int = PLAN_RELEASE_S) -> int:
    """Worst-case duration of one plan: every step at its timeout, plus one freeze and one engine release."""
    if any(t <= 0 for t in step_timeouts):
        raise ValueError("step timeouts must be positive")
    return int(sum(step_timeouts) + freeze_s + release_s)


def partition(estimates: list[tuple[str, int]], cap_s: int = DEFAULT_CAP_S, budgets: Budgets | None = None) -> list[Window]:
    """estimates: [(plan_id, estimate_s)] in campaign order. Returns the windows in order."""
    b = budgets or Budgets()
    if cap_s <= b.overhead_s:
        raise ValueError(f"cap {cap_s}s does not cover the window overhead {b.overhead_s}s")
    seen = set()
    for pid, est in estimates:
        if est <= 0:
            raise ValueError(f"{pid}: estimate must be positive")
        if pid in seen:
            raise ValueError(f"{pid}: duplicate plan id")
        seen.add(pid)
    windows: list[Window] = []
    cur: Window | None = None
    for pid, est in estimates:
        if cur is not None and cur.total_s + est <= cap_s:
            cur.plans.append(pid)
            cur.plan_s += est
            continue
        cur = Window(index=len(windows) + 1, plans=[pid], plan_s=est, overhead_s=b.overhead_s, cap_s=cap_s)
        windows.append(cur)
    return windows


def minimum_windows(estimates: list[tuple[str, int]], cap_s: int = DEFAULT_CAP_S, budgets: Budgets | None = None) -> int:
    return len(partition(estimates, cap_s, budgets))


def split_steps(steps: list[tuple[str, int]], max_plan_s: int, freeze_s: int = FREEZE_S, release_s: int = PLAN_RELEASE_S) -> list[list[str]]:
    """Group consecutive steps [(step_id, timeout_s)] so that each group's plan estimate is at most max_plan_s.
    A single step longer than the limit is its own group (reported by the caller). Order is preserved."""
    fixed = freeze_s + release_s
    groups: list[list[str]] = []
    cur: list[str] = []
    cur_s = fixed
    for sid, t in steps:
        if cur and cur_s + t > max_plan_s:
            groups.append(cur)
            cur, cur_s = [], fixed
        cur.append(sid)
        cur_s += t
    if cur:
        groups.append(cur)
    return groups


def table(windows: list[Window]) -> str:
    lines = ["window  plans  total_s  cap_s  fits"]
    for w in windows:
        lines.append(f"{w.index:>6}  {','.join(w.plans)}  {w.total_s}  {w.cap_s}  {'no, needs ' + str(w.total_s) if w.exceeds_cap else 'yes'}")
    return "\n".join(lines)
