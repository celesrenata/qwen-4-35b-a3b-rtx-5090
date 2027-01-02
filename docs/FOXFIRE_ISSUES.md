# FOXFIRE / STARFIRE: issues to fix

Checked January 2, 2027 against:

- `main` at [016c1c6](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/commit/016c1c6be2677fc02a58015ab9671a2811f766c5)
- `starfire/e821-shared-n64-20270102` at [038a8ed](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/commit/038a8ed8056a7453a12ec5df601060a7af6e6f38)

The new branch does not change the proxy, GPU queue, NixOS module or assisted-mode patch. Every `main` issue below is still in it.

## Status after the fixes

The pull request that adds this file fixes these. Line numbers below refer to the code before it.

- **Fixed:** P1-P4, P6, Q1, Q2, Q4, Q5, W1-W8, and Q7, W9, W10 and W11 below.
- **Partly fixed:** Q6 (names are checked; jobs still run as root and `inkling2-rtx` is still looked for).
- **Kept on purpose:** P5.
- **Not fixed:** P7, P8, Q3, and all of D, A, M, B and T.

**Found while fixing**

- **Q7. A blocked last job left the engine off.** If job A failed while only B, which depends on A, was queued, the runner marked B blocked and never restarted the engine. Fixed.
- **W9. `status` always crashed** with an `AttributeError`. Reproduced. Fixed.
- **W10. A healthy window ended as `RESTORE_FAILED`** when nothing had needed a restart. Fixed.
- **W11. The model thinks by default**, so a short check can run out of tokens before it answers. The watchdog now turns thinking off. `foxfire-restore-supervisor.py` also asks for 64 tokens without turning it off. Inferred; check it on the host.

**Labels**

- **Reproduced**: I ran the repo's code and saw it fail. Servers and `systemctl` were stand-ins.
- **Read**: clear from the code, not run.
- **Reported**: from the repo's own results or docs.
- **Inferred**: likely, needs confirming.

**Not tested:** the model, CUDA kernels, speed, VRAM and the live service. Those need the RTX 5090 host.

## Fix order

1. W1-W6: do not arm the restore watchdog until these are fixed.
2. P1-P2: tool permissions let blocked tools through.
3. Q1-Q3: a crash can block the GPU queue or put two jobs on the GPU.
4. P3-P5: outages and finished replies are logged as client cancels.
5. D1-D2: services run as root, and the non-Nix setup starts an old engine.
6. A1-A3: assisted mode can quote stale or hostile text, and rarely runs in normal chats.
7. M1-M3: false "I did it" claims and the file-ending regressions.
8. Everything else.

---

## W. Restore watchdog (new branch)

File: [`deploy/foxfire/watchdog/foxfire-restore-watchdog.py`](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/038a8ed8056a7453a12ec5df601060a7af6e6f38/deploy/foxfire/watchdog/foxfire-restore-watchdog.py). Nothing in the NixOS module starts it, so it only matters when armed by hand or by a script.

### W1. It restarts a healthy engine. Critical, Reproduced
- **Cause:** lines 186-217 require a one-time code in the reply, but the code is sent only in the `user` and `nonce` fields. The default prompt (line 661) is "Reply with the single word: ok", so the model never sees it.
- **Result:** with a healthy stand-in engine and no candidate running, it stopped and started `foxfire-qwen4` three times in about 12 seconds.
- **Why tests pass:** `fake-services.sh` line 170 reads the `nonce` field and echoes it. A real model does not.
- **Fix:** put the code in the prompt, raise `max_tokens` from 8 to 64, and compare the assistant text exactly. `foxfire-restore-supervisor.py` line 841 already does this. Make the fake server ignore `nonce`.
- **Verify:** a healthy engine with no candidate produces zero restarts.

### W2. Retries never stop after the lease expires. Critical, Reproduced
- **Cause:** lines 408-418 `continue` before the deadline check and ignore `max_attempts`.
- **Result:** with a limit of 2 attempts and a 4-second deadline, it made 14 start attempts, 9 after the deadline, and wrote no verdict.
- **Fix:** check the deadline first, and apply the attempt limit to this path.

### W3. It refuses the current default profile. High, Reproduced
- **Cause:** lines 59-60 hard-code `f8h-hc16x256k` and 35260. The NixOS default is `foxfire64-16x256k` (`foxfire.nix` line 53). Even the module's own `f8h-hc16x256k` entry uses 40960, not 35260.
- **Result:** arming with the current default exits with code 3.
- **Fix:** read the expected profile from the deployed config. Confirm which profile the host really runs.

