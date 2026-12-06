# FLIGHTCHECK burst-level corrections (append-only)

Historical burst reports matched every burst against the whole cell's server done lines, so a burst whose requests had the same (prompt, generated) counts as an earlier burst read that burst's lines. `tools/wildfire/burst_replay.py` recomputes each burst from the cell's own `requests.json` and `server.stdout`: the cell is matched once, one to one, and each burst reads only its own cohort's lines (`throughput_accounting.match_cell`). Where the attribution cannot be decided the corrected figure is null. Nothing was inferred for a cell without its requests or server log. The original reports, `report.json` files and whole-cell measurements are unchanged and stay on record; this document and `results/wildfire/wildfire2/flightcheck/burst-corrections/*.json` only add to them.

How to read the tables. `changed` means the per-request server rates the report published differ from the rates of the burst's own lines; `unchanged` means they are equal; `ambiguous` and `incomplete` bursts have no corrected figure (a duplicate, missing or tied done line, or a done list that is not the cell's own). The old aggregate columns can also differ for a second, older reason that this replay does not touch: Campaign G and H reports before accounting version 2 divided reasoning tokens by the content-event interval (about 2x; see `docs/CAMPAIGN_G_ANALYSIS_CORRECTION_1.md`). The corrected aggregate uses the current canonical accounting on the burst's own lines, so the two effects are not separated in the median columns; the per-burst rows in the JSON give the old and corrected rates side by side. A burst median covers the bursts that have a figure. Whole-cell measurements (`separated`, done-line gate) are valid as published and are not part of this correction.

## campaign-f

Cells: 8 (0 replayed, 8 without burst-level results, 0 not replayable).

