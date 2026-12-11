# OC-00/OC-05/OC-01: what was measured end to end, and what is deployed

Harness: the ASCEND-01 coding-agent corpus unchanged (185 cases, `inkbench_d.py` pass `6:full`, six workers, `analyze.py` grading, a task validates only when
every item scores 1.0), R0M-KV pack (`kaushikvira-3d7ac372`), `--max-context 149504 --max-running 6 --kv nvfp4 --greedy --vram-reserve-mib 1024`, FP32
indexer, all 10,240 experts resident in every arm (engine boot facts). Engine binaries hash-checked in every job. Raw: `.agents/tasks/overclock/raw/a01/`.

## Validated tasks per GPU-hour
| arm | engine | runs | validated | tasks / GPU-h | decode tok/s | TTFT p50 / p95 s | generated tokens |
|---|---|---|---|---|---|---|---|
| A INTEGRATED native | INTEGRATED | 1 | 147 | 1,363 | 186 | 1.1 / 5.1 | 71,896 |
| A INTEGRATED DFlash2 d8 | INTEGRATED | 3 | 147 | 1,491 / 1,493 / 1,473 | 203 | 1.1 / 5.2 | 71,896 |
| B upstream 0.7.2 native | U072 | 1 | 144 | 1,191 | 165 | 2.7 / 45.2 | 69,442 |
| B upstream 0.7.2 DFlash2 d8 | U072 | 1 | 144 | 1,333 | 233 | 2.9 / 60.3 | 67,624 |
| C 0.7.2 + readiness + bounded MTP, DFlash2 d8 | C072 | 1 | 144 | 1,285 | 243 | 3.1 / 57.7 | 79,959 |
| C, `--prefill 16384` / `--prefill auto` | C072 | 1 each | 145 / 144 | 1,307 / 1,334 | 249 / 233 | 3.0 / 54.7 | |
| main@14e0a6c2 DFlash2 d8 | main | 1 | 144 | 1,298 | 244 | 2.7 / 57.0 | 79,095 |
| **C + one-part prompt reads (C072w), DFlash2 d8** | C072w | 3 | 147 | **1,563 / 1,569 / 1,567** | 213 | 1.1 / 5.6 | 71,896 |
| C072w native | C072w | 1 | 147 | 1,426 | 195 | 1.1 / 4.7 | 71,896 |
| OC-05: C072w (cwh, `BASALT_HC_UP_Q8=0`) DFlash2 d8 / native | cwh | 1 / 1 | 147 | 1,563 / 1,435 | 213 / 196 | | 71,896 |
| OC-05: + producer-side q8_1 (OC-03) DFlash2 d8 / native | cwh | 1 / 1 | 147 | 1,560 / 1,425 | 213 / 194 | | 71,896 |
| OC-05: fold tree (main + #2050 + #2098 + ours), fold off, DFlash2 d8 | foldx | 1 | 147 | 1,566 | 214 | | 71,896 |
| OC-05: + `--exp gdn_fold=1` | foldx | 1 | 147 | 1,564 | 213 | | 71,896 |
| OC-05: + fold + producer-side q8_1 | foldx | 1 | 147 | 1,563 | 213 | | 71,896 |
| OC-06: C072w native with the narrow native verifier | cwhn | 1 | 147 | 1,425 | 194 | | 71,896 |
Every arm with one-part prompt reads validates the same 147 task ids as INTEGRATED and generates the same 71,896 tokens (the outputs are the same greedy
tokens). The arms with 0.7.2's chunked reads generate different tokens (67,088 to 79,959) and validate 144 or 145: reading a prompt in 8,192-row parts
beside running slots changes the prompt path's numerics, a behaviour change of upstream commit `8cb30752`, not an error of ours.

## Interactions, measured
- 0.7.2 against INTEGRATED: decode-active rate +15 to +20 percent (233 to 249 against 203 tok/s), single-request prefill +6 percent (37.4K against 35.3K tok/s, `results/overclock/prefill`), six concurrent 32K prompts 37.3K against 35.5K tok/s aggregate. On the corpus the gain is lost to the chunked prompt reads beside decoding slots: TTFT p95 of 45 to 60 s against 5 s, 128K-prompt TTFT median 39.5 s against 4.1 s.
- Reading prompts in one part (C072w, `BASALT_QWEN4_PROMPT_WHOLE=1`, one function in `qwen4exp/serve/qfn_session.cpp`) keeps 0.7.2's faster kernels and INTEGRATED's prompt scheduling: **+4.8 to +5.3 percent** over INTEGRATED in three runs each (ranges 1,563 to 1,569 against 1,473 to 1,493, not overlapping). Primary metric up from 1,481 (ASCEND) to 1,566 (mean of three).
- OC-03 (producer-side q8_1) on top: -0.2 percent DFlash2, -0.7 percent native: no effect, as the kernel capture predicted.
- OC-02 GDN fold on top (the only acquired GDN mechanism; native GDN candidates failed): -0.1 percent. Fold and q8_1 together: -0.2 percent. No interaction to report beyond "none of the three changes moves the corpus".
- No independent speedups are added in this table: every row is its own run.
Secondary objectives (measured, not met): native decode about 320 tok/s single session on 0.7.2 (server rate in the low-overhead capture; target 400); speculative useful decode up to about 1,100 tok/s aggregate on JSON at six sessions with DFlash2 (drafter probe), 750 to 930 on text, code and tool calls; six-agent aggregate decode about 900 to 1,120 tok/s (target 2,000); server prefill above 30,000 tok/s is met (33.8K median on the corpus with one-part reads, 37K single request).

## OC-08 DMTP and OC-09 batched MTP
DMTP checkpoint: `Piggy12/Qwen4-35B-A3B-dmtp` revision `dfa64aaed366e4e7082ab7959e0b1bd47c29d3fe`, Apache-2.0, draft weights only (359 M BF16 parameters, five layers, hidden 2048, conditioned on native MTP's T1), `model.safetensors` sha256 `63b3df91…4c6a`. Attached with upstream's converter (`convert.py --dmtp DIR --into PACK --undo-dir`, 0.7.2's `tools/convert`) to a reflink copy of R0M-KV-MTP1207 (`packs-candidates/r0mkv-mtp1207-dmtp/…r0mkv-mtp1207-dmtp.basalt`, sha256 `994943c2…49c3`, 21 sections; the undo record restores the input bit for bit; the source pack `9feaeed8…` is unchanged). Two local one-line changes were needed because our RadixArk-derived packs name the model `qwen4-35b-a3b-nvfp4`: the converter's `DMTP_MODELS` list (a working copy under `/var/lib/foxfire/dmtp/tools`) and the engine's `draft_models` list (`patches/overclock/c072d`). Every target tensor is kept (the converter adds one section and rewrites meta only).
Probe (`tools/overclock/spec_probe2.py`, 4K-token unique prompts, 256 new tokens, 12 requests per cell, aggregate committed tok/s; equivalence: every mode's greedy text equals spec 0's on all five workloads):
| workload, sessions | spec 0 | DFlash2 d8 | DMTP d8 NVFP4 | DMTP d8 BF16 |
|---|---|---|---|---|
| text 1 / 6 | 262 / 614 | 370 / 742 | 338 / 539 | 330 / 546 |
| code 1 / 6 | 264 / 625 | 509 / 902 | 439 / 682 | 435 / 685 |
| reasoning 1 / 6 | 263 / 624 | 535 / 907 | 476 / 712 | 487 / 700 |
| JSON 1 / 6 | 265 / 669 | 662 / 1,116 | 579 / 901 | 574 / 888 |
| tool calls 1 / 6 | 257 / 622 | 548 / 897 | 572 / 944 | 549 / 820 |
Acceptance 77 percent and 4.8 to 4.9 committed tokens a window for DMTP against 80 percent and 4.6 for DFlash2. VRAM free after load: 7.0 to 7.2 GiB with DMTP (7,179 and 7,399 MiB) against 9.3 GiB (9,477 MiB) with DFlash2 (DMTP loads the MTP layer, 313 MiB, and its own block drafter). The batched path exists (six-session cells run), but DMTP is 11 to 27 percent slower than DFlash2 on text, code, reasoning and JSON and level on tool calls. Not promoted; no corpus run (it would have to make up a 20 percent deficit on four of five workloads).
OC-09 (#2022 batched MTP drafts `5aaa6bf2`, #2037 batch thresholds `4134dc72`): built (`oc-pr2022`, `oc-pr2037`) and probed against main@`14e0a6c2` (`oc-main-m`, the newest main both PRs sit near), R0M-KV-MTP1207 pack, text, code and tool calls at 1, 2, 4, 6 sessions (`results/overclock/oc9-*`). Greedy text identical to the base in every cell. MTP depth 8 aggregate tok/s, base / #2022 / #2037: text at 6 sessions 641 / 635 / 640, code 716 / 712 / 716, tool calls 877 / 828 / 838; the largest single-cell change is #2037 on tool calls at 4 sessions (779 to 877, +13 percent), the rest within 5 percent either way. MTP stays below DFlash2 on text and code (DFlash2 718 to 930 at 6 sessions in the same runs). No material change to the end-to-end picture, so MTP is not reopened as a deployment candidate.

## OC-01 deployment
Primary engine since this session: C072w (`/nix/store/gwhkwybh…-basalt-qwen4-oc-c072w-0.7.2`, bin sha256 `9450ff8a…e5`), the exact flags of the winning ASCEND-01 arm plus `--health-loading 503`, `BASALT_QWEN4_PROMPT_WHOLE=1`, on loopback 18083, behind `deploy/foxfire/compat_proxy.py` on 127.0.0.1:18081 (the port the OmniRoute tunnel's socat already forwards). Units (runtime, `/run/systemd/system`, installed by `deploy/foxfire/install.sh`): `foxfire-qwen4` (the engine, from `/var/lib/foxfire/primary.env`), `foxfire-front` (bound to it), `foxfire-telemetry` (bound to it), `foxfire-primary-watch` (starts the engine when the GPU queue has been empty for 120 s and Inkling is not running; never stops anything). Every gpuq job stops the engine through `env_nw01.sh`, and the runner stops it too. Inkling (`inkling2-rtx`) is untouched and still starts by hand; while it runs the watcher does not start FOXFIRE. The INTEGRATED configuration is kept as `/var/lib/foxfire/primary.env.integrated` for a one-file rollback.
Compatibility, checked by `tools/overclock/deploy_smoke.py` on the deployed units (8 of 8 pass on INTEGRATED and on C072w): readiness 503 while loading then 200 (13.6 s); `/v1/models` lists `qwen4-35b-a3b` and the legacy id `inkling-2-mini` (an alias, `alias_of` the engine id; the existing OmniRoute combos name `vllm/inkling-2-mini`); a request naming the legacy id is answered by the engine with its true model id and usage; SSE streaming is incremental (114 events, final usage chunk); tool calls come back as `tool_calls`; an over-long request gets 400 (context 149,504); a cancelled stream ends the engine's request (`end=cancelled`) and the next request is served in 0.05 s; `foxfire_permissions: {"mode": "ask_only"}` withholds every tool not marked `x-readonly`.
Tool permissions: the engine executes no tools; the front enforces a request's `foxfire_permissions` before the engine sees the request (withheld tools cannot be called under the grammar), and `tools/ascend/tool_guard.py` is the execution-boundary guard for the clients that execute tools. Clients that send no `foxfire_permissions` get every offered tool, as before.
Not a qualification: gate v1 and v2 stay FAIL; this is an experimental homelab deployment. Context is 149,504 tokens a request (the measured configuration); see OC-06 for 262K.
