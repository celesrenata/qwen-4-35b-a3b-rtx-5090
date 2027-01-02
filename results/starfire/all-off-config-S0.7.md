# OPERATION STARFIRE S0.7 — production-equivalent all-off configuration record

## Parent correction (S0.7)

Appended by the integrating parent after this record was written.

- **What was corrected.** The worker's record already carried the LIVE production figures
  `--kv-resident 35260` and `--kv-ram-pool-mib 49152` throughout (§1 authority rule, §2
  flag table, §4 delta table, §6 argv, §7 cross-checks). The parent re-verified every
  occurrence against the authoritative source and found **no value correction was needed**;
  the documented `40960` appears in this record only as the explicitly-labelled nix-profile
  counter-value and the recorded `-5700` mismatch, never as a live figure.
- **Authoritative source.**
  [`results/foxfire-production-provenance-20261228.md`](../foxfire-production-provenance-20261228.md)
  ("Live process configuration", lines 46–64): host `esnixi`, service `foxfire-qwen4`, live
  args `--kv-resident 35260 --kv-ram-pool-mib 49152 --max-context 262144 --max-running 16
  --slot-contexts 262144x16 --prefill 8192 --kv nvfp4 --spec 8 --drafter dflash2
  --indexer-fp8 --greedy --gpu 0 --vram-reserve-mib 128 --vision dynamic --health-loading
  503`. The nix profile `f8h-hc16x256k`
  ([`deploy/foxfire/nixos/foxfire.nix`](../../deploy/foxfire/nixos/foxfire.nix)) still says
  `40960`; that documented value must never be used as the live figure. **Do NOT restore
  40960.**

The remainder of this record is unchanged from the worker's byte-exact text.

Date: 2026-12-28 (UTC). Audit-only record. No engine was built, no GPU was touched, no
production configuration was read or changed. Every value below was read from
[`deploy/foxfire/nixos/foxfire.nix`](../../deploy/foxfire/nixos/foxfire.nix),
[`results/foxfire-production-provenance-20261228.md`](../foxfire-production-provenance-20261228.md)
(the live-process record; host `esnixi`, service `foxfire-qwen4` — authoritative live args
`--kv-resident 35260 --kv-ram-pool-mib 49152`, see "Parent correction (S0.7)" above) and
[`tools/starfire/companion_memory_budget.py`](../../tools/starfire/companion_memory_budget.py).

## 1. What this record establishes

The launch configuration a STARFIRE screening harness must pass to reproduce the
**running** FOXFIRE production service — profile `f8h-hc16x256k` with one live
override — with every STARFIRE candidate gate OFF/absent. This is the configuration
record for the ladder's 15–25 minute candidate all-off equivalence leg
([`results/starfire/all-off-config-comparison.md`](all-off-config-comparison.md) §4;
[`results/starfire/S0.6-READINESS.md`](S0.6-READINESS.md) §7).

**Authority rule: the running configuration overrides the nix profile.** The live
`--kv-resident` is `35260`, not the nix profile's `40960`. The `-5700` mismatch is real,
recorded, and unresolved; `companion_memory_budget.py` refuses `40960` by name
(`admit()`, `kv_resident != LIVE_KV_RESIDENT` reason). **Do NOT restore 40960.**

## 2. Full flag list (the running service, verbatim)

Ground truth: [`deploy/foxfire/nixos/foxfire.nix:95-104`](../../deploy/foxfire/nixos/foxfire.nix)
profile `f8h-hc16x256k`, with `--kv-resident` overridden to the live value per
[`results/foxfire-production-provenance-20261228.md`](../foxfire-production-provenance-20261228.md)
("Live process configuration", line `--kv-resident 35260`; confirmed by
`LIVE_KV_RESIDENT = 35260` at
[`tools/starfire/companion_memory_budget.py:124`](../../tools/starfire/companion_memory_budget.py)).

