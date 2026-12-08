# FOXFIRE feedback loop: where builds and tests run, what they cost, what to run

Date 2026-12-08. Branch `infra-feedback`. Scripts: `tools/infra/`. Raw measurements and the long notes (not in git): `.agents/tasks/foxfire-infra/measurements/` (`tests-and-audit.md`, `builds-and-feedback.md`, `raw-tests/`, `raw-builds/`).
Nothing here needed a persistent NixOS change, a service restart, or a touch on esnixi. esnixi was only read (`uptime`, `free`, `df`, `/etc/nix`).

## 1. Answer first

* **Bottleneck of the test loop:** one test. `test_b1_lifecycle_part_of_the_graph_finishes_and_each_cell_owns_its_server` runs 138 s alone on a gremlin (150 s on the Mac) and mostly waits (29 % of one core). It cannot be split, so the full suite plateaus at about 141 to 145 s on 1, 2, 3 or 4 gremlins. Extra nodes do not shorten one run.
* **Bottleneck of the build loop:** the tail of each engine build. The last 17 of 430 ninja steps (the largest CUDA translation units) take 3 min 10 s of 9 min 28 s, mostly on one core. Host CPU averages 56 to 71 % of 22 threads. More jobs do not help. This is a source-layout issue, not an infra one, and was left alone.
* **Bottleneck of source change to GPU readiness:** engine build (95 % of the time to a closure), then the host freeze on esnixi (299 to 409 s, recorded in PHOENIX commits, not re-measured).
* **Biggest wins available now:** run the suite on one gremlin with 8 namespace-isolated shards (144 s versus 1,117 s on the Mac, 7.8x); reuse existing outputs instead of rebuilding (1.2 s versus 568 s); root candidates before the 2026-12-14 00:00 GC, because a rebuilt candidate has different bits.
* Four gremlins are for running several revisions or builds at once, not for a faster single suite.

## 2. Measurement tables

All figures are wall-clock, measured, unless a cell says estimated or blocked. Single runs, no repeats, except where two values are given.

### 2.1 Build time by engine and toolchain (idle gremlin, `nix build`, 430 ninja steps per engine)

| derivation | toolchain / arch | node, mode | elapsed |
|---|---|---|---|
| hawkeye2 engine | CUDA 13.3, "120" | gremlin-4, check mode | 568 s |
| up07-r0d (U7) | CUDA 13.3, "120" | gremlin-4, check mode | 580 s |
| U7 | CUDA 13.3 | gremlin-3, check mode | 1,068 s (gremlin-3 carries k3s tenants, about 3 cores) |
| r0d-cuda135 (C5) | CUDA 13.5, "120" | gremlin-4, plain | 400 s |
| r0d-cuda135-real | CUDA 13.5, "120-real" | gremlin-4, check mode | 395 s |
| C5 | CUDA 13.5 | gremlin-3, plain | 738 s (same tenant noise) |
| ffloop (new candidate via `mkCandidate`) | CUDA 13.5, "120-real" | offloaded by nix from gremlin-4 to gremlin-1, plain | 416.6 s including 218 MB copy back |
| hawkeye2-cpu-tests | CUDA 13.3 | gremlin-4, plain | 699 s (944 steps, `ctest -L cpu` 117/117) |
| any engine on stabulous | n/a | blocked | not measured: the Mac cannot build x86-64 CUDA derivations and has no builder entry (see section 7) |
| any engine on esnixi | n/a | blocked | esnixi is off limits while BREAKOUT runs |

CUDA 13.5 builds the same source 31 % faster than 13.3 (400 s versus 580 s, same node). `120-real` versus `120`: no measurable difference on gremlin-4. One read-only `uptime; ps` sample was taken on gremlin-1 before the HAWKEYE2 record existed (no build, test or store operation; a slip). All builds and tests on gremlin-1 came after `exec/hawkeye2/` held the HAWKEYE2 record, export and checksums.

### 2.2 Test runtime by node count (full suite, 1,997 collected tests)

