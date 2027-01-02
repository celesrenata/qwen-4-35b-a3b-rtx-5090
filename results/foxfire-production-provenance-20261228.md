# FOXFIRE production provenance — 2026-12-28

## Scope and constraint

This is a read-only production provenance and accelerator-gate verification on `esnixi`. No service was restarted or stopped, no GPU work was started, no GPU memory was allocated, no routing was changed, and no Git change was pushed.

Collection identity: `uid=1000(celes)`, primary group `users`, with `wheel` present in the group list.

## Host and service identity

- Host observed by journal records: `esnixi`.
- Service: `foxfire-qwen4.service`.
- Unit state: loaded, active, running, enabled.
- Description: `FOXFIRE primary inference engine (Qwen4-35B-A3B, profile f8h-hc16x256k); experimental, gate v1/v2 FAIL`.
- Main PID at observation time: `2659`.
- Unit fragment: `/etc/systemd/system/foxfire-qwen4.service`.

## Engine provenance

- Engine store path:
  `/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2`
- Engine binary:
  `/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt`
- Engine binary SHA-256, read successfully:
  `14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b`
- Service wrapper interpreter:
  `/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3`

The engine path is readable for the provenance checks performed here.

## Production model pack

- Pack path:
  `/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt`
- Expected pack identity recorded for this production artifact:
  - Hugging Face identity: `kaushikvira/Qwen4-35B-A3B-nvfp4-basalt`
  - revision: `3d7ac37200e3fd38219cca163f1fd4c3261b807d`
  - expected SHA-256: `713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c`
- Direct read result under uid 1000: **BLOCKED**.
- Exact error: `sha256sum: /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt: Permission denied`

The expected hash is recorded as the production artifact identity, not as a hash successfully recomputed by this unprivileged session.

## Live process configuration

Observed live `serve.server` arguments included:

- `--model /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt`
- `--max-context 262144`
- `--max-running 16`
- `--slot-contexts 262144x16`
- `--kv-resident 35260`
- `--kv-ram-pool-mib 49152`
- `--kv nvfp4`
- `--spec 8`
- `--drafter dflash2`
- `--greedy`
- `--gpu 0`
- `--vram-reserve-mib 128`
- `--prefill 8192`
- `--indexer-fp8`
- `--vision dynamic`
- `--expert-profile /nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof`
- `--health-loading 503`

Provenance interpretation:

- Drafter: `dflash2`.
- Speculation width: `8`.
- Expert profile: `qwen4exp-40x256.prof` from the recorded store path above.
- Live KV-resident value: `35260`.
- Documented comparison value requested for this record: `40960`.
- Difference: live value is `5700` below the documented value; this record reports the observed mismatch without altering the running configuration.

## NixOS deployment

- Current system generation symlink:
  `/nix/store/c574cfcngac02vcsyf0mb4prmx2ilp0k-nixos-system-esnixi-27.05.20261216.23bf328`
- Generation number requested for the record: `520`.
- The current system symlink read succeeded and resolves to the path above.
- Deployed flake checkout:
  `/home/celes/sources/celesrenata/nix-flakes-refactored`
- Deployed flake HEAD requested and observed:
  `7f5589e2fbd76654ed95f720ff14e551fffd418f`
- Deployed flake file:
  `esnixi/foxfire.nix`
- The file is modified in the deployed checkout relative to HEAD. The observed diff SHA-256 was:
  `63f32f21db740ce3d5191317098d06a503befc3f5bbb3aa9290b8fe6b766539c`
- Last commit touching `esnixi/foxfire.nix`:
  `e43dcd07aee8699e62b0906211a2666d009d0dfe esnixi: FOXFIRE (Qwen4) is the only 5090 engine; Inkling and Qwen 3.8 (qwen27b, nginx 2701) unimported; WireGuard proxy moved into foxfire.nix; transitional inkling-2-mini alias`

The generation number is recorded as requested; the symlink itself identifies the exact generation path and was independently readable.

## Access limitations

Unprivileged production evidence is incomplete in exactly these places:

