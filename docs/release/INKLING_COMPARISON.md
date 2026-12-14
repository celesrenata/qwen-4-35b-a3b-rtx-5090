# Comparison against Inkling 2 Mini

| metric | Inkling 2 Mini (historical) | FOXFIRE F8-H (measured) | ratio |
|---|---:|---:|---:|
| historical corpus validated | 120 / 185 | 148 / 185 | 1.23x |
| accuracy | 64.86 % | 80.0 % | +15.14 points |
| validated tasks / GPU-hour | 421 | 1,457.8 | 3.46x |
| failed tasks | 65 | 37 | 43.1 % fewer |
| concurrent sessions | 4 | 16 | 4x |
| context per session | 163,840 | 262,144 | 1.6x |
| configured aggregate context | 655,360 | 4,194,304 | 6.4x |

## Provenance and caution

* **Inkling is a historical reference.** The 120 / 185 validated tasks (64.86 %), 4 concurrent sessions and 163,840 tokens per session were supplied as the matched historical baseline. Only the 421 validated tasks/GPU-hour appears in a repository artifact (`docs/crown/DIRECTIVE.md`, "Inkling validated productivity"). The 120 / 185 figure is consistent with it (120 tasks in 1,026 s at 421 tasks/GPU-h), but the underlying run is not in this repository, and the currently installed Inkling unit (`inkling2-rtx`) is configured differently (`--parallel 6 --max-context 262144`). Do not read the table as a current Inkling measurement.
* **No other Inkling number is compared.** No comparable Inkling decode throughput, prefill, power, energy or latency measurement exists, so none is shown.
* **FOXFIRE side.** The release row is the six-worker run of the release profile (148 / 185, 365.5 s, 1,457.8 validated tasks/GPU-hour). With 16 workers the same profile reaches 1,536.1 (3.65× the Inkling reference); that is a different load shape and is reported separately.
* **Arithmetic.** Productivity 1,457.8 / 421 = 3.46×; accuracy 148 / 185 = 80.00 % against 64.86 % = +15.14 points; failed tasks 37 against 65 = 43.1 % fewer; sessions 16 / 4 = 4×; context per session 262,144 / 163,840 = 1.6×; configured aggregate 4,194,304 / 655,360 = 6.4×. Occupied capacity is separate: 4,194,176 tokens were actually held and decoded on the release profile; the Inkling configuration's occupancy was not measured here.

The ratios the owner expected (3.45×, +15.14 points, 6.4×, 4×, 1.6×, 43.1 %) were recalculated from the final measured results; productivity moved from 3.45× to 3.46×.

Charts: `charts/productivity_vs_inkling.svg`, `charts/accuracy_vs_inkling.svg`, `charts/context_vs_inkling.svg`. Grey bars are historical, blue bars measured, orange experimental, dashed outlines unmeasured.
