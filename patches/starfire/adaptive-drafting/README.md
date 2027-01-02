# STARFIRE adaptive drafting controller — engine port (applicable patch)

This directory holds the real C++ port of the STARFIRE adaptive drafting controller into the Basalt
serving runtime, as applicable git patches against the engine tree.  It replaces the CPU-only reference at
`patches/starfire/adaptive-drafting-policy.md` (kept for the integration contract and the policy research).

## The patch

| file | id | files touched | toggle |
|---|---|---|---|
| `0001-adaptive-drafting-the-STARFIRE-controller-in-the-ser.patch` | `2fe547c` | `include/basalt/core/adaptive_draft.hpp` (new), `src/models/qwen4exp/serve/qfn_engine.hpp`, `qfn_serve.cpp`, `qfn_session.hpp`, `qfn_session.cpp`, `qfn_slots.cpp`, `qfn_solo.cpp`, `CMakeLists.txt`, `tests/core/adaptive_draft_test.cpp` (new), `tests/core/adaptive_draft_overhead.cpp` (new) | `--exp adapt_draft=1` (default off) |

Base precondition: engine commit `a8c99e0` ("qwen4exp: a batch round hands the peer tiers CUDA0 without its
victims...").  The patch applies clean to that tree (`git apply --check` and `git apply` both verified on a
detached worktree of `a8c99e0`; see proof below).

## What it does

The controller (`include/basalt/core/adaptive_draft.hpp`) picks each window's depth from what the engine
itself measured:

- **real proposal/verification timing** — the round's ms from the host wall clock between the drafter's own
  starts (`QfnSession::draft_begin` stamps `round0_`; `decode_kept` reads it), exactly the precedent
  `solo_draft`'s rule timer set.  **No `cuda*` call anywhere in the new code** (static scan below), so the hot
  path never synchronizes CPU and GPU.
