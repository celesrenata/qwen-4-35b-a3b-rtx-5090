# Profile H recovery with FP8 (16 × 262,144)

Profile H is 16 sessions of 262,144 tokens (4,194,304 logical tokens), `--kv-resident 40960`, prefill chunk 8192, all 10,240 routed experts resident.

## 1. What FP8 alone recovers (engine `basalt-phx-fp8h` without the ring knob, same numerics as fp8b)

Memory (measured from the engine's own ledger and `nvidia-smi`, `MEMORY_ECONOMICS.md`):

| Quantity | FP32 H | F8-H |
|---|---|---|
| Ledger workspace | 11,485 MiB | 7,739 MiB (−3,746) |
| Hot KV (40,960 cells per layer) | 1,800 MiB | 3,600 MiB (+1,800) |
| Free VRAM after load | 1,644 MiB | 3,590 MiB (+1,946, about 51 % of the gross workspace change) |
| Peak VRAM | 31,400 MiB | 31,058 MiB |

Expert-cache loans (a prompt read that cannot hold its own buffers lends cache slots):

* Empty server, cold 32K prompt (nsys): the read kept its own buffers. 80 host-to-device copies, 550 MB, **zero expert-sized copies** (FP32 H: 6,145 copies, 10.9 GB).
* Corpus (185 tasks): **145 of 185 reads still lent** (`chunk 7168: buffers need 1.87 GiB, 2.94 GiB is free, floor 1.12 GiB`, about 50 MiB short). 40 reads kept their buffers. This is partial recovery.
* Occupied capacity reads (238K-token prompts at 4,194,176 tokens held): kept their buffers (2.02 GiB with about 3.5 GiB free).

Throughput: corpus 148 validated ×3, wall 383.5, 381.8, 382.4 s, about 1,392 validated tasks/GPU-h against FP32 H 1,320 (+5.5 %). Prefill 32.1 to 32.5K tok/s at 32K and 100K (FP32 H: 32.6K).

## 2. Ring depth 33 (`BASALT_QWEN4_OWN_MIN_RING=1`, engine `basalt-phx-fp8h`)

The knob lowers the depth of the prompt-path buffer ring from 256 to 33. The prefill chunk stays 8192. It was tested against the plain F8-H controls above and not tuned.

| Question | Result |
|---|---|
| Removes the ~50 MiB deficit | Yes. Read buffers shrink from 1.91 to 1.54 GiB on the same boot (engine line `a read keeps its buffers in X GiB`). Free VRAM after load is unchanged at 3,591 MiB, so the recovery is a smaller per-read requirement, not more free memory. |
| Eliminates loans under the corpus | **Yes: 0 lends, 185 keeps in run 1 and 185 keeps in run 2** (corpus windows filtered from the engine log by job start and end time). Buffers 1.43 to 1.66 GiB. Plain F8-H: 145 lends. |
| Preserves numerics | Yes at the level measured. A/B ring off vs on, six requests including two 29K-token recalls: **6 of 6 replies identical**. The 15 single-stream outputs of the stream probe have identical hashes to F8-H. Corpus validation is task for task identical to F8-H (148 / 148, same task set). |
| Throughput | Corpus wall 366.0 and 367.3 s: **1,456 and 1,451 validated tasks/GPU-h**, 4.1 % faster than plain F8-H, 10 % above FP32 H. Prefill at 32K: 35.6 to 36.4K tok/s (+11 % over F8-H); at 100K: 34.2K (+6 %). Decode is lower: single stream 687.5 vs 704.3 tok/s (−2.4 %), aggregate C2 / C4 / C6 779.4 / 1,123.0 / 1,271.1 vs 787.2 / 1,143.2 / 1,293.3 (−1.0 % to −1.8 %). |
| Full expert residency | Yes: the capacity probes below ran with 10,240 experts. |
| Occupied-context capacity | Preserved: the 20-session and 12-session probes ran with the knob and held 10,240 experts (`CAPACITY_FRONTIER.md`). Loans are **not** eliminated there: at 20 sessions 185 of 185 corpus reads lend (1,892 MiB free after load), at 12 × 1M 31 of 31. The elimination holds for 16 sessions in the corpus mix. |

Timing caveat: an analysis script of mine ran on esnixi for a few minutes during the end of ring-c1 and the start of ring-c2. The two wall times agree to 1.3 s, and the lend counts do not depend on timing, so the conclusions stand, but those two timings are not a clean control.

## 3. Verdict

F8-H with the ring knob (`fp8h` engine, `BASALT_QWEN4_OWN_MIN_RING=1`) is the high-capacity candidate. Loans are **eliminated in the corpus workload** and not shown to be eliminated at every state: the occupied-capacity runs with the ring (next documents) say what happens as sessions fill. The result is complete elimination for the corpus mix and for the empty and the occupied reads that were measured. It is not shown for all reads in all session mixes.

The 128K retrieval watch item and the 703/704 E4 apply unchanged, as the numerics are those of fp8b.
