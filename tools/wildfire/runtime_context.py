#!/usr/bin/env python3
"""The single canonical runtime context of one benchmark cell (FOXFIRE FLIGHTCHECK, directive section 5; pure path arithmetic, starts nothing, reads nothing but what it is asked to).

WILDFIRE II E-A failed because three programs each built the same evidence path by hand: the plan generator (the VRAM step read `<run root>/wf2-e-prefill-v1/<cell>.stdout.gpu.jsonl`
while the harness wrote `<run root>/wf2-e1a-prefill-32k-v1/...`, the id of the executed plan), the benchmark runner and the evidence validator (its --home was a directory that no step
used). Now there is one definition. A context is (run root, executed plan id, cell id); every path of the cell derives from it:

  harness step output   <run root>/<plan id>/<cell>.stdout | .stderr | .stdout.gpu.jsonl     written by baseline_harness.py `run --step <cell>` (the executed spec's id)
  cell directory        <run root>/<cell>/                                                      bench.json, bench.server.stdout (the server's stdout), report files
  HOME of the step      <run root>/home                                                         the plans' shared HOME (the engine log lives below it, named by the server)
  VRAM evidence         <run root>/<cell>-vram/vram.json                                         written by vram_measure.py from the context only
  summary               <run root>/<cell prefix>-sum/summary.json

The generator writes the paths as strings with the `${FOXFIRE_RUN_ROOT}` placeholder (`RuntimeContext(RUNROOT_VAR, plan, cell)`), the validator builds the same object from its
--run-root, --plan-id and --cell-id arguments. `verify_same_cell` fails closed on any path whose run root, plan id or cell id differs from the context. The engine log is never found
by globbing a HOME: it is the file the cell's own server stdout names (`[server] engine log: PATH`), and it must lie below the context's HOME."""
from __future__ import annotations
import dataclasses
import pathlib
import re

RUNROOT_VAR = "${FOXFIRE_RUN_ROOT}"
ENGINE_LOG_RE = re.compile(r"^\[server\] engine log: (\S+)", re.M)
# The executed plan id of a stage: the id of the spec whose harness steps write <run root>/<plan id>/<cell>.stdout. One table, read by the generators and by the validators.
STAGE_PLAN_ID = {"v1": {"E-A": "wf2-e1a-prefill-32k-v1", "E-B": "wf2-e1b-prefill-128k-v1", "E-C": "wf2-e1c-prefill-dispatch-quality-v1", "E2": "wf2-e2-prefill-toolchain-v1"},
                 "v2": {"E-A": "wf2-e1a-prefill-32k-v2", "E-B": "wf2-e1b-prefill-128k-v2", "E-C": "wf2-e1c-prefill-dispatch-quality-v2", "E2": "wf2-e2-prefill-toolchain-v2"},
                 # ASCENSION E2: the corrected 32K arm (quality and latency cells only) and the separate 128K arm; E-C and E2 are not regenerated in v3
                 "v3": {"E-A": "wf2-e1a-prefill-32k-v3", "E-B": "wf2-e1b-prefill-128k-v3"}}


class ContextError(ValueError):
    """A path does not belong to the context's cell."""


def stage_plan_id(stage: str, revision: str = "v2") -> str:
    return STAGE_PLAN_ID[revision][stage]


@dataclasses.dataclass(frozen=True)
class RuntimeContext:
    runroot: str            # a directory, or the placeholder RUNROOT_VAR when a generator writes the plan
    plan_id: str            # the executed plan's id
    cell_id: str            # the benchmark step's id (`wf2e-32k-c256-upgl`)

    # -- derived paths (strings: they go into plan argv)
    def _p(self, *parts: str) -> str:
        return "/".join((self.runroot.rstrip("/"),) + parts)

    @property
    def cell_dir(self) -> str:
        return self._p(self.cell_id)

    @property
    def home(self) -> str:
        return self._p("home")

    @property
    def step_dir(self) -> str:
        return self._p(self.plan_id)

    @property
    def step_stdout(self) -> str:
        return self._p(self.plan_id, f"{self.cell_id}.stdout")

    @property
    def step_stderr(self) -> str:
        return self._p(self.plan_id, f"{self.cell_id}.stderr")

    @property
    def gpu_jsonl(self) -> str:
        return self._p(self.plan_id, f"{self.cell_id}.stdout.gpu.jsonl")

    @property
    def bench_json(self) -> str:
        return self._p(self.cell_id, "bench.json")

    @property
    def server_stdout(self) -> str:
        return self._p(self.cell_id, "bench.server.stdout")

    @property
    def vram_cell_id(self) -> str:
        return f"{self.cell_id}-vram"

    @property
    def vram_json(self) -> str:
        return self._p(self.vram_cell_id, "vram.json")

    def sibling(self, cell_id: str) -> "RuntimeContext":
        return dataclasses.replace(self, cell_id=cell_id)

    def cell_file(self, cell_id: str, name: str) -> str:
        """<run root>/<cell>/<name>: an output of another step of the same plan (a summary, a report)."""
        return self._p(cell_id, name)

    # -- what the engine log is
    def engine_log(self) -> str | None:
        """The engine log the cell's server named on its stdout, or None (never a glob of HOME)."""
        p = pathlib.Path(self.server_stdout)
        try:
            m = ENGINE_LOG_RE.search(p.read_text(errors="replace"))
        except OSError:
            return None
        return m.group(1) if m else None

    # -- fail closed
    def verify_same_cell(self, *paths: str) -> None:
        """Every path must be one of this context's own derived paths, or lie below the cell directory / the HOME. A path of another cell or another plan raises ContextError."""
        own = {self.gpu_jsonl, self.step_stdout, self.step_stderr, self.bench_json, self.server_stdout, self.vram_json}
        under = (self.cell_dir + "/", self.home + "/", self.step_dir + f"/{self.cell_id}.", self.vram_cell_id + "/")
        for p in paths:
            if p in own or any(p.startswith(u) for u in under):
                continue
            raise ContextError(f"{p} is not a path of cell {self.cell_id!r} of plan {self.plan_id!r} under {self.runroot} (expected one of {sorted(own)[:3]}... or below {self.cell_dir}, {self.home})")

    def verify_engine_log(self, log: str) -> None:
        if not log.startswith(self.home + "/") or "/.cache/basalt/" not in log or not log.endswith("/engine.log"):
            raise ContextError(f"the engine log {log} is not <HOME>/.cache/basalt/<id>/engine.log below the plan's HOME {self.home}")


def from_ids(runroot: str, plan_id: str, cell_id: str) -> RuntimeContext:
    return RuntimeContext(str(runroot), plan_id, cell_id)
