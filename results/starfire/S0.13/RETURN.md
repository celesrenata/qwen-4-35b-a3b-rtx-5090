# STARFIRE S0.13 | 2026-12-28 Pacific

Job 20261228-195417-starfire-s013 ran 19:54:26–19:57:19. Capture succeeded. D1 timing remains rejected. The recovery supervisor verified all 12 steps including OmniRoute on attempt one. Production resumed with 16 × 262144, resident 35260, pool 49152 MiB, prefill 8192 and DFlash2 depth 8. No persistent service or model changes.

Six cold launches used the incumbent, C4 × 32768, 12 synthetic prompts each, 256 greedy tokens, top two logprobs. The first five launches matched all 3072 token records each across forward and reverse arrivals, native and DFlash2. CLI spec 0 reports 1 internally. Client arrivals were staggered by 25 ms. Server slots varied. The final DFlash2 repeat exactly reproduced the S0.12 closing text hashes, including five changes from the opening reference. First differing output positions (one-based) for zero-based cases 0,5,7,10,11 were 20,18,84,18,8. Case 6 retained identical text despite changed probabilities. Evidence uses streamed bytes and reported logprobs, without raw IDs or internal batch traces.

## Startup plan drift

Across both sets of six C4 runs the first five launches each logged a 4096 stream-all threshold at 28.2–28.4 GB/s. Each closing launch logged 5120 at 23.5 or 24.0 GB/s. The production restart logged 4096. In S0.13 every prompt from 4101 to 4123 changed logprobs starting at token one. All six from 4076 to 4095 stayed identical. No exact 4096 case was tested. The smaller expert arena and other startup choices co-varied. No native 5120 run was observed. This is strong evidence for a prefill-path difference, without isolation of the causal kernel or exclusion of a drafting interaction.

Source relative to work/starfire/basalt/src/models/qwen4exp — load/helpers.cpp stream_all_min_for_gbps rounds 100 / GBps up to a whole 1024-token step here. load/qfn_run.cpp applies the probe to PCIe fraction, swaps and streaming. prefill/run.hpp also checks ring and source eligibility. The threshold log alone cannot prove dispatch.

## Menagerie handoff

Run python3 -B check.py and python3 analyze.py from this directory. plan_gate.py data/stdout thresholds.txt exits 3 as intended for both mixed sessions. This offline filter uses local timestamps within ten seconds, requires unique probes and only checks threshold consistency. Independently require the full expected arm list, matching profiles, observed dispatch and original parity and timing gates. Collect per-invocation logs before timing.

Next controlled test should fix only stream_all_min in an isolated diagnostic build at 4096 versus 5120, cross native and DFlash2, and record actual chunk lengths and dispatch on both sides of each boundary. Hold expert placement and other planner choices fixed. The incumbent recognizes --reproducible but it changes other timing, swap and KV decisions too. Treat it as a separate control. No production flag change or promotion. B01/B11/S5 remain excluded.