A Linux worker runs 1,987; the 10 tests that need unshippable inputs (44 GB packs, safetensors shards) run on stabulous concurrently (36 s). "Shard" is a pytest process in its own pid and net namespace, 8 per node.

| setup | elapsed | result |
|---|---|---|
| stabulous, 1 process | 1,117 s (18:37) | 1,993 passed, 4 skipped |
| stabulous, xdist -n 4 | 274 s | 1 flaky failure |
| stabulous, xdist -n 8 | 251 s | 5 flaky failures |
| stabulous, xdist -n 12 | 240 s | 3 flaky failures |
| 1 gremlin, 1 process | 1,065 s | 1,948 passed, 39 skipped |
| **1 gremlin, 8 shards** | **144 s** (two runs: 145, 144) | 0 failed |
| 1 gremlin, 4 shards | 311 s | 1 flaky failure |
| 1 gremlin, 16 shards | 147 s | 4 flaky failures |
| **2 gremlins** | **141.9 s** | 0 failed |
| 3 gremlins | 141.9 s | 1 flaky shard failure |
| **4 gremlins** | **143.4 s** | 0 failed |
| scheduler end to end, 1 node (gremlin-2, picked by `sched.py`) | 159 s tests, 216 s from command to result including 55.9 s staging from the Mac | 0 failed, local 10 resource tests passed |
| scheduler end to end, 2 nodes (gremlin-2, gremlin-3; gremlin-4 reserved and skipped) | 143.8 s tests; staging 1.3 s (gremlin-2 to gremlin-3, the Mac stage had been done in the failed first attempt, 59 s) | 1 failure on gremlin-3: `test_a3_whole_graph...` (passes alone in 60 s, section 6) |

Why more nodes do not help: LPT gives the 138 s test its own shard on every node count. The next-longest tests are 64, 57 and 52 s. Shrinking that one test (look at its sleeps and timeouts) is the only way to go below about 140 s.

### 2.3 CPU utilization and peak memory

| run | CPU: process tree (100 = one core) / host avg, peak | peak memory |
|---|---|---|
| stabulous 1 process | 45.6 % / 20.9 %, 99.8 % | tree 3.9 GB; host used 103 GB (ds4-server wires 83 GB) |
| stabulous xdist -n 4 | n/a / 35.9 %, 100 % | tree 6.0 GB |
| stabulous xdist -n 12 | n/a / 40.6 %, 100 % | tree 10.4 GB |
| 1 gremlin, 1 process | 57 % / 8.9 %, 85.5 % | tree 0.67 GB; host 40 GB with k3s |
| 1 gremlin, 8 shards | 290 % / 25.3 %, 96.6 % | tree 2.9 GB; host 25.0 GB |
| 1 gremlin, 16 shards | 468 % / 35.3 %, 99.9 % | tree 4.9 GB |
| 2 gremlins | tree 228 and 264 %; host 33.8 and 23.4 % | tree 2.8 and 2.6 GB |
| 4 gremlins | tree 97 to 367 %; host 13.5 to 39 % | tree 1.9 to 2.2 GB each |
| engine build, CUDA 13.3, gremlin-4 | host 56 % / 98 % | host used 31.7 GB (baseline 21 to 25 GB) |
| engine build, CUDA 13.5, gremlin-4 | host 71 % / 92 % | host used 35.8 to 37.4 GB |
| cpu-tests build, gremlin-4 | host 61 % / 100 % | host used 31.5 GB |

Memory budget derived from this: a test node needs about 3 GB over baseline (the scheduler claims 8 GB), a build needs 8 to 16 GB over baseline (the scheduler claims 20 GB), plus 10 GB headroom. Two builds fit on one 93 GB gremlin; four do not once k3s is counted. Never more than two builds on a node were run.

Storage and network (short samples): gremlins' disks are 44 to 55 % of 3.6 TB; esnixi 77 % of 2 TB. The Mac reaches the gremlins through a userspace WireGuard tunnel (`wireguard-go`, about 180 % CPU).

### 2.4 Artifact transfer time

