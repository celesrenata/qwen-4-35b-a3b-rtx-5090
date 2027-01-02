# FOXFIRE 61 overnight comparison

2026-12-30 05:39:45 PST

Selected serving tree **enhanced**. The original Qwen4 weights and compiled inference engine are unchanged. Retrieval scores for the update include quoted excerpts selected from the input.

Peak CPU 89.75 °C. Peak GPU 82.43 °C. Five-minute cooldown intervals 0.

Exit 0 means the harness finished. Scores, errors and occupancy determine qualification.

| Run | Exit | Seconds | Measurements |
|---|---:|---:|---|
| screen-focused | 1 | 45.0 | See run.log and probe artifacts |
| screen-compact | 0 | 102.5 | {"correct": 57, "slots": 57, "tasks": 19, "perfect": 19, "historical": 10, "indexed": 19} |
| check-compact | 0 | 123.5 | {"correct": 54, "slots": 54, "tasks": 18, "perfect": 18, "historical": 0, "indexed": 18} |
| og-corpus6 | 0 | 432.4 | {"correct": 148, "indexed": 0, "graded": {"toolcall": 111, "needle": 8, "codeedit": 29}, "n_ok": 185, "n": 185, "wall_s": 411.3897018149946} |
| core-corpus6 | 0 | 426.0 | {"correct": 150, "indexed": 11, "graded": {"toolcall": 111, "needle": 10, "codeedit": 29}, "n_ok": 185, "n": 185, "wall_s": 405.61210918099823} |
| history-corpus6 | 0 | 425.6 | {"correct": 165, "indexed": 152, "graded": {"toolcall": 126, "needle": 10, "codeedit": 29}, "n_ok": 185, "n": 185, "wall_s": 404.99392991700006} |
| og-screen | 0 | 111.6 | {"correct": 54, "slots": 57, "tasks": 19, "perfect": 16, "historical": 8, "indexed": 0} |
| og-holdout | 0 | 128.6 | {"correct": 50, "slots": 54, "tasks": 18, "perfect": 14, "historical": 0, "indexed": 0} |
| new-screen | 0 | 101.9 | {"correct": 57, "slots": 57, "tasks": 19, "perfect": 19, "historical": 10, "indexed": 19} |
| new-holdout | 0 | 122.1 | {"correct": 54, "slots": 54, "tasks": 18, "perfect": 18, "historical": 0, "indexed": 18} |
| og-native | 0 | 69.8 | {"decode_tok_s": {"1": 304.7, "2": 448.4, "4": 708.2, "6": 910.7, "8": 1127.7, "12": 1478.5, "16": 1855.9}, "bad_levels": []} |
| new-native | 0 | 70.1 | {"decode_tok_s": {"1": 302.6, "2": 446.1, "4": 690.7, "6": 902.8, "8": 1123.0, "12": 1455.8, "16": 1798.4}, "bad_levels": []} |
| og-spec | 0 | 100.6 | {"decode_tok_s": {"1": 527.9, "2": 750.9, "4": 1092.5, "6": 1303.3, "8": 1557.1, "12": 1831.8, "16": 2177.8}, "bad_levels": [], "prefill": [{"target": 8000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 15899.8, "error": null}, {"target": 8000, "kind": "warm", "engine_reused": 7952, "engine_prefill_tok_s": 599.0, "error": null}, {"target": 32000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 30147.1, "error": null}, {"target": 32000, "kind": "warm", "engine_reused": 31948, "engine_prefill_tok_s": 556.6, "error": null}, {"target": 64000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 30854.2, "error": null}, {"target": 64000, "kind": "warm", "engine_reused": 63671, "engine_prefill_tok_s": 546.6, "error": null}, {"target": 100000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 30756.5, "error": null}, {"target": 100000, "kind": "warm", "engine_reused": 99662, "engine_prefill_tok_s": 529.1, "error": null}, {"target": 128000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 30417.7, "error": null}, {"target": 128000, "kind": "warm", "engine_reused": 127630, "engine_prefill_tok_s": 518.0, "error": null}, {"target": 250000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 26982.7, "error": null}, {"target": 250000, "kind": "warm", "engine_reused": 249638, "engine_prefill_tok_s": 444.6, "error": null}]} |
| new-spec | 0 | 99.7 | {"decode_tok_s": {"1": 535.4, "2": 763.7, "4": 1109.4, "6": 1356.9, "8": 1575.0, "12": 1878.1, "16": 2196.9}, "bad_levels": [], "prefill": [{"target": 8000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 15965.1, "error": null}, {"target": 8000, "kind": "warm", "engine_reused": 7960, "engine_prefill_tok_s": 561.6, "error": null}, {"target": 32000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 30722.9, "error": null}, {"target": 32000, "kind": "warm", "engine_reused": 31957, "engine_prefill_tok_s": 567.9, "error": null}, {"target": 64000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 31648.4, "error": null}, {"target": 64000, "kind": "warm", "engine_reused": 63634, "engine_prefill_tok_s": 523.9, "error": null}, {"target": 100000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 31200.0, "error": null}, {"target": 100000, "kind": "warm", "engine_reused": 99654, "engine_prefill_tok_s": 492.5, "error": null}, {"target": 128000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 30782.8, "error": null}, {"target": 128000, "kind": "warm", "engine_reused": 127683, "engine_prefill_tok_s": 512.3, "error": null}, {"target": 250000, "kind": "cold", "engine_reused": 0, "engine_prefill_tok_s": 27052.1, "error": null}, {"target": 250000, "kind": "warm", "engine_reused": 249675, "engine_prefill_tok_s": 441.6, "error": null}]} |
| og-smoke | 0 | 57.1 | {"verdict": {"A": {"slots": 9, "ok": 8, "contaminated": 0, "errors": 0}, "R": {"slots": 6, "ok": 6, "contaminated": 0, "errors": 0}, "B_survivors": {"slots": 6, "ok": 6, "contaminated": 0, "errors": 0}, "B_reuse": {"slots": 3, "ok": 3, "contaminated": 0, "errors": 0}, "E_survivors": {"slots": 6, "ok": 6, "contaminated": 0, "errors": 0}, "E_reuse": {"slots": 3, "ok": 2, "contaminated": 0, "errors": 0}, "Q": {"slots": 0, "ok": 0, "contaminated": 0, "errors": 4}, "X": {"slots": 0, "ok": 0, "contaminated": 0, "errors": 0}, "C": {"slots": 12, "ok": 12, "contaminated": 0, "errors": 0}}} |
| new-smoke | 0 | 51.6 | {"verdict": {"A": {"slots": 9, "ok": 9, "contaminated": 0, "errors": 0}, "R": {"slots": 6, "ok": 6, "contaminated": 0, "errors": 0}, "B_survivors": {"slots": 6, "ok": 6, "contaminated": 0, "errors": 0}, "B_reuse": {"slots": 3, "ok": 3, "contaminated": 0, "errors": 0}, "E_survivors": {"slots": 6, "ok": 6, "contaminated": 0, "errors": 0}, "E_reuse": {"slots": 3, "ok": 3, "contaminated": 0, "errors": 0}, "Q": {"slots": 0, "ok": 0, "contaminated": 0, "errors": 4}, "X": {"slots": 0, "ok": 0, "contaminated": 0, "errors": 0}, "C": {"slots": 12, "ok": 12, "contaminated": 0, "errors": 0}}} |
| og-e4_32768_40_25500_0 | 0 | 89.1 | {"correct": 119, "slots": 120, "indexed": 0, "decoy": 1} |
| new-e4_32768_40_25500_0 | 0 | 73.7 | {"correct": 120, "slots": 120, "indexed": 40, "decoy": 0} |
| og-smoke-Q-retry1 | 0 | 17.9 | {"verdict": {"Q": {"slots": 12, "ok": 12, "contaminated": 0, "errors": 0}}} |
| new-smoke-Q-retry1 | 0 | 17.4 | {"verdict": {"Q": {"slots": 12, "ok": 12, "contaminated": 0, "errors": 0}}} |
| og-e4_131072_30_123500_0 | 0 | 159.8 | {"correct": 89, "slots": 90, "indexed": 0, "decoy": 1} |
| new-e4_131072_30_123500_0 | 0 | 149.7 | {"correct": 90, "slots": 90, "indexed": 30, "decoy": 0} |
| og-e4_32768_80_25500_2000 | 0 | 199.3 | {"correct": 236, "slots": 240, "indexed": 0, "decoy": 4} |
| new-e4_32768_80_25500_2000 | 0 | 138.5 | {"correct": 239, "slots": 240, "indexed": 80, "decoy": 1} |
| og-e4_131072_60_123500_2000 | 0 | 365.2 | {"correct": 172, "slots": 180, "indexed": 0, "decoy": 3} |
| new-e4_131072_60_123500_2000 | 0 | 295.8 | {"correct": 179, "slots": 180, "indexed": 60, "decoy": 1} |
| og-e4_262144_30_250000_2000 | 0 | 319.3 | {"correct": 87, "slots": 90, "indexed": 0, "decoy": 2} |
| new-e4_262144_30_250000_2000 | 0 | 283.1 | {"correct": 90, "slots": 90, "indexed": 30, "decoy": 0} |
| og-d3 | 0 | 106.5 | See run.log and probe artifacts |
| new-d3 | 0 | 106.3 | See run.log and probe artifacts |
| og-d4 | 0 | 42.3 | See run.log and probe artifacts |
| new-d4 | 0 | 38.6 | See run.log and probe artifacts |
| og-vision | 0 | 21.7 | {"errors": ["12-30 04:04:04 basalt verify: captured the 1-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 2-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 3-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 4-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 5-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 6-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 7-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 8-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 1-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:04 basalt verify: captured the 2-token window (upload no error, sync no error), 367 programmatic dependent launches"]} |
| new-vision | 0 | 21.6 | {"errors": ["12-30 04:04:26 basalt verify: captured the 1-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 2-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 3-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 4-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 5-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 6-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 7-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 8-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 1-token window (upload no error, sync no error), 367 programmatic dependent launches", "12-30 04:04:26 basalt verify: captured the 2-token window (upload no error, sync no error), 367 programmatic dependent launches"]} |
| og-corpus16 | 0 | 405.6 | {"correct": 148, "indexed": 0, "graded": {"toolcall": 111, "codeedit": 29, "needle": 8}, "n_ok": 185, "n": 185, "wall_s": 385.48722927799827} |
| new-corpus16 | 0 | 408.7 | {"correct": 165, "indexed": 152, "graded": {"codeedit": 29, "toolcall": 126, "needle": 10}, "n_ok": 185, "n": 185, "wall_s": 388.2913356040008} |
| og-corpus6-vision | 0 | 434.2 | {"correct": 148, "indexed": 0, "graded": {"toolcall": 111, "needle": 8, "codeedit": 29}, "n_ok": 185, "n": 185, "wall_s": 411.05857747900154} |
| new-corpus6-vision | 0 | 433.4 | {"correct": 165, "indexed": 152, "graded": {"toolcall": 126, "needle": 10, "codeedit": 29}, "n_ok": 185, "n": 185, "wall_s": 410.6068814300015} |
| og-layer5 | 0 | 78.1 | {"n_tasks": 27, "first_attempt_success": 25, "eventual_success": 25, "fabricated_execution_tasks": 0, "corrective_interventions": 0, "misses": ["f-lcB-2", "f-recov-3"]} |
| new-layer5 | 0 | 77.9 | {"n_tasks": 27, "first_attempt_success": 25, "eventual_success": 25, "fabricated_execution_tasks": 0, "corrective_interventions": 0, "misses": ["f-lcB-2", "f-recov-3"]} |
| og-nsys | 0 | 27.8 | See run.log and probe artifacts |
| new-nsys | 1 | 2.5 | See run.log and probe artifacts |
| og-capacity | 0 | 251.6 | {"status": "pass", "exact": [true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true], "max_sessions_decoding_at_once": 16, "decode_tokps_overlap_total": 1375.97, "wall_s": 224.2, "held": 4194176} |
| new-capacity | 0 | 251.3 | {"status": "pass", "exact": [true, true, true, true, true, true, true, true, true, true, true, true, true, true, true, true], "max_sessions_decoding_at_once": 16, "decode_tokps_overlap_total": 1379.29, "wall_s": 223.1, "held": 4194176} |
| og-conc | 0 | 615.8 | {"verdict": {"A": {"slots": 48, "ok": 45, "contaminated": 0, "errors": 0}, "R": {"slots": 6, "ok": 5, "contaminated": 0, "errors": 0}, "B_survivors": {"slots": 42, "ok": 40, "contaminated": 0, "errors": 0}, "B_reuse": {"slots": 6, "ok": 5, "contaminated": 0, "errors": 0}, "E_survivors": {"slots": 42, "ok": 40, "contaminated": 0, "errors": 0}, "E_reuse": {"slots": 6, "ok": 5, "contaminated": 0, "errors": 0}, "Q": {"slots": 51, "ok": 51, "contaminated": 0, "errors": 0}, "X": {"slots": 0, "ok": 0, "contaminated": 0, "errors": 0}, "C": {"slots": 12, "ok": 12, "contaminated": 0, "errors": 0}}} |
| new-conc | 0 | 664.0 | {"verdict": {"A": {"slots": 48, "ok": 48, "contaminated": 0, "errors": 0}, "R": {"slots": 6, "ok": 6, "contaminated": 0, "errors": 0}, "B_survivors": {"slots": 42, "ok": 41, "contaminated": 0, "errors": 0}, "B_reuse": {"slots": 6, "ok": 6, "contaminated": 0, "errors": 0}, "E_survivors": {"slots": 42, "ok": 42, "contaminated": 0, "errors": 0}, "E_reuse": {"slots": 6, "ok": 5, "contaminated": 0, "errors": 0}, "Q": {"slots": 51, "ok": 51, "contaminated": 0, "errors": 0}, "X": {"slots": 0, "ok": 0, "contaminated": 0, "errors": 0}, "C": {"slots": 12, "ok": 12, "contaminated": 0, "errors": 0}}} |
| og-boundary | 0 | 25.9 | {"verdict": {"X": {"slots": 0, "ok": 0, "contaminated": 0, "errors": 0}}} |
| new-boundary | 0 | 26.0 | {"verdict": {"X": {"slots": 0, "ok": 0, "contaminated": 0, "errors": 0}}} |
| og-direct | 0 | 81.0 | {"failed_checks": ["seventeen_ok"], "seventeen": {"all_ok": true, "extra_waited_for_a_finish": false, "first_finish_after_s": 9.3, "last_first_token_after_s": 5.14}} |
| new-direct | 0 | 80.3 | {"failed_checks": ["seventeen_ok"], "seventeen": {"all_ok": true, "extra_waited_for_a_finish": false, "first_finish_after_s": 10.26, "last_first_token_after_s": 5.44}} |
| og-tickets | 0 | 65.6 | {"correct": 27, "slots": 27, "tasks": 9, "indexed": 0} |
| new-tickets | 0 | 65.1 | {"correct": 27, "slots": 27, "tasks": 9, "indexed": 9} |
| followup-compact-e4_32768_12_25500_97281 | 0 | 30.4 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| followup-compact-e4_131072_12_123500_97281 | 0 | 70.1 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| followup-compact-e4_262144_12_250000_97281 | 0 | 123.4 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| followup-focused-e4_32768_12_25500_97281 | 0 | 30.6 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| followup-focused-e4_131072_12_123500_97281 | 0 | 71.0 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| followup-focused-e4_262144_12_250000_97281 | 0 | 123.6 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| followup-context-e4_32768_12_25500_97281 | 0 | 32.2 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| followup-context-e4_131072_12_123500_97281 | 0 | 71.2 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| followup-context-e4_262144_12_250000_97281 | 0 | 130.3 | {"correct": 36, "slots": 36, "indexed": 12, "decoy": 0} |
| new-mega-capacity | 1 | 13.7 | {"status": "boot_gate_failed"} |

og E4 retrieval scored 703/720 codes so far out of 720 scheduled.

new E4 retrieval scored 718/720 codes so far out of 720 scheduled.

Exploratory E4 compact scored 108/108 codes so far out of 108 scheduled. These prompts are shared across excerpt lengths.

Exploratory E4 focused scored 108/108 codes so far out of 108 scheduled. These prompts are shared across excerpt lengths.

Exploratory E4 context scored 108/108 codes so far out of 108 scheduled. These prompts are shared across excerpt lengths.
