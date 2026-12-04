# Quantization Execution Ledger

Append-only record of FOXFIRE quantization runs (Requirement 16.1). Entries are
written by `tools/quantize/ledger.py`; do not edit or reorder existing entries.

Each entry is a `## Entry` heading followed by one fenced `json` block.

- `kind: "run"` entries record `command`, `inputs`, `revisions`, `outputs`,
  `duration_s` and `outcome`.
- `kind: "authorization"` entries record an Authorized_Action for a `step`
  (Requirement 14.5). A GPU_Experiment step cannot start without one.

Claims must be labelled verified, computed, measured or unverified (16.3).

<!-- LEDGER ENTRIES BELOW: append only -->

## Entry 2026-12-04T04:47:17Z (run)

```json
{
  "command": "python tools/checkpoint-inspect/source_registry.py",
  "duration_s": 4.95,
  "inputs": [
    "NVIDIA/Model-Optimizer",
    "ModelCloud/GPTQModel",
    "vllm-project/llm-compressor",
    "jesdga95/basalt",
    "jesdga95/basalt PR #1242",
    "jesdga95/basalt PR #1257",
    "jesdga95/basalt PR #1258",
    "li-yifei/gguf-to-nvfp4",
    "IteraCompute/qwen4-27b-nvfp4",
    "Qwen/Qwen4-35B-A3B",
    "Qwen/Qwen4-35B-A3B-FP8",
    "RadixArk/Qwen4-35B-A3B-NVFP4",
    "local-inference-lab/Qwen4-35B-A3B-NVFP4",
    "nvidia/Qwen3.8-Flash-Next-NVFP4",
    "nvidia/Qwen3.8-Flash-Next-NVFP4-QAD",
    "NVIDIA Qwen3.6-35B-A3B W4A4 QAD experiments"
  ],
  "kind": "run",
  "outcome": "completed with 1 missing",
  "outputs": {
    "counts": {
      "differs": 5,
      "exists": 10,
      "missing": 1
    },
    "pins_added": [
      "NVIDIA/Model-Optimizer",
      "ModelCloud/GPTQModel",
      "vllm-project/llm-compressor",
      "jesdga95/basalt",
      "jesdga95/basalt PR #1257",
      "li-yifei/gguf-to-nvfp4",
      "IteraCompute/qwen4-27b-nvfp4",
      "Qwen/Qwen4-35B-A3B",
      "Qwen/Qwen4-35B-A3B-FP8",
      "nvidia/Qwen3.8-Flash-Next-NVFP4",
      "NVIDIA Qwen3.6-35B-A3B W4A4 QAD experiments"
    ],
    "registry": "/Users/celes/sources/celesrenata/qwen-4-35b-a3b-rtx-5090/recon/foxfire/source_registry.json"
  },
  "revisions": {
    "IteraCompute/qwen4-27b-nvfp4": "9a118da85382d53b4527e688e56d0e75c9277e5f",
    "ModelCloud/GPTQModel": "1c34e2fbbf75739a19fb7921544370897431c0ff",
    "NVIDIA Qwen3.6-35B-A3B W4A4 QAD experiments": "1355db6a052410cfd62085d94b58866fd0f2c3c5",
    "NVIDIA/Model-Optimizer": "3ef84ecd95b4ffa8fa8f972b2dde8231ca0fe8e2",
    "Qwen/Qwen4-35B-A3B": "849378c8db0d4537b7c6731738147378729d8920",
    "Qwen/Qwen4-35B-A3B-FP8": "4d35041fcd017a5608bd83bb65388757919d029c",
    "RadixArk/Qwen4-35B-A3B-NVFP4": "7d83fac3c8f038eebf69d6373e332853fb5001a7",
    "jesdga95/basalt": "59183ab50d5614fcc93497a2f79a9947c10e573e",
    "jesdga95/basalt PR #1242": "16f92be45711c44076f46e86e43707903792739b",
    "jesdga95/basalt PR #1257": "4e83ad1209f842b27fa96d50b8e3a1e53d4819dd",
    "jesdga95/basalt PR #1258": "5772b8e84038064f86d54643faea5e9a91197cc3",
    "li-yifei/gguf-to-nvfp4": "9a9b33f328c61bf4256a14c49ca2198d8acf91c2",
    "local-inference-lab/Qwen4-35B-A3B-NVFP4": "42496ec4a707b56858943534cf3cd5b5aab93f15",
    "nvidia/Qwen3.8-Flash-Next-NVFP4": "fc694b54fb0174e0913e6adf86691ef85a4ead47",
    "vllm-project/llm-compressor": "258560ba1a598d9e2bb6f6dcaedd46adea8b6d4c"
  },
  "timestamp": "2026-12-04T04:47:17Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "shasum -a 256 work/packs/qwen4-radixark-nvfp4-text.basalt (existing artifact, untouched)",
  "duration_s": null,
  "inputs": {
    "pack": "work/packs/qwen4-radixark-nvfp4-text.basalt"
  },
  "kind": "run",
  "outcome": "completed (CPU)",
  "outputs": {
    "bytes": 44442523556,
    "sha256": "6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa"
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "shasum -a 256 work/models/radixark-nvfp4/*.safetensors; compared with Hugging Face LFS object ids",
  "duration_s": null,
  "inputs": {
    "manifest": "pins/manifests/radixark.manifest"
  },
  "kind": "run",
  "outcome": "completed (CPU)",
  "outputs": {
    "mismatches": 0,
    "shards_verified": 11
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "python3 third_party/basalt-patched/tools/convert/convert.py --checkpoint work/models/radixark-nvfp4 --out work/packs/repro/..repro1.basalt --name qwen4-35b-a3b-radixark-nvfp4 --workers 16 (with vision)",
  "duration_s": 57.4,
  "inputs": {
    "checkpoint": "work/models/radixark-nvfp4"
  },
  "kind": "run",
  "outcome": "completed (CPU)",
  "outputs": {
    "deleted_after_comparison": true,
    "differs": "meta (vision record)",
    "sections": 16,
    "shared_sections_identical_to_pack": 13
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "same converter with --no-vision -> work/packs/repro/..repro2.basalt",
  "duration_s": 54.17,
  "inputs": {
    "checkpoint": "work/models/radixark-nvfp4"
  },
  "kind": "run",
  "outcome": "completed (CPU)",
  "outputs": {
    "deleted_after_comparison": true,
    "identical_to_existing_pack": true,
    "sha256": "6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa"
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "third_party/basalt (pristine) convert.py --checkpoint ... --no-vision",
  "duration_s": null,
  "inputs": {
    "checkpoint": "work/models/radixark-nvfp4"
  },
  "kind": "run",
  "outcome": "failed as expected (CPU)",
  "outputs": {
    "error": "the PLE scale is not one BF16 value",
    "output_written": false
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "python3 tools/quantize/export.py convert --checkpoint work/models/radixark-nvfp4 --out work/packs/r0/qwen4-radixark-nvfp4-text.r0.basalt --run-dir results/ignition_pack/r0_export --hash-sources (first attempt interrupted by the tool timeout: SIGTERM, partial removed, journal state interrupted; second attempt completed)",
  "duration_s": 187.0,
  "inputs": {
    "lock": "pins/radixark-repro.lock"
  },
  "kind": "run",
  "outcome": "completed (CPU)",
  "outputs": {
    "child_max_rss_bytes": 3405643776,
    "pack": "work/packs/r0/qwen4-radixark-nvfp4-text.r0.basalt",
    "sha256": "6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa",
    "verification": "container, duplicates, hc8, mtp, ple, experts bit-exact: all passed"
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "python3 tools/recon/inspect_pack.py work/packs/qwen4-radixark-nvfp4-text.basalt --deep --experts --ple-rows 20000",
  "duration_s": 102.0,
  "inputs": {
    "pack": "work/packs/qwen4-radixark-nvfp4-text.basalt"
  },
  "kind": "run",
  "outcome": "completed (CPU)",
  "outputs": {
    "checks_failed": 0,
    "checks_passed": 8,
    "expert_matrices_bit_exact": 30720,
    "ple_rows_recomputed_identical": 20002,
    "report": "results/ignition_pack/inspection.json"
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "python3 tools/quantize/f6_investigation.py --blocks 300000",
  "duration_s": 13.5,
  "inputs": {
    "ratfire": "inkling-2-mini-rtx-5090@d69eaae (read-only)"
  },
  "kind": "run",
  "outcome": "completed (CPU)",
  "outputs": {
    "blocks_compared": 3300000,
    "byte_mismatch_found_and_fixed": "sign of zero",
    "report": "results/ignition_kv/f6_characterization.json",
    "scale_code_mismatches": 0,
    "value_mismatches": 0
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "python3 tools/quantize/build_corpus.py --pack work/packs/qwen4-radixark-nvfp4-text.basalt --out-dir results/ignition_calibration --per-category 16",
  "duration_s": 71.4,
  "inputs": {
    "repos": [
      "qwen-4-35b-a3b-rtx-5090",
      "third_party/basalt",
      "inkling-2-mini-rtx-5090 (read-only)"
    ]
  },
  "kind": "run",
  "outcome": "completed (CPU), corpus INCOMPLETE",
  "outputs": {
    "blocked": [
      "tool_calls",
      "multi_turn_agent",
      "speculative_generation",
      "ratfire_split"
    ],
    "calibration_tokens": 90372,
    "complete": false,
    "cross_side_content_overlap": 0
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:20:30Z (run)

```json
{
  "command": "python3 tools/firstlight/prepare_prompts.py + gen_specs.py",
  "duration_s": null,
  "inputs": {
    "pack": "work/packs/qwen4-radixark-nvfp4-text.basalt"
  },
  "kind": "run",
  "outcome": "completed (CPU)",
  "outputs": {
    "prompts_sha256": "54697b3d75c7b85de8ba01af18612d98cf7b120cc5fba1ebcc25dd26e81e28c1",
    "specs": 4
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac",
    "basalt_patch_0001_sha256": "182a23ceefcaada7ae43b391090f6df0aa0f53dfeace02cd3748d4a8a6fbd6f1",
    "radixark_nvfp4": "7d83fac3c8f038eebf69d6373e332853fb5001a7"
  },
  "timestamp": "2026-12-04T07:20:30Z"
}
```

## Entry 2026-12-04T07:22:57Z (run)

```json
{
  "command": "correction to the inspect_pack ledger record above",
  "duration_s": null,
  "inputs": {
    "corrects": "ple_rows_recomputed_identical: 20002"
  },
  "kind": "run",
  "outcome": "correction (record only)",
  "outputs": {
    "note": "20,000 rows were sampled, the first and last among them; the earlier record's 20002 was a miscount",
    "ple_rows_recomputed_identical": 20000
  },
  "revisions": {
    "basalt": "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac"
  },
  "timestamp": "2026-12-04T07:22:57Z"
}
```

## Entry 2026-12-04T15:18:34Z (authorization)

```json
{
  "approved_by": "celes (owner; recorded by agent on explicit owner instruction)",
  "auth_id": "aaa5d22b90d7470fad8569f1676d5a1f",
  "experiment_id": "fl-01-load-greedy",
  "kind": "authorization",
  "note": "FL-01 window 2026-12-04T07:18:34-08:00, owner said: just do it",
  "plan_sha256": "40a734fc09ac17b308fcf41745b1f9be63cd700ce7dbc76c7a35a8ace35f87b2",
  "single_use": true,
  "step": "gpu:fl-01-load-greedy",
  "timestamp": "2026-12-04T15:18:34Z"
}
```

## Entry 2026-12-04T15:23:25Z (consumption)

```json
{
  "authorization_id": "aaa5d22b90d7470fad8569f1676d5a1f",
  "authorization_timestamp": "2026-12-04T15:18:34Z",
  "experiment_id": "fl-01-load-greedy",
  "kind": "consumption",
  "plan_sha256": "40a734fc09ac17b308fcf41745b1f9be63cd700ce7dbc76c7a35a8ace35f87b2",
  "step": "gpu:fl-01-load-greedy",
  "timestamp": "2026-12-04T15:23:25Z"
}
```

## Entry 2026-12-04T15:23:44Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/firstlight/fl_step.py --step load --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/fl-01-r1/home --mkdir /var/lib/foxfire/runs/fl-01-r1/tmp --stdout-file /var/lib/foxfire/runs/fl-01-r1/fl-01/load.stdout --stderr-file /var/lib/foxfire/runs/fl-01-r1/fl-01/load.stderr --expect nvfp4|NVFP4 --expect ple|PLE --expect gdn|GDN --expect qsa|QSA --expect hc8 --expect experts live in VRAM --expect R4 hit path ON --expect token graph hit path -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/firstlight/ids/greedy_short.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --eos-ids 248046,248044 --max-new 1 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/firstlight/fl_step.py --step greedy_run_1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/fl-01-r1/home --mkdir /var/lib/foxfire/runs/fl-01-r1/tmp --stdout-file /var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_1.stdout --stderr-file /var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_1.stderr --expect nvfp4|NVFP4 --expect ple|PLE --expect gdn|GDN --expect qsa|QSA --expect hc8 --expect experts live in VRAM --expect R4 hit path ON --expect token graph hit path -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/firstlight/ids/greedy_short.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --eos-ids 248046,248044 --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/firstlight/fl_step.py --step greedy_run_2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/fl-01-r1/home --mkdir /var/lib/foxfire/runs/fl-01-r1/tmp --stdout-file /var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_2.stdout --stderr-file /var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_2.stderr --expect nvfp4|NVFP4 --expect ple|PLE --expect gdn|GDN --expect qsa|QSA --expect hc8 --expect experts live in VRAM --expect R4 hit path ON --expect token graph hit path -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/firstlight/ids/greedy_short.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --eos-ids 248046,248044 --max-new 64",
  "duration_s": 18.46,
  "inputs": {
    "inputs": [
      {
        "bytes": 141159,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/prompts.json",
        "sha256": "54697b3d75c7b85de8ba01af18612d98cf7b120cc5fba1ebcc25dd26e81e28c1"
      },
      {
        "bytes": 44442523556,
        "kind": "file",
        "path": "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt",
        "sha256": "6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 225965163,
        "files": 343,
        "kind": "tree",
        "path": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2",
        "sha256": "36c6140817042cdd4487e3a0a370e0522e4243b685ee0b4c62dd3f5bce47265e"
      },
      {
        "bytes": 2235,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/closure-manifest.txt",
        "sha256": "2aefbff0490f1ac68ec53d06a78d0fa24ce3a03b87b052b3608b1af0026b0ec3"
      },
      {
        "bytes": 8499,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/firstlight/fl_step.py",
        "sha256": "b21ee27bd505c61fa3b8ae0159e6df5e034d15b08de046f3c9ba8153b479ff85"
      },
      {
        "bytes": 6199,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/firstlight/serve_probe.py",
        "sha256": "e1c7995d39bf185de57c8c2bfb95c7b86022d8e900e4545b11f392237f4cf1a9"
      },
      {
        "bytes": 11901,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/firstlight/validate.py",
        "sha256": "b2470faccb1b4349d76d32ee2fd4ea9c6bb520bcd951fedad609b6ba93191ec5"
      },
      {
        "bytes": 19844,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/executor.py",
        "sha256": "0ac9f8bd9ab952878e3d7f2ff1b7e8ddebd9ed1a9adfbea428081148426c7151"
      },
      {
        "bytes": 12055,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/experiments.py",
        "sha256": "d94bd717c34462c2f02fb9270b19067e39e5dd0ff7473f62a859ebcd2d2746b1"
      },
      {
        "bytes": 8768,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/ledger.py",
        "sha256": "60dee318c82c24d22138e3d9d7cceba79345741a0b4aba23e6ca42703d7a48ba"
      },
      {
        "bytes": 1128,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/foxfire_env.py",
        "sha256": "806b02e30f53da1a743273d8d6301720ace5be2e0c2ef78adafdb392782e9b4d"
      },
      {
        "bytes": 159,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/ids/greedy_short.txt",
        "sha256": "c249e0bba32c87202f3c61cdebe5c457f11ce84184e87321b9dc2e18789e605e"
      }
    ],
    "plan_sha256": "40a734fc09ac17b308fcf41745b1f9be63cd700ce7dbc76c7a35a8ace35f87b2"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_1.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_1.stderr"
    },
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_1.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_1.stdout"
    },
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_1.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_1.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_2.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_2.stderr"
    },
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_2.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_2.stdout"
    },
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_2.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/greedy_run_2.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/load.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/load.stderr"
    },
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/load.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/load.stdout"
    },
    "/var/lib/foxfire/runs/fl-01-r1/fl-01/load.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/fl-01-r1/fl-01/load.stdout.gpu.jsonl"
    }
  },
  "revisions": {
    "locks": {
      "pins/basalt.lock": "5b274d5255a9f67d5b1a5ac03db775e092c033e7fe96105d75f06240be77c16f",
      "pins/foxfire-candidate.lock": "9dfe2a704e8ee22b1bfe49609c72750959b54a3a31f6cb1767546785cba0d9ce",
      "pins/radixark-repro.lock": "a539696266b43d84999b3adfa620da3c7493a250eb32ae177d363e2d033aca9d"
    },
    "python": "3.14.10"
  },
  "timestamp": "2026-12-04T15:23:44Z"
}
```