| transfer | size | time |
|---|---|---|
| Mac to gremlin, one ssh stream | 1,000 MB | 60.5 and 62.4 s (**16.5 MB/s**) |
| gremlin-4 to gremlin-2, one ssh stream | 2,000 MB | 7.7 s (**258 MB/s**) |
| stage test tree (1.9 GB inputs plus clone) Mac to 1, then 3 gremlins in parallel | | 115 s and 160 s; 55.9 to 59 s seen via `sched.py` for one node |
| stage test tree gremlin to gremlin | | 1.3 s (sched.py, incremental) to 8 s (cold) |
| flake tree to builder (only files the flake reads) | 0.9 MB | 0.3 s (full tracked tree 57 MB: 1.9 s) |
| HAWKEYE2 build closure, ssh-ng into an empty store | 8.0 GiB, 539 paths | 42.5 s (194 MiB/s) |
| same copy again | 0 paths | 0.58 s |
| engine closure export and import | 1.05 GB, 18 paths | 6.4 s |
| one engine output export, import, verify | 218 to 276 MB | 1.7 s, 0.5 s, 0.2 s (zstd -3 shrinks to 44 to 99 MB) |
| engine output to esnixi | 218 to 276 MB | **estimated 17 to 34 s** via the Mac (16.5 MB/s per leg), 2.5 s at 1 Gb/s direct; **blocked**: esnixi network and import speed not measured (off limits) |

### 2.5 Cache hit rate

| case | result |
|---|---|
| warm ssh-ng repeat of the 539-path closure | 539 of 539 hit |
| build inputs already on gremlin-2/3/4 for HAWKEYE2 | 100 % (nothing to fetch) |
| build inputs present for the CUDA 13.5 derivations before any copy | 93 % (gremlin-3), 83 % (gremlin-4) |
| closure presence versus gremlin-1's 539 paths | gremlin-3 530, gremlin-2 530 (98.3 %), gremlin-4 441 (81.8 %) |
| cold store with only cache.nixos.org (`--dry-run`) | 194 paths (698 MiB) hit; 25 derivations plus the engine would be built, among them every CUDA component. 88.6 % of non-engine units hit, the toolchain misses entirely |

No shared cache (nix-serve, attic, harmonia) exists. None was added. One gremlin serving its store over `ssh-ng` is enough: it keeps narHash, needs no signing (gremlins run `require-sigs = false`), and moves at disk speed.

### 2.6 Rebuild avoidance

| case | with reuse | without |
|---|---|---|
| request an existing output through the gremlins' own builder config | 1.2 s | 568 s |
| rerun `source_to_closure.sh` on an unchanged candidate | 1.3 s build phase | 416.6 s |
| `sched.py build ../convergence2 packages.x86_64-linux.basalt-up07-bck` (output existed) | 1.59 s build, 3.78 s total on gremlin-2 | about 400 s |

**Rebuilding does not recover a candidate.** 7 of 7 rebuilds compared against gremlin-1's outputs differ (4 in check mode, 3 plain builds with a different narHash), also seen earlier in PHOENIX (C5 `845175a0` rebuilt as `efc2e9a2`). Compiler flags were not touched. A candidate lost to GC can only be restored from a copy.

### 2.7 Source change to GPU readiness

| phase | time | status |
|---|---|---|
| stage flake tree | 0.3 s | measured |
| `nix eval` drvPath (same drvPath from minimal and full tree) | 0.6 to 1.0 s | measured |
| missing inputs on the builder | 0 s warm, 42.5 s cold | measured |
| engine build | 395 to 417 s (13.5), 568 to 580 s (13.3) | measured |
| cpu-tests build (second gremlin, concurrent) | 699 s (13.3) | measured; not on the shipping path |
| export, import, verify | 0.8 to 1.7 s, 0.5 s, 0.2 s | measured on gremlins |
| ship to esnixi | 3 to 26 s | **estimated** (esnixi off limits) |
| host freeze on esnixi | 299 s, 332 s, 409 s | recorded in PHOENIX commits, not re-measured |

