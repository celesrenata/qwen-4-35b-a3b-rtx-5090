# Operation AFTERSHOCK: consolidated report (AS-01 to AS-06, plus the 2026-12-09 evening upstream delta)

Status: campaign closed 2026-12-10 (final closeout authorization). Target: Basalt (C++/CUDA engine) serving Qwen4-35B-A3B (NVFP4 pack, R0M-KV int8-row dense
projections) on one RTX 5090 (SM120a, 170 SMs, PCIe Gen4 x16) in host esnixi. Primary metric: validated tasks per GPU-hour on the
matched agent corpus. All GPU work ran through the gpuq queue; every engine is identified by Nix store path and binary sha256; every
verdict quoted here was read from the job's own measured fields.

Detailed reports (repo `qwen-4-35b-a3b-rtx-5090`, `docs/aftershock/`): `DIRECTIVE.md`, `CONTEXT.md`, `AS01_HAWKEYE.md`,
`AS02_LAUNCH_AHEAD.md`, `AS03_GDN_PROJECTION.md`, `AS04_MEMORY.md`, `AS04_TIERED_KV.md`, `UPSTREAM_DELTA_20261209.md`,
`NUMERICAL_REFERENCE.md`. Predecessor: `docs/overclock/OVERCLOCK_REPORT.md`.

## 1. Summary

