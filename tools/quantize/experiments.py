"""Prepared GPU_Experiment specs and their CPU-side dry run (task 13.1; requirements 14.4, 14.5, 15.1, 15.4).

Specs live in ``recipes/foxfire/experiments/*.yaml``. The dry run is CPU-only: it resolves every input
(pins against pins/PINS.md, files on disk), validates every recipe step against the recipe registry and
checks the budgets, recovery mechanism and acceptance criteria. It never imports torch or touches a GPU.

``execute`` is the only entry point that could start an experiment. A spec with ``commands`` is frozen and run by
``executor`` (CPU directly; GPU only under a scoped single-use authorization for that exact plan). A legacy step-list spec
checks its step authorization and then refuses, because it carries nothing executable.
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Mapping

import pathlib as _pl
_TOOLS = str(_pl.Path(__file__).resolve().parents[1])
if _TOOLS not in sys.path:
    sys.path.insert(0, _TOOLS)
import foxfire_env  # noqa: E402,F401  (lets `python3 tools/quantize/experiments.py ...` run as a script)
from foxfire_quantize import pins  # noqa: E402
from foxfire_quantize.ledger import DEFAULT_LEDGER_PATH, REPO_ROOT, require_authorization
from foxfire_quantize.recipe_runner import RECIPES

EXPERIMENTS_DIR = REPO_ROOT / "recipes" / "foxfire" / "experiments"
FIRSTLIGHT_DIR = REPO_ROOT / "recipes" / "foxfire" / "firstlight"
RTX_5090_GIB = 32
BUDGET_KEYS = ("gpu_memory_gib", "host_memory_gib", "nvme_gib", "wall_time_hours")
RECOVERY_KEYS = ("mechanism", "checkpoint_dir", "resume_command")
STEP_ACTIONS = ("check_resources", "load_bf16_source", "calibrate", "quantize", "export_bundle", "validate_reload")


class ExperimentSpecError(ValueError):
    """The spec is malformed or an input does not resolve."""


class GpuExecutionUnavailableError(RuntimeError):
    """Authorization exists, but GPU execution is not implemented in this CPU-only toolkit build."""


@dataclass
class DryRunReport:
    experiment: str
    errors: list[str] = field(default_factory=list)
    resolved: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not self.errors


def load_spec(path: str | Path) -> dict[str, Any]:
    import yaml  # noqa: PLC0415
    spec = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    if not isinstance(spec, dict):
        raise ExperimentSpecError(f"{path}: spec must be a mapping")
    return spec


def list_specs(directory: str | Path = EXPERIMENTS_DIR) -> list[Path]:
    return sorted(Path(directory).glob("*.yaml"))


def _check_budgets(spec: Mapping[str, Any], errors: list[str]) -> None:
    budgets = spec.get("budgets")
    if not isinstance(budgets, dict):
        errors.append("budgets: missing")
        return
    for key in BUDGET_KEYS:
        v = budgets.get(key)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
            errors.append(f"budgets.{key}: must be a positive number")
    gpu = budgets.get("gpu_memory_gib")
    if isinstance(gpu, (int, float)) and not isinstance(gpu, bool) and gpu > RTX_5090_GIB:
        errors.append(f"budgets.gpu_memory_gib: {gpu} exceeds the RTX 5090's {RTX_5090_GIB} GiB")


def _check_inputs(spec: Mapping[str, Any], root: Path, pins_path: Path | None, report: DryRunReport) -> None:
    inputs = spec.get("inputs")
    if not isinstance(inputs, list) or not inputs:
        report.errors.append("inputs: must be a non-empty list")
        return
    for i, item in enumerate(inputs):
        kind = item.get("kind") if isinstance(item, dict) else None
        if kind == "pin":
            name, sha = item.get("name"), item.get("sha")
            try:
                pins.verify_pin(name, sha, pins_path=pins_path)
                report.resolved.append(f"pin {name}@{sha}")
            except pins.PinMismatchError as e:
                report.errors.append(f"inputs[{i}]: {e}")
        elif kind == "file":
            path = item.get("path")
            if not path or not (root / path).is_file():
                report.errors.append(f"inputs[{i}]: file {path!r} does not resolve under {root}")
            else:
                report.resolved.append(f"file {path}")
        else:
            report.errors.append(f"inputs[{i}]: unknown kind {kind!r}")


def _check_steps(spec: Mapping[str, Any], errors: list[str]) -> None:
    steps = spec.get("steps")
    if not isinstance(steps, list) or not steps:
        errors.append("steps: must be a non-empty list")
        return
    actions = []
    for i, step in enumerate(steps):
        action = step.get("action") if isinstance(step, dict) else None
        if action not in STEP_ACTIONS:
            errors.append(f"steps[{i}]: unknown action {action!r}")
            continue
        actions.append(action)
        if action == "quantize":
            recipe = step.get("recipe")
            if recipe not in RECIPES:
                errors.append(f"steps[{i}]: unknown recipe {recipe!r}")
            elif recipe != spec.get("recipe"):
                errors.append(f"steps[{i}]: recipe {recipe!r} differs from experiment recipe {spec.get('recipe')!r}")
    if "quantize" not in actions:
        errors.append("steps: no quantize step")
    elif "load_bf16_source" not in actions or actions.index("load_bf16_source") > actions.index("quantize"):
        errors.append("steps: load_bf16_source must precede quantize")
    if actions and actions[0] != "check_resources":
        errors.append("steps: first step must be check_resources")


def dry_run(spec: Mapping[str, Any] | str | Path, root: Path = REPO_ROOT,
            pins_path: Path | None = None) -> DryRunReport:
    """Validate a spec on the CPU. Allocates no GPU, imports no GPU library, runs no recipe."""
    if not isinstance(spec, Mapping):
        spec = load_spec(spec)
    report = DryRunReport(str(spec.get("id", "<unnamed>")))
    errors = report.errors
    if spec.get("commands"):                    # executable spec: validate by freezing it (no hashing, no execution)
        import os  # noqa: PLC0415
        from foxfire_quantize import executor  # noqa: PLC0415
        env = {n: os.environ.get(n, "/dry-run/" + n.lower()) for n in spec.get("variables", [])}
        saved = {n: os.environ.get(n) for n in env}
        os.environ.update(env)
        try:
            plan = executor.freeze(spec, root=root, hash_inputs=False)
            report.resolved.append(f"frozen plan {plan.plan_sha256[:12]} (variables placeholder-filled, nothing hashed)")
        except (executor.PlanError, ValueError) as e:
            errors.extend(getattr(e, "problems", [str(e)]))
        finally:
            for n, v in saved.items():
                if v is None:
                    os.environ.pop(n, None)
                else:
                    os.environ[n] = v
        _check_budgets(spec, errors)
        return report
    if not spec.get("id"):
        errors.append("id: missing")
    recipe = spec.get("recipe")
    adapter = RECIPES.get(recipe)
    if adapter is None:
        errors.append(f"recipe: unknown recipe {recipe!r}")
    elif spec.get("authorization_step") != adapter.auth_step:
        errors.append(f"authorization_step: expected {adapter.auth_step!r}, got {spec.get('authorization_step')!r}")
    _check_budgets(spec, errors)
    _check_inputs(spec, root, pins_path, report)
    _check_steps(spec, errors)
    recovery = spec.get("recovery")
    if not isinstance(recovery, dict) or any(not recovery.get(k) for k in RECOVERY_KEYS):
        errors.append(f"recovery: needs {', '.join(RECOVERY_KEYS)}")
    acceptance = spec.get("acceptance")
    if not isinstance(acceptance, list) or not acceptance or not all(isinstance(a, str) and a.strip() for a in acceptance):
        errors.append("acceptance: needs at least one non-empty criterion")
    return report


def execute(spec: Mapping[str, Any] | str | Path, ledger_path: str | Path = DEFAULT_LEDGER_PATH, run_dir: str | Path | None = None):
    """Run a prepared experiment. A spec with `commands` goes to the executor: CPU specs run directly, GPU specs only with a
    scoped single-use authorization for exactly that frozen plan (14.5). A legacy spec (step list, no commands) still checks
    its step authorization first and then refuses, because it carries nothing executable."""
    from foxfire_quantize import executor  # noqa: PLC0415
    if not isinstance(spec, Mapping):
        spec = load_spec(spec)
    if spec.get("commands"):
        # a spec that declares its bookkeeping (run_dir, ledger) runs with exactly those; the executor refuses any other
        declared = {n: os.environ[n] for n in spec.get("variables", []) or [] if n in os.environ}
        if run_dir is None and spec.get("run_dir"):
            run_dir = executor._expand(spec["run_dir"], declared)
        if spec.get("ledger") and Path(ledger_path) == DEFAULT_LEDGER_PATH:
            ledger_path = REPO_ROOT / spec["ledger"]
        rd = Path(run_dir) if run_dir else REPO_ROOT / "results" / "experiments" / str(spec.get("id")) / time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
        runner = executor.execute_cpu if spec.get("backend", "gpu") == "cpu" else executor.execute_gpu
        return runner(spec, run_dir=rd, ledger_path=ledger_path)
    require_authorization(str(spec.get("authorization_step", "")), ledger_path)
    raise GpuExecutionUnavailableError(
        f"experiment {spec.get('id')!r} has no frozen `commands` (legacy step list); add commands to make it executable")
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    dr = sub.add_parser("dry-run", help="validate specs on the CPU (default: all)")
    dr.add_argument("specs", nargs="*")
    ex = sub.add_parser("execute", help="run an experiment (GPU specs need a scoped authorization for the frozen plan)")
    ex.add_argument("spec")
    ck = sub.add_parser("check-gpu", help="read-only: freeze, preflight, and confirm an unused scoped authorization exists for exactly this plan (consumes nothing)")
    ck.add_argument("spec")
    ck.add_argument("--ledger", default=str(DEFAULT_LEDGER_PATH))
    fr = sub.add_parser("freeze", help="print the frozen plan and its SHA-256 (no execution); this is what an authorization names")
    fr.add_argument("spec")
    fr.add_argument("--write", help="write plan.json here")
    args = ap.parse_args(argv)
    if args.cmd == "dry-run":
        paths = [Path(s) for s in args.specs] or list_specs() + list_specs(FIRSTLIGHT_DIR)
        bad = 0
        for p in paths:
            rep = dry_run(p)
            print(f"{'OK  ' if rep.ok else 'FAIL'} {rep.experiment}")
            for e in rep.errors:
                print(f"     {e}")
            bad += not rep.ok
        return 1 if bad else 0
    path = Path(args.spec)
    if not path.exists():
        fname = args.spec if args.spec.endswith(".yaml") else args.spec + ".yaml"
        path = next((d / fname for d in (EXPERIMENTS_DIR, FIRSTLIGHT_DIR) if (d / fname).exists()), EXPERIMENTS_DIR / fname)
    if args.cmd == "check-gpu":
        from foxfire_quantize import executor, ledger  # noqa: PLC0415
        plan = executor.freeze(load_spec(path))
        auth = ledger.require_scoped_authorization(plan.authorization_step, plan.experiment_id, plan.plan_sha256, args.ledger)
        info = executor.preflight(plan)
        print(f"READY experiment={plan.experiment_id} plan_sha256={plan.plan_sha256} authorization_ts={auth.get('timestamp', auth.get('ts', '?'))} {info}")
        return 0
    if args.cmd == "freeze":
        from foxfire_quantize import executor  # noqa: PLC0415
        plan = executor.freeze(load_spec(path))
        print(plan.to_json())
        if args.write:
            Path(args.write).write_text(plan.to_json() + "\n")
        return 0
    execute(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
