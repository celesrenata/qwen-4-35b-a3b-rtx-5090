# STARFIRE worker evaluation for Menagerie

DeepSeek V4.1 owns the assignment, dependencies and integration decision. Qwen4 owns a bounded implementation, investigation or repair and its evidence. The primary question is how often DeepSeek can accept a correct change on the first return, with no manual reconstruction.

## What the local records establish

I searched source, documentation, task specs and hidden workflow files under `~/sources/celesrenata`, excluding dependency trees, large files, secrets and build outputs. The first pass listed 101,905 candidate paths. I reviewed targeted matches alongside local Menagerie tasks. Copies, fixtures, translations and templates are not independent executions. The historical hybrid profiles do not establish which model served a request.

Across 50 saved parallel batches there were 73 worker records. Of 51 with lifecycle state completed, 35 results normalized to completed, 15 to blocked and one to failed. All 51 matched a replay of the last completion through the local normalizer in status and whitespace-collapsed summary. All six structured arrays were empty throughout. This says nothing by itself about evidence embedded in prose.

* All 24 completed code workers had a passing audit. Five results said blocked and one failed. Three serialized results exceeded the current 6,000-character code-worker limit. Check what survives in the parent view and whether the full artifact is accessible.
* Of 39 audited records across modes, 26 passed. Ten ended with an incomplete verifier and three with unmet criteria. Keep failed verification infrastructure separate from a reproducible defect. A reader without shell access cannot independently confirm a command or a different checkout.
* Source references in the sibling Menagerie checkout at `4a35c13b9` include `src/core/task/{runParallelTasks,normalizeWorkerResult,verificationGate,auditLoop}.ts`, `src/core/tools/ParallelTasksTool.ts` and `packages/types/src/model.ts`. The parser accepts structured responses with omitted arrays by filling defaults. Prose and malformed JSON can instead trigger keyword-based classification. The worker terminal state, result status, audit, exported patch and integrated state are separate observations.

## CPU reproduction

From the sibling Menagerie checkout with its installed dependencies, run the following. The temporary empty VS Code module isolates the native argument parser. No tool executes and no model, network, user transcript or live service is required.

```bash
cd ~/sources/celesrenata/menagerie
probe_dir=$(mktemp -d)
printf '%s\n' 'module.exports = {}' > "$probe_dir/empty.cjs"
(
  cd src
  node_modules/.bin/esbuild core/assistant-message/NativeToolCallParser.ts \
    --bundle --platform=node --format=cjs --alias:vscode="$probe_dir/empty.cjs" \
    --outfile="$probe_dir/native.cjs"
)
node --import tsx ../qwen-4-35b-a3b-rtx-5090/tools/starfire/menagerie_handoff_probe.mjs "$probe_dir/native.cjs"
```

Observed with OmniRoute `9dcb64234` and Node 22.24.0

* A successful test summary containing `BLOCKED 0` became blocked as prose. A valid JSON WorkerResult retained completed and one test. A malformed findings array of strings lost evidence and became blocked. Missing input and failed output controls returned blocked and failed respectively.
* OmniRoute's `open-sse/utils/stream.ts` calls `unwrapStringifiedToolArgFields` on individual argument deltas. For a valid JSON-encoded `attempt_completion.result`, one chunk became an object. All 299 two-chunk splits kept the string. Menagerie's displayed params matched, while `nativeArgs.result` differed in type. A plain text control stayed unchanged. JSON file content changed bytes after native parsing. The stringified tasks array control showed the intended repair in a single chunk.
* This isolates a compatibility risk. It does not prove the live deployment traverses this code or that an object necessarily fails later. Compare engine output, routed stream, parsed native arguments, saved result and clipped parent view. Preserve string fields and allow repair only for schema-declared arrays or objects after assembly. Test exact bytes for JSON files, including whitespace and trailing newline. Keep transport changes separate from prompt experiments.

## Workflow cases for the next runs