| scenario | source change to closure on esnixi | to "GPU experiment can start" |
|---|---|---|
| CUDA 13.5 "120-real" candidate, idle warm gremlin | about 425 to 450 s | **about 12 to 14 min** (estimated), cpu-tests gate concurrently on a second gremlin |
| CUDA 13.3 candidate | about 580 to 625 s | about 15 to 17 min (estimated) |
| all steps in series | | about 25 min (estimated) |
| output already built | about 5 s plus shipping | freeze only, about 5 to 7 min (estimated) |

Not measured at all: the freeze internals and any step on esnixi.

### 2.8 Inference isolation on stabulous

`ds4-server` probe (8-token greedy completion every 2 s). A quiet baseline of 0.175 s was seen once; afterwards the machine was never that quiet. Idle median 1.65 s (max 2.75 s). With xdist -n 4: median 1.36 s, max 4.19 s; -n 8: 1.65 s, max 4.25 s; -n 12: 1.28 s, max 4.55 s. No effect separable from idle noise, but samples are few. Memory is the tighter limit (127 GB used, ds4 wires 83 GB; xdist peaks of 6 to 10 GB). **Cap on stabulous: 4 xdist workers, quick look only.** The suite does not need to run there.

## 3. The /tmp failure

`test_gridlock_critical_path.py::test_index_copy_is_under_tmp_only_and_leaves_the_source_untouched` asserted that `ROOT/"results"/"not-allowed"` is rejected as outside /tmp. In any checkout under /tmp (a staged tree on a worker) that path is legal and the test fails with "DID NOT RAISE ValueError". The negative case now uses `/usr/not-allowed`. Not reproduced in the main worktree layout; if the failure seen elsewhere came from a /tmp checkout, this is the cause. A second environment problem found on NixOS: the flightcheck sandbox `PATH` had no `ps`, which failed 9 tests; the real `ps` directory is now appended.

## 4. Scheduler (applied, in `tools/infra/sched.py`)

Plain ssh, `/proc` reads and small files. No daemon. K3s is present (4 nodes) and `kubectl` works from the Mac, but it was not used: it would add images, manifests and a second place where state lives for a job that ssh and nix already do.

Allocation is per call, never fixed:

* **Skipped** node: reserved (`~/.foxfire-reserved` on the node, optional `until <epoch>`, or `FOXFIRE_RESERVED=h1,h2`), 1-minute load above 0.5 per core, a `ninja`/`nvcc`/`cc1plus`/`cicc`/`ptxas` process running, unreachable, or not enough memory.
* **Memory:** free = `MemAvailable` minus memory claimed by live leases on that node minus 10 GB headroom. A test job claims 8 GB, a build 20 GB. A lease is a file in `~/.foxfire-leases` with an expiry (3 h); finished runs delete it, crashed runs expire.
* **Choice:** each job goes to the eligible node with the most unclaimed memory, then lowest load. Two builds therefore share a node only when the memory allows it.
* **gremlin-1** holds the primary candidate store and is out of the default pool (`FOXFIRE_HOSTS="gremlin-1 gremlin-2 ..."` opts in). To keep a node free for BREAKOUT: `sched.py reserve gremlin-1 --hours 12 --why BREAKOUT`.
* **Transfers:** the tree is staged from the Mac at most once (16.5 MB/s link) and only if no picked node already holds that commit (`ff-stage/.ff-ref`); the other nodes copy from it gremlin to gremlin (258 MB/s). Builds stage 0.9 MB and move closures only over `ssh-ng` between gremlins. Nothing is moved to the Mac.
* **Tests** run in the foreground (`test_firstlight` needs SIGINT delivery). The exit code is non-zero if any shard, node or local resource test fails (changed in this branch: `run_shards.py` and `run_cluster.py` used to exit 0 on failed shards).
* Builds go through `source_to_closure.sh`: Nix may still offload to another machine in the gremlins' `/etc/nix/machines` (an unprivileged user cannot change `builders`), so the build log, not the picked node, says where compiling happened.

