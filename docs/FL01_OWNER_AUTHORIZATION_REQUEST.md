# FL-01 owner authorization request (NOT AUTHORIZED, NOT RECORDED)
> **SUPERSEDED OPERATIONS (2026-12-09): this document implements production protection (windows, deadman, restoration, authorization or manual markers) that the owner removed on 2026-12-09. It is kept as historical evidence of how earlier results were produced. Do not treat it as a requirement and do not reuse it; see docs/OPERATING_POLICY.md and docs/SUPERSEDED_OPERATIONS.md.**
Nothing in this repository records an authorization. One authorization covers one run of one frozen plan. Evidence: `docs/FIRST_LIGHT_GATE.md` (this gate), `docs/FL01_HOST_PREFLIGHT.md`, `docs/LIFTOFF_STATUS.md`, `docs/SM120_BASELINE.md`.

## Identities
| | |
|---|---|
| Engine | `/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2`, `bin/basalt` SHA-256 `2a4a5a79920ab250a1896b358d7673bc927714f86364044af5f1db070e2a8c7a` (unchanged) |
| Runtime closure | manifest SHA-256 `2aefbff0490f1ac68ec53d06a78d0fa24ce3a03b87b052b3608b1af0026b0ec3` (unchanged) |
| Pack | 44,442,523,556 bytes, SHA-256 `6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa` (unchanged) |
| FL-01 Python | `/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env` (unchanged) |
| Window controller | `/nix/store/00rr38zi3xyin8nhz2ran6pii8rq4f77-qwen4-window` (new: absolute deadline, sandboxed run unit) |
| Closure export | `~celes/foxfire-incoming/foxfire-closure.nixexport`, SHA-256 `d59c96f979d742b7a7528b492ec9f1ee67ddca1e645c1997758c299503365b94` (6 store paths) |
| Repository archive | `~celes/foxfire-incoming/foxfire-repo.tar`: revision and SHA-256 in the FIRST LIGHT gate report |
| FL-01 `plan_sha256` | `40a734fc09ac17b308fcf41745b1f9be63cd700ce7dbc76c7a35a8ace35f87b2` (replaces `e0d0cb42...`; the difference is exactly the executor, experiments and ledger code and the declared `run_dir` and `ledger`) |

## Part A: privileged staging (no GPU, production keeps running)
On esnixi, as the owner. Step 2 is the one manual check: compare the printed hash with the report.
```
sudo install -d -m 0700 -o root -g root /root/foxfire
sudo install -m 0400 -o root -g root ~celes/foxfire-incoming/foxfire-repo.tar /root/foxfire/foxfire-repo.tar
sudo sha256sum /root/foxfire/foxfire-repo.tar                                          # must equal the archive SHA-256 in the report
sudo sh -c 'tar -xOf /root/foxfire/foxfire-repo.tar tools/deploy/foxfire_root_stage.sh > /root/foxfire/foxfire_root_stage.sh'
sudo bash /root/foxfire/foxfire_root_stage.sh /root/foxfire/foxfire-repo.tar <archive sha256> 40a734fc09ac17b308fcf41745b1f9be63cd700ce7dbc76c7a35a8ace35f87b2
```
It must end with `STAGING OK` (step 8), `plan_sha256=40a734fc...` (step 9), `production untouched` and `FOXFIRE PART A COMPLETE`. It writes `/var/lib/foxfire/stage/fl-01-authorize.sh` and `/var/lib/foxfire/stage/fl-01-window.sh` (root, 0500) and prints their SHA-256. Read both; they are short.

## Part B: authorization (no GPU; the owner only)
```
sudo /var/lib/foxfire/stage/fl-01-authorize.sh "<owner name>" "<window date and time>"
```
It appends one single-use authorization for `gpu:fl-01-load-greedy`, experiment `fl-01-load-greedy`, plan `40a734fc...`, to `/var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md`, under the ledger lock. An agent never runs this.

## Part C: the maintenance window (separately approved; it stops Inkling)
Authorizes: stopping `inkling2-rtx.service` once, running the frozen FL-01 plan once on GPU 0, and the automatic restoration. Not: FL-02 to FL-04, OmniRoute, Inkling's unit or files, or a second run.
```
sudo /var/lib/foxfire/engine/window/bin/qwen4-window record-prod        # read-only; read it
sudo /var/lib/foxfire/stage/fl-01-window.sh
```
`fl-01-window.sh` runs `qwen4-window run 1800 --precheck <check-gpu as vllm> -- -- <execute>`: the 30-minute deadline is fixed when it starts, before production is stopped. The precheck (authorization present for exactly this plan; plan freezes to `40a734fc...`; 1 to 3 minutes, it hashes the pack) runs before T0 and changes nothing if it fails. The window record is `/var/lib/qwen4-rtx-exp/window/outage-<t0>.txt`; it ends with `deadline: MET`, `MISSED by Ns` or `NOT MET (<reason>)`. Manual stop at any time: `sudo /var/lib/foxfire/engine/window/bin/qwen4-window close --reason manual`.

## Afterwards (CPU)
Results are in `/var/lib/foxfire/runs/fl-01-r1/` (`executor/result.json`, `fl-01/*.stdout|stderr|gpu.jsonl`). `tools/firstlight/validate.py` and `tools/firstlight/decode_output.py` read them; FL-02 to FL-04 need separate requests.