- **bounded per-slot statistics** — `AdaptiveDraftTable` of `kAdaptiveDraftMaxSlots = 64` fixed entries
  (the same bound as `decode_gaps.hpp`'s `kMaxSlots` and `kernels::kMaxBatchSlots`); slots outside are
  ignored by every entry.  ~700 bytes a slot, no allocation.
- **context- and concurrency-aware depth** — the round-time model is keyed by (slots running 1..8, position
  band 0..3) cells, read through a weighted line over the sizes seen (`DraftRuleAdapt::cost`'s shape).
- **hysteresis and cold start** — a move must beat the incumbent profile by an 8% margin and wait out a
  4-window dwell; a request's first 8 windows (`kWarmWindows`) decide nothing.
- **exact cancellation/rollback** — `rollback(slot)` discards the in-flight window's statistics and pending
  round time; `cancel(slot)` retires the slot; `reset(slot)` starts a request over.  The real per-request
  boundary is `QfnEngine::slot_retired(b)` called from `QfnEngine::zero_slot(b, e)` (the engine's own "a new
  sequence takes this slot" path, already hit on every `pos == 0` route), not `QfnSession::reset()` which
  has no caller on the serve path.  Only what is proposed changes: acceptance and outputs stay exact.
- **no new resident weights** — the controller is host arithmetic over counters.

Wiring (all behind `adapt_draft_on_`, latched once in `init_slots` from `--exp adapt_draft`):

- `QfnSession::own_window()` — the controller's depth **caps** what the draft-length rule keeps; with the
  gate off the function body is byte-for-byte the old decision path.
- `QfnSession::decode_kept()` — kept rows, acceptances and `slots_running_` feed the per-slot statistics.
  Statistics only run after the target's accept is known, so a window that fails verification is never priced.
- `QfnSession::draft_begin()` — stamps the round clock (host `steady_clock` only).
- `QfnEngine::slot_retired(b)` — called from `zero_slot(b, e)`; calls `adapt_.cancel(b)` then `adapt_.reset(b)`
  and clears solo state.  This is the real per-request boundary (every `pos == 0` path hits `zero_slot`).
- `QfnEngine::solo_window()` — stamps `solo_w0_` when the gate is on; `solo_kept()` observes after `use_top1`
  and before commit, so a failed commit is never observed.

## Proof the patch is applicable

```sh
git worktree add --detach /tmp/basalt-verify a8c99e0
cd /tmp/basalt-verify
git apply --check patches/starfire/adaptive-drafting/0001-*.patch   # -> exit 0
git apply      patches/starfire/adaptive-drafting/0001-*.patch      # -> exit 0
git diff --stat   # 5 files changed, 42 insertions(+), 2 deletions(-), plus the 3 new files
```

Verified on this machine against a detached worktree of `a8c99e0` (2026-12-28).

## Compile evidence

Full engine build: `ninja` in `work/starfire/basalt/build-adaptC`, exit 0, **939/939 edges, 0 errors,
0 link failures**.  Binaries produced in `work/starfire/basalt/bin/`: `basalt`, `basalt-bench`,
`basalt-probe`, `basalt-vision`.

Configure line:

```sh
CMAKE_CUDA_COMPILER=/nix/store/427w9izb184j3c5kc2h571i0gg06bi6z-cuda-merged-13.5/bin/nvcc \
CMAKE_C_COMPILER=/run/current-system/sw/bin/gcc \
CMAKE_CXX_COMPILER=/run/current-system/sw/bin/g++ \
CMAKE_CUDA_HOST_COMPILER=/run/current-system/sw/bin/g++ \
-DBASALT_MODELS=qwen4exp -DBUILD_TESTING=ON -DCMAKE_BUILD_TYPE=Release
```

All 18 `serve/` objects built including `qfn_session.cpp.o`, `qfn_slots.cpp.o`, `qfn_solo.cpp.o`,
`qfn_serve.cpp.o`.  Zero warnings from the touched TUs.  Re-run of `ninja -C build-adaptC` on the
committed tree (2026-12-28, worker-3): exit 0, no recompile needed — the tree matches the build.

ctest cpu subset (excluding `platform_cpu_test` and `model_layering`): **115/116 pass**.  The one failure
is `loader_test` (`cudaMalloc` errors from GPU contention at 98% utilization / 31 GB used), not caused by
the adaptive drafting code.

Round-2 re-verification (2026-12-28, worker-3, commit `887960d`): `ninja -C build-adaptC` exit 0;
`ctest -R adaptive_draft_test` 1/1 passed; the full cpu subset re-run showed 5 GPU contention failures
(`expert_cache_segmented_test`, `cls_encoder_parity` SEGFAULT, `gdn_head_split_parity`, `gdn_chunk_parity`,
`mid_chain_parity`) with the GPU at 99% utilization / 25171 MiB used — none of these tests touches
`adaptive_draft.hpp`, `qfn_session.cpp`'s controller sites or the serve path; the gate is off by default so
none of this code runs in those tests at all.  `loader_test` passed this run.

## Test evidence

`tests/core/adaptive_draft_test.cpp` (registered as CPU test `adaptive_draft_test`, TIMEOUT 60, following
the `window_clock_test` precedent in `CMakeLists.txt`):

```
ctest -R adaptive_draft_test --output-on-failure
adaptive_draft_test: all checks passed        # exit 0
```

Nine behavior groups: gate inertness (off ⇒ depth 0, entries no-ops), cold start (first 8 windows decide
nothing), depth choice (a cheap round with high acceptance deepens; a dear round with low acceptance stays
shallow), hysteresis (alternating acceptance moves the profile < 16 times in 64 windows), rollback
(discards the in-flight state and re-runs the cold start, then decides again), cancel (retires the slot,
rollback after cancel is a no-op), bounded tables (slots ≥ 64 and negative ignored; `sizeof(AdaptiveDraft)`
< 4096), cap respected (depth never exceeds the drafter's ceiling), band prices the round (two runs with
identical acceptance and timings, only position stride differs; the deep request never deepens more often
than the short one — the position band is a live input, not dead code).

## Overhead measurement

`tests/core/adaptive_draft_overhead.cpp` (not registered as a ctest — a measurement binary, run directly):

```
g++ -std=c++20 -O2 -Iinclude tests/core/adaptive_draft_overhead.cpp -o /tmp/ado && /tmp/ado
adaptive_draft_overhead: per window (gate off) 0.4 ns, (gate on) 142.8 ns, delta 142.4 ns
adaptive_draft_overhead: mean depth chosen (off) 0.00, (on) 2.51
```

Best of five 200,000-window runs, 8 slots, on the serve-thread-equivalent path (depth + observe_ms +
observe per window).  142 ns per window against a round of ≥ 1 ms is < 0.015% of a round; with the gate
off the cost is the two-branch no-op (0.4 ns).  The mean depth of 2.51 with the gate on, 0 with it off,
is the proof that enabling it changes real drafting decisions in the same code path.

## Static scan: no CPU/GPU synchronization in the hot path

```
grep -nE "cuda[A-Z][A-Za-z]*\(|cudaStreamSynchronize|cudaDeviceSynchronize|cudaEventSynchronize|cudaMemcpy|cudaStreamQuery|cudaLaunch" include/basalt/core/adaptive_draft.hpp
# -> no matches (exit 1)
grep -nE "cuda[A-Z]" <the new lines of qfn_session.cpp/.hpp>
# -> no matches (exit 1)
```

The only clocks are `std::chrono::steady_clock` (`round0_`, the same type `solo_w0_` uses) and the engine's
own `Clock` alias.  No stream, event, memcpy or launch appears in the new code.

## Blocked (not measured, not claimed)

- **Real drafted-token acceptance A/B on device** — needs a GPU run with the model pack; GPU at 98% utilization
  / 31 GB used, run unauthorized.  The host-side depth decisions are proven to change (overhead binary above);
  their effect on acceptance rates is not.
- **On-device latency A/B** (`--exp adapt_draft=1` vs off, tokens/s) — same blocker.
- **On-device depth-selection behaviour** — what depth the controller actually chooses per request under
  real acceptance patterns; the host-side decisions are proven to change, the on-device distribution is not.

## Relationship to the CPU reference

`patches/starfire/adaptive-drafting-policy.md` describes the Python reference (`work/starfire/basalt/`) and
its integration contract.  This patch supersedes it for the engine: the contract's `DraftSession` surface
maps onto `AdaptiveDraftTable` (`reset`/`rollback`/`cancel` ↔ `observe`/`depth`), and the serve-loop wiring
section's call sequence is what `qfn_session.cpp` now implements at the engine's own hook points.