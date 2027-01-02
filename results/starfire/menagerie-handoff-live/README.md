# Menagerie and OmniRoute handoff verification

Run on esnixi, 2027-01-02 UTC. This is a handoff smoke test. No change to model weights, serving precision or routing policy was made.

## Deployed revisions

* Menagerie 3.84.5 at `fbd6e2e25283de5a28b14e89690eaaf572c0dc20` on `fix/menagerie-worker-handoff`. The installed extension matched the package built through the esnixi Home Manager target. The Menagerie lock entry was the only pin changed in the existing Nix checkout. The active extension JavaScript SHA-256 was `1b3bc1ab856f4874b91cb91bca5511ff59edc3734469d61afaab654e3c1cde0f`.
* OmniRoute `e97402ebbf8b84f9e363921bff639fbb7352cd15` on `fix/menagerie-tool-strings`, release base `409b9e8e6`. The image `registry.celestium.life/library/omniroute:3.8.52-handoff-e97402ebb` reached all three replicas at digest `sha256:92447bffee257ce30f2b98861b5bbcacfec30e672d9e92bd9c58a19a340f5600`. All three were ready with zero restarts. Anonymous model enumeration returned 401. The authenticated pinned Qwen4 nonce check passed. Three of four ingress addresses timed out from esnixi before and after the update. The first root check during rollout timed out, then the reachable ingress returned 307.

## What was exercised

The [route observations](route.jsonl) cover eight synthetic streaming requests via Menagerie's configured `hybrid/code` and three via `vllm/qwen4-35b-a3b`. Every response reported `qwen4-35b-a3b`, HTTP 200, one expected tool, tool_calls finish and DONE. No tool from the echo tests was executed. The supervisor-style parallel dispatch kept its array, nulls and background flag. Three deterministic replays of each captured call through the patched passthrough transform and Menagerie's native parser preserved all arguments (33/33). Replays used original deltas, one whole argument and a split after the first character. One earlier pre-rollout pinned file attempt returned stop without a tool. It was excluded from argument replays.

* `exact` compares echo values with requested bytes or object values. It is null for open-ended tasks. Both JSON file echoes dropped the requested final LF. The direct FOXFIRE control also dropped it. Never count a byte-exact file pass from the transport check alone.
* `preserved` compares the received string with the native argument. The replay separately checks wire bytes. It cannot recover content already omitted by the model or server. The parallel task checks use `tasksIsArray` and `backgroundPreserved` instead.
* The [extension observations](extension.json) use VS Code with a disposable profile and Git workspace, a scripted parent, and two concurrent live Qwen4 workers. A local relay allowed only the synthetic worker text and completion schema, substituted temporary identifiers, required the expected backend and passed through the real SSE responses. A completed check kept test evidence and a missing-input report kept a blocker. Both workers ended with lifecycle state completed. Only one completed its assignment. This does not measure a live DeepSeek supervisor or integrated coding throughput.
* Early checks caught false blockers from zero counts, test pairs returned as objects, empty optional line ranges, and plain-string findings. The final normalizer preserves those observations. Three verifier responses with correct criterion entries passed on replay. A file-only report still failed. The post-rollout live verifier returned both exact criterion results. Do not credit status alone, fabricated execution, or a patch that has not landed in the parent.

## Controls for further iterations

Keep the pre-fix results separate. Freeze model, route, worker packet, history and tool schema. Score native type fidelity, result status, retained evidence, verified parent integration and elapsed time separately. Use fresh fixture IDs and cache bypass for model attribution. Earlier repeated requests returned an empty model identifier and were rejected as unattributed. Preserve exact file bytes in the oracle. Keep required-verifier rejection and an unavailable verifier as distinct outcomes.

Menagerie passed 539 focused tests. OmniRoute passed 11 stream regressions and 493 Vitest checks. Its broader Node suite also had failures on the unchanged base. The smoke result does not certify a green repository-wide suite.
