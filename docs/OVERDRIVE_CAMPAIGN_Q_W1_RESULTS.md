# Campaign Q window 1 (`cq-w1-r1`, 2026-12-05): failed on plan defects; window 2 not run
Raw evidence: `results/campaign-q/raw/cq-w1-r1/` (gitignored, 41 files, SHA-256 in `results/campaign-q/cq-w1-r1.sha256`); text evidence committed in `results/campaign-q/cq-w1-r1/`.

| Item | Value |
|---|---|
| Window | T0 08:02:09 PST, deadline +2,700 s; stop 6 s; controller 123 s; outage **133 s**, `deadline: MET`, result `verified` |
| Restoration (independent) | `inkling2-rtx` active, MainPID 8324 (PID counter wrapped; boot unchanged since 2026-12-04 13:40), holds the lease; GPU query exit 0, one process in `system.slice/inkling2-rtx.service`; `/v1/models` lists `inkling-2-mini`; chat "9*9" answered `81`, `stop`; no experimental process; no armed window |
| q-01-upstream-correctness | **failed** at its first engine step `gen-up-c256-s0`: generate mode with `--spec 0`, refused by the engine (`needs --spec T (T >= 2; --serve also takes 0)`). Authorization `4f9610d3…` consumed 16:02:44Z |
| q-02-dflash2 | **failed** at `df2-r0d-s0-coding8K-up` (same `--spec 0` refusal). The two teacher-forced steps before it exited 0 but wrote no output (0-byte stdout and stderr; card peak 22,010 MiB). Authorization `5c250434…` consumed 16:03:47Z |
| q-03, q-04 (window 2) | **not run**; authorizations `aa1a64b5…` and `d70391e4…` recorded and unconsumed. Every server step passes `--batch 2/6`, which exists neither in the upstream server's argument parser (`serve/config.py`; concurrency is `--max-running`) nor in the engine binary's strings, so the window would most likely have failed at server start |

## Root causes (plan generation, not the engine)
1. The generators emit generate-mode `--spec 0` no-speculation arms although OVERDRIVE had documented that generate mode refuses `--spec < 2` (the no-speculation reference is server `--spec 0`). Affected across the frozen set: q-01, q-02, q-03 (server, valid), q-05b, q-07.
2. Server cells use a flag (`--batch`) the upstream server does not define.
3. The teacher-forced harness steps can exit 0 with no output, and nothing in the plan's required evidence caught it.
4. The rehearsal runs stub engines that accept any flags, so none of this was caught before the window.

## Needed before any rerun
New plan identities generated with (a) a CLI conformance check of every engine argv against the real binaries' option tables (and the server's argparse), executed CPU-only, (b) generate-mode arms restricted to `--spec >= 2`, no-speculation arms in server mode only, (c) required evidence that rejects empty teacher-forced outputs, (d) stub engines in the rehearsal that refuse unknown flags and generate `--spec < 2`. The unconsumed q-03/q-04 authorizations bind the defective hashes and must not be used.