End-to-end check, 2026-12-08, on idle gremlins:

| step | result |
|---|---|
| `sched.py status` | gremlin-2/3/4 eligible; gremlin-1 not in pool |
| `pick --jobs test,build,build` | gremlin-4, gremlin-4, gremlin-2; leases visible in `status` (claimed 28 GB on gremlin-4), cleared afterwards |
| `reserve gremlin-4`, then `test --nodes 2` | gremlin-4 skipped, nodes gremlin-2, gremlin-3 chosen, staged, sharded, leases released |
| `test --nodes 1` | gremlin-2, 216 s total, 0 failed |
| `build ../convergence2 packages.x86_64-linux.basalt-up07-bck` | picked gremlin-2, existing output reused, 3.78 s, 3-day root `loop-000851` |

Not done: a fresh multi-node build through the scheduler (about 400 s each, not repeated; fresh builds of the same script were timed in 2.1). Two simultaneous builds picking two nodes was shown with `pick`, not with real compiles.

## 5. GC-root retention policy

Implemented by `tools/infra/gcroots.sh`, run on the node that holds the paths. Existing roots (`gcroots-hawkeye2`, `gcroots-convergence2`, `foxfire-cuda135-roots`) are not managed or touched.

* **Roots:** `~/gcroots-foxfire-infra/<name>@<expiry YYYY-MM-DD>`, one indirect root per symlink, manifest `roots.tsv` (name, path, deriver, created, expiry, owner, host, closure kB).
* **Expiry:** 21 days by default; 30 days for BREAKOUT candidates (the 2026-12-08 roots below expire 2027-01-06); 3 days for loop outputs (`source_to_closure.sh` adds one per run). Renew with `remove` then `add`.
* **Bounds per node:** 40 roots, 60 GB (closure sizes are summed per root, so shared paths count twice; the cap is conservative). `add` refuses beyond that.
* **Two copies:** a candidate that evidence depends on is rooted on gremlin-1 (existing roots) and at least one other gremlin. `replicate_roots.sh` copies with `nix copy` and refuses any path whose narHash differs from the source.
* **Toolchain:** `gcroots.sh add-inputs NAME DRV` roots a text path whose references are the derivation's 522 to 538 build inputs, so the compiler closure survives. Rooting only an engine keeps its runtime closure, not nvcc.
* **Cleanup command:** `bash ~/ff-meas/gcroots.sh expire` lists expired roots; `... expire --apply` removes only those symlinks. It never runs a GC and never deletes a store path. `... dead` prints what the next GC would delete.
* **Never:** `nix-collect-garbage` is not run by any script here. The existing weekly `nix-gc.timer` (Mondays 00:00, `--delete-older-than 14d`) is untouched; the next run is **2026-12-14 00:00**. A read-only `--print-dead` on gremlin-1 lists 358 paths it would delete, including four candidate outputs (`batch-a-check`, `hawkeye-cpu-tests`, `bcf`, `hawkeye2-gpu-tests`) and 55 CUDA toolchain paths. Three of the four are rooted on gremlin-4, `hawkeye-cpu-tests` on gremlin-3.
* Evidence-bound outputs named by BREAKOUT or ledger manifests do not expire on their own: keep them under their owner roots.

Roots created (all expire 2027-01-06 unless noted):

| node | roots |
|---|---|
| gremlin-3 | `hawkeye2`, `hawkeye2-cpu-tests`, `ba`, `hawkeye-orig`, `u7`, `up07-r0d-cuda135`, `hawkeye-cpu-tests`, `inputs-hawkeye2-buildinputs` (538 inputs, 7,977 MiB) |
| gremlin-4 | `hawkeye2`, `ba`, `hawkeye-orig`, `u7`, `up07-r0d-cuda135-real`, `inputs-hawkeye2-buildinputs`, `inputs-real135-buildinputs` (522 inputs, 8,131 MiB), `loop-235312` (expires 2026-12-10) |
| gremlin-2 | `loop-000851` (expires 2026-12-11, from the scheduler build test) |
| gremlin-1 | none added |

