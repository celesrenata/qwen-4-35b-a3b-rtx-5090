# FL-02 to FL-04: performance baseline campaign (prepared, not authorized, not to start before FL-01 has run)

Purpose: find where time and memory are spent before any optimization. Each item says where the number comes from and whether the source was read.

## Verified server argument semantics (read in `third_party/basalt` at `53aa09a6`)

- `basalt serve MODEL.basalt [--python PY] [server args]` is `cli/serve.cpp`: only the first bare word is the model, `--python` selects the interpreter, everything else is passed to `python -m serve.server --engine-bin <basalt> ...`. The working directory becomes the install root (`<engine>/`), so file arguments are made absolute first.
- `serve/config.py` knows its own flags (`--model --host --port --gpu --slots --batch --parallel --kv-pool --max-running ...`). Unknown words go to the engine as typed (`parse_known_args`, `engine_flags_of`, `check_engine_flags`): `--max-context`, `--spec`, `--prefill`, `--vram-reserve-mib`, `--expert-profile` and `--kv` are engine flags and are validated against the engine's own flag list. `--vram-reserve-mib` is renamed `reserve` and `--max-context` `ctx` internally.
- **Defect in the prepared FL-02 to FL-04 argv:** `serve_step` does not pass `--python`, and the interpreter then falls back to `python3` from the frozen `PATH` (`/run/current-system/sw/bin`). The server imports `jinja2` (and `regex`, `psutil`, `pillow`, `pypdf` per `requirements.txt`), none of which is in `foxfire-python`. The flake now exports `serve-python` (`/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env`: numpy, jinja2, markupsafe, regex, pyyaml, tqdm, pillow, pypdf, psutil). FL-02 to FL-04 must add `--python <serve-python>/bin/python3` and hash that tree as an input. This is a change to those specs, so their identities change; FL-01 is unaffected because it runs the engine directly.
- Not read or verified: `serve_probe.py`'s health and shutdown handling against `serve/server.py`.

## What the baseline captures, and from where

| Measurement | Source | Status |
|---|---|---|
| Actual GPU weight residency | engine `experts live in VRAM` placement line (`dispatch.cpp:113`), `basalt_experts` and `basalt_experts_spilled`, per-process `nvidia-smi` memory after `session is up` | metrics names read in `serve/prometheus.py`; the log line is read from source, not observed |
| Expert offload | `basalt_experts_spilled`, same placement line | as above |
| Host-resident PLE | process RSS and `basalt_ram_used_bytes` against the 20.27 GiB Q8_0 table (pack inspection) | derived expectation |
| Cold load time | wall time from process start to `session is up`, after dropping the pack from page cache (needs root: `echo 1 > /proc/sys/vm/drop_caches`, **a window-time action to authorize separately**) or using a copy not read recently | not yet possible |
| Prefill throughput | `basalt_prefill_tokens_per_second`, engine report `prefill ... in X ms` | names read |
| Decode throughput | `basalt_decode_tokens_per_second`, `decode ... in X ms` | names read |
| MTP acceptance, committed tokens per verification window | `basalt_draft_tokens_accepted_total / basalt_draft_tokens_total`; committed per window needs the engine's per-window count (not read: **open**) | partly |
| KV allocation | engine allocation log lines at load against `docs/KV_ALLOCATION_MODEL.md` (FL-04, `--kv nvfp4` at 32K) | derived model only |
| Recurrent-state allocation | GDN state, expected 62.8 MiB (derived) | open until a log line is found |
| Indexer allocation | `idx_pooled` rows (cells/4 + 2, 512 B each), derived | open |
| GPU power, utilization, temperature | `basalt_gpu_power_watts`, `basalt_gpu_utilization_ratio`, `nvidia-smi -lms 500` in `fl_step.py` | names read |
| Kernel dispatch evidence | `nsys profile --trace=cuda` kernel list or `ncu` per kernel, intersected with `docs/SM120_BASELINE.md` families | **needs `nsys` and `ncu` in the closure and a window authorization** (neither is staged; both come from `cudaPackages_13_3.nsight_systems` and `nsight_compute`) |

## Order

FL-01 (load, determinism) first. Then one request each, in this order, each with its own plan hash and window: FL-04 for KV and rollback (it exercises `--kv nvfp4`), FL-02 for MTP off versus on, FL-03 for tokenizer and tools, then a profile window that adds `nsys`/`ncu`. Nothing in this file authorizes any of them.