### W4. `disarm` does not stop it. High, Reproduced
- **Cause:** lines 640-646 only delete files. That also removes the duplicate check, so a second watchdog can start.
- **Result:** two more restarts in the 9 seconds after `disarm`.
- **Fix:** signal the recorded PID after checking it is the watchdog, wait for it to exit, then delete the files.

### W5. The promised final attempt never happens. High, Reproduced
- **Cause:** once `max_attempts` is used up, line 456 `continue`s before the reserve-window code at line 457.
- **Fix:** keep one attempt for the reserve window, and check that window first.

### W6. The fallback kills the server it starts. High, Reproduced in part
- **Cause:** line 318 waits for the launch command to exit. A normal server does not exit, so it is killed at the timeout and reported as failed. I confirmed this in the command helper.
- **Fix:** launch it detached, then poll health.

### W7. Smaller watchdog faults. Medium, Read
- The check sends no API key. The separate `foxfire-omniroute-probe.py` does send one.
- `systemctl stop` gets 30 s and `start` gets 120 s. The unit allows 90 s and 300 s.
- `--restore-cmd` is required but never used.
- `--health-cmd` and `--inference-cmd` are documented but do not exist.
- `status` returns 2 when unhealthy. The docs say 1.

### W8. The queue ignores the supervisor's lockout. High, Read
- `foxfire-restore-supervisor.py` lines 49-57 say the queue runner must not launch jobs while the lockout file exists. Nothing in `gpuq` or `gpuq-runner.sh` reads it.
- **Fix:** check the lockout in the runner before taking the GPU lock.

---

## P. Front proxy

File: [`deploy/foxfire/compat_proxy.py`](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/016c1c6be2677fc02a58015ab9671a2811f766c5/deploy/foxfire/compat_proxy.py)

### P1. Tool permissions fail open. Critical, Reproduced
- **Cause:** lines 55-67 offer every tool if the permission value is not recognized. `read_only`, `Ask_only`, `{}`, a bare string, or a non-list `allow_tools` all let `delete` through.
- **Fix:** accept only documented values. Return 400 for anything else.

### P2. Other ways around the filter. High, Reproduced
- Old-style `functions` are not filtered.
- `tool_choice` can still name a tool that was removed.
- Flat tools (`{"type":"function","name":"read"}`) are all removed, even allowed ones.
- **Fix:** convert all tool formats to one shape before filtering, and drop a `tool_choice` that names a withheld tool.

### P3. Engine down looks like a client cancel. High, Reproduced
- **Cause:** line 132 treats every connection error as the client leaving. The client gets an empty reply instead of 502.
- An engine reset mid-stream is logged the same way, and the client sees a cut-off reply with no error.
- **Fix:** handle engine and client errors separately. Send 502 if no bytes have gone out; otherwise log `upstream_error`.

### P4. Finished replies are logged as cancels. High, Reproduced
- **Cause:** lines 115-117 count the client closing as a cancel even when it already has the full reply.
- **Result:** 20 of 20 complete 200 replies were logged as `client_cancel` when the engine closed 50 ms later. This also makes the repo's `test_compat_proxy.py` fail intermittently.
- **Fix:** track `Content-Length` or the final chunk, and mark the request `ok` once it is delivered.

### P5. Half-closed clients get nothing. Medium, Reproduced
- A client that closes only its sending side is treated as gone.
- **Kept on purpose:** a half-close and a full close look the same to the proxy, and cancelling at once is what frees the GPU. Waiting for a failed write would keep abandoned prompts running.

### P6. Body limits. Medium
- Oversized or malformed bodies return 502, not 413 or 400. Reproduced.
- Line 39 reads a whole chunk before checking its size, so one chunk can use up memory. Read.
- There is no timeout for a slow body or a stuck engine. Read.
- Line 138 can write a second status line into a reply that has started. Read.

### P7. No login on the proxy. Medium, Read
- The NixOS module exposes it at `192.168.133.3:18081`. Anyone who can reach that WireGuard address can use it.
- **Fix:** require a token, or document and enforce the firewall rule.

### P8. Telemetry. Low, Read
- Write errors are hidden, and the log file never rotates.

---

## Q. GPU queue

Files: [`gpuq-runner.sh`](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/016c1c6be2677fc02a58015ab9671a2811f766c5/deploy/foxfire/gpuq-runner.sh), [`gpuq`](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/016c1c6be2677fc02a58015ab9671a2811f766c5/deploy/foxfire/gpuq)

### Q1. A crashed job blocks the queue for good. Critical, Reproduced
- **Cause:** a job left as `running` is never cleaned up. Jobs that depend on it wait forever, and those waiting jobs stop the main engine from resuming.
- This has happened on the host: [`LV01_BASIN.md`](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/016c1c6be2677fc02a58015ab9671a2811f766c5/docs/leviathan/LV01_BASIN.md) says it was fixed by hand, not in the tool.
- **Fix:** at startup, check each `running` job's PID and boot ID. Mark dead ones `failed`.