1. **Model pack read**: uid 1000 cannot read the production pack, so its SHA-256 could not be recomputed. Root read of the pack is required for direct verification.
2. **Primary environment**: `/var/lib/foxfire/primary.env` returned `Permission denied`. Root read is required to record its contents or environment-derived settings.
3. **Engine journal**: `journalctl -u foxfire-qwen4 -n 5 --no-pager` returned recent journal lines in this session, so current journal access was available for the recorded tail. A policy of full journal access may still require root depending on the installed journal ACLs. This record does not claim a full journal export.
4. **Passwordless sudo**: `sudo -n true` failed with:
   `sudo: a password is required`
   and exit code `1`.

The observed access requirement is therefore: root read for the production pack and `/var/lib/foxfire/primary.env`; root or equivalent journal ACL access for any full engine journal export beyond the tail already readable by this user.

## S0.3 accelerator coverage gate

Command:

```sh
./result-sf/bin/python tools/starfire/b01_qsa_evidence.py --check
```

Result: **PASS** (exit code 0).

The gate ran five CPU-side cases. Four came from real selector runs; one used an edited observation dictionary as documented by the tool.

| Case | Expected | Observed | Result |
|---|---:|---:|---|
| `always_fallback` | `False` | `False` | PASS |
| `accelerated_pruned_not_timed` | `False` | `False` | PASS |
| `accelerated_zero_pruning` | `False` | `False` | PASS |
| `low_accelerated_share` | `False` | `False` | PASS |
| `accelerated_pruned_timed` | `True` | `True` | PASS |

Recorded reasons:

- `always_fallback`: `always-fallback: zero accelerated invocations`
- `accelerated_pruned_not_timed`: `accelerated invocations recorded but no accelerated latency sample: pass latency_us to select() so the run is measurable`
- `accelerated_zero_pruning`: `screen never pruned a block (no acceleration work saved)`
- `low_accelerated_share`: `accelerated share 0.100 below required 0.5`
- `accelerated_pruned_timed`: `accelerated path executed, pruned and was timed`

The primary accelerated workload passed its pinned expectations: 4096 blocks examined, 3987 blocks pruned, 108 candidates, one exact-tail block, one accelerated invocation, a 97.34% pruned share, and exact agreement with the incumbent selector. The second documented workload produced floor `F=1128.13`, true 8th-largest block score `1121.87`, 9 candidates, and 4 uncertain refinements.

This gate is CPU evidence. It is not GPU kernel timing, real-activation exactness, VRAM measurement, or end-to-end throughput evidence.

## Test and manifest verification

Commands and observed results:

```sh
./result-sf/bin/python -m pytest tests/starfire -q
# 277 passed in 6.55s
# exit 0

./result-sf/bin/python tools/starfire/manifest_check.py
# mismatches: none
# candidates: 4 specification + 4 applicable
# tests: 100
# blocked groups: ['ALL', 'B01', 'B07', 'B10', 'B11', 'S1', 'S2', 'S3', 'S4']
# exit 0
```

The evidence collector’s nested STARFIRE run independently recorded `277 passed in 6.89s`; its B01 selector suite recorded `30 passed in 3.91s`.

## Verdict

- Production engine store path and binary hash: **VERIFIED**.
- Production pack identity: **RECORDED**, direct recomputation **BLOCKED** by filesystem permissions.
- Live service configuration, DFlash2 window 8, and expert profile: **VERIFIED from live process arguments**.
- Live `--kv-resident 35260` versus documented `40960`: **MISMATCH RECORDED**.
- NixOS generation path and deployed flake HEAD: **RECORDED**; deployed `esnixi/foxfire.nix` has an uncommitted working-tree diff.
- `sudo -n true`: **FAILED — password required**.
- S0.3 accelerator coverage gate: **PASS — all five expected case outcomes matched**.
- STARFIRE tests: **PASS — 277 passed**.
- Manifest check: **PASS — no mismatches**.
- GPU, service lifecycle, routing, and Git push operations: **NOT PERFORMED**.