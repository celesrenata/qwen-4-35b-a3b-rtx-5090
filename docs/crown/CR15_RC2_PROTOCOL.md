# CR-15 RC2 release compatibility protocol (prospective, frozen at the commit that adds this file)

Date 2026-12-13. Directive: `RELEASE_CLOSEOUT_DIRECTIVE.md` (owner, items 1 to 10 and the upstream addendum). This file is committed before any CR-15 job is submitted and before any CR-15 result is read. Changes after this commit are new dated `## Amendment` sections only.

Preserved and not edited: `QUALIFICATION_PROTOCOL.md` (CROWN protocol v1; Gate v1 and v2 stay FAIL), `CR13_D_PROTOCOL.md` and its verdict (**family D on `basalt-crown-rc-k8v5`: REJECTED**, D1 145 < 147 and D2 0.854x, run r1 of `20261212-161813-cr11-corpus-D`), every CR-11, CR-13 and CR-14 result. CR-15 is a new, separately labelled evaluation of a different engine identity. It does not re-grade, replace or average in the rc-k8v5 runs. Like D, it is a compatibility qualification on the R0M-KV pack: it makes no accuracy claim, and no configuration it qualifies is labelled "meets CROWN accuracy objectives".

## 1. Identities (verified 2026-12-13 on esnixi, `nix-store --verify-path` ok)

| item | identity |
|---|---|
| R engine `basalt-crown-rc2` | `/nix/store/x0rs6pki3cf8ysrdq3pw4y7xx4izwbvb-basalt-qwen4-crown-rc2-0.7.2`, `bin/basalt` sha256 `549178402b3502e8d4b14c89157b93f59b97e69d930aad5a5883dc3ce88504ec` (flake attr `crownRc2` on `overclock`, outPath equal) |
| F engine, incumbent `c072w-d8` | `/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2`, sha256 `9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5` |
| pack R0M-KV | `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt`, sha256 `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c` |

Every job hash-gates engine and pack and writes the hashes it read. A mismatch is a failed job, not a result.

## 2. Configurations

All use the pack above, the incumbent serving line `--max-context 149504 --max-running 6 --spec 8 --kv nvfp4 --greedy --gpu 0 --vram-reserve-mib 1024 --drafter dflash2`, env `BASALT_QWEN4_PROMPT_WHOLE=1`, FP32 indexer.

| id | engine | extra |
|---|---|---|
| F | incumbent | none (control) |
| R | rc2 | none |
| Fp | incumbent | `--prefill 8192` |
| Rp | rc2 | `--prefill 8192` |

A modified engine (for example an upstream performance bundle on top of rc2) is a separate configuration with its own id. It is qualified under this same protocol in full, after R, and never replaces R's record.

## 3. Checks

Rules D1 to D8 are those of `CR13_D_PROTOCOL.md`, applied to each candidate (R, Fp, Rp) with F as the incumbent, and are not relaxed. CR-15 adds repetition, matching and the rows marked new.