| Flag | Value | Source |
|---|---|---|
| subcommand | `serve` | launcher line, foxfire.nix:22 |
| pack | `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt` | `cfg.pack` default, foxfire.nix:46 |
| `--python` | `/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3` | `serveEnv` default, foxfire.nix:48 |
| `--host` | `127.0.0.1` | launcher, foxfire.nix:22 |
| `--port` | `18083` | `enginePort` default, foxfire.nix:45 |
| `--alias` | `qwen4-35b-a3b` | `modelId` default, foxfire.nix:43 |
| `--max-context` | `262144` | profile flags, foxfire.nix:98 |
| `--max-running` | `16` | profile flags, foxfire.nix:98 |
| `--slot-contexts` | `262144x16` | profile flags, foxfire.nix:98 |
| `--kv-resident` | **`35260`** (live override; nix profile says `40960`) | provenance live args; companion_memory_budget.py:124 |
| `--kv-ram-pool-mib` | `49152` | profile flags, foxfire.nix:98; companion_memory_budget.py:127 |
| `--kv` | `nvfp4` | profile flags, foxfire.nix:98 |
| `--spec` | `8` | profile flags, foxfire.nix:98 |
| `--drafter` | `dflash2` | profile flags, foxfire.nix:98 |
| `--greedy` | (boolean) | profile flags, foxfire.nix:98 |
| `--gpu` | `0` | profile flags, foxfire.nix:99 |
| `--vram-reserve-mib` | `128` | profile flags, foxfire.nix:99 |
| `--prefill` | `8192` | profile flags, foxfire.nix:99; companion_memory_budget.py:131 |
| `--indexer-fp8` | (boolean) | profile flags, foxfire.nix:99 |
| `--vision` | `dynamic` | profile flags, foxfire.nix:99 |
| `--expert-profile` | `/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof` | `cfg.expertProfile` default, foxfire.nix:50; matches live arg |
| `--health-loading` | `503` | profile flags, foxfire.nix:101 |

Engine identity: store path
`/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2`,
`bin/basalt` sha256
`14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b`
(foxfire.nix:96-97; independently verified against the live service in
[`results/foxfire-production-provenance-20261228.md`](../foxfire-production-provenance-20261228.md)).
The launcher refuses any binary whose hash differs (foxfire.nix:20).

Launcher process environment (foxfire.nix:18, fixed by the generated launcher):
`PATH=/run/current-system/sw/bin:$PATH`,
`LD_LIBRARY_PATH=/run/opengl-driver/lib`,
`CUDA_MODULE_LOADING=LAZY`,
`CUDA_VISIBLE_DEVICES=0`,
`HOME=/var/lib/foxfire/service-home`.

## 3. Environment map (profile `env`, afEnv // extra)

From [`deploy/foxfire/nixos/foxfire.nix:34-35`](../../deploy/foxfire/nixos/foxfire.nix)
(`afEnv`) and `:102` (profile override):