| item | outcome | adopt for AS-06 combined arm? |
|---|---|---|
| AS-01 HAWKEYE FP8 indexer on 0.7.2 | ported; FP32 default bit-identical to c072w; FP8 opt-in neutral in throughput, keeps 262K retrieval, changes greedy text on 3 of 5 kinds, needed for capacity | yes (FP8 + narrow verifier) |
| AS-02 graph launch-ahead | closed as a negative performance result; the 180–187 µs launch estimate was substantially inflated by profiling instrumentation | no (kept opt-in, off) |
| AS-03 GDN projection rewrite | exact (byte-identical) pair-loop change, about −1% graph time per token, +1–4% single-session spec_probe2; no corpus gain in AS-06 | carried in the F stack |
| AS-04 DFlash2 max-context memory | four opt-in switches free 537 MiB; full residency (6 x 262,136, all 10,240 experts, DFlash2) only with `--vram-reserve-mib 128` | 128 MiB authorized for experimental maximum-capacity testing only (`af-maxcap`); production reserve unchanged |
| AS-04b tiered sparse KV (upstream #2107/#2126) | real traces + PCIe measured; not implemented (no remaining deficit; 3–6% critical-path cost where it would apply) | no |
| AS-05 permanent deployment | declarative NixOS units live and committed (`ff5de83`, `022b102`); profiles `c072w-d8` (default), `af-balanced`, `af-maxcap` (experimental), `integrated-d8`; queue runner resumes the primary immediately; OmniRoute combos on the true model id | done |
| Upstream #2123 (commit settle before checkpoint restore) | real defect in our tree; fixed, equivalent, no cost | yes |
| Upstream #2118 / #2150 | #2118 inert on our graphs; #2150's race absent in 0.7.2 | no |
| Numerical reference (#2139) | published BF16 reference acquired, identity and tokenizer verified, first score of our pack | tool, not an arm |
| AS-06 combined evaluation | complete: no arm beats c072w on the corpus (−0.4 to −0.7%); F max keeps all experts at 6 x 262K | production unchanged |

Deployed today: unchanged engine c072w (Basalt 0.7.2 + whole-prompt admission, R0M-KV, NVFP4 KV, FP32 indexer, DFlash2 depth 8),
1,563 / 1,569 / 1,567 validated tasks per GPU-hour, now under declarative NixOS units.

## 2. Engines

| name | content | store path | bin sha256 |
|---|---|---|---|
| c072w (control, deployed) | 0.7.2 + `e4c59959` + 0051 + c072d + c072w | `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2` | `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` |
| INTEGRATED (reference) | 0.7.0 + HAWKEYE | `/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0` | `430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c` |
| as-hk | c072w + HAWKEYE port (`as01`) + narrow native verifier (`as01n`) | `/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2` | `3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702` |
| as02 | as-hk + launch-ahead (`BASALT_QWEN4_LAUNCH_AHEAD=1`) | `/nix/store/zqpa7k8vlccplln66l1jwbxzzvhbd3pk-basalt-qwen4-as02-0.7.2` | `145c0001421eed74209f050678b25bd9cef7a7bf83499309f8c628be39cf8d6a` |
| as03e | as-hk + int8-row pair loop PAD+HALF (`MID_I8_CAND=3`, compile-time) | `/nix/store/fg0jwpvbc6bccfgvd0zpmlla176s4sws-basalt-qwen4-as03-eng-0.7.2` | `e2e03f19f2bcea38f5964f0b6eb6d347983122c64f07bb4918d1a0b408d6c73e` |
| as04 (engine 3) | as-hk + four opt-in memory switches | `/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2` | `102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb` |
| as-up1 | as-hk + #2123 (`5caa025c`) + #2118 (`27988641`, adapted) | `/nix/store/1nga9c5nk3f0bm9qiyl9q83nrl9jc6jb-basalt-qwen4-as-up1-0.7.2` | `f6667d8f00efd5c26689eab011a7d48af58dd2b66c7aadaaa1ba6063c73e6049` |
| as-trace (research) | as-up1 + `BASALT_QWEN4_QSA_TRACE` | `/nix/store/f5lc09fb6qpcnah718r8c1h7d8jd3ihs-basalt-qwen4-as-trace-0.7.2` | `6c49ee432776a9337ed16a42698029b007a5d7e0afd661a643a3eaa827676a65` |

Patches live in `.worktrees/overclock/patches/overclock/{as01,as01n,as03b,as04,asup,astrace}` (and `.worktrees/as02/...` for
as02); flake attributes `basalt-as-*`. Pack: `Qwen4-35B-A3B-NVFP4.basalt` sha256 `713ac2fb…`.

## 3. AS-01: HAWKEYE (FP8 indexer) on 0.7.2

Port: the integrated 0040 commit of upstream #1739, adapted onto c072w (conflicts resolved keeping 0.7.2's `qsa_kv_rotated` and the
partitioned select; pooled-row sizes follow `g_idx_fp8 ? 1 : 4`). FP32 default, `--indexer-fp8` opt-in, the pack's own selection
budget (2,048 cells / 513 blocks) in both modes; snapshot/restore, slot ownership and speculative rollback paths carry the one-byte
row fixes.

| check | result |
|---|---|
| matched corpus, DFlash2 d8 (validated / tasks per GPU-hour) | c072w 147 / 1,563–1,569; hk FP32 147 / 1,558; hk FP8 145 / 1,569; INTEGRATED FP8 145 / 1,494. 185 of 185 matched |
| greedy equivalence vs c072w (5 kinds x spec0, dflash8) | hk FP32 10/10 identical. hk FP8 and INTEGRATED FP8 each 2/5 per mode; they differ from each other on 3 kinds (text, code, reasoning) within the first ~110 characters |
| passkey retrieval at ~258,002 prompt tokens (5 depths x 2 keys) | 10/10 on c072w, hk FP32, hk FP8 (original budget), INTEGRATED FP8 |
| isolation / cancel / ~81K retrieval / parked reuse | pass on every engine; reuse hits 14,796–14,797 cached tokens. Warm answer ≠ cold answer on every engine including c072w (restored conversations decode their last rows; cold ones read them as prompt), so exact warm=cold is not a valid criterion |
| six sessions x 262,136 tokens, native, FP8 + narrow verifier | six exact sessions decoding at once, min_expert_slots 10,240, no pool waits, peak 31,127 MiB (`asx-cap2`) |
| same, DFlash2 without AS-04 | experts evicted: 9,668 slots at depth 8, 9,738 at depth 4 (`as01-cap2`) |

Measurement note: the serve layer ends a reply on the chat template's stop tokens regardless of `--eos-ids` and refuses `logit_bias`
when other slots are active, so a capacity attempt may end a session early; the capacity job repeats attempts until all six are
exact and keeps every attempt.

Upstream #1739 at `dce3ae66` reviewed: all correctness fixes up to `abe8ff35` are already in our port. Not acquired: the FP8 budget
doubling (`ad97d277`, `dce3ae66`; owner instruction; our 262K needles pass at the original budget), the selection watch (`8ef40cec`;
superseded by our full selection trace), the FP8 score-parity harness (`678817e8`; a test, worth running if FP8 is adopted). The
doubling's streamed-KV residency floor only matters with `--kv-resident`, which we do not use.

## 4. AS-02: graph launch-ahead — rejected

Mechanism built (opt-in `BASALT_QWEN4_LAUNCH_AHEAD=1`): the successor window is `[gate kernel] → IF conditional → [whole 708-node
one-row window]`, enqueued behind window N with double-buffered staging and two gated executables; the gate takes N's greedy token
from device-mapped memory, checks a device stop state, and spins on a host word; the host releases (`go`) only after its own
termination checks, otherwise the IF skips and no body node runs. Committed state (GDN state, conv history, KV/QSA cells, indexer
appends, PLE history, prefix/conversation snapshots) is never touched by an unreleased successor; no rollback copy exists or is needed.

| stage | result |
|---|---|
| 1, native single session | correct: EOS, stop strings, max_tokens, context exhaustion, cancel, tool-call end, slot reuse, prefix cache all equal c072w per case on fresh servers (`term6`); greedy equivalence holds. Throughput: c072w 320.75, OFF 320.4, ON 319.65 tok/s (noise ±1.5). Traced graph gap 185 → 4 µs and traced span −4% appear only under CUPTI; an unprofiled event probe puts launch-to-start of an idle-stream 708-node graph at 1–2 µs, so the bound on saving is the overlapped host time (~23 µs a window, ~0.7%) |
| 2, batched native | closed with a written negative result from stage 1's evidence (no measurement) |
| 3, DFlash2 | closed negative: ON 790.9 vs c072w 792.5 median tok/s; graph launch ~20 µs; the ~520 µs inter-window interval is host work (accept read, draft, commit) that the loop already overlaps. Speculative launch-ahead would need device-side drafting, a conditional graph per window size and rollback of speculative writes |

Audit of upstream #2150 / #2123 / #2118 against launch-ahead: #2123 is a precondition for any speculative launch-ahead (see §8).
Closeout (owner, 2026-12-10): closed as a negative performance result; implementation and evidence preserved (merged into `overclock` `adcc1aab`), not enabled in any profile. The previously estimated graph launch overhead (180–187 µs, OC-04) was substantially inflated by profiling instrumentation: it came from the CUPTI graph trace, removing it changed nothing unprofiled, and an instrumentation-free probe measures 1–2 µs launch-to-start. The review loop's documentation findings were corrected at closeout.
records, FEAT-003 marked complete with unmet criteria, one wrong sentence about cancel, an unexplained ~100 µs per iteration in the
probe); the engine, the control path and the numbers were accepted. Recommendation unchanged: leave the variable unset; no AS-06 arm.