- `f01-bf16-updf`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `f02-dump-short-updf`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `f06-agents6-mtp2-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `f06-agents6-mtp4-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `f06-agents6-s0-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `f07b-tasks-mtp2-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `f07b-tasks-mtp2-up-kvnvfp4`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `f07b-tasks-s0-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched

## campaign-g

Cells: 15 (8 replayed, 7 without burst-level results, 0 not replayable).

| cell | bursts | unchanged | changed | ambiguous | incomplete | old median tok/s per level | corrected median tok/s per level |
|---|---|---|---|---|---|---|---|
| gl-a-mtp2-up | 8 | 1 | 7 | 0 | 0 | decode:1 726.8, decode:2 235.1, decode:4 233.7, decode:6 233.8 | decode:1 383.4, decode:2 127.5, decode:4 125.8, decode:6 125.7 |
| gl-a-mtp4-up | 8 | 1 | 7 | 0 | 0 | decode:1 691.5, decode:2 236.8, decode:4 234.9, decode:6 236.2 | decode:1 365.8, decode:2 129.5, decode:4 127.0, decode:6 127.5 |
| gl-a-s0-up | 8 | 1 | 7 | 0 | 0 | decode:1 624.0, decode:2 162.7, decode:4 163.1, decode:6 164.3 | decode:1 312.3, decode:2 81.4, decode:4 82.0, decode:6 82.1 |
| gl-b-mtp2-up | 8 | 2 | 6 | 0 | 0 | arrival:1 1371.3, arrival:2 363.0 | arrival:1 455.0, arrival:2 230.1, arrival:4 188.7, arrival:6 142.0 |
| gl-b-mtp4-up | 8 | 2 | 6 | 0 | 0 | arrival:1 1333.8, arrival:2 409.0 | arrival:1 432.6, arrival:2 241.5, arrival:4 201.5, arrival:6 148.3 |
| gl-b-s0-up | 8 | 2 | 6 | 0 | 0 | arrival:1 870.0, arrival:2 183.9 | arrival:1 315.5, arrival:2 139.8, arrival:4 114.3, arrival:6 87.7 |
| gl-trace-mtp2-up | 2 | 2 | 0 | 0 | 0 | decode:6 109.6 | arrival:6 45.7, decode:6 58.4 |
| gl-trace-s0-up | 2 | 2 | 0 | 0 | 0 | decode:6 54.3 | arrival:6 32.4, decode:6 31.5 |

- `g01-bf16-updf`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `g02-dump-short-updf`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `gl-c-mtp2-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `gl-c-mtp4-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `gl-c-s0-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `glr-tasks-mtp2-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `glr-tasks-s0-up`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched

## campaign-h

Cells: 17 (12 replayed, 5 without burst-level results, 0 not replayable).

| cell | bursts | unchanged | changed | ambiguous | incomplete | old median tok/s per level | corrected median tok/s per level |
|---|---|---|---|---|---|---|---|
| h04-conc-s0-expert-upgl | 3 | 1 | 2 | 0 | 0 | conc:1 573.0, conc:2 926.4, conc:4 1412.6 | conc:1 288.7, conc:2 429.2, conc:4 629.1 |
| h04-conc-s0-host-upgl | 3 | 1 | 2 | 0 | 0 | conc:1 595.2, conc:2 955.2, conc:4 1424.3 | conc:1 298.1, conc:2 441.4, conc:4 642.6 |
| h04-conc-s0-off-upgl | 6 | 1 | 5 | 0 | 0 | conc:1 605.1, conc:2 979.6, conc:4 1483.1 | conc:1 302.2, conc:2 461.2, conc:4 685.3 |
| h04-ctl-s0-l1-upgl | 12 | 1 | 11 | 0 | 0 | conc:1 615.6 | conc:1 306.7 |
| h04-trace-s0-l1-upgl | 12 | 1 | 8 | 0 | 3 | conc:1 594.3 | conc:1 296.2 |
| h05-conc-mtp2-expert-upgl | 3 | 1 | 2 | 0 | 0 | conc:1 693.6, conc:2 1001.3, conc:4 1241.5 | conc:1 362.2, conc:2 486.1, conc:4 639.1 |
| h05-conc-mtp2-host-upgl | 3 | 1 | 2 | 0 | 0 | conc:1 731.8, conc:2 1066.6, conc:4 1496.0 | conc:1 378.8, conc:2 515.6, conc:4 687.4 |
| h05-conc-mtp2-off-upgl | 6 | 1 | 5 | 0 | 0 | conc:1 745.5, conc:2 1011.7, conc:4 1624.9 | conc:1 386.7, conc:2 518.8, conc:4 764.7 |
| h05-ctl-mtp2-l1-upgl | 13 | 1 | 12 | 0 | 0 | conc:1 775.1 | conc:1 401.6 |
| h05-trace-mtp2-l1-upgl | 13 | 1 | 9 | 0 | 3 | conc:1 736.8 | conc:1 383.4 |
| h08-conc6-mtp2-host-upgl | 3 | 1 | 2 | 0 | 0 | conc:6 1890.0 | conc:6 894.1 |
| h08-conc6-s0-host-upgl | 3 | 1 | 2 | 0 | 0 | conc:6 1900.6 | conc:6 831.7 |

- `h01-expert-mtp2-upgl`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `h01-host-mtp2-upgl`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `h01-off-mtp2-upgl`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `h02-natural-gate-upgl`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched
- `h03-first-draft-upgl`: no_burst_level_results: a sustained-load or single-session cell: it has no burst figures, its whole-cell measurement is untouched

## wildfire2-a1

Cells: 3 (3 replayed, 0 without burst-level results, 0 not replayable).

| cell | bursts | unchanged | changed | ambiguous | incomplete | old median tok/s per level | corrected median tok/s per level |
|---|---|---|---|---|---|---|---|
| wf2a-g-up-fp168k-l1_2 | 6 | 1 | 5 | 0 | 0 | decode:1 296.2, decode:2 592.6 | decode:1 296.3, decode:2 460.8 |
| wf2a-g-upgl-fp168k-l1_2 | 6 | 1 | 5 | 0 | 0 | decode:1 298.2, decode:2 596.2 | decode:1 298.0, decode:2 456.1 |
| wf2a-h-up-fp168k-l1_2 | 6 | 1 | 5 | 0 | 0 | conc:1 298.3, conc:2 604.7 | conc:1 306.4, conc:2 483.1 |


## wildfire2-b1

Cells: 3 (3 replayed, 0 without burst-level results, 0 not replayable).

| cell | bursts | unchanged | changed | ambiguous | incomplete | old median tok/s per level | corrected median tok/s per level |
|---|---|---|---|---|---|---|---|
| wf2b-b1-ctl-s0-l1-upgl | 12 | 1 | 11 | 0 | 0 | conc:1 299.6 | conc:1 307.6 |
| wf2b-b1-graph-s0-l1-upgl | 12 | 0 | 0 | 12 | 0 | conc:1 294.9 | null |
| wf2b-b1-node-s0-l1-upgl | 12 | 0 | 0 | 0 | 12 | conc:1 307.5 | null |


