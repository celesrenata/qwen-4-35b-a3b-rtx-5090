# STARFIRE GPU results · January 1, 2027 PST

**Retain shared N64 for STQ experiments and leave the FP8 indexer disabled by default.** FOXFIRE resumed on the original engine. No candidate was deployed.

## Shared N64 versus CompileIQ

| 16 concurrent clients | Shared N64 | CompileIQ |
|---|---:|---:|
| Committed tokens/s | 2,754.30 | 2,727.69 |
| Median process tokens/s | 2,754.47 | 2,747.85 |
| Coding first token p95 | 1.494 s | 1.675 s |
| Coding completion p95 | 4.057 s | 4.123 s |
| All completion p95 | 4.128 s | 4.358 s |
| Exact timed completions | 1,024/1,024 | 1,024/1,024 |

The saved control file removed reported spills in the shared kernel, but the text grew 5.16% and the device row kernel acquired spills. The four balanced blocks favored shared N64 by varying amounts. CompileIQ throughput changes were −2.991%, −0.032%, −0.642% and −0.146%. The first series lost 1.532% including one slow candidate process at 2,601 tokens/s. The reverse-order confirmation lost 0.394%. Across 524,288 timed tokens the aggregate change was −0.966%. Keep the slow process in the result. This experiment found no speed advantage and does not isolate a hardware cause.

Both fixed plans matched byte for byte across the four replay processes. Live exactness covers frozen greedy responses on a repeated workload. These measurements apply to the saved compiler sample and workload only.

[Method and fixed replay](METHOD.md) · [Aggregate](aggregate.txt) · [First series](first.md) · [Confirmation](confirmation.md) · [First clocks](first-clocks.csv) · [Confirmation clocks](confirmation-clocks.csv)

## FP8 indexer

The disabled path reproduced the pre-migration FP32 distributions exactly. The CPU-double and GPU reader tests passed, as did 4,627 snapshot checks. Both FP8 modes matched the FP32 top token on 267/320 rows. The full distributions diverged near the first sparse selection boundary. The x2 budget did not recover overall agreement. On the fixture itself the FP8 modes had slightly more correct next-token predictions. Use independent quality holdouts before making a model-quality claim.

[Detailed FP8 results](FP8.md) · [GPU parity](20270101-191715-starfire-ciq120/parity.txt) · [Selection widths](boundary.txt) · [Per-mode metrics](metrics.txt)

## Restoration and evidence

The queue stopped FOXFIRE at 19:17:22. All three jobs succeeded on attempt one. After the final job ended at 19:24:31 the queue resumed FOXFIRE. Readiness initially returned 503 during loading. By 19:24:52 the front reported loaded and a live greedy request returned exactly OK with finish reason stop. Elapsed time from stop to successful verification was 7 minutes 30 seconds of the authorized 30 minutes. The engine path, argument hash, model ID, 262,144-token context, GPU identity and 575 W limit matched. Inference, front end, queue and telemetry were active.

[Queue](queue.txt) · [Before](before.json) · [After](after.json) · [Health check](health.py) · [Verification time](verified.txt)

Run `bash verify.sh` for offline validation of the saved records. Raw full-vocabulary matrices stay in the original scratch directories listed in scores.sha256. Rebuilding or rerunning GPU jobs is separate from offline verification.
