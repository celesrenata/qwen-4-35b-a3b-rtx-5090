# STARFIRE E821 · final newline fix · 2027-01-02 UTC

The [Qwen4 file-ending patch](../../../../patches/starfire/e821/qwen4-file-ending.patch) fixed every attempted required-LF write in the scored rerun. Keep this candidate isolated. Its changed model-facing schema affected unrelated behavior, including three long-context coding regressions and lower diagnostic acceptance. No production changes were deployed.

## Trace

In [stock generation](20270101-222758-starfire-lftrace/short-fp32/raw.jsonl), token 198 was the only LF between the JSON body and the XML parameter close. The same delimiter appeared for the no-LF control. Qwen4 frames parameter values with LF and both STARFIRE parsers consume that framing. There was no second byte to retain. SSE and Menagerie faithfully carried the parsed content.

The fix separates that decision from XML whitespace using a private final_newline boolean in the Qwen4 prompt, constrained grammar and history. The server emits the existing path/content call after the whole write arrives. Other tools can still stream. A true flag appends one LF to the supplied body. No task text, expected bytes or filenames are used to decide. The [trace report](trace-report.json) links raw output, flag, parsed body, SSE argument and native argument to the token record by session and line. [Method and reproduction](METHOD.md) include the rejected prototype and grammar correction.

## Results per precision

Both fixed FP32 and fixed packed 28-bit used shared N64. All 226 paired worker responses matched down to generated IDs across the two precision variants. Independent replay matched on both arms. The [stock comparison](../n64/README.md) used the same 17 packets at each context. All rows except attempted writes use trials as the denominator.

| Measure | Stock | Patched |
|---|---:|---:|
| Required LF, exact writes / attempted writes | 0/17 | 9/9 |
| Required LF, byte checks passed | 0/10 | 9/10 |
| Required LF, verified repairs | 0/10 | 8/10 |
| No-LF JSON, verified | 2/2 | 2/2 |
| All short repairs | 5/13 | 11/13 |
| All long repairs | 8/13 | 10/13 |
| Combined repairs | 13/26 | 21/26 |
| Strict diagnostics | 4/8 | 2/8 |

The two remaining LF failures occurred on short prompts. The worker on lf2 wrote correct bytes and passed check.py but exhausted its turn budget before submitting. On lf3 it returned a plain-text claim of a successful edit and test without using any tools. Both failed acceptance. All five long LF tasks were verified. Across both variants all 18 attempted required-LF writes and all four no-LF control trials were exact.

## Other behavior and performance

- All 27 structured reports per arm passed schema validation and preserved evidence. Twenty repairs passed first submission and the short mixed-upload repair passed after correction. A submitted report is not proof of task success.
- In long context the sensor worker repeatedly read the file, the mixed-upload worker timed out after passing a local check and the outbox worker twice reported success on unchanged code failing the hidden restart test. All three had previously passed. Gains on the same three short cases offset these losses. The short and long conditions use different run IDs as well as different prefixes.
- Missing input and wrong revision exhausted the budget in both contexts. Short failed-export returned text instead of a native submission. Long read-only correctly identified the queue and reported a rejected command, which the original strict scorer excludes. This is a single observation per condition and does not establish a general reliability improvement.
- Aggregate engine prefill was 25,258 vs 25,252 tok/s and decode was 736 vs 734 tok/s, FP32 then packed. Post-task process memory held at 20,810 vs 20,770 MiB. Recorded responses include instrumentation. Different action sequences limit comparisons with stock timing.
- [Queue](queue.txt) completed the scored run. FOXFIRE resumed with the same executable, argument hash, model and 262,144-token context. Both [before](before.json) and [after](after.json) live smoke requests passed.

[Byte outcomes](bytes.json) · [Trial table](20270101-223134-starfire-e821wire/outcomes.csv) · [Paired timings](20270101-223134-starfire-e821wire/paired.json) · [Verification log](20270101-223134-starfire-e821wire/verification.log) · [CPU regression log](regressions.log)
