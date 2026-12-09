# FIRST LIGHT readiness (FL-01): nothing here is authorized or executed
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
Continues from `019a9d3`. No GPU was used. `esnixi`, Inkling and OmniRoute were not touched; no remote host was contacted, nothing was built, pushed or published. Labels: **[S]** read from the pinned engine source, **[V]** verified here on this machine, **[D]** derived, **[U]** unverified until a GPU run.

## 1. Defects found in the frozen FL-01 plan, and their fixes
Reading the plan against the pinned source (`53aa09a6`) showed that the plan as committed in IGNITION would not have produced a first token. Each was fixed in `tools/firstlight/gen_specs.py` and is covered by `tests/quantize/test_fl01_plan.py`.

| # | Defect in the IGNITION plan | Evidence | Effect if run | Fix |
|---|---|---|---|---|
| 1 | argv was `basalt generate --model ...` | `src/program/cli/arguments.cpp` rejects an unknown word with `unknown argument`; `basalt generate` is only a log label. `--version` is accepted only as `argc == 2` [S] | every engine step exits 2 | no subcommand; the argv starts at `--model` |
| 2 | no `--expert-profile` | `--spec` needs the device residency table (`load/decode.cpp:62`, `decode/verify/lifecycle.cpp:143`); the engine ships a profile only for `qwen4exp-48x512` (`cli/options.cpp`). This pack is 40x256 (upstream issue #1256) [S] | exit 2 after the model was loaded | `results/firstlight/expert-profile-qwen4exp-40x256.prof`, a uniform placeholder in the engine's own writer format (`tools/firstlight/make_expert_profile.py`, 81,940 B, SHA-256 `bcefd99c...`). Every (layer, expert) pair once, ranked round-robin over layers. It changes which experts sit in the VRAM tier, not routing |
| 3 | "fp16 KV" was never on the command line | `cli/options.cpp:83` defaults to fp16 [S] | none, but the plan did not state its configuration | `--kv fp16` is explicit |
| 4 | stdout bytes were compared for determinism | generate mode prints `prompt  :`, `output  :`, then `decode ... in X ms` and `prefill ... in X ms` at the end of the run (`cli/report.cpp:152`) [S] | the two runs could never be byte-identical, so the check would always fail | the generated token id lists are compared; stdout bytes are recorded only |
| 5 | EOS behaviour not captured | `stop_eos` is off unless `--eos-ids` is given (`decode.cpp:57`) [S] | 64 tokens always generated, EOS not observable | `--eos-ids 248046,248044` (`<|im_end|>`, `<|endoftext|>`, `generation_config.json`) |
| 6 | "after loading" had no marker | tokens are printed only when the run ends; the engine logs `session is up` after loading (`load/token_path.cpp:138`) [S] | no after-load memory sample | `fl_step.py --load-marker` (default that line); sample series written to `<step>.stdout.gpu.jsonl`; per-process GPU memory at peak; stdout and stderr are pumped through separate files with SHA-256 each |
| 7 | the 15 GiB delta check passed `actual_gpu_weight_residency` | | a large delta was read as proof of residency | `gpu_memory_delta_threshold` (passed/failed) is a lower bound only. `actual_gpu_weight_residency` is never `passed` automatically: it is `unevaluable` above the threshold, `failed` below, and lists allocation findings (peak within 512 MiB of the card, a low after-load figure, a missing `experts live in VRAM` line) |
| 8 | environment was inherited | `_run_commands` copied `PATH`, `HOME`, ... from the invoking shell, unrecorded | the plan hash did not cover what the process saw | `hermetic_env`: a command receives exactly its frozen `env` (PATH, HOME under the run root, `CUDA_VISIBLE_DEVICES=0`, `CUDA_MODULE_LOADING=LAZY`, no `LD_*`) |
| 9 | the engine behind `fl_step.py --` and its closure were not hashed | only `argv[0]` was hashed | a different binary behind the wrapper kept the hash | the program after `--` is hashed (`wrapped_executable`); the engine store path is a `tree` input; `FOXFIRE_CLOSURE_MANIFEST` is a file input; `fl_step.py`, `serve_probe.py`, `validate.py`, `executor.py`, `experiments.py`, `ledger.py`, `foxfire_env.py` and `pins/basalt.lock` are inputs |
| 10 | `/var/lib/foxfire/` (D3) was refused as a "system path" | `executor.PROD_PATH_PREFIXES` | preflight would reject the run root | `/var/lib/foxfire/` is allowed only when the output is also inside a declared `write_prefixes` entry; `/etc`, `/nix/store`, `/run` and every other `/var/lib` stay refused |

**MTP as configured.** `--spec 2` is kept. The engine also has prompt lookup on by default (`suffix_draft = 3`), and `normalize_speculation_options` then sets `mtp_max_t = 2` and widens the verify window to `spec = 4`. FL-01 leaves both untouched ("preserve the existing MTP configuration"); the effective window is recorded here so that a result is not misread. The drafter's Q2_0 experts are part of the pack.
**Not changed and not verified:** `--vram-reserve-mib 1024` is above the engine's Linux floor of 128 MiB (`serve/state.hpp`) [S]. The serve argv of FL-02 to FL-04 (`basalt serve MODEL ...`) is a real subcommand (`cli/serve.cpp`), but its server flags are not yet checked against `serve/config.py` and `--expert-profile` is the only flag added there. Those three plans are not ready for an authorization request.

## 2. Identity of the FL-01 plan
`recipes/foxfire/firstlight/fl-01-load-greedy.yaml`: canonical spec SHA-256 `54e38ed1e477a09f47fbd972dbbf1d84936ed2ae55817aebb1f2bf4061c01b80` (host independent; file SHA-256 `09dc5ff8ae94f77806548204c21780929219bb3d1e49fe8bd1bcbb5fe39d829d`; both in `results/firstlight/stage-manifest.json`). `plan_sha256` is computed on the host by `freeze`, because it covers the hashes of the engine tree, closure manifest, pack, interpreter and the host paths. It cannot be stated before staging.
Command shape (per step, wrapped by `fl_step.py`, hermetic env):
`ENGINE --model PACK --tokens-file results/firstlight/ids/greedy_short.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --eos-ids 248046,248044 --max-new {1,64,64}`
One GPU, one sequence, 8,192 tokens, the R0-Basalt pack, the 33-token authoritative prompt (`greedy_short`), one smoke token and two greedy completions of 64 tokens, no stdin, no network.

## 3. Owner decisions D1 to D4 (proposed, not accepted)
| | Proposal | Needs from the owner |
|---|---|---|
| D1 | `esnixi` (the RTX 5090 production host), inside an explicitly authorized window. Inkling (`inkling2-rtx.service`, port 18081) is stopped for the window and restored automatically | a window date and length, and who may stop production |
| D2 | build on a separate x86_64-linux host. `nixos-k3s-configs/modules/remote-build.nix` lists `gremlin-1` to `gremlin-4` as x86_64-linux builders (16 jobs each); whether these are the BeeLink systems was not verified. The build needs no GPU (section 4) | name the builder, and allow a `nix build` there |
| D3 | `/var/lib/foxfire/{repo,packs,engine,runs,stage}` owned by `vllm`, created by `systemd.tmpfiles` in `nix/module.nix` (a NixOS rebuild is needed; until then the owner creates the directories) | approve the path |
| D4 | the encoder (`encoding_qwen4.py`) defines prompt tokens. Basalt's default template is a diagnostic subject (FL-03) | none |

## 4. Deployment-independent build
**Does compilation need a GPU? No.** `nix/basalt.nix` builds with `-DCMAKE_CUDA_ARCHITECTURES=120`, which compiles for sm_120 without a device. The nix sandbox has no `/dev/nvidia*`; the engine's own CPU tests (`ctest -L cpu`, `basalt-cpu-tests`) run there. The derivation never runs the GPU parity programs [S: `nix/basalt.nix`].
**Pinned revisions.**
- engine: `jesdga95/basalt@53aa09a656f1d754ac9bdcc9ed01a174c100c1ac` (flake input, `flake.lock`), patch series `patches/basalt/series` = `0001-convert-read-an-F32-PLE-scale-PR1257.patch` (SHA-256 `182a23ce...`). `patch --dry-run` applies it cleanly to a `git archive` of the pin [V]. It touches only `tools/convert/*.py`; no C++ or CUDA file changes, so the binary is the pristine `53aa09a6` build.
- nixpkgs `2786a2a72088ecf32aea5b3ec52099e6a7cff78f` (the revision esnixi runs, so CUDA store paths are shared), `cudaPackages_13_3`: nvcc 13.3.73, cudart 13.3.29, libcublas 13.6.3.23. Compiler: gcc 15.3 (nixpkgs default for this revision).
- flags: `-GNinja -DBASALT_MODELS=qwen4exp -DCMAKE_CUDA_ARCHITECTURES=120 -DCMAKE_BUILD_TYPE=Release -DBUILD_TESTING=OFF`, `-j8`.
**Identities, computed locally without building [V].**
- derivation `/nix/store/r1kzd12bhvlvcdzlv27dlqgv954851g1-basalt-qwen4-0.6.2.drv`
- output `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2` (input-addressed: any host that builds this derivation produces this path; the output bytes are checked by `bin_sha256`, recorded after the build)
- `nix build --dry-run`: 26 derivations to build (the CUDA 13.3 nvcc, cudart, cublas, cccl, nvrtc, crt and nvvm packages are repackaged NVIDIA redistributables, plus the engine) and 194 paths to fetch from cache.nixos.org (698 MiB download, 2.7 GiB unpacked, mostly the stdenv bootstrap).
- the window tool: `.#packages.x86_64-linux.window` = `/nix/store/73x5bi2hlr8k9hcaa9zpqyhb2vf353vj-qwen4-window (output)` (PATH pinned for transient units).
**Why not build here.** This machine is `aarch64-darwin` with no remote builder (`nix config show` lists none), so an x86_64-linux build cannot start here. **Remaining:** the artifact has not been produced; `bin_sha256` and `closure_sha256` in `results/firstlight/stage-manifest.json` are `null` until it is.
**Commands (on the chosen builder, after the owner names it).**
```
git clone <repo> foxfire && cd foxfire && git checkout <the committed revision>
nix build .#basalt --print-out-paths --no-link          # must print /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2
nix build .#basalt-tests --no-link                       # runs ctest -L cpu in the sandbox (no GPU)
python3 tools/deploy/foxfire_stage.py record-build results/firstlight/stage-manifest.json /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2
python3 tools/deploy/foxfire_stage.py closure /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2 --out results/firstlight/closure-manifest.txt
nix build .#window --no-link
```
**Runtime closure.** `nix path-info -r` of the output, one `narHash size path` line each, sorted, hashed (`foxfire_stage.py closure`). Libraries come from RUNPATH entries into the store plus `/run/opengl-driver/lib` (libcuda from the host driver, via the `autoAddDriverRunpath` hook); the plan carries no `LD_LIBRARY_PATH`. [U] until the binary exists: `readelf -d bin/basalt` should show `libcudart`, `libcublas`, `libstdc++` and the driver runpath only.

## 5. Staging (before any window; no GPU, no production stop)
Authorization part A (below) covers it. All of it can run while Inkling serves; it competes only for disk, network and some host RAM.
1. On the host: `df -h /var/lib/foxfire /nix/store`; need at least 60 GiB free (pack 41.4 GiB, engine closure about 3 GiB, run outputs under 1 GiB, margin).
2. Create `/var/lib/foxfire/{repo,packs,engine,runs,stage}` (`install -d -o vllm -g vllm -m 0750`).
3. Engine and window tool: `nix copy --from ssh://<builder> /nix/store/z9z0...-basalt-qwen4-0.6.2 <window path>` run on the host. This adds store paths only; no profile or generation changes, no `nixos-rebuild`.
4. Pack: copy once to `/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt` (44,442,523,556 bytes) at low priority (`nice -n 19 ionice -c3 rsync --partial`), then hash it on the host. Never during the window.
5. Repo checkout of the committed revision into `/var/lib/foxfire/repo` (`git archive | tar -x`), so `cwd: .` and every relative input exist.
6. Verify, read-only: `python3 tools/deploy/foxfire_stage.py verify results/firstlight/stage-manifest.json --root /var/lib/foxfire --require-build` must end with `STAGING OK`. It checks pack size and SHA-256 (`6dd4272a...45aa`), engine binary SHA-256, closure SHA-256, profile and prompt SHA-256.
7. Freeze and hash (no execution): the environment and the freeze command are in `docs/FL01_OWNER_AUTHORIZATION_REQUEST.md`.

## 6. Expected GPU and host allocation (FL-01; [D], for comparison with the measurement)
| category | expected | source |
|---|---:|---|
| routed experts, NVFP4 (VRAM tier, filled in profile order; the rest page-locked in host RAM) | 16.9 GiB if all fit | pack `experts` 16.875 GiB; `dispatch.cpp:113` prints the split |
| dense tensors, QSA, GDN, shared experts, head, embedding | 2.83 GiB | pack inspection |
| MTP drafter (Q2_0 experts + dense) | 0.275 GiB | pack inspection |
| hc8 int8 hyper-connection copies | 0.35 GiB | pack inspection; whether the BF16 copies are also in VRAM is [U] |
| main KV, fp16, 8,192 cells, 10 QSA layers | 160 MiB | 2,048 B per cell per layer |
| indexer pooled keys, FP32 | about 10 MiB main plus the drafter's unused copy | `idx_pooled` rows = cells/4 + 2, 512 B each |
| drafter KV (persistent), rope tables, GDN state (62.8 MiB), PLE history, prefill workspace (chunk 256), graphs | well under 1 GiB together | `docs/KV_ALLOCATION_MODEL.md` |
| CUDA context and lazy kernel modules | about 0.5 GiB | |
| engine reserve | 1,024 MiB left free | `--vram-reserve-mib 1024` |
| host: PLE n-gram table (Q8_0) | 20.27 GiB, host-resident | pack inspection |
Expect an after-load figure in the low-to-mid 20s of GiB and a peak at most a few GiB above it. A result far from this is a finding to record, not a failure by itself; **the threshold in `validate.py` is only a floor**.

## 7. Production protection and automatic restoration
Mechanisms already tested offline and extended here (`tools/deploy/qwen4-window.sh run`, 38 offline tests, `bash tests/deploy/test_window.sh`). The owner approves the use; nothing runs without it.
- **Before anything is stopped** (`run` refuses and changes nothing if any item fails): production unit active and `/health` answering; no window armed; no deadman pending; no more than `ACTIVE_CONN_MAX` (default 0) established connections to port 18081; **the 5090 lease `/run/arcane-gpu/5090.lock` must be held** (a free lease means the convention is not in force); production's unit text, `ExecStart` identity, binary SHA-256, model file size and mtime (`HASH_ARTIFACTS=1` hashes them), GPU processes and connection count are written to `/var/lib/qwen4-rtx-exp/window/prod-record-*.txt`.
- **Independent recovery, all armed before production stops, none needing SSH:** (1) a transient deadman timer that runs `close` at max + grace; (2) a transient watcher unit `foxfire-fl-watch` that closes the window when `foxfire-fl.service` ends; (3) `ExecStopPost=+qwen4-window restore-prod` on the FOXFIRE unit, which starts production on every exit path (success, non-zero exit, crash, timeout, stop); (4) `RuntimeMaxSec` on the FOXFIRE unit, SIGINT first then SIGKILL after 90 s; (5) the unit is never `wantedBy` anything, so a reboot returns the host to production.
- **FOXFIRE cannot take the GPU while Inkling owns it:** production's launcher holds the lease for its lifetime; FOXFIRE runs as `flock -n LEASE command`, which fails at once if anything holds it, and production's memory must fall under 1,500 MiB before the unit starts. Both conditions have to hold.
- **After the restore** (`close`): production unit active and healthy, `ExecStart` identity equal to the recorded one, **GPU ownership** (every compute process belongs to `inkling2-rtx.service`'s cgroup, at least one exists), `GET /v1/models` answers, and an optional one-token request to the production endpoint (`PROD_PROBE_URL`, `PROD_PROBE_BODY`). Any failure is reported as `RESTORED BUT NOT VERIFIED` with exit 1; there is no retry loop and no kill by name.
- OmniRoute routing is not read or changed. The script never mentions it (tested).
- **Not verified, needs the host:** the NixOS `qwen4-window` package must be installed (`nix profile install` of the window derivation, or `services.qwen4-rtx-exp.enable` which also creates `/var/lib/foxfire`); `systemd-run --property=ExecStopPost=` behaviour on the host's systemd; `vllm` write access to `/var/lib/foxfire/runs`; that `ss` sees production's connections as expected. Run `qwen4-window record-prod` first (read-only) and read its output.
- Window length (reconciled for 30 minutes): `version` 60 s plus three engine steps of at most 420 s each is 1,320 s of step timeouts, inside `run 1500` (RuntimeMaxSec); the deadman closes the window at 1,500 + 300 = 1,800 s. Restoring production is seconds on this host (Inkling stops in 2 to 5 s when idle, `ready` in 3 s, weights loaded in about 10 s; `TimeoutStopSec` is 10 min, so the idle-connection precondition matters). The second and third engine loads read a warm page cache; the one-token `load` step is kept as the cheapest abort point and not merged, so the experiment's correctness checks are unchanged.

## 8. Chat template and authoritative prompts (FL-03 prerequisite, not FL-01's)
`tools/firstlight/qwen4_prompt_adapter.py` renders an OpenAI-style request through the checkpoint's `encoding_qwen4.py`, segment by segment (data never `allow_special`), with no defaults of its own. `tools/firstlight/prompt_parity.py` compares token ids on 26 cases: system, multi-turn, assistant reasoning, five effort modes plus thinking flags, generation prefixes (including the pre-closed think block for `off`), tool declarations with and without a system message, tool responses, structured-output requests, Unicode, control-token text inside user and tool data, empty content, a long prompt, and conversation continuation; plus two requests both must refuse. Record: `results/firstlight/prompt_parity.json` (SHA-256 in git).
- Result: the adapter over the pack's tokenizer equals the encoder over an independent tiktoken build of the checkpoint tokenizer on **26 of 26** cases, and both refuse `medium` and the `enable_thinking=False` + `high` conflict. This also checks Basalt's tokenizer against tiktoken on these strings.
- **The server's default template differs on 17 of 26 cases**, including the default effort (it renders `xhigh`, rewrites `high` to `xhigh`, accepts `medium` and conflicts), every tools case, every structured-output case, and it **lets user data spelling `<|im_end|>` become control tokens** (it tokenises the rendered string with special tokens on). FL-03 keeps this as the diagnostic subject.
- Not done: the adapter is not wired into the Basalt server (a patch to `serve/prompt.py`, a later patch-series item). Promotion criterion: the parity record `promotion_criterion_met: true` for the committed encoder SHA-256 plus a server `/tokenize` and `/v1/chat/completions` parity run (FL-03 with the adapter). The tiktoken run needs `tiktoken` (not in the pinned Python); the committed record is checked by tests, and the live run is skipped when `tiktoken` is absent.

## 9. Remaining blockers for FL-01
1. **Engine artifact not built.** Needs the owner's D2 answer and a Linux builder (about the 26 derivations above; CUDA redistributables download from NVIDIA).
2. **Staging needs write access to `esnixi`** (store paths, 41 GiB of pack, `/var/lib/foxfire`). Authorization part A.
3. **Maintenance window** (part B), with production stopped for the run.
4. **Unverifiable until a GPU run:** that the engine accepts the pack, the placeholder profile's effect on the VRAM tier, the `session is up` and `experts live in VRAM` lines (read from source, not observed), `ss`, systemd properties on the host.
5. The two `expert-profile`-dependent plans FL-02 to FL-04 are unverified (section 1).
6. Fixed here: `test_ledger_refuses_any_path_inside_the_inkling_repository` failed on the generated example `rel='..'`, which resolves to the repository's parent and is correctly not forbidden; the test now excludes paths that climb out (the guard is unchanged).

## 10. Order of work
1. Owner answers D1 to D4 and approves part A. 2. Build and record identities on the builder. 3. Stage and `verify` on the host. 4. `freeze` on the host; owner reads the plan. 5. Owner approves part B and records the single-use authorization for that exact `plan_sha256`. 6. `qwen4-window run`. 7. Production is restored by the host; read `validate.py`; request FL-02 to FL-04 separately.