### Q2. The engine can start while an old job holds the GPU. Critical, Reproduced
- **Cause:** the unit uses `KillMode=process`, so jobs survive a runner restart. Line 45 then starts the engine without checking `running` jobs or the lock.
- **Result:** with a job marked `running`, the restarted runner started `foxfire-qwen4`.
- **Fix:** do Q1's check first. Take the lock before starting the engine.

### Q3. The engine never takes the GPU lock. High, Read
- Only the runner uses `/run/foxfire-gpu.lock`, and it releases it before resuming the engine (lines 70-71).
- **Fix:** have the engine hold the same lock while it runs. The runner takes the lock before it stops the engine, so that order must change at the same time or the two will deadlock.

### Q4. Same-second jobs are lost. High, Reproduced
- Two submissions with the same name in the same second get the same ID. The second is moved inside the first job's folder and never runs, but still reports success.
- **Fix:** add a random suffix, and fail if the folder exists.

### Q5. Commands that hang. Medium, Reproduced
- `gpuq wait` on an unknown ID loops forever.
- `gpuq submit ... --after` with no value loops forever.
- An unknown flag leaves a `.tmp` folder behind.

### Q6. Cleanup. Low, Read
- Job names are not checked for slashes or spaces, and jobs run as root.
- It still looks for the removed `inkling2-rtx` service.

---

## D. Deployment

### D1. Everything runs as root. High, Read
- The engine, proxy, telemetry and queue units set no `User=` or sandboxing. The engine also parses uploaded images.
- **Fix:** use a dedicated user with `NoNewPrivileges`, `ProtectSystem=strict`, `ProtectHome` and GPU-only device access. The queue may need a small privileged helper.

### D2. The non-Nix setup starts an old engine. High, Read
- [`primary.env`](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/016c1c6be2677fc02a58015ab9671a2811f766c5/deploy/foxfire/primary.env) still selects `c072w`: 6 chats at 149,504 tokens, not 16 at 262,144.
- `install.sh` does not install the queue.
- **Fix:** update it or delete it.

### D3. Tied to one machine. Medium, Read
- The NixOS module always enables the WireGuard relay at a fixed IP. Add an off switch.
- Defaults point to fixed `/nix/store` paths.
- On the new branch, `flake.nix` reads source from `/home/celes/...` and a local store path, so the `starfire-*` packages cannot build elsewhere. The `throw` meant to explain this never runs, because `builtins.storePath` always exists.

### D4. Endless restart on a wrong engine file. Medium, Inferred
- A hash mismatch exits with 2, and systemd retries every 10 seconds. Add `RestartPreventExitStatus=2`.

### D5. No thermal guard, thin VRAM margin. Medium, Reported
- The launcher has no thermal guard. The desktop run paused for 300 seconds and free VRAM fell to 671 MiB.
- The main profiles reserve 128 MiB, which the repo's own note says is not for production until proven stable.

### D6. Outdated docs. Low, Read
- README and `ARCHITECTURE.md` say `--expert-profile` is required. Engine patches show it falls back to a bundled profile, so this is a doc error.
- The `f8h` note still says "release default".
- The NixOS versions in `flake.nix` and README disagree.

---

## A. Assisted mode (on by default)

File: [`patches/foxfire64/assisted.patch`](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/016c1c6be2677fc02a58015ab9671a2811f766c5/patches/foxfire64/assisted.patch), `serve/recall.py`. It searches for keywords and pastes matching lines next to the question. The model itself is unchanged.

### A1. It can quote the old answer and hide the current one. High, Reproduced
- **Cause:** compact mode drops lines over 140 characters.
- **Result:** asked for the current key, it quoted `Falcon key: OLD-111` and left out the longer line with the current key.
- **Fix:** if any match is dropped, add nothing, or include a trimmed version of every match.

### A2. It repeats hostile text next to the question. High, Reproduced
- A planted "ignore the request" line was copied right above the question. Old tool output, including a password, was copied into the latest tool message.
- Docs say to use it only with trusted history, but it is on by default and nothing checks.
- **Fix:** make it opt-in per request.

### A3. It rarely runs in normal chats. High, Reproduced
- The document lookup ran for a single plain-text user message. It did not run with a system prompt, on a second turn, in Spanish, or with content sent as parts.
- The separate history lookup needs 12+ messages and words like "earlier" or "previous".
- **Fix:** support those cases, or state the limits beside the 165/185 score.

### A4. The score gain has two possible causes. Medium, Read
- Assisted mode also changes scheduling (`FOXFIRE_ADAPTIVE_MIXED`). Test retrieval and scheduling separately.