A caveat about my own builds: three plain builds put output trees with different bits under original store paths on gremlin-3 (`c2wdip7k...-r0d-cuda135-real`) and gremlin-4 (`srg316fy...-r0d-cuda135`, `gqcz7nkr...-hawkeye2-cpu-tests`). They are unrooted and the weekly GC will collect them on 2026-12-14. Until then a build dispatched to those nodes for those derivations returns those bits instead of gremlin-1's. Removing them now needs root (`nix-store --delete <path>`, no referrers); that was not done. Later work used check mode, which creates nothing new.

## 6. Isolation and flaky tests

Found by detection (port polling, process-table tracing, file-write tracing) and encoded in `tools/infra/`:

* Fixed ports (18190 to 18192, 18417, 18419): collide when two such modules share a host. Each shard has its own network namespace.
* Whole-process-table readers (`ps -A` in `test_proc_scope`, `test_restoration_lifecycle`, `test_profiler_lifecycle`, campaign controllers): each shard has its own pid namespace with a reaping pid 1 (`ns_run.sh`, `unshare --user --pid --net --mount-proc`, unprivileged).
* Mutators of the shared tree (`tests/test_regen_docs.py`, `test_campaign_specs.py::test_regeneration_is_byte_identical`): run in a private checkout copy (`mutators.txt`).
* 10 tests needing 44 GB packs or safetensors shards (`needs-resources.txt`): stay on stabulous.
* Linux-only tests run on Linux workers; macOS gets only xdist, which flakes on both OSes (`--dist loadgroup` via `exclusive_plugin.py`), so use it as a quick look, not a gate.
* Timing flakes under load, unfixed, all pass serially or in an 8-shard run: `test_campaign_q::test_rehearsal_*`, `test_campaign_o::*`, `test_campaign_rehearsal::test_engine_release_failure_is_fatal`, `test_ascension_fc_plans[E-B3]`, `test_profiler_lifecycle::*`, `test_fl02_04_rehearsal::test_server_failure_is_recorded_and_leaves_no_child`, and, seen once in the scheduler's 2-node run, `test_flightcheck_certify::test_a3_whole_graph_finishes_the_geometry_is_recorded_and_ambiguous_done_lines_give_no_rate` (assertion on an "ambiguous done-line set" negative; passed alone on the same node in 60 s). A failing run should be rerun once for the named tests before it is treated as a regression. 16 shards on 22 threads triggers more flakes; use 8.
* Leftover `basalt --stub-child serve` processes were found on the Mac after test runs; check `pgrep -f stub-child`.

## 7. Applied versus proposed

**Applied** (user-level, reversible, in the branch or in home directories):

* `tools/infra/*` scripts (staging, sharding, namespaces, scheduler, measurement, root management), committed on `infra-feedback`.
* Test fixes: /tmp-safe negative case, `ps` on the sandbox PATH.
* Worker environment per gremlin: `~/ff-pyenv`, `~/ff-procps` (nix build out-links from `tools/infra/pyenv.nix`), `~/ff-stage`, `~/ff-meas`, `~/ff-loop`.
* GC roots in `~/gcroots-foxfire-infra` on gremlin-2, 3 and 4 (section 5).
* Scheduler state: `~/.foxfire-leases/`, optional `~/.foxfire-reserved`; `accept-new` host keys added to `~/.ssh/known_hosts` on gremlin-2 for gremlin-3 (and similar) by the gremlin to gremlin rsync.
* Store paths copied into gremlin-3 and gremlin-4 by `nix copy` (additive).

**Proposed only, not applied** (each needs root, a NixOS edit, or an owner decision):

