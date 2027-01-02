# STARFIRE S0.31 on esnixi, 29 December 2026

## Scope and build

Start from ../S0.14/base and apply foxfire-s031.patch with patch -p1 to a separate copy at /tmp/sf31-celes/engine. port.py constructs the same changes there, and export.py regenerates the patch. Use compile.sh from the parent of engine in the pure nix-shell for the stock binary derivation in binaries.txt, then build moe_ffn_parity with ninja -C obj. Target SM120. The installed binary is the control. Neither S0.29 nor S0.30 patches are layered into this experiment.

## Selection

Under the GPU lock, with FOXFIRE stopped, the launcher passed an open read-only descriptor 8 for the same NVFP4 model to all cases. The case files (.args, .env, .info, .load, .log, .jsonl) preserve raw settings, admission checks, ready time, engine trace and generated token IDs. Use fresh case labels for new runs. The harness uses /proc/self/fd/8 via a symlink. The pilot traces two 4K rotations at four concurrency levels. rank.py freezes row-count frequencies by descending count with smaller row counts first on ties. The fixed four-row policy consists of the following.

- Allocate DFlash2 lane 1 at startup using the engine's existing non-VMM mode. This avoids allocation during prompt admission. It does not guarantee enough free device memory for all other allocations.
- Warm the measured bucket list in heat4.txt subject to free-space and count guards. Groups up through 16 rows are exact. Larger groups round down to multiples of four using the server's existing draft trimming logic. This retains at least one row per slot and leaves prompt rows alone. CUDA graphs are reused only for the exact resulting row count and matching doorbell mode.
- Use recency with a bounded decaying frequency bonus for any eviction. No artificial shape cap in the selected policy. Dynamic prompt reclaim applies only to VMM arms. The experimental router packing path is disabled in the selected arm.

The screen compares three descending sweeps at 1024 input tokens, changing the prompt rotation each time. The initial sweep is cold. See summary.py and screen.txt. The selected combination is separately checked for exact token equality in qualifying. The standalone arithmetic fixture tests generic FFN operations. It does not validate the entire routing path. The pilot logged pack dispatch during capture, and fused was screened end to end. The supervisor tested the 48-shape cap under forced eviction. No deliberate system-wide GPU memory exhaustion was attempted.

## Primary comparison

Run bash campaign.sh baseline stock cold and bash campaign.sh final in sequence under the maintenance launcher. The latter runs qualifying then candidate. Both matrix arms begin at 262144 tokens per stream on a fresh process without a warmup request. They descend by input size and concurrency in identical order. The first request includes any remaining on-demand captures. Shorter contexts have progressively more cached graphs. This design measures a cold largest cell and a warmed remainder, not an independent cold launch for every cell.

Each arm measures 42 waves, 217 output sequences and 15,903,744 cold input tokens. The synthetic prompt ladder and slot digits match S0.30. Greedy DFlash2 width 8, all 10240 experts, 16 slots, FP8 indexer, NVFP4 KV, effective 40960 resident cells, host pool budget 48 GiB, prefill 4096. No prompt reuse. The temporary context limit of 263168 fits true 262144-token inputs plus generation and guards. Production has 262144 total context.

Throughput pools tokens emitted after the final admission over time from final admission to last token, including early-stop tails. Single-stream cells pool three tasks. Concurrent cells have one wave per arm and include mixed tasks. Submission-to-final-completion wall time includes serial prefill and excludes process startup. Timings are descriptive, subject to clock, temperature and shared desktop variation. Token equality is a regression check on these greedy tasks, not a general accuracy guarantee.

Run python3 -B check.py baseline candidate and python3 -B captures.py baseline candidate. captures.csv excludes prewarmed batch shapes but includes other verifier captures within the wave. The first-wave post-admission batch count in the report measures only batch captures after the last admission. Run bash campaign.sh validate for A-B-B-A identical-prompt first and warmed 16-stream runs followed by a candidate-only 8192-prefill pressure replay. replay.py checks these raw logs. The stock and candidate in the replay are the same as in the matrix.

After the candidate pressure test, a matched stock control ran with PF=8192 bash campaign.sh pressurestock stock pressure. Use pressurecheck.py for same-prefill parity. repeat.txt contains the cross-prefill comparison against the main 4096 baseline and pressure.txt adds the matched controls.
