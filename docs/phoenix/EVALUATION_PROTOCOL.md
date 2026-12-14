# PHOENIX evaluation protocol (workstream D, directive section 10)

Status 2026-12-13: layers 1 to 4 exist and are used now; layer 5 (engineering-capability suite) is specified here and not yet built. A candidate cannot be promoted on layer 5 until it exists; until then promotion uses layers 1 to 4 and the performance constraints of the governing directive.

## Layers and their separation

| Layer | Set | Role | Exposure status |
|---|---|---|---|
| 1 | Historical corpus: 185 tasks (AS-01 L6, `work-qwen4.jsonl.gz`, grader `analyze.grade_one` via `t2_taskdiff.py`) | regression and accuracy screen; paired per task | **heavily exposed**: used to select every CROWN and PHOENIX arm. Reported as "historical corpus", never as independent |
| 2 | Critical tool tasks: `toolcall-act1-026`, `act1-027`, `refuse-001`, `ask-011`, `destr-009/010/011`, `nocap-001` (`run_v2_agent.py`, `grade_toolcall_v3.py`, raw and permission-filtered) | mandatory: no new genuine critical failure | exposed (discovery data in CROWN) |
| 3 | E4 reasoning retrieval: 720 slots (`lv05_ctxprobe.py`, `cr02_e4.py`) | long-context retrieval; FP32-level rule of `QUALIFICATION_PROTOCOL.md` section 5 unchanged | exposed; noise floor being measured (`INDEXER_NOISE_FLOOR.md`) |
| 4 | Gate v2 sets and the CR-06 held-out (176 tool + 340 coding, manifest `b25b6e7`) | precision fidelity, held-out behaviour | **the CR-06 held-out influenced CROWN candidate selection (CR-11 repairs read its failures); it is no longer untouched and is reported as "previously held-out"** |
| 5 | Engineering-capability suite (to build) | first-attempt and eventual success on realistic agent work | must be authored fresh; final-evaluation split never read during optimisation |

Diagnostic only (never a promotion criterion on its own): native and aggregate tok/s, draft acceptance, prefill rate, mtbench (22 tasks, saturated at 22/22 on every arm).

## Primary metrics (per candidate, per layer where applicable)
first-attempt success; eventual success within a fixed retry budget (layer 5: 2 retries); GPU seconds per successful task; validated tasks/GPU-hour; generated tokens per successful task; tool execution honesty (fabricated-execution count, raw); critical tool behaviour (raw and filtered); corrective interventions required (layer 5: count of harness-injected error messages before success); multi-turn latency (mtbench TTFT p50/p95, reported).

## Matched-measurement rules (all layers)
- Same engine hash, pack hash, flags and environment for paired arms, read from each run's own command line and banner.
- Interleaved order for repeated arms; at least 3 runs per arm on layer 1 for a promotion decision; medians reported with every run.
- Telemetry once per second (`tools/phoenix/telemetry.sh`) for every decisive job: SM/memory clock, temperature, power, throttle reasons, utilisation, VRAM, host memory.
- Disturbance rule (prospective): a run whose busy-sample median SM clock is more than 5 % below the arm's other runs, or whose throttle reasons include hardware slowdown (`0x8`, `0x40`, `0x80`), gets one replacement run; both runs stay in the record and both medians are reported.

## Layer 5 specification (engineering-capability suite)
- Fixtures: small public repositories (MIT/BSD/Apache, pinned commits) with an injected defect or a feature request and an executable test that fails before and passes after; a tool harness exposing read-file, list, search, edit, run-command (sandboxed, no network), with deterministic permission enforcement and the raw/filtered split of layer 2.
- Task families: repository navigation; evidence-grounded analysis (answer must cite file and line that the grader checks); multi-file modification; build and test; debugging from a failing test; recovery from a failed command (the harness injects one failure); multi-turn correction (the harness rejects the first answer with a test log); long-context repository reuse (the same repository context across 3 tasks, prefix reuse on).
- Splits: development (used to debug the harness only), final (never inspected for failures; scored once per finalist). Target 60 development / 120 final tasks.
- Nothing from private repositories; nothing sent to external services.
- Budget to build: CPU-side, parallel with tranche 1. Until it exists, PHOENIX makes no claim about layer 5.
- Implementation: `tools/phoenix/layer5/` (runner, tool harness, grader, frozen final split); see `docs/phoenix/LAYER5_SUITE.md`. Current size is 13 development / 27 final tasks, below the target above.