| # | Check | CR-15 workload | Pass rule |
|---|---|---|---|
| D1 | corpus validated | 185-task AS-01 corpus, `inkbench_d.py --passes 6:full`, CR-14 runner `job_cr14_run.sh`. Three matched rounds; order r1 F, R, Fp, Rp; r2 Rp, Fp, R, F; r3 R, F, Rp, Fp; graded by `t2_taskdiff.py` | **every** candidate run >= the lowest of the three matched F counts, and no task validated in all three F runs fails in a candidate run without its cause listed. No run is dropped as an outlier |
| D2 | tasks/GPU-h | same runs, validated / (L6-full wall_s / 3600) | **every** candidate run >= 0.98 x the median of the three matched F runs. Throughput net benefit: candidate median > 1.01 x F median |
| D3 | greedy behaviour | `spec_probe_crown.py` (CR-13 `eq` part), spec0 and dflash8, five kinds, concurrency 1 and 6; ctl F, new = candidate engine with the candidate's extra flags | as CR-13 D3 |
| D4 | tool behaviour | CR-13 `job_cr13_d.sh` `tool` part, unchanged harness (it fixes `--prefill 16384`), incumbent vs rc2, two repeats | as CR-13 D4. For Fp and Rp the harness cannot carry the flag unchanged; they inherit the D4 result of F or R respectively **only if** every D4 prompt is <= 8192 tokens by the engine's own `prompt N tokens` lines in that run (then auto, 16384 and 8192 chunking give the same single chunk). Otherwise D4 is unmeasured for them (PROVISIONAL) |
| D5 | isolation and rollback | rc2 Tier 0 `csuite` (`20261212-171849-crown-rc2-tier0b`, on this engine identity) plus D3's `dflash8` equality | 0 failures by the matrix's own lines. For Fp and Rp, D5 is satisfied by their base engine's D5 plus their own D3 (the flag changes prompt chunking only) |
| D6 | prefix reuse | CR-08 bench, rc2 Tier 0 `prefix` part on this engine identity | the bench's own `VERDICT pass` |
| D7 | serving | rc2 Tier 0 `serve`, `pytest`, `live` parts (this engine identity) and mtbench (`job_cr14_run.sh KIND=mt`) per candidate | all parts pass; multi-turn validated >= F's |
| D8 | admission and capacity | engine's own admission lines at the serving line above in every corpus run; CR-07 capacity probe at the CR-07B 8M mixed flags on rc2 | admits F's configuration; capacity reported beside F, not gated |
| C1 (new) | cancellation | `cancel_probe.py` native and dflash on rc2 (repeat of `20261212-192720-crown-rc2-cancel`), and on F if F accepts the probe's flags | rc2: every run `VERDICT pass`, no crash line, no illegal memory access. F's runs are a record |
| P1 (new) | prefix cold vs warm | CR-14 prefix bench (`KIND=prefix`) for F and R at spec 8 and at spec 0 | **classification, not waiver.** A divergence present in F with byte-identical replies in R (both modes) is inherited and stays an open finding; any R reply that differs from F's in the same mode and spec is a new regression and REJECTS R. The guard `guard_every_divergence_near_tie_or_pre_cr08` is reported as measured; it is not a D1 to D8 requirement and is not marked passed |

Rows not measured make a candidate PROVISIONAL. A PROVISIONAL candidate is not installed.

## 4. Net benefit and decision

A candidate is QUALIFIED AS RELEASE COMPATIBILITY CONFIGURATION when D1, D3 to D7, C1 pass and P1 shows no new regression. It is installed only if it is qualified **and** has a demonstrable net benefit, either:

- (a) throughput: candidate median tasks/GPU-h > 1.01 x matched F median (D2), or
- (b) correctness: a defect reproduced on F by a check's own failing lines (engine log, probe verdict) that passes on the candidate in the same check, with the candidate passing everything above.

Correctness fixes asserted from code or from runs on other engines are not (b). If several candidates qualify with a net benefit, the highest D2 median is chosen; within 1 % the one with a (b) benefit, then the simpler one (no extra flag). Otherwise F stays. Installation is a NixOS profile change through `switch_at_boundary.sh` with F kept as the rollback profile, followed by an endpoint check (engine and pack hash, `/health`, `/v1/models`, OmniRoute route).

## 5. Outlier investigation (directive item 4)