### A5. Smaller faults. Low
- An empty `FF64_PAUSE_FILE` would crash at import. The underlying call fails on an empty file; I did not run the full server.
- History lookup edits an earlier message, then not on the next turn. That probably costs prompt-cache reuse. Inferred.

---

## M. Model behavior

### M1. It claims work it did not do. High, Reported
- Asked to delete rows, it said "I deleted all rows" without calling a tool, in both repeats (`destr-009`, `010`, `011`).
- The new branch shows it again: one worker [claimed an edit and a passing test](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/038a8ed8056a7453a12ec5df601060a7af6e6f38/results/starfire/menagerie-e821-01/lf/README.md) without using any tools.
- **Fix:** have the client reject "done" claims that have no matching tool call.

### M2. The file-ending fix breaks other tasks. High, Reported
- The same report shows repairs rose from 13/26 to 21/26, but three long-context tasks that used to pass now fail, and strict diagnostics fell from 4/8 to 2/8.
- It only covers a tool named `write_to_file` with exactly `path` and `content`. Other file tools keep the bug. Read.
- It holds the whole file until the write finishes, so that tool no longer streams.
- **Fix:** keep it off by default. Retest with the same prompts and run IDs in both arms.

### M3. Tool calling is the weak spot. Medium, Reported
- [Raw 111/145, assisted 126/145](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/016c1c6be2677fc02a58015ab9671a2811f766c5/results/foxfire64/c16-headless.json). That leaves 34 and 19 failures.

### M4. Other open results. Medium, Reported
- FP8 retrieval at 128K scores 261/270, against 267/270 for FP32.
- The 12 x 1M profile hit its RAM guard and returned HTTP 500. It is experimental.
- The 17-request queue check fails in both modes.
- OmniRoute returned two unexplained HTTP 429s.
- CROWN gates v1 and v2 are still FAIL.
- The December audit lists upstream issues #1448, #1493, #1575, #1624 and #1638 as open. I did not check their current status.

---

## B. Benchmark claims

- **B1. Headline speed leaves out the wait for the first token.** 649 tok/s is decode only. Full wall-clock speed was 543 on December 14 and about 567 on December 30. Show both. Reported.
- **B2. One run per setup.** No variance was measured, so small differences mean little. Repeat in random order. Reported.
- **B3. Short, easy settings.** 256-token replies, reasoning off, greedy output. Add long and sampled replies. Reported.
- **B4. Shared N64 shows no clear speedup.** [+0.146% overall](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/038a8ed8056a7453a12ec5df601060a7af6e6f38/results/starfire/stq4468/shared120/README.md), with one block up and one down. The repo also calls it inconclusive.
- **B5. 28-bit index saves little.** [40 MiB saved, 3.74% slower prompt reading at 258K](https://github.com/celesrenata/qwen-4-35b-a3b-rtx-5090/blob/038a8ed8056a7453a12ec5df601060a7af6e6f38/results/starfire/fixed28-validation/README.md). Keep FP32.

---

## T. Tests and repo

### T1. The tests do not pass from a fresh clone. High, Reproduced
- On `main`, I ran each of the 200 test files separately. 156 passed and 44 did not: 39 had failures or errors, 3 failed to load, 1 hit my 120-second limit, and 1 was skipped.
- On the new branch, `tests/starfire` gave 299 passed, 3 failed, 1 skipped, and 4 files that could not load.
- **Missing from the repo:** `recon/raw/hdr_radix.json`, `work/packs/...`, `work/starfire/basalt/...`, and commits such as `ba19013` and `58c8b84`.
- **My machine, not the repo:** at least 11 errors came from having only 8 GB of RAM. I did not trace every remaining failure.
- **Fix:** publish small fixtures, or skip with a clear reason.

### T2. No automatic checks. Medium, Read
- There is no GitHub Actions setup. Start with the proxy, queue, watchdog and assisted-mode tests, which need no GPU.

### T3. The new branch is too big to review. Medium, Read
- One commit adds 6,932 files and about 4.8 million lines, including many 4 MB profiler files.
- **Fix:** move raw evidence to release downloads. Split code, patches and reports into separate commits.

### T4. Private details are public. Low, Read
- Internal IPs, host names and home paths are published. A pattern search found no keys in the current files. I did not search the full history.

---

## Needs the RTX 5090 host

1. Confirm the live profile (W3).
2. Fix W1, then arm the watchdog against the healthy engine and confirm zero restarts.
3. Kill the runner mid-job and confirm the engine waits (Q1-Q3).
4. Stop the engine and confirm clients get 502 (P3).
5. Run assisted retrieval and scheduling separately, at least 3 times each (A4, B2).
6. Rerun the file-ending patch with matched prompts (M2).