## 5. AS-03: GDN projection rewrite (`mkmid_a3b::k_mid`, int8-row) — adopt, small exact gain

Baseline (real tensors from the pack, 48 cold layers, unprofiled graph timing; ncu): chain 27.0 µs/layer at T=1, pair phase 19.9 µs,
read-only ceiling 16.1–17.1 µs, so at most 3.5–4.5 µs/layer was available. Causes found: shared-memory bank conflicts (84.6% of
load wavefronts) and no load/compute overlap (one 32 KB slot per warp group). Launch-geometry variants were not repeated.

| candidate | mechanism | result |
|---|---|---|
| c1 PAD | padded-row smem ring (removes bank conflicts) | byte-identical; benched, not run in the engine |
| **c2 PAD+HALF** | padded rows + column-half sub-slots (load of one half overlaps compute of the other) | byte-identical; chain 28.34/30.46/39.48 → 27.14/27.47/36.88 µs at T=1/3/8 (−4.2/−9.8/−6.6%) |
| c3, c4 PFO | L2 prefetch of the out tile / next tiles | slower; rejected |

Engine as03e: greedy hashes equal c072w in all 10 mode/kind cells (two repeats); graph time per token −45.8 µs native (−1.05%),
−18.2 µs DFlash2 d8 (−0.97%); throughput +0.4 to +2.0% single session, within noise at six. Under nsys the k_mid node alone is ~5%
slower while the whole graph is faster (unexplained). Parity dumps use synthetic activations; engine equivalence covers real ones.
Upstream #2138 (wide-window Q8_0 MMA) and #2141 (wide-window hc8): techniques mapped to the int8-row loop, no new candidate (their
gains come from other weight representations; no representation change made). Remaining headroom: DRAM at 1.2 of 1.76 TB/s; the
chain still sits above the read-only ceiling. Review approved (non-blocking: no ctest for the int8-row ring, no static_assert on the
slot-bit budget).

