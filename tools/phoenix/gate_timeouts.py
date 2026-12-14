"""Canonical gate-step timeouts for generated FOXFIRE plans (the fix of the open gate-timeout defect; new file so it rebases onto any branch without a conflict).
Defect: Stage 1's `GATE_S = 10` (stage1_cells.py) was reused for every `gate-<layer>` step. A gate that parses an nsys sqlite export needs about 42.5 s on esnixi (206 MB trace), so it was
killed at 10 s and stopped BREAKOUT W1 (gate-B) and CUDA135 (gate-E). The frozen plans that carry the 10 s timeout are historical and immutable (HISTORICAL_FROZEN); they are not regenerated.
Policy for every plan generated from now on (the same values the CONVERGENCE generator uses, `breakout_cells.GATE_NSYS_S, GATE_S, SMALL_S = 180, 45, 30`, ported from phoenix-w2-hawkeye2):
  a gate-<layer> step that follows an nsys-evidence step (any step id containing `nsys` since the previous gate) gets GATE_NSYS_S (4.2x the measured parse time),
  every other gate-<layer> step gets GATE_S, the closing gate-final and import/decision steps get at least SMALL_S.
`undersized(plan)` is the check; tests/phoenix/test_gate_timeouts.py fails on any non-historical frozen plan with an under-sized gate."""
from __future__ import annotations
import pathlib
GATE_NSYS_S, GATE_S, SMALL_S = 180, 45, 30
MEASURED_NSYS_PARSE_S = 42.5
HISTORICAL_FROZEN = frozenset(p for p in """
results/phoenix/breakout/frozen/breakout-frozen-plans.json
results/phoenix/breakout/host/breakout-host-frozen-plans.json
results/phoenix/breakout/host/superseded-v1/breakout-host-frozen-plans-v1-3cdac087.json
results/phoenix/cuda135-comparison/host/cx-host-frozen-plans.json
results/phoenix/cuda135/frozen/cuda135-frozen-plans.json
results/phoenix/ignition/b6/b6-frozen-plans.json
results/phoenix/ignition/b6/host-frozen-plans.json
results/phoenix/ignition/b6/host-manifests/phoenix-host-frozen-plans.json
results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans-v2-superseded.json
results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans-v3-superseded.json
results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans-v4-superseded.json
results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans-v5-superseded.json
results/phoenix/reforge/frozen/phoenix-stage1-frozen-plans.json
results/phoenix/reforge/host/phoenix-host-frozen-plans-v2-superseded.json
results/phoenix/reforge/host/phoenix-host-frozen-plans-v3-superseded.json
results/phoenix/reforge/host/phoenix-host-frozen-plans-v4-superseded.json
results/phoenix/reforge/host/phoenix-host-frozen-plans-v5-superseded.json
results/phoenix/reforge/host/phoenix-host-frozen-plans.json
""".split())
def required_s(plan: dict) -> dict[str, int]:
    """step id -> minimum timeout_s for every gate-* step of the plan (steps are in execution order)."""
    out, nsys = {}, False
    for sid in plan.get("steps", []):
        if "nsys" in sid:
            nsys = True
        elif sid.startswith("gate-"):
            out[sid] = SMALL_S if sid == "gate-final" else GATE_NSYS_S if nsys else GATE_S
            nsys = False
    return out
def undersized(plan: dict) -> list[str]:
    """-> one message per gate step whose cell timeout_s is below the policy minimum (empty = fine)."""
    have = {c["step"]: c.get("timeout_s") for c in plan.get("cells", [])}
    return [f"{plan.get('plan_id') or plan.get('experiment_id')}: {sid} timeout {have.get(sid)} s < {need} s" for sid, need in required_s(plan).items()
            if not isinstance(have.get(sid), (int, float)) or have[sid] < need]
def plans_of(doc: dict) -> list[dict]:
    return [p for p in doc.get("plans", []) if isinstance(p, dict)]
