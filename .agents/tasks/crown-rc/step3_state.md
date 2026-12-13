# crown-rc step 3 state (TUNING)
Written 2026-12-12 evening (esnixi clock). No engine change in this step.
## Heads
- basalt `crown-rc` (/tmp/wt-crown-rc): **6161f9cbe** (unchanged from step 2). Engine `basalt-crown-rc`: `/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2`, bin/basalt sha256 `11339b4be5e5afb18207e739c141f57cd00f365f9a24f91bb0b66dc65186c4cc` (hash gate passed in every sweep job). Tests out `/nix/store/a6bwg2r71mi3wnzpn9j20jcsx5x19w05-basalt-qwen4-crown-rc-tests-0.7.2`.
- qwen `crown-rc` worktree: 5ec6f92. Sweep scripts and reader are on qwen `main`: `tools/crown/jobs/job_crown_rc_tune*.sh`, `tools/crown/rc_tune_report.py`.
- Pack R0-dense-q8 sha256 `def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8`, KV profile `--kv nvfp4` (the only profile that has hot cell- Pack R0-deMTP (the pack has no dflash2 section).
## Method
One variable at a time around the untuned arm; no Cartesian search. Untuned = `--max-context 149504 --max-running 6 --spec 3 --drafter mtp --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024`, default prefill, no `--kv-resident` (the 185-task corpus job shape of CR02, `inkbench_d.py`, six workers, `BASALT_QWEN4_PROMPT_WHOLE=1`).
Corpus: validated by the AS-01 grader (`analyze.grade_one`, a task validates only when every item scores 1.0; the same grader reproduced 156/185 on the CR02 dq8 arm before use). tasks/GPU-hour = validated / (L6-full wall / 3600), CR02's estimator.
mtbench (`tools/crown/mtbench`, 22 tasks, seed 1212): base line is the CR08 workload (`--max-context 262144 --max-running 2 --prefill 16384 --kv-resident 40960 --prompt-cache 2 --conversation-cache-mib 8192 --kv-ram-pool-mib 24576`) with `--drafter mtp --spec 3`. Its run wall is about 145 s in every arm because the runner's 1.5 s read-back settle after each of 97 steps dominates, so its tasks/GPU-hour (494 to 498) cannot rank arms; it is a check (validated count, decode tok/s, VRAM).
Each arm counts only when the server's own `[server] ... spec= drafter= prefill= max-running= kv-resident=` line (and for the 24K list the engine's draft-vocabulary line) matched the arm's flags; the job checks this.
With the MTP drafter, verification width and draft depth are the same knob (`--spec N`: N drafted tokens per verified window). DFlash2 depth is not available on this pack. The drafter-side arm is the 24K draft list.
## Sweep table (corpus of 185, mtbench of 22)
| variable | arm (change from untuned) | corpus validated | corpus wall s | corpus tasks/GPU-h | mtbench validated | mtbench decode tok/s | mtbench VRAM peak MiB |
|---|---|---:|---:|---:|---:|---:|---:|
| untuned (spec 3, mr 6 / 2, pf default / 16384, no hot cells / 40960) | base | 156 | 434.8 | 1291.6 | 20 | 454.7 | 26676 |
| untuned repeat | base2 | 156 | 436.8 | 1285.7 | 20 | 449.7 | 26674 |
| verification width | `--spec 2` | 156 | 432.7 | 1297.8 | 20 | 451.7 | 26654 |
| verification width | `--spec 4` | 156 | 440.7 | 1274.3 | 20 | 462.8 | 26696 |
| draft list | `--draft-vocab 24k.bin` | 156 | 436.8 | 1285.8 | 20 | 435.5 | 26502 |
| active concurrency | `--max-running 4` (mtbench 4) | 155 | 456.1 | 1223.4 | 20 | 451.1 | 28050 |
| active concurrency | `--max-running 8` (mtbench: not run) | 156 | 439.8 | 1277.0 | | | |
| active concurrency | mtbench `--max-running 1` (corpus: not run) | | | | 20 | 501.8 | 25942 |
| prefill budget | `--prefill 8192` | 156 | 433.0 | 1296.9 | 20 | 461.3 | 25540 |
| prefill budget | `--prefill 16384` (mtbench: that is its base) | 156 | 439.5 | 1277.7 | | | |
| prefill budget | `--prefill 32768` | 156 | 466.2 | 1204.7 | 20 | 444.8 | 28022 |
| hot cells | `--kv-resident 20480` | 156 | 454.1 | 1236.8 | 20 | 459.8 | 26448 |
| hot cells | `--kv-resident 40960` (mtbench: that is its base) | 156 | 452.1 | 1242.3 | | | |
| hot cells | `--kv-resident 81920` | 156 | 453.5 | 1238.5 | 20 | 462.4 | 27128 |
| confirmation | spec 2 + prefill 8192 (fin1 / fin2) | 156 / 156 | 433.0 / 433.2 | 1297.0 / 1296.4 | 20 (fin) | 435.4 | 25520 |
| confirmation | **spec 3 + prefill 8192 (alt)** | 156 | 433.2 | **1296.5** | 20 | **458.3** | 25540 |
Noise: the two untuned runs differ by 0.45 % (1291.6 vs 1285.7). Every arm validated the same 156 task ids as the untuned arm except `--max-running 4` (155: one task lost, none gained). No arm exceeded 156, so the count criterion (>= the untuned run) separates nothing but the `--max-running 4` loss.
mtbench fails the same two tasks in every arm (S1.c3, S3.p1; the earlier mtbench runs on the R0M-KV pack validated 22/22, so this is the R0-dense-q8 pack with MTP, identical across all 16 mtbench runs). That is not caused by tuning.
Decisions by variable: width 2 and 3 tie (+0.5 % is inside the noise), 4 is -1.2 %. 24K draft list: neutral on the corpus, lower mtbench decode (435 vs 455 and 450): not chosen. `--max-running 6` stays (4 loses a task and 5 %, 8 ties and costs VRAM). Prefill 8192 is +0.4 to +0.6 % over default, 32768 is -6 %. Hot cells cost 4 % on the corpus when enabled (BASIN streaming is active) and change nothing in mtbench: the corpus profile leaves it off. Capacity profiles that need long contexts add `--kv-resident` themselves (CR07/CR08).
## Final configuration (frozen)
Engine `/nix/store/f53ihkgwixs4mkf4jyd7g58h00g1flli-basalt-qwen4-crown-rc-0.7.2/bin/basalt serve /var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt --python <serve python> --port <port> --max-context 149504 --max-running 6 --spec 3 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --drafter mtp --prefill 8192` (deployment adds `--health-loading 503`).
Env (the five switches of every crown-rc job, plus the one inkbench sets): `BASALT_QWEN4_PROMPT_WHOLE=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QSA_FP8_BUDGET_MULT=1`.
Not in the line: `--draft-vocab`, `--kv-resident`, `--indexer-fp8`, DFlash2. Choice rule: highest corpus tasks/GPU-h with validated >= untuned (156), mtbench decode as the tie-break between spec 2 and spec 3 (458 vs 435). Gain over untuned is +0.5 % (1296.5 vs 1291.6 and 1285.7), about the size of the noise, and +3.8 % over the spec 0 dq8 corpus arm of CR02 (1249, an earlier engine). Correctness: 156/185 is the same set of tasks as the untuned arm, it is not above the 157 criterion of protocol v1 (CR02: profile B missed by one; step 4 decides).
## gpuq jobs (state read from `gpuq status`; verdict file read in the job log)
| job | state | verdict |
|---|---|---|
| 20261212-104042-crown-rc-tune-base | succeeded | pass |
| 20261212-104042-crown-rc-tune-width | succeeded | pass |
| 20261212-104042-crown-rc-tune-draft | succeeded | pass |
| 20261212-104042-crown-rc-tune-conc | succeeded | pass |
| 20261212-104042-crown-rc-tune-prefill | succeeded | pass |
| 20261212-104042-crown-rc-tune-hot | succeeded | pass |
| 20261212-142856-crown-rc-tune-final | succeeded | pass |
Outputs: `/var/lib/foxfire/crown/rc/tune/run-<job>/{corpus,mt}/<arm>` on esnixi (arm.txt = the server line, flags.txt, arm.verdict, L6-full, result.json). Table by `python3 tools/crown/rc_tune_report.py RAW` (RAW holds the fetched run dirs and `work/cases-qwen4.pkl`). The final line's boot is arm `alt` of the final job: corpus 185/185 responses, server line `drafter=mtp prefill=8192 max-running=6 spec=3`.