## 6. AS-04: DFlash2 max-context memory

Inventory with lifetimes (`AS04_MEMORY.md`). The 3.02 GiB prompt-read region is not part of the deficit: it is held only while a read
runs; slots are lost when the sixth session's K/V is mapped at admission and while six sessions grow from 250,492 to 262,144 cells.

| switch (opt-in env) | saving | lifetime proof (summary) |
|---|---|---|
| `BASALT_QWEN4_AS04_GRAPH_MIB=0` | 244 MiB of start-time batch graphs | graphs captured on first use instead |
| `BASALT_QWEN4_AS04_LANE1_WS=1` | 157 MiB (lane-1 window-gemm workspace 300 → 143 MiB) | sized to the calls that reach the window gemm |
| `BASALT_QWEN4_AS04_LANE1_VMM=1` | 140 MiB outside prompt reads | lane-1 buffers mapped only while a read runs |
| `BASALT_QWEN4_AS04_SPEC_ROWS=1` | depth 4 only: arena 294 → 241 MiB, graphs 244 → 182 MiB | verifier rows = slots x window rows |

Capacity, six exact sessions x 262,136 tokens, FP8 indexer + narrow verifier + all four switches (`asx-cap2`, pass; `as04-cap4`):
- reserve 128 MiB: depth 8 and depth 4 both keep 10,240 expert slots, six decoding at once, no pool waits, peak ~31.8 GB;
- reserve 700 MiB (default): depth 8 keeps 9,982–10,074 slots (smallest measured shortfall 258 slots ≈ 436 MiB); depth 4 10,007.
Equivalence: 15 of 15 greedy hashes equal c072w (spec0, dflash8, dflash4); state probe matches the switches-off control.
Decision needed: whether production may run at `--vram-reserve-mib 128` (the engine's documented floor; nine attempts showed no
allocation error, but it leaves little room for driver or fragmentation surprises).

## 7. AS-04b: tiered sparse KV research (upstream #2107, #2126) — not implemented

Method: engine trace `BASALT_QWEN4_QSA_TRACE` (one captured D2H copy of each QSA layer's selection per verify window; inert when
unset); real prompts of Basalt source files with code-reading questions; scenarios ~118K d8, ~118K native, ~248K d8, 6 x ~38.5K d8.

| scenario | cold share (W=4096) | cold blocks/round, B=4/16/64 | verify-row reuse (B=16) | LRU hit B=16, C=512/2048/8192 | MB/round all layers, B=16, C=0/2048/8192 |
|---|---:|---|---:|---|---|
| 118K d8 | 85% | 829 / 517 / 314 | 1.81 | 31 / 88 / 97% | 56.3 / 7.3 / 1.7 |
| 118K native | 87% | 450 / 294 / 190 | 1.00 | 68 / 93 / 97% | 32.0 / 2.3 / 0.9 |
| 248K d8 | 86% | 1,022 / 683 / 451 | 1.79 | 13 / 75 / 94% | 74.4 / 19.9 / 4.8 |
| 6 x 38.5K d8 | 40% | 218 / 116 / 57 | 1.33 | 61 / 95 / 95% | 12.7 / 0.6 / 0.6 |

