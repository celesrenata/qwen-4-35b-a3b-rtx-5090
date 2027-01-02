# STARFIRE S0.21 | 2026-12-28 | CPU-only checkpoint

No model requests, restarts, routing changes or deployment. S0.20 remains an archive projection. Use this directory privately. Raw prompts and answer keys are separate. Never dispatch benchmark outputs.

## Findings

The deployed Qwen4Template inserts effort before the tools. overlap.txt columns are seed, case, low tokens, low/high common tokens, S0.19 ground tokens, low/ground common tokens, ground suffix. All 60 flagged A/B retries differ at zero-based token 9 only under high, invalidating downstream KV reuse. S0.19 ground at unchanged effort preserves 3404251 of 3407961 original tokens. Actual hits depend on engine policy, slot state and scheduling.

C is development. D is confirmation. Both contain 125 short and 20 long tool cases plus 6 short and 4 long needle cases. No code editing. Both use the original generator family. D has no candidate evaluation. Keep truth isolated until grading. The full request seed is set to the generation seed. JSON sorted tool keys match the release archive. recount.log records the correction from generator order, +9 per tool case. cost.txt columns are ID, saved baseline tokens, focused tokens, common prefix, focused suffix and obsolete pre-correction estimate. Only use columns 1-5.

evidence.py focus and needle are experimental text transformations for synthetic inputs only. No external calls. Excerpts from tool output change role when quoted in a user message. Do not enable on live client data. Coverage checks look for literal presence, not correctness, authority or complete conflict detection. C adds 11470 tool and 865 needle prompt tokens. No inference claim.

## Reproduce

Use the deployed Basalt store directory as B and its Python environment interpreter as py, both exported. Set PYTHONPATH to B, B/tools, ../S0.19, ../S0.20 and the Inkling tools/inkling2-quality directory using absolute paths. Run Python with -B. pack.sh streams only tokenizer files from the local model via SSH. Pipe bash pack.sh into the interpreter running verify.py or overlap.py. Run focus_check.py, audit21.py and -m unittest test21 test_offline directly. Do not rerun generation or recount in the frozen directory.

## Next live gate

GPU mapping failure, multiple BAR mapping warning, compositor Xid and then Basalt failures on the previous boot. No proof of cause. Keep the six-worker run stopped. Use an isolated GPU window with desktop recovery available. Capture BAR1, VRAM, kernel faults, slot occupancy and service health before and during tests. Halt at any mapping error, Xid, 5xx or engine change. Serial paired C low versus focused low, counterbalance order and separate cold and warm timings. Record IDs before submit and save usage, timings, errors, cache hits and returned proposals only. No dispatch. Freeze candidate before D. Require accuracy, validated tasks/hour, latency, exact-path and production capacity gates before any promotion.