## Entry 2026-12-04T15:35:02Z (authorization)

```json
{
  "approved_by": "celes (owner; recorded by agent on explicit owner instruction)",
  "auth_id": "0d6f6c66b9794ae397edca1bfea5eb44",
  "experiment_id": "fl-01-load-greedy",
  "kind": "authorization",
  "note": "FL-01 attempt 3 2026-12-04T07:35:02-08:00: corrected plan after attempt 2 (missing step output directory); owner said: just do it",
  "plan_sha256": "f2e486d859bbdc79e122e2067ec234555c4db7071a1f2cbfafb6432c6ce0aa25",
  "single_use": true,
  "step": "gpu:fl-01-load-greedy",
  "timestamp": "2026-12-04T15:35:02Z"
}
```

## Entry 2026-12-04T15:36:00Z (consumption)

```json
{
  "authorization_id": "0d6f6c66b9794ae397edca1bfea5eb44",
  "authorization_timestamp": "2026-12-04T15:35:02Z",
  "experiment_id": "fl-01-load-greedy",
  "kind": "consumption",
  "plan_sha256": "f2e486d859bbdc79e122e2067ec234555c4db7071a1f2cbfafb6432c6ce0aa25",
  "step": "gpu:fl-01-load-greedy",
  "timestamp": "2026-12-04T15:36:00Z"
}
```