About half of re-used cold blocks were used in the previous round. PCIe on esnixi (measured): 28.3 GB/s H2D bulk, 5.0 µs for a
synchronized 4 KiB copy, zero-copy gather 21–26 GB/s even at 768-byte blocks. Estimate: at 248K, a 2,048-block cache per layer
frees ~95% of that session's K/V body (~1.6 GB) for ~0.6 ms of critical-path fetch per ~11 ms round (5–6%); ~3% at 118K. Not
built because six 262K DFlash2 sessions now fit fully (§6), and `--kv-resident` streaming is not available with `--kv nvfp4`.
Reopen for >6 x 262K or ~1M context; the design the traces support is in `AS04_TIERED_KV.md`. Upstream's 32-agent budget was not
used as evidence.

## 8. Upstream delta (resolved 2026-12-09)

| PR | head | verdict |
|---|---|---|
| #1739 | `dce3ae66cebe62195fc006e04d51a362ecf7820e` | §3 |
| #2118 | `dbd4100bd94edfe28cb0a544dd8a7d0e51b44eb6` | inert: our DFlash2 graphs run `decode_mma_kernel<128,…,1>` with and without it (nsys node trace, 795 instances each); the warmup only affects HD=256 NTL=2. Not a reason to adopt anything |
| #2150 | `7c1e9c2222f23565a53ac89854a6ded84dd2052b` | the unlocked `from_` read does not exist in 0.7.2 |
| #2123 | `855d91bc508bad0393c278defc0ba8e4207afa06` | real defect (restore paths did not settle the commit a drafter leaves open). as-up1: greedy hashes equal c072w (10/10), throughput within noise, DFlash2 state probe passes. Adopt |
| #2138 | `ae8c25fdd7ba4f1d661f34cce8871b1c40269a7c` (merged) | §5 |
| #2141 | `803060cb5ca3f74790cf11cdfa18f42857d00a84` | §5 |
| #2139 | `09066e670804a89cb08f1ae8b59d37b746bac7dc` | §9 |

No multi-GPU-only fix was acquired.

## 9. Numerical reference (#2139)

The BF16 reference `jesdga/basalt-quality-v2/qwen4-35b-a3b/ref_qwen4_35b_assistant.safetensors` (sha256 `6ad492ae…3957`, matches the
PR) is stored read-only on esnixi with its corpus. Its checkpoint-index hash equals `Qwen/Qwen4-35B-A3B` main. Tokenizer
compatibility with our pack: 417/417 token streams equal the corpus, 482/482 non-assistant segments round-trip, special ids agree.
First score of our pack (suite estimator: top-256 + leftover KLD, assistant rows, 5,120 context, `--kv nvfp4 --spec 0`, 2,000
bootstrap): KLD 0.08462 ± 0.00431, median 0.000524, p99 1.362, top-1 92.98 ± 0.27%, PPL ratio 1.0620 ± 0.0033. FP32 and FP8
indexer rows are byte-identical at 5,120 cells, so this suite cannot rank indexer storage; it is a paired check for kernel and
numeric changes. Not comparable to #2139's table (different pack) or to the wikitext KLD gate (different estimator).

## 10. AS-05: permanent deployment (done)

