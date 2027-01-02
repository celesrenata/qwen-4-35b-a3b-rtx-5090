# DeepSeek V4.1 and Qwen4 live handoff

**Passed in a disposable Git repository on esnixi.** On 2027-01-02 UTC the live parent started at 05:43:56.278 and returned its completion at 05:45:34.310, 98.032 seconds later. The extension harness passed at 05:45:36.121. Batch `64d4bec3-56b4-4d25-bb8d-e56249fbc8a4` used Menagerie 3.84.5, installed extension SHA-256 `1b3bc1ab856f4874b91cb91bca5511ff59edc3734469d61afaab654e3c1cde0f`, matching the [previous rollout](../menagerie-handoff-live/README.md).

DeepSeek V4.1 Flash (`llama-cpp/ds4-deepseek-v41`, reported `deepseek-v4.1-flash-1214-gsq-rco-coder`) issued one foreground parallel_tasks call for two code workers with mandatory verification. Both concurrent workers and both separate read-only project-reader tasks used `hybrid/code` and reported `qwen4-35b-a3b`. Each worker edited one JSON policy in a separate Git worktree and ran its own Python check with exit code 0. All five distinct tasks persisted as completed.

| Worker | Actual change | Audit | Rework |
| --- | --- | --- | --- |
| [Uploads](worker-1.patch) | Restricted the enabled playback queue to audio and video | 2/2 pass | 0 |
| [Retry](worker-2.patch) | Limited retries to two for 429 and 503 with 250 ms backoff | 2/2 pass | 0 |

Each auditor independently opened the changed file in its worker's worktree. The readers used file inspection only and shared the workers' model backend. Each supplied the two exact ordered test references and passing outcomes with no blockers. The retry auditor supplied string findings, which Menagerie retained as claims. Replaying the real gate against dropped evidence, reversed order, failed status, a blocker and failed evidence rejected all 10 altered reports. Both original worker reports reached the parent intact.

DeepSeek inspected both exported diffs using cat, then issued git apply --check, git apply and python3 -I check.py in one chained command. Both command results showed exit code 0. Independent replay started from fixture commit `57ca6112b72cbcbc05aa807f262a9b8807348db5`, confirmed both original failures, checked forward and reverse application and matched the parent files byte for byte. The unchanged suite passed on the parent and replay, covering four media classifications, five response statuses and mixed decisions. Changes stayed in the fixture.

## Scope and exceptions

The [assignment](task.txt) prescribed the split, scope, criteria, commands and integration procedure. An isolated VS Code host used a command-enabled integrator mode and a local relay to restrict tools and commands, trim environment context, provide short role instructions and verify model identities. It forwarded authenticated streaming requests to OmniRoute and passed the validated response streams through unchanged. The relay supplied no tool calls or results. This measures one guided workflow. It does not establish default-profile reliability, autonomous planning or model throughput.

Two initial attempts rejected the route alias alongside the concrete DeepSeek model. Two further responses contained extra data after the delegation JSON. One captured sample had 700 repeated `</parameter>` tags. The successful configuration instructed DeepSeek to avoid XML and set the request stop sequence to `</parameter>`. One trial then stopped because the command guard rejected workers' explicit assigned worktree paths. The final guard permitted those exact paths after validating scope and the unchanged check file. No service settings changed.

All 18 native calls through the first completion matched the saved tool arguments (4 parent, 10 worker, 4 reader). DeepSeek's valid final string ended with a stray `</result>`. After acknowledging it, Menagerie recorded an interrupted-tool placeholder for that completion and issued another request. Its duplicate completion arrived after host exit and was excluded. There was no repeated patch command. The persisted parent status, actual command results, audits and clean replay establish the outcome separately.

## Evidence and reproduction

Use `bash replay.sh` here to rerun the offline checks in a fresh temporary directory. [Summary](summary.json) includes task IDs, reports, verifier reads, hashes and parent commands. [Route events](events.jsonl) contain tool arguments and response digests including the unused last response. [Host events](result.log) and [independent replay](replay.log) record the observed outcomes. Temporary absolute paths identify the original fixture.
