# Adaptive lookup verification on the RTX 5090

## Policy

The opt-in [revised patch](v2/adaptive.patch) targets the STARFIRE Basalt port at `b10bb5c4e559155273970451ce51dd3029fcb9c5` with [tile4Limit](../long-prefill/gather120/clean-port/tile4Limit.patch). Apply the revised patch independently of the first prototype. Rebuild Basalt and set `STARFIRE_ADAPTIVE_VERIFY=1` in the candidate process before startup. The tested option combination is `--drafter dflash2 --spec 14 --suffix-draft 3 --greedy`. On this pin it provides a 16-row target arena with an eight-row neural block. The policy is off by default. Turning off adaptation with these flags leaves a fixed capacity of 16. Use `--spec 8` for the eight-row control.

Only unconstrained greedy requests with that 8/16 geometry use the new rule. It caps the existing suffix and series lookup decisions. It never forces the target to execute all available rows. The neural drafter, sampling policy, weights, and GPU kernels are unchanged. Allocating a 16-row arena still costs memory when a slot is capped at eight. The patch is in shared serving code. The opt-in environment setting should be confined to the tested engine. Other models with matching geometry were not qualified.

Each request begins at eight. After a lookup of at least eight rows, 85% or greater draft acceptance grants access to 16 rows for the next decision. The first row carries the preceding token, so at eight rows that requires six of seven proposals, at 16 it requires 13 of 15. Version two also qualifies an eight-row neural window with all seven proposals accepted. A weaker or shorter block immediately returns to eight. Existing per-request WideCopy storage carries this state through admission to a slot. No global acceptance counter or cross-request history is used. The A trace records slot, next cap and terminal status alongside W records when draft logging is on. Terminal cap values are ignored because there is no following decision.

## Evidence and controls

1. [Offline screening](offline.txt) uses the previous [fixed-width traces](../spec120/RESULTS.md). The four values per task count observed wide windows, wide opportunities retained, accepted proposals beyond eight, and those retained. A prior window is clipped to the simulated cap. This can rank rules on a fixed history but cannot predict what tokens and timing a changed window would produce. Minimum evidence thresholds tied, so the first test required a full seven-proposal opportunity.
2. [Pilot](PILOT.md) mixed fresh coding and repetitive work. The initial 32-field edit prompt still copied fields at token 256. Its figures are excluded from the corrected comparison.
3. [Lookup-only policy](LOOKUP.md) reused the [prototype](adaptive.patch) with a six-field class. [Decoded coverage](edit-coverage.txt) checks for a function following those fields. The protocol does not execute generated code or grade its correctness.
4. [Revised policy](RESULTS.md) uses the same corrected prompts. Its two control arms were remeasured in the same GPU job. [Per-slot replay](RESULTS-WINDOWS.md) verifies requested transitions and counts actual wide windows. One-token admission events preceding a batch slot are omitted from slot counts. The final decision at completion cannot affect later tokens.

Each GPU job ran the same three arms in forward and reverse order, one process per arm per direction for each server size. The one-slot engine ran Python, TypeScript, Rust and Go requests, Python class edits and repetitive Python generation in alternating order. The 16-slot server ran batches of four and sixteen, each 50% fresh code, 25% edit and 25% repetition. Positions rotated between trials. Two warmups per client count were excluded. Each measured completion had 256 tokens. Repeated sequences increase timing coverage, not the number of unique problems.

Rates divide generated tokens by summed elapsed time from sending a batch to receiving its last completion. They include prompt processing and local pipe overhead. Median time to first token uses per-request arrivals from that same start. All arms logged draft windows. The adaptive arm additionally logged slot decisions. With two process observations per configuration, small differences should be treated cautiously. Absolute results are for 4,096 context, resident STQ 4.000 bpw experts, 2,048 prefill cap, NVFP4 KV, prompt cache off and a 575 W RTX 5090. They do not measure HTTP service, 262,144-token occupancy or sampled generation.

## Upstream review

[Basalt PR 5881](https://github.com/jesdga95/basalt/pull/5881) addresses graph memory for single-slot series verification. [PR 4215](https://github.com/jesdga95/basalt/pull/4215) covers wide lookup with expert spill. This experiment uses the existing resident path. [Issue 5685](https://github.com/jesdga95/basalt/issues/5685) documents long-run timing estimator drift. The new width rule uses accepted counts from the previous window without adding a time estimator. The underlying Basalt cost policy remains in place.

## Reproduction

Run `bash verify.sh` here with the previous spec120 archive alongside this directory. To check both patches against an unpatched Basalt checkout and run their C++ CPU tests, pass its absolute path. An optional second argument supplies the STQ pack to repeat tokenizer-based edit coverage with Python's regex package. The archived build and queue scripts reflect the original local paths under `/tmp/opencode/starfire/stq4468` and require prior object files. The unified patch is the portable source change.

The [completion order report](COMPLETION.md) uses the arrival order of BDONE records and their per-slot elapsed milliseconds. Slot timers start individually during admission, so a median slot time cannot be substituted for batch wall time. No inference is made about a streaming queue where new requests replace finished ones.