- NixOS module `esnixi/foxfire.nix` (repo `nix-flakes-refactored`, committed locally: `ff5de83` module, `022b102` the import in
  `vllm-proxy.nix` together with the Inkling engine module it depends on, verified to evaluate on its own; other staged, unrelated
  changes in that repo were left untouched). Profiles: `c072w-d8` (default, production), `af-balanced` (arm F, production reserve,
  FP32 indexer), `af-maxcap` (arm F, FP8, 128 MiB reserve, 262,144 context: experimental maximum-capacity testing only until sustained
  allocation stability is established), `integrated-d8` (rollback). Select with `my.foxfire.profile`. Units `foxfire-qwen4` (engine, declarative
  profiles `c072w-d8` default and `integrated-d8` rollback, `conflicts=inkling2-rtx`), `foxfire-front` (compatibility proxy),
  `foxfire-telemetry`, `foxfire-gpuq` (queue runner). Inkling stays installed, not started at boot.
- Switched live at a job boundary (holding the GPU lock so no job was killed); survives reboot (boot default).
- The 120 s queue-empty watcher is gone: the runner starts the primary as soon as nothing is queued, Inkling is inactive and
  `/var/lib/foxfire/primary.disabled` is absent. Verified: primary active with an empty queue.
- Runner fix: a verdict file that is not exactly `pass` (including a crashed grader's empty file) now counts as unsuccessful.
- OmniRoute: 12 combos point at `vllm/qwen4-35b-a3b` (backup taken); the connection's model list holds `qwen4-35b-a3b` and the
  temporary alias `inkling-2-mini`. Smoke: both route and answer. The front returns the true id `qwen4-35b-a3b` for either name;
  OmniRoute echoes the requested name back for the alias, so alias callers see `inkling-2-mini` in its response (the combos use the
  true id).

## 11. AS-06: combined evaluation (complete, 2026-12-10)

All jobs from 20261210-001921 (corpus) and 20261210-002018 (`a06-eqstate`, `a06-cap`, `a06-qual`), every verdict `pass`. Engines and
hashes in §2 plus arm F `/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2`, sha256
`dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619` (as-hk + as04 + as03e + #2123; #2118 excluded as inert). The corpus
harness's production reserve is 1,024 MiB; E and Fmax override it. All arms DFlash2 depth 8 on the 185-task corpus, three repeats each,
run back to back the same night (tonight's control sits ~1% under OVERCLOCK's 1,563–1,569, so every arm is compared with tonight's A).

| arm | configuration | validated | tasks per GPU-hour r1 / r2 / r3 | committed tok/s | vs A (mean) |
|---|---|---:|---|---:|---:|
| A | c072w (deployed) | 147 | 1,549 / 1,549 / 1,547 | 211 | — |
| B | HAWKEYE FP8 + narrow verifier | 145 | 1,529 / 1,545 / 1,545 | 200–202 | −0.6% |
| D | AS-03 PAD+HALF | 147 | 1,550 / 1,547 / 1,532 | 209–211 | −0.4% (r1/r2 equal A, r3 low) |
| E700 | AS-04 switches, reserve 700 | 147 | 1,534 / 1,541 / 1,539 | 209–210 | −0.7% |
| E128 | AS-04 switches, reserve 128 | 147 | 1,544 / 1,538 / 1,535 | 209–211 | −0.6% |
| F balanced | B's engine stack + D + E + #2123, FP32 indexer, reserve 1,024 | 147 | 1,538 / 1,543 / 1,540 | 210 | −0.5% |
| F max | same, FP8 indexer, reserve 128 | 145 | 1,536 / 1,538 / 1,539 | 201 | −0.7% |

Committed outputs: every FP32 arm (D, E700, E128, F balanced) generates the same greedy hashes as A in all 10 spec_probe2 cells
(spec0 and dflash8, 5 kinds) and the same 147 validated task ids; the FP8 arms (B, F max) match on 2 of 5 kinds per mode and validate 145.
spec_probe2 throughput (mean of kinds, tok/s, c1 / c6): A spec0 257.6 / 522.3, dflash8 509.5 / 834.6; F balanced 267.8 / 534.4,
513.4 / 828.5; F max 269.2 / 532.7, 517.5 / 813.5; D 262.9 / 523.3, 511.2 / 835.0 — single-session and native gains of 1–4%, no
gain at six DFlash2 sessions.

Numerical fidelity (BF16 reference, suite estimator, assistant rows, 5,120 context): A, a repeat of A, D, E128, F balanced and F max all
give KLD 0.084618 ± 0.004313, top-1 92.98%, PPL ratio 1.06195, and their per-row files are byte-identical to A's. At this context the
reference cannot see the FP8 indexer (as in §9) and confirms that D, E and F leave the scored numerics unchanged.

Capacity (six sessions x 262,136 tokens, attempts repeated until all six are exact):

| configuration | exact attempt | decoding at once | min expert slots | pool waits | peak MiB |
|---|---|---:|---:|---:|---:|
| A, DFlash2 d8, reserve 1,024 | a2 | 6 | 8,625 (a1: 8,714) | 0 | 31,047 |
| F balanced, d8, reserve 1,024 | a1 | 6 | 8,937 | 0 | 31,173 |
| F max, d8, reserve 128 | a2 | 6 | **10,240** | 0 | 31,836 |
| F max, d4, reserve 128 | a1 | 6 | **10,240** | 0 | 31,754 |
| F max, native, reserve 128 | a2 | 6 | **10,240** | 0 | 31,110 |

State (DFlash2): isolation, cancellation and retrieval pass for A, F balanced and F max; parked reuse hits 14,796–14,797 cached tokens
on all three, and warm ≠ cold on all three including A (the known property, §3).

FP8 corpus cases (requested before any FP8 default): the "two lost" tasks are a net of 10 lost and 8 gained against FP32; hk FP8 and
INTEGRATED FP8 have identical per-task outcomes. Every loss is a long-context value-recall error (needle-32-001 passkey VQ69089 →
TQ68196; toolcall-128-017 DELETE → PUT; toolcall-32-098 prod → dev; toolcall-32-030 raven-9933 → raven-3201; toolcall-32-056 and -073
missed the note and answered in text), and FP32 makes the same kind of error on the 8 tasks FP8 gets right. 10 versus 8 discordant
tasks is not a significant difference, but the pattern is the one an indexer cut that drops a needle block produces. The root cause
(rounding, cutoff, accumulation, layout, lifecycle or prompt path) is assigned to LEVIATHAN LV-05.

**Decision.** No candidate justifies replacing c072w on the corpus: every arm is within −0.4% to −0.7% of A, with D's best repeats equal
to A. Production stays `c072w-d8`. F balanced is output-identical to A and gains capacity headroom (8,937 vs ~8,670 expert slots at six
262K DFlash2 sessions) at a ~0.5% corpus cost; F max is the only configuration that keeps all 10,240 experts at six 262K sessions, and
is selectable as the experimental `af-maxcap` profile only. FP8 is not recommended as a production default (above). The F engine stack is
the baseline for LEVIATHAN. Gate v1 and v2 remain FAIL.

## 12. Known gaps and caveats

- FP8 indexer: greedy divergence from FP32 and from INTEGRATED FP8 is unexplained beyond E4M3 rounding at selection ties; 2 fewer
  validated tasks than FP32 on the corpus, the same count as INTEGRATED FP8.
- AS-03: two nsys repeats and three throughput runs on one corpus; gains below ~1% at six sessions cannot be confirmed or excluded.
- AS-02: device-side stop state never exercised; no partial-graph-split comparison; stage 2 has no measurement.
- Tiered-KV traces: one corpus kind (source code); idealized per-layer LRU; K/V body bytes only.
- Capacity runs depend on retrying attempts because the serve layer's own stop tokens can end a session early.

## 13. Campaign status

AFTERSHOCK is closed. Deployed: `c072w-d8`, unchanged. Carried forward to LEVIATHAN as its baseline: the arm F stack (HAWKEYE port,
narrow verifier switch, AS-04 switches, AS-03 PAD+HALF, #2123). Preserved verdicts: gate v1 FAIL, gate v2 FAIL.
