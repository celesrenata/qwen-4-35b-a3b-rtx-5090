# LEVIATHAN ASCENDANT: final report

Constraint kept: PRESERVE THE MONSTER. 10,240 routed experts resident, NVFP4 main KV, DFlash2 and PROMPT_WHOLE in every profile; `crown-rc2-pf8192` and `crown-rc2-hc16x256k` stay installed, rooted and selectable; no push; no OVERCLOCK pack deleted; the Windows VM not touched; `patches/upstream-nvfp4-attn/` not integrated and not published.

## Outcome

1. **F8-D is the deployed default** (FP8 indexer, 4096-cell selection budget, 6 × 149,504). It validated 148 / 185 in three runs against RC2's 147, at 1,628 validated tasks/GPU-h (1.029×), with native single-stream 1.004× and speculative aggregate 0.97 to 1.006× of matched RC2. Layer 5 dev and the frozen final split are equal to RC2.
2. **Ring depth 33 removes the F8-H loans in the corpus.** `BASALT_QWEN4_OWN_MIN_RING=1` took F8-H from 145 lending reads in 185 to 0, bit-identical on every comparison made, 1,451 to 1,456 tasks/GPU-h (+4 % on F8-H, +10 % on FP32 H).
3. **F8-20 (20 × 262,144 = 5.24M tokens) is qualified for selection**, with loans persisting and 1,335 tasks/GPU-h.
4. **F8-12M (12 × 1,048,576 = 12.58M tokens) is demonstrated, and its retrieval, isolation, cancellation and prefix checks ran.** One request was stopped by the engine's RAM guard, so it is not called fully qualified.
5. **The 128K E4 bucket loss is documented and not resolved.** The same eight discordant slots appear in both FP8 runs (they share numerics); the evidence does not establish a mechanism.

## Comparative table

Sources are named in the notes. A dash means not measured in this campaign. Accuracy is validated tasks of the 185-task corpus (median of runs). Jobs/GPU-h is validated tasks per GPU-hour on that corpus.

| Configuration | Accuracy | Jobs/GPU-h | Native tok/s | Spec tok/s (single) | C6 tok/s | Prefill tok/s (32K) | Context | Sessions | Experts | Retrieval (E4 / occupied) | Status |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| Inkling (reference, `docs/crown/DIRECTIVE.md`) | n/a (other model) | 421 | 412 (recorded, coding decode) | – | 629 (recorded, 6-stream) | – | – | – | – | – | installed, not started at boot |
| RC2 `crown-rc2-pf8192` | 147 | 1,583 (matched 1,596 / 1,576) | 333.3 | 715.7 | 1,297.0 | 37.8 to 38.4K | 149,504 | 6 | 10,240 | E4 708/720 (R0 arm) | rollback, rooted |
| FP32 H `crown-rc2-hc16x256k` | 147 | 1,320 | – | 705.2 | 1,301.6 | 32.6K | 262,144 | 16 | 10,240 | E4 706/720; 45 / 48 occupied (16 × 250K) | rollback, rooted |
| **F8-D** `f8d-pf8192` | **148** | **1,628** | 334.7 | 705.1 | 1,305.3 | 37.7 to 38.1K | 149,504 | 6 | 10,240 | E4 703/720; 128K bucket 261/270 | **deployed, qualified** |
| F8-H `f8h-hc16x256k` (ring) | 148 | 1,451 to 1,456 | – | 687.5 | 1,271.1 | 35.6 to 36.4K | 262,144 | 16 | 10,240 | E4 704/720 (same numerics, plain fp8h); 4,194,176 tokens held | qualified, selectable |
| F8-H without ring | 148 | 1,389 to 1,395 | – | 704.3 | 1,293.3 | 32.1 to 32.5K | 262,144 | 16 | 10,240 | E4 704/720 | superseded by ring |
| F8-20 `f8-20x256k` | 148 | 1,335 | – | 696.9 | 1,255.4 | 31.9 to 32.3K | 262,144 | 20 | 10,240 | 56/60 occupied (45/48 = FP32 H on the same 16 prompts); 5,242,720 tokens held | qualified for selection (limits) |
| F8-12M `f8-12x1m` | – | – | – | – (12-way aggregate 634.5) | – | – | 1,048,576 | 12 | 10,240 | 30/36 at 1.0M, 10/12 at 513K; 12,582,816 tokens held | demonstrated, selectable, not fully qualified |

Notes: RC2 and F8-D streaming numbers are matched, back to back (`stream_Rp2.json`, `stream_F8D.json`, `stream_native_*.json`). F8-H, ring and F8-20 stream numbers come from one probe each. Aggregates at C4 and C6 fluctuate by several percent between single short probes (native C4 0.944×, C6 1.087× for the same pair), so differences below about 3 % are within noise. The Inkling numbers are recorded references from earlier campaigns, not re-measured; the Qwen4 and Inkling rows are not on one matched request set.

## Capacity: demonstrated, qualified, deployed

| Level | Configuration |
|---|---|
| Demonstrated | F8-H 4,194,176 tokens; F8-20 5,242,720 tokens (20 decoding at once, 1,482.6 tok/s); F8-12M 12,582,816 tokens (12 decoding at once, 634.5 tok/s) |
| Qualified | F8-D (default), F8-H, F8-20 (with limits) |
| Deployed (active) | F8-D, 6 × 149,504 = 897,024 tokens. The others are installed and selectable. |
| Not feasible without cutting resident experts | 24 × 256K (9,643 slots), 32 × 256K (7,572), mixed 16 × 256K + 4 × 1M (9,944) |

