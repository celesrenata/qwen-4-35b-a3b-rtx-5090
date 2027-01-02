# E821 companion • menagerie-e821-01

## Current evaluation boundary · 2027-01-02 UTC

Use **Menagerie 3.84.5 `fbd6e2e25` and OmniRoute `e97402ebb`** for the next authorized screen. The gateway source is the sibling worktree `../OmniRoute/.claude/worktrees/menagerie-tool-strings` relative to the project root. Both checkout revisions match the [extension record](../menagerie-handoff-live/extension.json). The [rollout report](../menagerie-handoff-live/README.md) records the verified esnixi Home Manager pin and three ready replicas at one digest with zero restarts. Model, weights, serving precision and routing policy were unchanged. Keep earlier baselines separate.

* The [11 synthetic calls](../menagerie-handoff-live/route.jsonl) all returned the expected tool and reported `qwen4-35b-a3b`. Eight used `hybrid/code` and three used `vllm/qwen4-35b-a3b`. The rollout report records 33/33 argument-preserving replays across received, whole and split chunks. Replays are not additional model requests. OmniRoute preserves string fields and repairs assembled `parallel_tasks.tasks` selectively.
* The isolated VS Code test used a scripted parent, completion-only relay and two concurrent live Qwen4 workers. Both lifecycles completed. One assignment completed with one test and one evidence item. The other returned blocked with one blocker. No live DeepSeek inference or verified parent integration was measured.
* Menagerie's structured contract covers `BLOCKED 0`, object-valued results, check/outcome test pairs, empty optional line ranges and string findings. Reject malformed passes. A required verifier must return one passing test evidence item for each exact criterion in order, with no blockers. File-only evidence failed. Three valid replies passed replay and the post-rollout live check passed.

## Next authorized screen

Keep the existing workflow cases below. Add matched direct FOXFIRE and routed calls using byte-sensitive edits, valid JSON strings with significant whitespace, final LF present and absent, and genuine missing inputs. Check requested bytes, received argument bytes, native types, file bytes and the parent-visible result separately. Both routed file echoes omitted the final LF and the direct control did too. Track this as a model or serving exactness risk without assigning the loss to the gateway.

Use fresh paired fixture IDs and no-cache requests. Require explicit backend attribution and exclude blank model IDs from model comparisons while retaining their elapsed time. Three of four ingress IPs timed out from esnixi before and after rollout. Log connection time, inference time and dropped calls separately. Grade lifecycle, normalized `result.status`, verifier evidence and independently retested parent acceptance separately. Distinguish verifier outages from failed criteria.

This entry incorporates prior evidence only. No new campaign was launched. [Frozen checksums](baseline.sha256) cover the historical CPU artifacts and the rollout records.

## Historical CPU transport control

The historical control ran after the fixed 28-bit report and FOXFIRE restoration. No service interruption, model call, production edit, routing change or external delegation was made for this control.

Keep `run.sh` and its outputs frozen. It writes into this directory. Use an isolated copy at Menagerie `4a35c13b9` and OmniRoute `9dcb64234` to reproduce [the saved observations](results.jsonl). [Source revisions](inputs.txt) identify the Menagerie parser, normalizer and OmniRoute helper. The VS Code host module was stubbed. Structured completion retained completed status and one evidence record. Prose containing BLOCKED 0 and malformed findings both normalized to blocked. The missing input and failed output examples produced blocked and failed, respectively. One complete argument delta converted the completion result string to an object. All 299 two-part splits differed from that outcome. JSON file content changed too. These measurements do not establish which route a deployed model uses.

The next phase is the [matched worker protocol](../../../docs/starfire/MENAGERIE_WORKER_EVAL.md). Freeze the baseline and candidate on identical open-ended packets and tool schemas in disposable repositories. Compare raw calls, normalized evidence and parent-visible integration independently. Include wrong revision and amendment, failed output, real blockers, read-only versus missing export, SM89 CPU-only checks, new files and hidden regressions, verifier corrections versus infrastructure failures, mixed uploads, duplicate delivery after restart, missing versus zero readings and protected visual scope. Reject fabricated execution and unauthorized edits. Verify the actual route and served model before assigning causes. Keep live DeepSeek supervision separate from packet replay. No worker acceptance or model-quality result is available from this CPU check.