The rc-k8v5 D r1 run (145, 0.855x, TTFT p95 62.7 s, prefill 25.7K tok/s against 33.9K) is investigated from existing evidence only (its server log, job timing, host activity at that time). It stays in the record and in the D verdict whatever the cause. CR-15 runs that fall below a rule are reported and fail the rule; they are not rerun to replace them. A job that fails for a harness or host defect (job verdict not `pass` by the runner's own rule) is fixed and resubmitted, and the failed attempt stays listed.

## Amendment 1, 2026-12-13 07:45 (job ordering, no rule change)

The first submission (ids `20261213-074049-cr15-*`, `20261213-074050-cr15-*`) shared one-second id prefixes; the gpuq runner orders by id, so within a second it ran jobs by name and started `20261213-074049-cr15-corpus-Fp-r1` first, against the section 3 round order. The still-queued jobs of that submission were marked `cancelled` (with a `note` file) before they ran, and the whole set was resubmitted one per second in protocol order (`20261213-074311-cr15-prefix-F-nat` onward). `20261213-074049-cr15-corpus-Fp-r1` is kept in the record as an extra, out-of-order run; it is reported beside the results and is not one of the three graded Fp runs. No rule, threshold or check changed.

## Amendment 2, 2026-12-13 07:56 (modified candidate P1, declared before its jobs)

Configuration **P1** = `basalt-crown-rc2-p1` (rc2 + upstream #2361 `d8103e666`; `/nix/store/72y71sg11ygk16qv2pvbfx4h7fnz74dz-basalt-qwen4-crown-rc2-p1-0.7.2`, `bin/basalt` sha256 `f31087cdf7681b39d059dbcd6a0e51d3961ee0e3e84db8cf4033977900028ae8`, same bytes on gremlin-1, gremlin-4 and esnixi), serving line of R. #2545 and #2509 do not apply to rc2 (`CR15_UPSTREAM.md`) and are not part of it.
Screen (runs after every R, Fp, Rp job): `eq` probe as D3 (ctl incumbent, new P1) and two corpus runs P1 r1, r2. P1 advances to full qualification under sections 3 and 4 only if (i) every P1 eq hash equals the R eq hash for the same mode, kind and concurrency (upstream claims the same bits; a difference stops P1), and (ii) the P1 corpus median tasks/GPU-h > 1.01 x the R median and both P1 runs validate the same task ids as some R run. Otherwise P1 is recorded as screened out, and R's record is unaffected.

## Amendment 3, 2026-12-13 08:05 (host disturbance during F r1, declared before any corpus grade is read)

`20261213-074315-cr15-corpus-F-r1` ran while the host copied 58 GB of a running VM's disk image (an unrelated data-recovery action, 08:02:07 to 08:03:17, container paused for the copy). The run stays in the record and in the matched set. Rule fixed now, before its numbers are read: if its tasks/GPU-h lies outside the range of the other two F runs by more than that range, one replacement F run is added after the last scheduled CR-15 job and the D2 reference median is then taken over all four F runs; both choices are reported. Its validated count is used as measured either way.

## Amendment 4, 2026-12-13 09:26 (P1 for the prefill variants; declared before these jobs)

Section 3 row P1 names F and R only; the flag `--prefill 8192` changes prompt partitions, so Rp's and Fp's P1 is measured at their own flag: the CR-14 prefix bench (`KIND=prefix`, spec 8) with `PREFILL=8192` on rc2 (Rp) and on the incumbent (Fp), and Rp's replies are compared with Fp's in each mode under the same classification rule (an Rp reply that differs from Fp's in the same mode is a new regression and rejects Rp). Rows D5, D6 and the Tier 0 parts of D7 are engine-identity evidence: Rp shares R's engine identity and takes R's; Fp's engine is the incumbent, which has no CR-08 Tier 0 prefix run (its build has no host pool), so Fp's D6 is unmeasured unless it can be measured, and Fp is PROVISIONAL on D6. No threshold changed.

## Amendment 5, 2026-12-13 10:17 (D8 capacity run, declared before the job)

D8's elastic capacity probe runs on rc2 with the release indexer (FP32; the CR-07 job scripts passed `--indexer fp8`, so CR-07's 8.39M figure was not taken at the release indexer). Two runs of `basin_capacity.py` (unchanged) on rc2, NVFP4 KV, dflash8: the CR-07 8M mixed shape `--slot-contexts 262144x16,1048576x4 --kv-resident 20480 --kv-ram-pool-mib 49152`, and the release shape without tiering cannot be probed by this tool (it requires `--kv-resident`), so the release configuration's capacity is the engine's own admission line in every corpus run (`elastic slots=6 ceiling=897024`). Reported, not gated (D8).

## Amendment 6, 2026-12-13 10:19 (C1 for Rp, declared before the job)

C1 is not inherited by flag variants: cancellation stops a read between prefill chunks, and `--prefill 8192` changes the chunks. `cancel_probe.py` fixes `--prefill 16384`; a copy `tools/crown/jobs/cr15_cancel_probe.py` takes `--prefill N` (default 16384, so the R runs' behaviour is unchanged) and the C1 job runs it on rc2 at 8192, native and dflash, twice each, same pass rule. Fp's C1 cannot be measured (the incumbent refuses `--kv-ram-pool-mib`: job `20261213-074333-cr15-cancel`, its own line `command line: --kv-ram-pool-mib is not an engine flag`) and stays unmeasured.
