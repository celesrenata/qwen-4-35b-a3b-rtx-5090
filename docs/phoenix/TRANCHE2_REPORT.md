# PHOENIX tranche II report: PRECISION WITHOUT PENALTY

Date 2026-12-13. Directive: `TRANCHE2_DIRECTIVE.md` and its targeted upstream intelligence addendum, under "PRESERVE THE MONSTER". All runs on esnixi's RTX 5090 through gpuq, R0M-KV pack (`713ac2fb…`) unless stated, production line `--max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --vram-reserve-mib 1024 --drafter dflash2 --prefill 8192`, `BASALT_QWEN4_PROMPT_WHOLE=1`. Matched reference: Rp, the deployed `crown-rc2-pf8192` (147 validated tasks in 4 of 4 runs, 1,582.6 tasks/GPU-h, stream single 703.5, aggregate 820 / 1,171 / 1,287).

## Outcome

**No candidate qualified. The default stays `crown-rc2-pf8192`; profile H stays qualified and selectable, not default.** Nothing was installed. The production service is running the rc2 engine on R0M-KV.

| Candidate | Validated tasks (3 runs) | Tasks/GPU-h vs Rp | Stream single / agg 2-4-6 vs Rp | Other | Verdict |
|---|---|---|---|---|---|
| QSA restoration (40 QSA projections Q8_0 from BF16, rest int8) | 151, 151, 151 | 0.971 x | 0.980 / 0.983, 0.911, 0.940 | E4 699/720 (floor 706); Tier 1 dKLD -1.1 % (CI includes 0); D3 pass; D4 no new failure | not qualified |
| U+W−r (main + PROMPT_WHOLE − `80b9e531f`) | 144, 144 (r3 cancelled) | not computed | not run | revert is a no-op with all experts resident | rejected |
| U+W+a (main + PROMPT_WHOLE, NVFP4 decode attention back on the scalar kernel) | 147, 147, 147 (Rp's exact task set and token count) | 1.011 x | 1.048 / 1.057, 1.023, 1.041 | bitwise equal to rc2 on the A/B set | rule for the port not met (needs > 1.02 x) |

## Findings by directive section

**§1 Provenance.** Every run records engine path and sha256, pack sha256, command line, environment (`env.txt`), PROMPT_WHOLE, concurrency, context, drafter banner and 1 s telemetry; jobs fail closed on hash mismatch, and probe modes must show `loaded`. Throttle reasons stayed at 0x4/0x400 throughout.

**§2 P0 selective QSA restoration: closed.** Engine `basalt-phx-qsar` (rc2 + `patches/phoenix/qsa-restore`) picks native Q8_0 or int8 per QSA layer and is bitwise identical to rc2 on an int8 pack (control 6/6). Pack writer `tools/phoenix/qsa_restore_pack.py` keeps every other section byte-for-byte; +290 MB on disk, +22 MiB VRAM. The candidate gains 4 corpus tasks (not significant, p = 0.56) but generates 32 % more tokens (three tool tasks reason for about 9,300 tokens), loses 2.3 points of DFlash2 acceptance, falls to 699/720 on E4, and its prompt path costs +3.7 % kernel time (the Q8_0 GEMMs are about 1.7 x slower than the int8 per-row GEMMs they replace). The losses are mostly behavioural, so a cheaper subfamily was not tried. Details: `QSA_RESTORE.md`.

**§3 P0 upstream attribution: localized.** Fp (0.7.2 + PROMPT_WHOLE) already validated Rp's 147, so the 3-task gap is upstream, not local. A first-parent bisection with a six-request bitwise A/B found the single change: **`631600e40` (NVFP4 verify and batch windows on the tensor-core attention)**. With that kernel dispatch sent back to `attn_chunk_v2<6>`, main reproduces RC2 bit for bit on the A/B set and on the corpus (147 x3, identical token counts). Upstream main without it is 1.1 % more productive on the corpus and about 4 to 6 % faster in decode. That is below the pre-registered 1.02 x bar for the subsystem port, which would have to re-land the conflicting CROWN elastic memory and prefix reuse, the BASIN bypass and the AS-04 gates. The port was not started. The 146 threshold was not changed. The eight named commits are all already in rc2. Details: `UPSTREAM_BASELINE.md`.

**§4 QSA batch invariance (from tranche II workstream C).** The prompt result depends on chunk length through the routed-expert path chosen by rows per chunk (MMQ below 1,024, `compute_fp4` up to `stream_all_min`, fused flat NVFP4 above), and `stream_all_min` is re-timed from H2D bandwidth at each start unless `--reproducible`. The GEMMs are not the cause. The correction is not bounded, so the item stays open. Details: `QSA_PARTITION_ANALYSIS.md`.

**§5 Profile H prefill: localized, no flag fix.** H's 16 sessions hold 7.3 GiB of VRAM, so the 2.02 GiB prompt buffers do not fit. The prompt path then borrows 1,229 expert-cache slots and re-streams those experts from pinned RAM for every chunk: 6,145 copies, 10.9 GB H2D, for a 32K prompt. Chunk size and `--kv-resident` do not change it. Recovering it needs either fewer slots, which is forbidden, or engine work on the 1.12 GiB safety margin or the buffer sizing. Details: `CAPACITY_PROFILE.md`.

**§6.** FP8 indexer and K8V5 stay closed.

**§7 Layer 5 suite: built and frozen.** `tools/phoenix/layer5/` has 13 development and 27 final tasks covering all eight families. Every task is verified to fail before its reference fix and pass after. The final split is frozen with a 263-file sha256 manifest. The suite runs under `unshare -rn` on esnixi. A development run on rc2 scored 12/13 first-attempt with 0 fabricated executions, so the harness works. The final split was not used, because no accuracy claim reached the finalist stage. Details: `LAYER5_SUITE.md`.

**§8 OmniRoute: done and validated.** `maxConcurrent` 6 and `context_length` 148,992 for `vllm/qwen4-35b-a3b` and `vllm/inkling-2-mini`. A 148,330-token prompt was served through OmniRoute. A 153,654-token prompt got a clear 400. Six simultaneous requests all returned 200 with overlapping intervals. OmniRoute caches identical request bodies, so the validator puts a nonce in every request (`tools/phoenix/omniroute_validate.py`, `results/phoenix/II/omniroute_validation.json`). Profile H is not advertised.

**Addendum.** #1108 is already in rc2 and covers only FP16/BF16, which the INT8 projections never take. Q8_0 INT8 tensor-core prefill was measured in the QSA candidate (slower than int8 per-row). The mixed native-dense/INT8-indexer plane init path was audited and no uninitialized read was found. `dense_tc`/`dense_tc_pair` were not evaluated, because no candidate reached the stage where they would matter. libosmos was used as a reference only.

## GPU time
29 gpuq jobs since 16:30 used 2.3 GPU-h. With the earlier tranche II jobs the total is at most 2.6 h, so about 5.5 to 5.8 h of the 8.06 h remain. No time was spent just because budget was left.

## Recommendations (owner decisions)
1. The upstream port now has a known cost and value: upstream gives about 1 % corpus productivity and 4 to 6 % decode, provided `631600e40`'s attention change is kept off or made accurate. A port is worth it only together with something else that upstream offers, or if that kernel's accuracy loss can be fixed. Its FP16-tile P·V path is the first place to look. Reporting the accuracy delta upstream is cheap.
2. H's prefill loss needs engine work on prompt-buffer sizing, not configuration.
3. Housekeeping still pending: the two OVERCLOCK packs (75 GB) await deletion approval. The Windows VM should be checked after its next restart.