| Variable | Value | Origin |
|---|---|---|
| `BASALT_QWEN4_PROMPT_WHOLE` | `1` | afEnv (re-set identically in the profile's `env` merge) |
| `BASALT_QWEN4_NATIVE_WINDOW_ROWS` | `1` | afEnv |
| `BASALT_QWEN4_AS04_LANE1_WS` | `1` | afEnv |
| `BASALT_QWEN4_AS04_LANE1_VMM` | `1` | afEnv |
| `BASALT_QWEN4_AS04_SPEC_ROWS` | `1` | afEnv |
| `BASALT_QWEN4_AS04_GRAPH_MIB` | `0` | afEnv |
| `BASALT_QWEN4_OWN_MIN_RING` | `1` | profile `env` merge (foxfire.nix:102; ring depth 33, chunk stays 8192) |

## 4. Delta vs the nix profile (only kv-resident differs)

| Field | nix profile `f8h-hc16x256k` | Running service | Delta |
|---|---|---|---|
| `--kv-resident` | `40960` | `35260` | **-5700 — the only delta.** Live value is authoritative for screening; `companion_memory_budget.py` refuses `40960` by name. |
| every other flag | — | — | identical (verified flag-by-flag above against foxfire.nix:98-101 and the live args in the provenance record) |
| env map | afEnv // own-min-ring | same | identical |
| engine + sha256 | `rz4xlqhch…` / `14b9ff52…` | same | identical (hash-checked by the launcher) |

## 5. All-off gate inventory

Every STARFIRE gate that must be **OFF / absent** for the all-off equivalence arm. Each
gate's default is off at source; the inventory states the required operator action so a
screening harness cannot accidentally turn one on.

| # | Gate | Mechanism | Default | Required state for all-off | Gate source |
|---|---|---|---|---|---|
| 1 | B10 report | `basalt::core::exp_flag("hc_dup_report", 0.0)` | off (default `0.0`) | do **not** pass `--exp hc_dup_report=…`; no `BASALT_*` variable reads this flag | `src/models/qwen4exp/load/weights.cpp` (per-row + summary log lines); see `patches/starfire/engine/0002-…B10….patch` |
| 2 | B10 drop | `exp_flag("hc_dup_drop", 0.0)` (engine) + converter `--one-copy` | off | do not pass `--exp hc_dup_drop=…` and never invoke the converter with `--one-copy`; `dropped` stays false | `weights.cpp`, `load/layer_plan.cpp` |
| 3 | B07 scratch audit | `getenv("BASALT_QWEN4_HC_SCRATCH_AUDIT")` | off (unset → false) | variable **unset** in the screening environment | `prefill/layout.cpp`, `serve/qfn_read.cpp` |
| 4 | B11 lazy GDN commit | `getenv("BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS")` | off (unset → false) | variable **unset**. Note the historical `GND` spelling defect in the pre-repair tree; the repaired patch (`6676e567…`) reads `GDN`. Both spellings read false when unset, so the default holds either way — but an operator must unset both spellings | `decode/verify/record_moe.cpp` |
| 5 | AD1 adaptive drafting | `exp_flag("adapt_draft", 0)` / `ControllerConfig.enabled = False` | off | do **not** pass `--exp adapt_draft=1`; AD1 is not in the incumbent binary anyway | engine port `adaptive_draft.hpp` / host `adaptive_drafting_policy.py` |
| 6 | B01 q8 indexer selector | `kv_idx_q8_on(...)` selector → `kOff` | off | no selector env/flag set; selector returns `kOff` and both call sites take the base path | `decode/layer.cpp` |

Cross-check: none of gates 3–6 appears in the production env map (§3) or flag list (§2),
and gates 1/2/5 are experiment flags the production argv does not pass. The production
configuration is therefore already all-off with respect to every STARFIRE gate; the
screening harness only has to keep it that way (assertion, not action).

## 6. Exact argv a screening harness would pass

Mirrors the launcher template (`<engine>/bin/basalt serve <pack> --python … --host …
--port … --alias … <flags>`, foxfire.nix:22) with the live override applied:

```sh
<nix-store-engine>/bin/basalt serve \
  /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt \
  --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 \
  --host 127.0.0.1 --port 18083 --alias qwen4-35b-a3b \
  --max-context 262144 \
  --max-running 16 \
  --slot-contexts 262144x16 \
  --kv-resident 35260 \
  --kv-ram-pool-mib 49152 \
  --kv nvfp4 \
  --spec 8 \
  --drafter dflash2 \
  --greedy \
  --gpu 0 \
  --vram-reserve-mib 128 \
  --prefill 8192 \
  --indexer-fp8 \
  --vision dynamic \
  --expert-profile /nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof \
  --health-loading 503
```

With the environment exactly as §3 (plus the launcher's fixed process env in §2), and
**no** `--exp` argument at all (which keeps gates 1, 2 and 5 off), and `BASALT_QWEN4_HC_SCRATCH_AUDIT`,
`BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS` (and the historical `…GND…` spelling) unset.

Notes:

- `--port 18083` is the production port; a screening run on a non-production host or in
  parallel with the live service should change only `--port`/`--host` — every other
  value is the production-equivalence surface and must not drift.
- `--kv-resident 35260` is mandatory on **both** arms (candidate all-off and incumbent
  reference); using `40960` would compare neither arm to production
  ([`all-off-config-comparison.md`](all-off-config-comparison.md) §4).
- The candidate binary under test replaces only `<nix-store-engine>/bin/basalt`; its
  engine sha256 must be recorded by the harness, and the incumbent reference arm must
  use the `14b9ff52…` binary above.

## 7. Cross-checks performed

- [`tools/starfire/companion_memory_budget.py`](../../tools/starfire/companion_memory_budget.py):
  `LIVE_KV_RESIDENT = 35260` (:124), `LIVE_KV_RAM_POOL_MIB = 49152` (:127),
  `LIVE_VRAM_RESERVE_MIB = 128` (:128), `LIVE_MAX_CONTEXT = 262144` (:129),
  `LIVE_MAX_RUNNING = 16` (:130), `LIVE_PREFILL = 8192` (:131),
  `LIVE_KV_RESIDENT_DIFFERENCE = 35260 - 40960 = -5700` (:126). All match §2.
- [`results/foxfire-production-provenance-20261228.md`](../foxfire-production-provenance-20261228.md):
  live args list matches §2 flag-for-flag; engine sha256 `14b9ff52…f32b` matches;
  live-vs-documented `--kv-resident` mismatch recorded there, not resolved here.
- [`deploy/foxfire/nixos/foxfire.nix`](../../deploy/foxfire/nixos/foxfire.nix): afEnv
  (:34-35), profile flags (:98-101), profile env merge (:102), launcher template (:22),
  engine path/hash (:96-97), expert-profile default (:50), serveEnv default (:48).

**Status: configuration record only.** This record does not verify binary behaviour,
gate runtime state, or equivalence — those require the built engines and GPU
authorization (see [`S0.7-engine-gates-receipt.md`](S0.7-engine-gates-receipt.md)).