## Entry 2026-12-04T15:36:29Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/firstlight/fl_step.py --step load --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/fl-01-r2/home --mkdir /var/lib/foxfire/runs/fl-01-r2/tmp --mkdir /var/lib/foxfire/runs/fl-01-r2/fl-01 --stdout-file /var/lib/foxfire/runs/fl-01-r2/fl-01/load.stdout --stderr-file /var/lib/foxfire/runs/fl-01-r2/fl-01/load.stderr --expect nvfp4|NVFP4 --expect ple|PLE --expect gdn|GDN --expect qsa|QSA --expect hc8 --expect experts live in VRAM --expect R4 hit path ON --expect token graph hit path -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/firstlight/ids/greedy_short.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --eos-ids 248046,248044 --max-new 1 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/firstlight/fl_step.py --step greedy_run_1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/fl-01-r2/home --mkdir /var/lib/foxfire/runs/fl-01-r2/tmp --mkdir /var/lib/foxfire/runs/fl-01-r2/fl-01 --stdout-file /var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_1.stdout --stderr-file /var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_1.stderr --expect nvfp4|NVFP4 --expect ple|PLE --expect gdn|GDN --expect qsa|QSA --expect hc8 --expect experts live in VRAM --expect R4 hit path ON --expect token graph hit path -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/firstlight/ids/greedy_short.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --eos-ids 248046,248044 --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/firstlight/fl_step.py --step greedy_run_2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/fl-01-r2/home --mkdir /var/lib/foxfire/runs/fl-01-r2/tmp --mkdir /var/lib/foxfire/runs/fl-01-r2/fl-01 --stdout-file /var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_2.stdout --stderr-file /var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_2.stderr --expect nvfp4|NVFP4 --expect ple|PLE --expect gdn|GDN --expect qsa|QSA --expect hc8 --expect experts live in VRAM --expect R4 hit path ON --expect token graph hit path -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/firstlight/ids/greedy_short.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --eos-ids 248046,248044 --max-new 64",
  "duration_s": 29.46,
  "inputs": {
    "inputs": [
      {
        "bytes": 141159,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/prompts.json",
        "sha256": "54697b3d75c7b85de8ba01af18612d98cf7b120cc5fba1ebcc25dd26e81e28c1"
      },
      {
        "bytes": 44442523556,
        "kind": "file",
        "path": "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt",
        "sha256": "6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 225965163,
        "files": 343,
        "kind": "tree",
        "path": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2",
        "sha256": "36c6140817042cdd4487e3a0a370e0522e4243b685ee0b4c62dd3f5bce47265e"
      },
      {
        "bytes": 2235,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/closure-manifest.txt",
        "sha256": "2aefbff0490f1ac68ec53d06a78d0fa24ce3a03b87b052b3608b1af0026b0ec3"
      },
      {
        "bytes": 8842,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/firstlight/fl_step.py",
        "sha256": "77e3aa0ccef4d51b488a599f693fe036c8332adafd49fe0480e7bfe2d07cf2b1"
      },
      {
        "bytes": 6199,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/firstlight/serve_probe.py",
        "sha256": "e1c7995d39bf185de57c8c2bfb95c7b86022d8e900e4545b11f392237f4cf1a9"
      },
      {
        "bytes": 11901,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/firstlight/validate.py",
        "sha256": "b2470faccb1b4349d76d32ee2fd4ea9c6bb520bcd951fedad609b6ba93191ec5"
      },
      {
        "bytes": 19844,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/executor.py",
        "sha256": "0ac9f8bd9ab952878e3d7f2ff1b7e8ddebd9ed1a9adfbea428081148426c7151"
      },
      {
        "bytes": 12055,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/experiments.py",
        "sha256": "d94bd717c34462c2f02fb9270b19067e39e5dd0ff7473f62a859ebcd2d2746b1"
      },
      {
        "bytes": 8768,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/ledger.py",
        "sha256": "60dee318c82c24d22138e3d9d7cceba79345741a0b4aba23e6ca42703d7a48ba"
      },
      {
        "bytes": 1128,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/foxfire_env.py",
        "sha256": "806b02e30f53da1a743273d8d6301720ace5be2e0c2ef78adafdb392782e9b4d"
      },
      {
        "bytes": 159,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/ids/greedy_short.txt",
        "sha256": "c249e0bba32c87202f3c61cdebe5c457f11ce84184e87321b9dc2e18789e605e"
      }
    ],
    "plan_sha256": "f2e486d859bbdc79e122e2067ec234555c4db7071a1f2cbfafb6432c6ce0aa25"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_1.stderr": {
      "bytes": 14205,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_1.stderr",
      "sha256": "5140a45072115f80e1e9a4bd3645f89fcbe6267d83ff858d01afaae4e948f80c"
    },
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_1.stdout": {
      "bytes": 1736,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_1.stdout",
      "sha256": "e946f88ac2a245894319c4747152339df23d2450acb011943e7f9069a43371cf"
    },
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_1.stdout.gpu.jsonl": {
      "bytes": 749,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_1.stdout.gpu.jsonl",
      "sha256": "5f8a019ad949c6cf34d6ef17f9d33affcb51d85a79a3b8c79ec61c65a9e991e0"
    },
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_2.stderr": {
      "bytes": 14205,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_2.stderr",
      "sha256": "edefcfdd240429a226efb9e8b7d98f9d361b54c2aafbe471a06d50738ce50386"
    },
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_2.stdout": {
      "bytes": 1736,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_2.stdout",
      "sha256": "dc11f912bc090786b25ec2296b751f78e04e9058e5432ad3471dab666dfaaefc"
    },
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_2.stdout.gpu.jsonl": {
      "bytes": 750,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/greedy_run_2.stdout.gpu.jsonl",
      "sha256": "c1c406306423fa6c7e11dbbd0dd4ad9688d2d8366d63001621e4d36cc7f8641e"
    },
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/load.stderr": {
      "bytes": 13981,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/load.stderr",
      "sha256": "94218b5accd0cd5312cfcad05be3af31bf71a5932ffaccd53edf8db27f489a31"
    },
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/load.stdout": {
      "bytes": 1476,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/load.stdout",
      "sha256": "9603c11784d1414181a273f6403a8ba19cd991b2c429c7550bc1e8339e488296"
    },
    "/var/lib/foxfire/runs/fl-01-r2/fl-01/load.stdout.gpu.jsonl": {
      "bytes": 2486,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/fl-01-r2/fl-01/load.stdout.gpu.jsonl",
      "sha256": "28e9b2796f535e9b30d11dcfd2af661009caa9fa1b2a2f4129185b3b3ae7fcad"
    }
  },
  "revisions": {
    "locks": {
      "pins/basalt.lock": "5b274d5255a9f67d5b1a5ac03db775e092c033e7fe96105d75f06240be77c16f",
      "pins/foxfire-candidate.lock": "9dfe2a704e8ee22b1bfe49609c72750959b54a3a31f6cb1767546785cba0d9ce",
      "pins/radixark-repro.lock": "a539696266b43d84999b3adfa620da3c7493a250eb32ae177d363e2d033aca9d"
    },
    "python": "3.14.10"
  },
  "timestamp": "2026-12-04T15:36:29Z"
}
```
