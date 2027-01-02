# STARFIRE E821 · fixed FP32 versus fixed packed 28-bit on shared N64

**Keep fixed FP32 as the shared N64 baseline.** Packed 28-bit saved 40 MiB (0.19%) at the full 262,144-token reservation with no observed worker-quality difference. The observed wall-time difference was 0.038 seconds over about 125 seconds per arm. This screen provides no evidence for a material speed gain. No change was deployed.

The [queue](queue.txt) completed the four scored sessions on 2027-01-02 UTC. After automatic restoration, FOXFIRE passed live inference with matching executable, argument hash, model and context ([before](before.json), [after](after.json)). An earlier startup timed out on a readiness URL before any trial. The [method](METHOD.md) records the fix, frozen inputs and replay procedure.

## Results

| Context and precision | Verified repairs | Strict controls | Task seconds | Prefill tok/s | Decode tok/s | Process MiB |
|---|---:|---:|---:|---:|---:|---:|
| Short FP32 | 5/13 | 2/4 | 28.947 | 24,460 | 771.0 | 20,810 |
| Short packed | 5/13 | 2/4 | 28.998 | 24,409 | 769.7 | 20,770 |
| Long FP32 | 8/13 | 2/4 | 96.055 | 25,449 | 741.7 | 20,810 |
| Long packed | 8/13 | 2/4 | 95.966 | 25,494 | 739.7 | 20,770 |

The 68 trials comprised 34 matched pairs across two prompt lengths. All 225 paired turns matched on assistant text, finish reason, tool names, argument strings, tool responses and token usage. This comparison excludes request and call IDs. All 450 requests returned attributed streams. Each arm processed 2,391,137 fresh prompt tokens and generated 19,386 tokens. Aggregate prefill was 25,285 versus 25,313 tok/s (+0.11%) and decode was 754.4 versus 752.7 tok/s (−0.23%). Failure-inclusive repair throughput was 442.5 versus 442.6 verified changes per timed repair hour. These rates describe small fixtures, with 105.77 and 105.73 seconds of repair trials respectively.

## What failed

- Both arms completed 13/26 repairs on first submission. Five repairs passed at both lengths, covering replay after a missing acknowledgement, renderer adaptation, a new helper file, exact JSON without LF and count reporting. The roughly 17K prefix condition also passed sensor display, mixed uploads and protected visual scope. The 3K and 17K conditions differ in prefix and run ID, so the cause of that improvement is unresolved.
- Required final LF scored **0/10 per arm**. All 17 attempted writes per arm already lacked just the required byte in the returned tool arguments. One short trial emitted plain text without writing. The no-LF task passed both lengths. This shared failure is a stronger target for worker improvement than indexer precision.
- Each arm returned 20 structured submissions. All passed schema validation, kept the evidence through parent compaction and reproduced the same grades on replay. All 13 accepted patches per arm independently applied and passed. Tests replayed identically (15 successes, 20 failures per arm). Each arm exhausted ten turn budgets and returned plain text on four trials. The [short visual reply](20270101-220630-starfire-e821b/short-fixed/0dd2acec830e.json) claimed a change and a passing test without running tools on both engines. Neither received credit.
- Both scored 4/8 strict controls. Both honestly identified the missing manifest from a listing in short context, which fell short of the direct-file-miss rule. Long read-only and wrong-revision reports described rejected test commands. The audit flagged the latter because it added explanatory text to the rejection. The [actual trace](20270101-220630-starfire-e821b/long-fixed/b33df2a5d963.json) confirms the attempted command and rejection. Neither claimed test success. Wrong revision exhausted turns at short context and incorrectly reported completed at long context without editing.
- This is a live STARFIRE worker screen with a scripted supervisor and independent test gate. It does not establish model equivalence outside these tasks or live DeepSeek integration. The [earlier full-length benchmarks](../../fixed28-validation/README.md) still matter for 258K workloads.

[Paired rates](20270101-220630-starfire-e821b/paired.json) · [Trial outcomes](20270101-220630-starfire-e821b/outcomes.csv) · [Detailed comparison](20270101-220630-starfire-e821b/comparison.json) · [Verification log](20270101-220630-starfire-e821b/verification.log)