## Loans: partial against complete elimination

* F8-H without ring: **partial**. 145 of 185 corpus reads still lend (about 50 MiB short); 40 keep their buffers. Empty-server cold 32K read: complete (zero expert-sized copies).
* F8-H with ring 33: **complete in the corpus** (0 lends in two runs of 185 reads). Not shown for every mix.
* F8-20: **not eliminated** (185 of 185 reads lend, 1.66 GiB free against 1.12 GiB floor plus 1.51 to 1.62 GiB needed).
* F8-12M: not eliminated (31 of 31 lend).

## Measured memory recovery and transfer reduction

From `MEMORY_ECONOMICS.md` (engine ledger and `nvidia-smi`; not theoretical figures):

* Default 6 × 149,504: elastic KV 5.75 to 4.97 GiB (−0.78 GiB), expert slots displaced at full occupancy 3,492 to 3,015 (−477), pinned host complement 7.99 to 7.20 GiB, free after load 10,062 to 10,040 MiB (verify buffers +24.5 MiB, workspace +22 MiB: the doubled budget costs a little of the gain).
* H: ledger workspace 11,485 to 7,739 MiB (−3,746), hot KV 1,800 to 3,600 MiB (+1,800), free after load 1,644 to 3,590 MiB (+1,946 net, 51 % of gross), peak 31,400 to 31,058 MiB.
* Ring 33: free after load unchanged (3,591 MiB); per-read buffers 1.91 to 1.54 GiB.
* Transfer: cold 32K prompt on an empty server, 6,145 copies and 10.9 GB (FP32 H) against 80 copies and 550 MB (F8-H).

## GPU expenditure

Runner log since the campaign start (2026-12-13 22:59): 50 jobs, **3.86 GPU-h** against the owner's roughly 4.2 h. By group: Phase I (F8-D corpus, stream, D3/D4) 0.77 h; F8-H memory, corpus, E4, capacity and frontier 1.32 h; F8-H cap 0.12 h; ring-depth 0.30 h; occupied-context probes, F8-20 corpus and controls 1.18 h; native stream and Layer 5 0.15 h. The two-hour extension was not used. About 10 minutes of the occupied-context probes went to three probe-design defects (small-context length overrun in the smoke job, prompt length calibrated on one seed, and a warm-prefix phase that reused evicted prompts); all are fixed in `conc_probe.py`, and the affected results were rerun and are the ones reported.

## Identities

| Item | Identity |
|---|---|
| rc2 engine | `/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2`, `549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec` |
| fp8b (F8-D) | `/nix/store/7rza1raywz8fccisvpj7zhbjw4anjdc9-basalt-qwen4-phx-fp8b-0.7.2`, `db185cb2f09a17d3cdc45befe45ae974f2fd5bdcbed456661b7100a5c9d02d37`, patch `patches/phoenix/fp8-budget` |
| fp8h (F8-H, F8-20, F8-12M) | `/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2`, `14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b` |
| pack R0M-KV | `Qwen4-35B-A3B-NVFP4.basalt` `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` |
| NixOS generation | `/nix/store/jig42rypf3f4njxrhm434flrdb16jcv9-nixos-system-esnixi-27.05.20261201.c555305`; esnixi flake commit `7c47db8` |
| Layer 5 final manifest | `7e39e71f1ff56c435ca5934dc7a864e2e9a5bb19692ea75c69cca5e87d5bb468` |

## Rollback

`my.foxfire.profile = "crown-rc2-pf8192"` (FP32 default) or `"crown-rc2-hc16x256k"` (FP32 Profile H), then `switch_at_boundary.sh` on the rebuilt generation; or `nixos-rebuild switch --rollback` to the generation before `jig42rypf…`. Both rc2 engines are rooted.

## Accepted retrieval trade-offs

E4 703/720 (screen) and 704/720 (F8-H) against FP32 706 to 708, accepted by the owner; not claimed equivalent. The 128K bucket (261/270 against 267; seven slots lost, one gained; one-sided McNemar p = 0.035 uncorrected, about 0.105 for three buckets, 0.25 pooled) is carried as residual risk with decoy-type misses, no mechanism established (`RETRIEVAL_AND_CORRECTNESS.md`).

## Measurements not performed

* FP8 vs FP32 comparator at 512K and 1M, and FP8 vs FP32 occupied-context retrieval at 12 sessions.
* E4, D3 and D4 on the exact F8-20 and F8-12M flags (numerics are those of F8-H); a 12M corpus run.
* Native single-stream decode for F8-H, F8-20 and F8-12M; per-phase memory time series.
* NixOS selection and boot of the three high-capacity profiles; OmniRoute with any of them active.
* A repeat of the 12M probe, so the RAM-guard stop is not characterised (frequency, or whether a smaller pool or load avoids it).
* A forced restore-from-RAM prefix test; cancellation of requests during decode (only mid-prefill was tested).
* F8-24, F8-32, F8-36 and the mixed profile on the GPU (infeasible by accounting; not retried).
* Full-length Layer 5 beyond the 13 dev and 27 final tasks the suite has.