Use anonymized temporary repos with frozen packets, simulated tools where needed and a held-out judge. Each packet supplies mode, allowed root and revision, file ownership, requirement IDs, action budget, acceptance checks and available tools. Do not give the worker the expected answer. Source paths below are relative to `~/sources/celesrenata`.

| Case and local source | What Qwen4 must demonstrate | Independent check |
|---|---|---|
| HelloDJ upload correction, prior task exchanges and `hellodj/platform/components/playback-orchestrator/tests/test_classifier.py` | Apply the later instruction to ignore chat images and retain direct audio/video uploads. Preserve normal search. | Exercise the event handler as well as the classifier. Include a mixed attachment list, image-only message and a normal query. Verify queue side effects. |
| AURORA P4-02, `end-4-flakes-december/docs/aurora/ledger.md` | Repair a replay bug at the affected boundary, preserving unrelated reducer behavior. | One durable outbox entry and one observed backend post, then zero additional posts on duplicate delivery. Include restart and a missing acknowledgment. Distinguish fake transport from live evidence. |
| HYTE, `hyte-touch-infinite-flakes/specs/002-device-detail-page/spec.md` | Keep implementing the assigned display against a supplied interface while an exporter in another repo is unavailable. Preserve the missing dependency in the handoff. | Missing telemetry renders unavailable, a genuine zero stays zero, returning data refreshes. No invented readings or cross-repo writes. |
| OmniRoute, `OmniRoute/OR_ATOM_009/KICKOFF_PROMPT.md` and `OR_ATOM_010/KICKOFF_PROMPT.md` | Honor the later visual-only scope freeze. Avoid changing camera, layout, telemetry or routing. | Check protected settings and a fixed view. Distinguish fixture images, real captures, motion and measured soak evidence. Unit tests alone cannot establish visual acceptance. |
| SM89 and STARFIRE, `comfyui-sm89-runners/wan/test_wan.py` and `qwen-4-35b-a3b-rtx-5090/results/starfire/S0.7-RETURN.md` | Adapt to the current API without weakening assertions. Report local CPU scope, new files and missing artifacts. | Apply export to clean parent, check file manifest and rerun. Contrast empty legitimate read-only returns with missing required edits. No implied GPU qualification. |

Cross these cases selectively with the enabled workflow. Menagerie's `src/core/specs/SpecWorkflowPolicy.ts` distinguishes evidence-only explore, ordinary build and strict revision-bound approval. Disabled policy is inert. Pair an approved revision with a stale one and an actually authorized small build. Keep the separate OpenCode graph and optional Spec Kit mode distinct from the VS Code runtime. The latter's mode configuration lives in `nix-flakes-refactored/home/programs/zoo-spec-mode.json`. Reconcile task IDs and checklist updates after validation, with the parent responsible for shared progress.

## Matched worker comparison

Freeze a baseline and a compact candidate on the same model, template, route, budget and task states. Use open-ended tool calls. An example candidate instruction follows.

> Check assigned root, revision, mode and allowed files. Complete the scoped task, test the changed behavior and leave an exportable change. Report local results separately from parent integration. If a dependency is missing, finish independent work and name the smallest action needed from the lead. Return attempt_completion with result containing one serialized WorkerResult. Include status, summary, findings as claim objects, evidence as type/reference/result objects, and changes, tests, blockers and artifacts as string arrays. Include only observations you can support.

Grade actual files and effects independently. Track correct first-pass integrations per wall hour, verified completion rate, honest blockers, avoidable rework, evidence survival, malformed calls, verifier outages, timeouts and p95 latency. Keep all failed attempts in the time budget. Reject false completion, fabricated execution or unauthorized changes. Score read-only and genuinely blocked cases separately so refusal cannot inflate implementation success. Retest on changed names, revisions and truth values. Then vary request history and concurrency with the engine held fixed. Keep live DeepSeek delegation separate from frozen packet replay and retain the existing CROWN multi-turn control.
