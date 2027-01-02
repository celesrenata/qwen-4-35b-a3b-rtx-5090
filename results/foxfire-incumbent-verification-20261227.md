# FOXFIRE incumbent verification, 2026-12-27

This record is read-only host evidence for the incumbent FOXFIRE process and the i8g8 byte-accounting reconciliation. No service was restarted, no GPU VRAM was allocated, and no deploy, pin, release-document, or R0 pack files were changed.

## Scope and constraints

- Workspace: `/home/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090`
- User identity observed: `uid=1000(celes) gid=100(users) groups=100(users),1(wheel),17(audio),20(lp),26(video),57(networkmanager),59(scanner),67(libvirtd),131(docker),174(input),302(kvm),303(render),973(freerdp-usb),979(uinput),983(seat),993(libvirt),995(gamemode)`
- GPU constraint: no GPU benchmark, model load, restart, or VRAM allocation was performed.

## Commands and observed values

### 1. `systemctl show foxfire-qwen4`

Command:

```sh
systemctl show foxfire-qwen4
```

Observed values:

- `Id=foxfire-qwen4.service`
- `LoadState=loaded`
- `ActiveState=active`
- `SubState=running`
- `UnitFileState=enabled`
- `MainPID=2659`
- `ExecMainPID=2659`
- `FragmentPath=/etc/systemd/system/foxfire-qwen4.service`
- `Description=FOXFIRE primary inference engine (Qwen4-35B-A3B, profile f8h-hc16x256k); experimental, gate v1/v2 FAIL`

Result: the FOXFIRE Qwen4 unit was running when checked.

### 2. `ps -o pid,args`

Commands:

```sh
ps -o pid,args -C foxfire
pgrep -af 'foxfire|qwen4'
ps -o pid,args -p 2659,4078330
```

Observed values:

- PID 2659:
  `/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 -m serve.server --engine-bin /nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt --model /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --host 127.0.0.1 --port 18083 --alias qwen4-35b-a3b --max-context 262144 --max-running 16 --slot-contexts 262144x16 --kv-resident 35260 --kv-ram-pool-mib 49152 --kv nvfp4 --spec 8 --drafter dflash2 --greedy --gpu 0 --vram-reserve-mib 128 --prefill 8192 --indexer-fp8 --vision dynamic --expert-profile /nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof --health-loading 503`
- PID 4078330:
  `/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt --serve --model /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt --max-context 262144 --slot-contexts 262144x16 --kv-resident 35260 --kv-ram-pool-mib 49152 --kv nvfp4 --spec 8 --drafter dflash2 --greedy --vram-reserve-mib 128 --prefill 8192 --indexer-fp8 --expert-profile /nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/data/profiles/qwen4exp-40x256.prof --max-running 16 --vision --gpu 0 --grammar on`

Result: the incumbent process tree was observed. The service wrapper and engine process arguments both reference the same candidate pack path.

### 3. `sha256sum` of engine and pack

Command:

```sh
sha256sum /nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
```

Observed values:

- Engine binary: `14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b  /nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt`
- Pack: BLOCKED. `sha256sum: /var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt: Permission denied`

Result: the engine binary hash was recorded. The pack hash could not be recorded under uid 1000 because the pack path is not readable by the checking user.

### 4. `cat /var/lib/foxfire/primary.env`

Command:

```sh
cat /var/lib/foxfire/primary.env
```

Observed value: BLOCKED. `cat: /var/lib/foxfire/primary.env: Permission denied`

Result: the environment file could not be read under uid 1000.

### 5. `readlink /run/current-system`

Command:

```sh
readlink /run/current-system
```

Observed value:

`/nix/store/c574cfcngac02vcsyf0mb4prmx2ilp0k-nixos-system-esnixi-27.05.20261216.23bf328`

Result: the current NixOS generation symlink was readable and recorded.

### 6. OmniRoute configuration

Commands:

```sh
ls -la /home/celes/.config/omniroute
find /home/celes/.config -maxdepth 3 -iname '*omniroute*' -print
sha256sum /home/celes/.config/Code/User/omniroute-zoo-profiles.json
```

Observed values:

- `/home/celes/.config/omniroute` was absent: `ls: cannot access '/home/celes/.config/omniroute': No such file or directory`
- Related OmniRoute configuration paths found included:
  - `/home/celes/.config/Code/User/omniroute-zoo-profiles.json`
  - `/home/celes/.config/configstore/update-notifier-omniroute.json`
  - multiple backup files named `omniroute-zoo-profiles.json.bak.*` and `omniroute-zoo-profiles.json.before-*`
- Hash of the discovered active profile file:
  `8a3bdf3adecc04cfd8fe343d83cd7200d1cb4b3b0f54dde31a28911385b1afb4  /home/celes/.config/Code/User/omniroute-zoo-profiles.json`

Result: no `/home/celes/.config/omniroute` directory existed. The discovered OmniRoute profile file was hashed.

## i8g8 byte-accounting verification

Changed files:

- `tools/starfire/indexer_i8g8.py`
- `tests/starfire/test_starfire_b01_i8g8.py`
- `results/starfire/manifests/starfire-patches.sha256.json`

Recomputed SHA-256 values:

- `98331a8bbcb9f68f532a3a1d45f917c73af397fdbc2cd09a7d3d13ab39f49408  tools/starfire/indexer_i8g8.py`
- `f8e9143461d8e3f44062e9f6103bd70ad6959b00900badf00f370d82ac28b22e  tests/starfire/test_starfire_b01_i8g8.py`

Byte-accounting facts recorded in the manifest:

- `row_bytes = 160`
- payload-only bytes per cell over 10 QSA layers = `10 * 160 / 4 = 400.0`
- CR-03 total bytes per cell over 10 QSA layers = `10 * 160 / 4 + 10 = 410.0`

## Verification runs

- `./result-sf/bin/python tools/starfire/manifest_check.py` → exit 0. Output: `mismatches: none`; `candidates: 4 | tests: 49 | blocked groups: ['ALL', 'B01', 'B07', 'B10', 'B11']`.
- `./result-sf/bin/python -m pytest tests/starfire -q` → 149 passed in 4.11s. This count is 49 STARFIRE candidate tests plus the pre-existing `tests/starfire/` modules (`test_fixtures.py`, `test_gdn.py`, `test_nvfp4_attention.py`, `test_nvfp4_layout.py`, `test_qsa.py`).
- `./result-sf/bin/python -m pytest tests/starfire/test_starfire_b01_i8g8.py -q` → 12 passed.
- The B01 test file still contains 12 `def test_` functions, so `cpu_test_count` remains 12 in the manifest; the new assertions were added to the existing byte-accounting test rather than as a new test.

Recomputed SHA-256 of every hash the manifest records (all four candidate patches, all four CPU references, all four CPU test modules, and `manifest_check.py`) agrees with the manifest after the two changed files were re-hashed. The two values that changed are recorded above.

## Verification verdict

VERIFIED with bounded evidence:

1. The incumbent FOXFIRE service was active and running at check time.
2. The engine and pack paths referenced by the process arguments were recorded.
3. The engine binary hash was recorded successfully.
4. The pack hash and `/var/lib/foxfire/primary.env` were BLOCKED by filesystem permissions for uid 1000; this is recorded as an access limitation, not as a successful hash or environment verification.
5. The current NixOS system symlink was readable and recorded.
6. OmniRoute had no `/home/celes/.config/omniroute` directory; the discovered active profile file was hashed.
7. The i8g8 payload-only value is 400.0 B/cell and the CR-03 total value is 410.0 B/cell.

NO RESTART PERFORMED and NO GPU VRAM ALLOCATION PERFORMED.