* Replace `nix-gc.timer`'s `--delete-older-than 14d` with a GC that respects the roots above, or confirm the roots suffice before 2026-12-14. Nothing here changes the timer.
* A real `builders` list on stabulous (trusted user, nix-darwin): lets the Mac dispatch `nix build` to a gremlin. Not needed with the ssh pattern used here.
* esnixi as substituter or a cache service: needs a NixOS edit and signing keys. Closure shipping stays `nix-store --export | ssh root@esnixi nix-store --import`.
* Delete the three bit-different unrooted outputs (section 5) with `nix-store --delete` as root.
* Shorten the 138 s lifecycle test, reorder the largest CUDA translation units first in the engine build, and look at the host freeze on esnixi after BREAKOUT. All are source changes or esnixi work.
* K3s as scheduler: judged not simpler.

## 8. Revert every user-level change

```
# gremlins (run per host): scripts, env, staging, results, scheduler state
ssh gremlin-N 'rm -rf ~/ff-pyenv ~/ff-procps ~/ff-stage ~/ff-stage-mut-* ~/ff-meas ~/ff-loop ~/.foxfire-leases ~/.foxfire-reserved /tmp/ff-pyenv.nix'
# GC roots (store paths stay until the next normal GC; no GC is run)
ssh gremlin-N 'rm -rf ~/gcroots-foxfire-infra'          # N = 2, 3, 4
# known_hosts: remove the lines the gremlin-to-gremlin rsync added (ssh-keygen -R gremlin-M) if unwanted
# Mac
rm -rf /tmp/ff-stage /tmp/ff-xdist /tmp/ff-meas /tmp/ff-e2e-tree
git -C <repo> worktree remove .worktrees/infra-feedback   # drops the branch checkout; the branch itself stays
```

Nothing was changed in `/etc`, `nix.conf`, NixOS configuration, k3s, `~/.ssh/config`, or on esnixi. No kube manifests exist, so nothing was replicated to 192.168.133.3.

## 9. Recommended default commands

From the infra-feedback worktree on stabulous.

```
python3 tools/infra/sched.py status                       # who is free, who is reserved or busy
python3 tools/infra/sched.py test                         # full suite on one picked gremlin, 8 shards, about 2.5 to 4 min
python3 tools/infra/sched.py test --nodes 2 --ref <sha>   # two nodes only when several revisions run at once
python3 tools/infra/sched.py build <flake-tree> packages.x86_64-linux.<attr> [<attr2> ...]   # each attr on its own node
python3 tools/infra/sched.py reserve gremlin-1 --hours 12 --why BREAKOUT     # keep a node free
python3 tools/infra/sched.py unreserve gremlin-1
# after every new candidate, on two nodes:
bash tools/infra/replicate_roots.sh gremlin-3 gremlin-1 30 NAME=/nix/store/...
ssh gremlin-3 'bash ~/ff-meas/gcroots.sh list; bash ~/ff-meas/gcroots.sh expire'   # expire --apply to remove expired roots
# stabulous quick look only (inference stays responsive): 4 workers
PYTHONPATH=/tmp/ff-xdist:tools/infra .venv/bin/python -m pytest -n 4 -p exclusive_plugin --dist loadgroup
```

Rules: build with CUDA 13.5 (`mkCandidate`); copy a candidate with `nix copy --from ssh-ng://gremlin-1 PATH` instead of rebuilding it; root it on two nodes the day it is built; ship to esnixi only with `nix-store --export | ssh root@esnixi nix-store --import`; never run the suite on esnixi or gremlin-1 while a BREAKOUT build or export is in flight (reserve the node).

## 10. Caveats

* Single runs. Build times differ between nodes by up to 1.8x because of k3s tenants (gremlin-2 and gremlin-3 carry load; gremlin-4 is the quietest).
* Test durations for sharding come from one serial Mac run; shard predictions stayed within a few seconds of measured shard times.
* numpy 2.5.4 and python 3.13.18 on the gremlins versus numpy 2.5.3 in the Mac `.venv`; no behavior difference except the NixOS path issue.
* gremlin-1 is measured only for the recorded builds, the four-node test row and one offloaded build, and only after the HAWKEYE2 evidence existed, apart from one read-only `uptime; ps` sample taken before it (no build, test or store operation). Anything on esnixi is estimated or blocked.
* The time-to-GPU-ready figures are estimates built from measured parts plus recorded freeze times.
