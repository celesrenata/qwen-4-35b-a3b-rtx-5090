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

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "a3b2c5abfac648459fa7d7a835a95ff4",
  "experiment_id": "cr-01-kv-nvfp4-smoke",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "66c87545baa160b10e08683ac79e9a7b9b0e7da1ed66777c85c15d1590b091e6",
  "single_use": true,
  "step": "gpu:cr-01-kv-nvfp4-smoke",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "7fd31824b4bd4101b88369c2b563608f",
  "experiment_id": "cr-02-rollback-smoke",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "e09ae5e461486f956ca640349d19429030ac195e736168bb3b18f88bf819497d",
  "single_use": true,
  "step": "gpu:cr-02-rollback-smoke",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "44e31649ee5f44aea8466a8d069cde57",
  "experiment_id": "cr-03-baseline",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "7178ac44e6b0d4114b30d28fc2126171354108be434a09dc2691fd4c67eeb27b",
  "single_use": true,
  "step": "gpu:cr-03-baseline",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "01721873d6aa41ffba9d434f096a73fa",
  "experiment_id": "cr-04-prefill-c256",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "755e6716b1ea489a1f92e0851664c284dc3fd7103cf13295c847bc9922eecb24",
  "single_use": true,
  "step": "gpu:cr-04-prefill-c256",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "4cb8590ba7a94a5fab53c34d50a037ee",
  "experiment_id": "cr-04-prefill-c1024",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "49d57a65f522e4bd191655bfcb9b5b60bd1653138071fcddfbe65cb29b518e06",
  "single_use": true,
  "step": "gpu:cr-04-prefill-c1024",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "0b77853b5ea04f76a82de508810f5578",
  "experiment_id": "cr-05-nsys",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "a8cd9e068c401b2e64232f4837543d267990bde2f488c2c9b32b0fb126d87ab6",
  "single_use": true,
  "step": "gpu:cr-05-nsys",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "b164dd8e258143ef87b51ccdf275ab2f",
  "experiment_id": "cr-04-prefill-c2048",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "5c9897b9762450bd330e0d15c4318213f2f726ed0800479335131d9b44769598",
  "single_use": true,
  "step": "gpu:cr-04-prefill-c2048",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "1d015d87def941ba9b111f3b55a8f55a",
  "experiment_id": "cr-04-prefill-c4096",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "7ae631d04dc68b53e39ca7ee4b192605d2d40c8c5720f46410f6fd47579bf3f6",
  "single_use": true,
  "step": "gpu:cr-04-prefill-c4096",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "65992c92a65645c2961a3a0cd8166653",
  "experiment_id": "cr-04-prefill-c512",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "02b092695c24ea10ec8dac184496055e0cd7e5b9c220e6aa8584af4973d6b990",
  "single_use": true,
  "step": "gpu:cr-04-prefill-c512",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:02:16Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "eed9ca9cf93f425bbea6315e95cb0d8b",
  "experiment_id": "cr-06-prefill-c8192",
  "kind": "authorization",
  "note": "COMBUSTION Campaign R; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=d66f34d674115eeb1d6e6d6dce95b475a5d4410bd27f6826c630cbfb15186e6a archive=ebc4368f428192f4508257383e55d16faf8a84ba11316dfd76d17364a3ed8252 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
  "plan_sha256": "935c2a11497f9a45194e204c9ee7d64518e6e0a51150d044370cd5a293b896d5",
  "single_use": true,
  "step": "gpu:cr-06-prefill-c8192",
  "timestamp": "2026-12-04T23:02:16Z"
}
```

## Entry 2026-12-04T23:07:17Z (consumption)

```json
{
  "authorization_id": "a3b2c5abfac648459fa7d7a835a95ff4",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-01-kv-nvfp4-smoke",
  "kind": "consumption",
  "plan_sha256": "66c87545baa160b10e08683ac79e9a7b9b0e7da1ed66777c85c15d1590b091e6",
  "step": "gpu:cr-01-kv-nvfp4-smoke",
  "timestamp": "2026-12-04T23:07:17Z"
}
```

## Entry 2026-12-04T23:07:48Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step kv_fp16_16K --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_fp16_16K.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_fp16_16K.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step kv_nvfp4_16K --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_nvfp4_16K.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_nvfp4_16K.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv nvfp4 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 64",
  "duration_s": 30.39,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "66c87545baa160b10e08683ac79e9a7b9b0e7da1ed66777c85c15d1590b091e6"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_fp16_16K.stderr": {
      "bytes": 14336,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_fp16_16K.stderr",
      "sha256": "0a19003824a4df3d8b18a0a0c5e683e9a69371936ff8d6ad86b648366d0d6515"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_fp16_16K.stdout": {
      "bytes": 68893,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_fp16_16K.stdout",
      "sha256": "0a10d121a5de74e04a3acde37796369347b8059fbec3a40d70dd9a909213139c"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_fp16_16K.stdout.gpu.jsonl": {
      "bytes": 6107,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_fp16_16K.stdout.gpu.jsonl",
      "sha256": "21c5bb2e14bb4861f56661b7f03023879843a3998fe6caf4bdcfa88815b1a695"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_nvfp4_16K.stderr": {
      "bytes": 14335,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_nvfp4_16K.stderr",
      "sha256": "d6d842a10f524c47fff32dde6bba5975c4441656d1e96047690ac63dbcab1298"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_nvfp4_16K.stdout": {
      "bytes": 68877,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_nvfp4_16K.stdout",
      "sha256": "14998ce573f289f1822b5e4b8eb3e157a9b50d9f5cf6b54f5db628731de69159"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_nvfp4_16K.stdout.gpu.jsonl": {
      "bytes": 2895,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-01-kv-nvfp4-smoke/kv_nvfp4_16K.stdout.gpu.jsonl",
      "sha256": "e3c8f6fb4e129f9fbed651d60a74d514be1753bf22eab9ab93f90a541bd89c11"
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
  "timestamp": "2026-12-04T23:07:48Z"
}
```

## Entry 2026-12-04T23:08:17Z (consumption)

```json
{
  "authorization_id": "7fd31824b4bd4101b88369c2b563608f",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-02-rollback-smoke",
  "kind": "consumption",
  "plan_sha256": "e09ae5e461486f956ca640349d19429030ac195e736168bb3b18f88bf819497d",
  "step": "gpu:cr-02-rollback-smoke",
  "timestamp": "2026-12-04T23:08:17Z"
}
```

## Entry 2026-12-04T23:08:27Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step rb_nvfp4_forced3_16K --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke/rb_nvfp4_forced3_16K.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke/rb_nvfp4_forced3_16K.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv nvfp4 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --spec-corrupt 3 --max-new 64",
  "duration_s": 10.29,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "e09ae5e461486f956ca640349d19429030ac195e736168bb3b18f88bf819497d"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke/rb_nvfp4_forced3_16K.stderr": {
      "bytes": 14335,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke/rb_nvfp4_forced3_16K.stderr",
      "sha256": "e5aa507c4344a69caf7f8338e977495dc133dd89c8d235c5cfc0ae4f72e97a70"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke/rb_nvfp4_forced3_16K.stdout": {
      "bytes": 68877,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke/rb_nvfp4_forced3_16K.stdout",
      "sha256": "500a3e1e63c90da795718d29905c6d2f133c8251039404fb3e7e98860ef2c729"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke/rb_nvfp4_forced3_16K.stdout.gpu.jsonl": {
      "bytes": 2888,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-02-rollback-smoke/rb_nvfp4_forced3_16K.stdout.gpu.jsonl",
      "sha256": "d5702b616c123006cf1a2abd4284c0d418c33eb17caf4d7b9da764eaa605e1be"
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
  "timestamp": "2026-12-04T23:08:27Z"
}
```

## Entry 2026-12-04T23:08:57Z (consumption)

```json
{
  "authorization_id": "44e31649ee5f44aea8466a8d069cde57",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-03-baseline",
  "kind": "consumption",
  "plan_sha256": "7178ac44e6b0d4114b30d28fc2126171354108be434a09dc2691fd4c67eeb27b",
  "step": "gpu:cr-03-baseline",
  "timestamp": "2026-12-04T23:08:57Z"
}
```

## Entry 2026-12-04T23:09:28Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step base_8K_a --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_a.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_a.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step base_8K_b --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_b.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_b.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step base_32K --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_32K.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_32K.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 128",
  "duration_s": 30.46,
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
        "bytes": 136649,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_32K.txt",
        "sha256": "0cd0bc8515784589a61036bd1cea4b2d5e360a5ee88bed8866a8db4bfa1b3e2a"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "7178ac44e6b0d4114b30d28fc2126171354108be434a09dc2691fd4c67eeb27b"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_32K.stderr": {
      "bytes": 14393,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_32K.stderr",
      "sha256": "aecfbd07824b2574d44ab7ace5f9428aa1b9c169c0dbd1121f8e271e45e8b01e"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_32K.stdout": {
      "bytes": 138548,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_32K.stdout",
      "sha256": "5b5fa1e66ce45f608b71049742bca0c3e43479faf02575a09882cfd70d83dc8c"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_32K.stdout.gpu.jsonl": {
      "bytes": 4203,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_32K.stdout.gpu.jsonl",
      "sha256": "dad01ea21d4224b9176ae53d46cde693d6566f4dece1ad7b9d2a109bc2ff53ab"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_a.stderr": {
      "bytes": 14441,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_a.stderr",
      "sha256": "aa5ac2414eb2492adbf499dfcc35efa9bbaff209fdef9ffe6312038736ac9fdd"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_a.stdout": {
      "bytes": 35223,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_a.stdout",
      "sha256": "e35dd3f4f555e3cccabe39451b240a4462f446152bd2f729ee28bb17115c249f"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_a.stdout.gpu.jsonl": {
      "bytes": 2404,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_a.stdout.gpu.jsonl",
      "sha256": "dcec5d9a9e109f51e29f9ea1907fb8fcf0f3c60cef2ced1899b115287ac43ebb"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_b.stderr": {
      "bytes": 14442,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_b.stderr",
      "sha256": "dffd47df8c00627813072bc3372d7343e7fccd1f10fe2218bcfb65f687665c15"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_b.stdout": {
      "bytes": 35223,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_b.stdout",
      "sha256": "91930256e2e34828d4e1f129bc60639b19d620df434d6698ada86efc748826ba"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_b.stdout.gpu.jsonl": {
      "bytes": 2250,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-03-baseline/base_8K_b.stdout.gpu.jsonl",
      "sha256": "d3ff5778e7846911c1f5033c0aa0228c73d6fadf478d2917f9aca75e6a25ed69"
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
  "timestamp": "2026-12-04T23:09:28Z"
}
```

## Entry 2026-12-04T23:09:58Z (consumption)

```json
{
  "authorization_id": "01721873d6aa41ffba9d434f096a73fa",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-04-prefill-c256",
  "kind": "consumption",
  "plan_sha256": "755e6716b1ea489a1f92e0851664c284dc3fd7103cf13295c847bc9922eecb24",
  "step": "gpu:cr-04-prefill-c256",
  "timestamp": "2026-12-04T23:09:58Z"
}
```

## Entry 2026-12-04T23:10:28Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_8K_c256 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_8K_c256.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_8K_c256.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_16K_c256 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_16K_c256.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_16K_c256.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_32K_c256 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_32K_c256.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_32K_c256.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32",
  "duration_s": 30.81,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 136649,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_32K.txt",
        "sha256": "0cd0bc8515784589a61036bd1cea4b2d5e360a5ee88bed8866a8db4bfa1b3e2a"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "755e6716b1ea489a1f92e0851664c284dc3fd7103cf13295c847bc9922eecb24"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_16K_c256.stderr": {
      "bytes": 14335,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_16K_c256.stderr",
      "sha256": "bf62d72e4aae8e76894cf143163327d1d78fa827afad2d23cecd9f71605fa154"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_16K_c256.stdout": {
      "bytes": 69353,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_16K_c256.stdout",
      "sha256": "266aaa805ca061cac1cd30cd05d6d0a99be5c1c9e6f2177e8dbd60e19ce31ed4"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_16K_c256.stdout.gpu.jsonl": {
      "bytes": 2733,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_16K_c256.stdout.gpu.jsonl",
      "sha256": "e46d2fe5476716f2a66648c3cab12c025906c96575d7342b394923ea9ef1a972"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_32K_c256.stderr": {
      "bytes": 14338,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_32K_c256.stderr",
      "sha256": "535ac0b752738adfec292024002d8de080b62ab5185c18cc1a053f4235d3680c"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_32K_c256.stdout": {
      "bytes": 138723,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_32K_c256.stdout",
      "sha256": "fef076e5e0c89f0f70954fae0dd7b4c942dccdd319a4ae13f04cb764e4d6ef3b"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_32K_c256.stdout.gpu.jsonl": {
      "bytes": 4032,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_32K_c256.stdout.gpu.jsonl",
      "sha256": "2cdab66b0abb0c4b053ebacd0e3003c8b90e3612cb7e51b41c9b180f96bec4c4"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_8K_c256.stderr": {
      "bytes": 14219,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_8K_c256.stderr",
      "sha256": "2fb6bcb5eff6cabe72ee7fce02ac4da7bf421a10cb50686679fc7f8a711dba8e"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_8K_c256.stdout": {
      "bytes": 34788,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_8K_c256.stdout",
      "sha256": "ab2aa64602f5aff94a1c1e409ae65e56a307241c88ff553ca059c669bf3ff9a9"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_8K_c256.stdout.gpu.jsonl": {
      "bytes": 2082,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c256/pf_8K_c256.stdout.gpu.jsonl",
      "sha256": "13a762f0f0261994a66ecc33faa52d6b9c8453a86f550559f709e174d7b88f87"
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
  "timestamp": "2026-12-04T23:10:28Z"
}
```

## Entry 2026-12-04T23:10:58Z (consumption)

```json
{
  "authorization_id": "4cb8590ba7a94a5fab53c34d50a037ee",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-04-prefill-c1024",
  "kind": "consumption",
  "plan_sha256": "49d57a65f522e4bd191655bfcb9b5b60bd1653138071fcddfbe65cb29b518e06",
  "step": "gpu:cr-04-prefill-c1024",
  "timestamp": "2026-12-04T23:10:58Z"
}
```

## Entry 2026-12-04T23:11:20Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_8K_c1024 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_8K_c1024.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_8K_c1024.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 1024 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_16K_c1024 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_16K_c1024.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_16K_c1024.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 1024 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_32K_c1024 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_32K_c1024.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_32K_c1024.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 1024 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32",
  "duration_s": 21.49,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 136649,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_32K.txt",
        "sha256": "0cd0bc8515784589a61036bd1cea4b2d5e360a5ee88bed8866a8db4bfa1b3e2a"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "49d57a65f522e4bd191655bfcb9b5b60bd1653138071fcddfbe65cb29b518e06"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_16K_c1024.stderr": {
      "bytes": 14334,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_16K_c1024.stderr",
      "sha256": "8d7b0d8bdb0909e41c42be9cd4408ee2a76ffd80eb77f4fac3ab606f195b30bc"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_16K_c1024.stdout": {
      "bytes": 69348,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_16K_c1024.stdout",
      "sha256": "2fa808bcf62893542f2729e46f30a0eaa304ab6d643405267dfefb2718b8ff2b"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_16K_c1024.stdout.gpu.jsonl": {
      "bytes": 1929,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_16K_c1024.stdout.gpu.jsonl",
      "sha256": "568aba892692790590ae0141bb56a6af202dcae482bc114f4f0a802c171686e1"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_32K_c1024.stderr": {
      "bytes": 14223,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_32K_c1024.stderr",
      "sha256": "b52f73eba2f0b903bdef9ed97a2afc42d744ef5251f615e40b80adc0f9e23a2a"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_32K_c1024.stdout": {
      "bytes": 138722,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_32K_c1024.stdout",
      "sha256": "6a4781c6515fcf337b84dc199776316242c00e021917b7f20fe4c567175d02cf"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_32K_c1024.stdout.gpu.jsonl": {
      "bytes": 2419,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_32K_c1024.stdout.gpu.jsonl",
      "sha256": "ea650b2043095b43e78dc8d68159ad1eeaf62486465fdbe9dc03f3c788566ec9"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_8K_c1024.stderr": {
      "bytes": 14216,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_8K_c1024.stderr",
      "sha256": "1ceb386a545901771c7624a49a46d1ef9085ac4b181aa6148b22ae8d29e757c5"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_8K_c1024.stdout": {
      "bytes": 34793,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_8K_c1024.stdout",
      "sha256": "64bc13f6f97a23b6e1ccd5d83234caf1d2bbebc166d37f6331ba8ac1714ad63b"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_8K_c1024.stdout.gpu.jsonl": {
      "bytes": 1759,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c1024/pf_8K_c1024.stdout.gpu.jsonl",
      "sha256": "d5fc8c3496b1fda89cc65b5a7c27ecc417ed4358816278035874183611ad24f2"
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
  "timestamp": "2026-12-04T23:11:20Z"
}
```

## Entry 2026-12-04T23:11:51Z (consumption)

```json
{
  "authorization_id": "0b77853b5ea04f76a82de508810f5578",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-05-nsys",
  "kind": "consumption",
  "plan_sha256": "a8cd9e068c401b2e64232f4837543d267990bde2f488c2c9b32b0fb126d87ab6",
  "step": "gpu:cr-05-nsys",
  "timestamp": "2026-12-04T23:11:51Z"
}
```

## Entry 2026-12-04T23:13:06Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step nsys_prefill_16K_c256 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 1 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step nsys_prefill_16K_c1024 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 1024 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 1 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step nsys_decode_8K_spec2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 64",
  "duration_s": 75.48,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 1285482920,
        "files": 3425,
        "kind": "tree",
        "path": "/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425",
        "sha256": "327953ca5715c42f25fbf725579c3fdf8a75e93e562d18d0291d84994b6bbb1e"
      }
    ],
    "plan_sha256": "a8cd9e068c401b2e64232f4837543d267990bde2f488c2c9b32b0fb126d87ab6"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.nsys-rep": {
      "bytes": 31654904,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.nsys-rep",
      "sha256": "72c860cef1fab9938d94efa5de45e6e3cfa92ba13ba0d045e5aa18df4a369274"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.sqlite": {
      "bytes": 101355520,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.sqlite",
      "sha256": "d541d65d1161af73a0e90e00faace8c830a168cc5237559d141d936e27d96ceb"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.stderr": {
      "bytes": 14337,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.stderr",
      "sha256": "b159cf214602039ede8b5735f57dd431aae19a99e340a1dfe915385de5bf7633"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.stdout": {
      "bytes": 44888,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.stdout",
      "sha256": "a3d9433a184556f1592e20648ba27999fe96eddcfc8c2ca1e2c0847fb29afbe5"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.stdout.gpu.jsonl": {
      "bytes": 6984,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_decode_8K_spec2.stdout.gpu.jsonl",
      "sha256": "35ac91560f7faf51ecbb5556dc5784cceeddf14ffe0736ae3b935c7b1471ea5c"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.nsys-rep": {
      "bytes": 10643332,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.nsys-rep",
      "sha256": "4b547eab5dc31cd6143beafa4e55b8147a65fe9746cac03f6f0cc1a036d7a3e6"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.sqlite": {
      "bytes": 42274816,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.sqlite",
      "sha256": "cdc764f83d4684c181e3f7bfed44ed07b1d793fb2ddd04320791e49d988ecb18"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.stderr": {
      "bytes": 14001,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.stderr",
      "sha256": "39b12a9a7caf0d6bef1b122a251d6c4bd61d90efb2a309fc55299a13d7b9ff6c"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.stdout": {
      "bytes": 78171,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.stdout",
      "sha256": "e4619ffb694cd02ff944b7a52583234add9614d0b6f1bd3555d4d58f5a39a68c"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.stdout.gpu.jsonl": {
      "bytes": 4300,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c1024.stdout.gpu.jsonl",
      "sha256": "68cddb0f5d34c0ea60adbc702897c2d0e98e41ef8c6734a7e9f0307072fc50a0"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.nsys-rep": {
      "bytes": 57432191,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.nsys-rep",
      "sha256": "c3ebb43393ebe0febfec072ec71bc8f08f440f66b87721e597e7a15f17340cbe"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.sqlite": {
      "bytes": 175489024,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.sqlite",
      "sha256": "03755f98432d4251a60d32204de680838f3ba50fc97241c05c2bb1246aaa267d"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.stderr": {
      "bytes": 14001,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.stderr",
      "sha256": "6d6ce6779a5a0049f4bb566836cd000bc163d3f9dc0c5f573cf9a7180ae997d1"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.stdout": {
      "bytes": 79255,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.stdout",
      "sha256": "838f3e5be39ccb712bd0889cd3103b93d1bb04deefcf8486ee9cce2fa968ed96"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.stdout.gpu.jsonl": {
      "bytes": 10758,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-05-nsys/nsys_prefill_16K_c256.stdout.gpu.jsonl",
      "sha256": "e98534796b5a5b90ef14af48c1b1991649d68c7da5ac88d9e7a2812f2616eb5e"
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
  "timestamp": "2026-12-04T23:13:06Z"
}
```

## Entry 2026-12-04T23:13:36Z (consumption)

```json
{
  "authorization_id": "b164dd8e258143ef87b51ccdf275ab2f",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-04-prefill-c2048",
  "kind": "consumption",
  "plan_sha256": "5c9897b9762450bd330e0d15c4318213f2f726ed0800479335131d9b44769598",
  "step": "gpu:cr-04-prefill-c2048",
  "timestamp": "2026-12-04T23:13:36Z"
}
```

## Entry 2026-12-04T23:13:57Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_8K_c2048 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_8K_c2048.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_8K_c2048.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 2048 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_16K_c2048 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_16K_c2048.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_16K_c2048.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 2048 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_32K_c2048 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_32K_c2048.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_32K_c2048.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 2048 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32",
  "duration_s": 20.94,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 136649,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_32K.txt",
        "sha256": "0cd0bc8515784589a61036bd1cea4b2d5e360a5ee88bed8866a8db4bfa1b3e2a"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "5c9897b9762450bd330e0d15c4318213f2f726ed0800479335131d9b44769598"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_16K_c2048.stderr": {
      "bytes": 14219,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_16K_c2048.stderr",
      "sha256": "42d91958e9ec2ac660e941d908922e241bc3fb2088211e8383dd46d9c88d8931"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_16K_c2048.stdout": {
      "bytes": 69346,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_16K_c2048.stdout",
      "sha256": "ee72907e70152a7d07d189fff508accd98f344207b6953373834918978005a9a"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_16K_c2048.stdout.gpu.jsonl": {
      "bytes": 1925,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_16K_c2048.stdout.gpu.jsonl",
      "sha256": "44ba628f9298b7d1161343398c0119d0b324fc2d7234145ca11828750c8f9e26"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_32K_c2048.stderr": {
      "bytes": 14335,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_32K_c2048.stderr",
      "sha256": "9ba39ad642f13fb0a088a4e2576e9bd2a1c796692ff622030b2fb6c2da0b4981"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_32K_c2048.stdout": {
      "bytes": 138721,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_32K_c2048.stdout",
      "sha256": "f8ddd6eedcce7f8257ce7bc99f760e3e80941d3f432e2679b28d4ee3f0d5c773"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_32K_c2048.stdout.gpu.jsonl": {
      "bytes": 2409,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_32K_c2048.stdout.gpu.jsonl",
      "sha256": "d5df3c771d446c9f5a22e3134cd5a9bf1de2c52cc22c6e84354db2d8f0f8b55c"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_8K_c2048.stderr": {
      "bytes": 14103,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_8K_c2048.stderr",
      "sha256": "efc652d88f5ac4264c813d85ff094cb9a3840433e58945e2faca112644870606"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_8K_c2048.stdout": {
      "bytes": 34783,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_8K_c2048.stdout",
      "sha256": "9cabc83c74ee81d2c1025e7cf0c3e1c10af12b9fe80ade5507268468cc4d7f9b"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_8K_c2048.stdout.gpu.jsonl": {
      "bytes": 1757,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c2048/pf_8K_c2048.stdout.gpu.jsonl",
      "sha256": "d3d5f0c893db23902152e47093d7c588907f3dffe6e2802240416fd2415233cf"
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
  "timestamp": "2026-12-04T23:13:57Z"
}
```

## Entry 2026-12-04T23:14:27Z (consumption)

```json
{
  "authorization_id": "1d015d87def941ba9b111f3b55a8f55a",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-04-prefill-c4096",
  "kind": "consumption",
  "plan_sha256": "7ae631d04dc68b53e39ca7ee4b192605d2d40c8c5720f46410f6fd47579bf3f6",
  "step": "gpu:cr-04-prefill-c4096",
  "timestamp": "2026-12-04T23:14:27Z"
}
```

## Entry 2026-12-04T23:14:42Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_16K_c4096 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_16K_c4096.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_16K_c4096.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 4096 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_32K_c4096 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_32K_c4096.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_32K_c4096.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 4096 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32",
  "duration_s": 14.52,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 136649,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_32K.txt",
        "sha256": "0cd0bc8515784589a61036bd1cea4b2d5e360a5ee88bed8866a8db4bfa1b3e2a"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "7ae631d04dc68b53e39ca7ee4b192605d2d40c8c5720f46410f6fd47579bf3f6"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_16K_c4096.stderr": {
      "bytes": 14333,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_16K_c4096.stderr",
      "sha256": "abc9f140904eadf7312b5370ae312075a872669f85df240cd5c278f769a0e986"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_16K_c4096.stdout": {
      "bytes": 69351,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_16K_c4096.stdout",
      "sha256": "adc1dff4437f888240fb9f6ead4385ee3e59fb56f4c50cde0933ac6da93134c8"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_16K_c4096.stdout.gpu.jsonl": {
      "bytes": 1922,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_16K_c4096.stdout.gpu.jsonl",
      "sha256": "43a03122cf4c83ab368260017ae688092d548e1760c156db9a17cd15687454c9"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_32K_c4096.stderr": {
      "bytes": 14334,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_32K_c4096.stderr",
      "sha256": "3bd26f96346a19f788e3aa01c4b4fe1d153dde29c44e352afd19c6c02a470c16"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_32K_c4096.stdout": {
      "bytes": 138722,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_32K_c4096.stdout",
      "sha256": "8ca7aa2119a036f41ceb2fa702ce97a8325eb538949d3c855bc6218ff810fc8b"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_32K_c4096.stdout.gpu.jsonl": {
      "bytes": 2252,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c4096/pf_32K_c4096.stdout.gpu.jsonl",
      "sha256": "9752bbde9df63f14b814c36980d14c4cc12a29267158e2db32e6e8001f4870c9"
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
  "timestamp": "2026-12-04T23:14:42Z"
}
```

## Entry 2026-12-04T23:15:11Z (consumption)

```json
{
  "authorization_id": "65992c92a65645c2961a3a0cd8166653",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-04-prefill-c512",
  "kind": "consumption",
  "plan_sha256": "02b092695c24ea10ec8dac184496055e0cd7e5b9c220e6aa8584af4973d6b990",
  "step": "gpu:cr-04-prefill-c512",
  "timestamp": "2026-12-04T23:15:11Z"
}
```

## Entry 2026-12-04T23:15:38Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_8K_c512 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_8K_c512.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_8K_c512.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 512 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_16K_c512 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_16K_c512.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_16K_c512.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 512 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_32K_c512 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_32K_c512.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_32K_c512.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 512 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32",
  "duration_s": 26.5,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 136649,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_32K.txt",
        "sha256": "0cd0bc8515784589a61036bd1cea4b2d5e360a5ee88bed8866a8db4bfa1b3e2a"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "02b092695c24ea10ec8dac184496055e0cd7e5b9c220e6aa8584af4973d6b990"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_16K_c512.stderr": {
      "bytes": 14223,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_16K_c512.stderr",
      "sha256": "ee42eb3558c2892e879b778bfbbb8c1c5e56924714755be8deede11624e8900f"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_16K_c512.stdout": {
      "bytes": 69353,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_16K_c512.stdout",
      "sha256": "3b792946959a883c06897459604a2bb53dc56219b320670886a30931551a578e"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_16K_c512.stdout.gpu.jsonl": {
      "bytes": 2408,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_16K_c512.stdout.gpu.jsonl",
      "sha256": "ce629becd4e4cdf7511d05358d24a97e4a21b894a8c592b07ecb3cf3340df9b0"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_32K_c512.stderr": {
      "bytes": 14338,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_32K_c512.stderr",
      "sha256": "26d96f4ab00d8d99a04f589f0b6b9507107b4289fce9cf0b528ed4cfac35b109"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_32K_c512.stdout": {
      "bytes": 138723,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_32K_c512.stdout",
      "sha256": "301a2c3366af0221e25022762d17a452321768c26785ea3ec3b5c9989d9542f1"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_32K_c512.stdout.gpu.jsonl": {
      "bytes": 3219,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_32K_c512.stdout.gpu.jsonl",
      "sha256": "9a5f0f0e604757d038da52641899fabcdc24b0d18f51a4558036238527323b06"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_8K_c512.stderr": {
      "bytes": 14330,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_8K_c512.stderr",
      "sha256": "eb59e545f326eb60698aa3313b31f107e29a34d82ea75f01c244d1523e2034a1"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_8K_c512.stdout": {
      "bytes": 34792,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_8K_c512.stdout",
      "sha256": "e66668f0e3a79df5814f26a681f275c8943db7629d37b2464c95098d18c8e712"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_8K_c512.stdout.gpu.jsonl": {
      "bytes": 1920,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-04-prefill-c512/pf_8K_c512.stdout.gpu.jsonl",
      "sha256": "276dba133ac5335a83c4aadba113210aae8269573e7459c216fe8484bda35774"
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
  "timestamp": "2026-12-04T23:15:38Z"
}
```

## Entry 2026-12-04T23:16:07Z (consumption)

```json
{
  "authorization_id": "eed9ca9cf93f425bbea6315e95cb0d8b",
  "authorization_timestamp": "2026-12-04T23:02:16Z",
  "experiment_id": "cr-06-prefill-c8192",
  "kind": "consumption",
  "plan_sha256": "935c2a11497f9a45194e204c9ee7d64518e6e0a51150d044370cd5a293b896d5",
  "step": "gpu:cr-06-prefill-c8192",
  "timestamp": "2026-12-04T23:16:07Z"
}
```

## Entry 2026-12-04T23:16:15Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf_32K_c8192 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cr-w1-r1/home --mkdir /var/lib/foxfire/runs/cr-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192 --stdout-file /var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192/pf_32K_c8192.stdout --stderr-file /var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192/pf_32K_c8192.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 8192 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32",
  "duration_s": 8.04,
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
        "bytes": 136649,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_32K.txt",
        "sha256": "0cd0bc8515784589a61036bd1cea4b2d5e360a5ee88bed8866a8db4bfa1b3e2a"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      }
    ],
    "plan_sha256": "935c2a11497f9a45194e204c9ee7d64518e6e0a51150d044370cd5a293b896d5"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192/pf_32K_c8192.stderr": {
      "bytes": 14407,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192/pf_32K_c8192.stderr",
      "sha256": "24c16c0602573b1171715eff39997da6a75c48ee7b06791760b4a18180a52be7"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192/pf_32K_c8192.stdout": {
      "bytes": 138722,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192/pf_32K_c8192.stdout",
      "sha256": "995ca5c86c4aebdf05008de223e50e47f08f49c932bdc676101285c6539c187c"
    },
    "/var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192/pf_32K_c8192.stdout.gpu.jsonl": {
      "bytes": 2248,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cr-w1-r1/cr-06-prefill-c8192/pf_32K_c8192.stdout.gpu.jsonl",
      "sha256": "ed5cc2558cc88f425dee44db6fd4736d957985f1b077d334e478926285ce26fb"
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
  "timestamp": "2026-12-04T23:16:15Z"
}
```

## Entry 2026-12-05T02:14:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "2d4e42740417498cb5477c77429366ff",
  "experiment_id": "o-01-cuda133-vs-135-abba",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign O; entered by the agent on the owner's explicit instruction (2026-12-04); secret-masking drop-in b09c5dd9 approved; manifest=3457c1e91db3d98bd9b32d99136faf25b22a6a89aa19254e54febd29abfd4552 archive=5c2bb3c2c2dd0c0b17ef77d38dcc2c9dcc5f3c682c10f34617771140b6873680 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 pack=6dd4272a engines=2a4a5a79/86a4db34/717facad/91d60ed1",
  "plan_sha256": "4ac2b2a704766df7cb4dac52386dc9e2f9165daf3fd0193bc6fae56f4cde9861",
  "single_use": true,
  "step": "gpu:o-01-cuda133-vs-135-abba",
  "timestamp": "2026-12-05T02:14:41Z"
}
```

## Entry 2026-12-05T02:14:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "5b134bb4e00345f5bb8e6638cf6a6b7d",
  "experiment_id": "o-02-spectre-controls",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign O; entered by the agent on the owner's explicit instruction (2026-12-04); secret-masking drop-in b09c5dd9 approved; manifest=3457c1e91db3d98bd9b32d99136faf25b22a6a89aa19254e54febd29abfd4552 archive=5c2bb3c2c2dd0c0b17ef77d38dcc2c9dcc5f3c682c10f34617771140b6873680 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 pack=6dd4272a engines=2a4a5a79/86a4db34/717facad/91d60ed1",
  "plan_sha256": "28613a937fdc768d567809cf48261e97f650956e4b46cf44fcb0e9993f8b34b8",
  "single_use": true,
  "step": "gpu:o-02-spectre-controls",
  "timestamp": "2026-12-05T02:14:41Z"
}
```

## Entry 2026-12-05T02:14:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "57351f08d359441782790eb7f0e3a359",
  "experiment_id": "o-03-ncu-hc8",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign O; entered by the agent on the owner's explicit instruction (2026-12-04); secret-masking drop-in b09c5dd9 approved; manifest=3457c1e91db3d98bd9b32d99136faf25b22a6a89aa19254e54febd29abfd4552 archive=5c2bb3c2c2dd0c0b17ef77d38dcc2c9dcc5f3c682c10f34617771140b6873680 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 pack=6dd4272a engines=2a4a5a79/86a4db34/717facad/91d60ed1",
  "plan_sha256": "39b8fe0132f3fe0af4920ffabcf8690a9819a472b80919899ed1b1f60e353284",
  "single_use": true,
  "step": "gpu:o-03-ncu-hc8",
  "timestamp": "2026-12-05T02:14:41Z"
}
```

## Entry 2026-12-05T02:14:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "8a9f87994e1b4c94aa2a1a486a9fa44b",
  "experiment_id": "o-04-ncu-decode-kernels",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign O; entered by the agent on the owner's explicit instruction (2026-12-04); secret-masking drop-in b09c5dd9 approved; manifest=3457c1e91db3d98bd9b32d99136faf25b22a6a89aa19254e54febd29abfd4552 archive=5c2bb3c2c2dd0c0b17ef77d38dcc2c9dcc5f3c682c10f34617771140b6873680 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 pack=6dd4272a engines=2a4a5a79/86a4db34/717facad/91d60ed1",
  "plan_sha256": "7c742b95ae352f6ea8ed2be08e733e7d2b97e06398458b81acd993fd538b6cf1",
  "single_use": true,
  "step": "gpu:o-04-ncu-decode-kernels",
  "timestamp": "2026-12-05T02:14:41Z"
}
```

## Entry 2026-12-05T02:14:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "f1feea6d6a3e4349bcf935f3fe20f307",
  "experiment_id": "o-05-kv-alloc-and-dispatch",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign O; entered by the agent on the owner's explicit instruction (2026-12-04); secret-masking drop-in b09c5dd9 approved; manifest=3457c1e91db3d98bd9b32d99136faf25b22a6a89aa19254e54febd29abfd4552 archive=5c2bb3c2c2dd0c0b17ef77d38dcc2c9dcc5f3c682c10f34617771140b6873680 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 pack=6dd4272a engines=2a4a5a79/86a4db34/717facad/91d60ed1",
  "plan_sha256": "4d75bb56a953a36dde3f9b5b88e96362700f0a78059336914b85551a1ccfd3c6",
  "single_use": true,
  "step": "gpu:o-05-kv-alloc-and-dispatch",
  "timestamp": "2026-12-05T02:14:41Z"
}
```

## Entry 2026-12-05T02:14:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "54527265feeb4e65b0f8112b4a597483",
  "experiment_id": "o-07-candidate-smoke",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign O; entered by the agent on the owner's explicit instruction (2026-12-04); secret-masking drop-in b09c5dd9 approved; manifest=3457c1e91db3d98bd9b32d99136faf25b22a6a89aa19254e54febd29abfd4552 archive=5c2bb3c2c2dd0c0b17ef77d38dcc2c9dcc5f3c682c10f34617771140b6873680 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 pack=6dd4272a engines=2a4a5a79/86a4db34/717facad/91d60ed1",
  "plan_sha256": "15956b03a394feae976bfd01eb2870009098e4dc9e4123f58bea0c64911579dd",
  "single_use": true,
  "step": "gpu:o-07-candidate-smoke",
  "timestamp": "2026-12-05T02:14:41Z"
}
```

## Entry 2026-12-05T02:14:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "50daa43b77ea422ab42bbd8a1beb3d6f",
  "experiment_id": "o-08-prefill-qualification",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign O; entered by the agent on the owner's explicit instruction (2026-12-04); secret-masking drop-in b09c5dd9 approved; manifest=3457c1e91db3d98bd9b32d99136faf25b22a6a89aa19254e54febd29abfd4552 archive=5c2bb3c2c2dd0c0b17ef77d38dcc2c9dcc5f3c682c10f34617771140b6873680 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 pack=6dd4272a engines=2a4a5a79/86a4db34/717facad/91d60ed1",
  "plan_sha256": "d2149296ab85cd51f5b80ab85893c1253a22b6b9d4bed5b783ac9d7af85d9083",
  "single_use": true,
  "step": "gpu:o-08-prefill-qualification",
  "timestamp": "2026-12-05T02:14:41Z"
}
```

## Entry 2026-12-05T02:18:30Z (consumption)

```json
{
  "authorization_id": "2d4e42740417498cb5477c77429366ff",
  "authorization_timestamp": "2026-12-05T02:14:41Z",
  "experiment_id": "o-01-cuda133-vs-135-abba",
  "kind": "consumption",
  "plan_sha256": "4ac2b2a704766df7cb4dac52386dc9e2f9165daf3fd0193bc6fae56f4cde9861",
  "step": "gpu:o-01-cuda133-vs-135-abba",
  "timestamp": "2026-12-05T02:18:30Z"
}
```

## Entry 2026-12-05T02:19:42Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step dec8K_A1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A1.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A1.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step dec8K_B1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B1.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B1.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step dec8K_B2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B2.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step dec8K_A2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A2.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf32K_A1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A1.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A1.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 4096 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf32K_B1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B1.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B1.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 4096 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf32K_B2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B2.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 4096 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pf32K_A2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A2.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_32K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 4096 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 64",
  "duration_s": 72.56,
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
        "bytes": 136649,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_32K.txt",
        "sha256": "0cd0bc8515784589a61036bd1cea4b2d5e360a5ee88bed8866a8db4bfa1b3e2a"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 3406,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/ab_compare.py",
        "sha256": "e932c193b6f8bb309b609233f36c3bebc09c23b00bd84e1f2c555f180ee7162e"
      },
      {
        "bytes": 7056,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spectre_reconcile.py",
        "sha256": "7a1642ee9e6366b0c4c2ba6dd36cb9ff2b5b90ced9437a684910fcdf004c58ae"
      },
      {
        "bytes": 222937011,
        "files": 343,
        "kind": "tree",
        "path": "/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2",
        "sha256": "6f783527ccdae0184bcc2baaadca09158b3dc5dc653ec3e379a82af5a8fcd47b"
      },
      {
        "bytes": 2236,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/cuda135-closure-manifest.txt",
        "sha256": "aae381ef671a881fd2252321a78904227fa91940d06e6c20caeca3827ac47bad"
      }
    ],
    "plan_sha256": "4ac2b2a704766df7cb4dac52386dc9e2f9165daf3fd0193bc6fae56f4cde9861"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A1.stderr": {
      "bytes": 14387,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A1.stderr",
      "sha256": "8842d1ba8792edc64642ddbd5a78ea68226611548b3ae7dd14f4c26e148b8962"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A1.stdout": {
      "bytes": 35220,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A1.stdout",
      "sha256": "85640b4abbe04e2a4f3c2da79779087e7e39eba77d845da8394bcf6680baaa0d"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A1.stdout.gpu.jsonl": {
      "bytes": 5615,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A1.stdout.gpu.jsonl",
      "sha256": "8fd67e61e9a44d30088b2e5ef93589bee8ca888ae6fc1a985f73cfeab523031c"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A2.stderr": {
      "bytes": 14386,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A2.stderr",
      "sha256": "a7516819989e88f72b903f839f61a849eeb7c0173a2765bf3f02a80bda815f4d"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A2.stdout": {
      "bytes": 35219,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A2.stdout",
      "sha256": "678e8e6c28179b7a109678c936ee652aebb5ef2248bbce4760bd7e8c80c509b0"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A2.stdout.gpu.jsonl": {
      "bytes": 2248,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_A2.stdout.gpu.jsonl",
      "sha256": "55b308fefeccc9b19e15b0f0d87f9e962908716ecc361e865a46a46dff04dc71"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B1.stderr": {
      "bytes": 14387,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B1.stderr",
      "sha256": "e2a3f862dff550edee67d7ded2cc6f1cefb3060c9afcc3b46246109b48697618"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B1.stdout": {
      "bytes": 35218,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B1.stdout",
      "sha256": "3655982f0425af3f11387b3179f59892c4a7dc27c38a1aac9364dfc3bebfb4e0"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B1.stdout.gpu.jsonl": {
      "bytes": 2089,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B1.stdout.gpu.jsonl",
      "sha256": "cb0b943bc857f292384f6c65b14920e24aefac606a8a7b21d7292552f8baee50"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B2.stderr": {
      "bytes": 14386,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B2.stderr",
      "sha256": "452fdcd530e64d7b73bd9388cf0fb801e84a799bde7c08c1cb7ad04559b8cb3c"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B2.stdout": {
      "bytes": 35218,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B2.stdout",
      "sha256": "b4d9a84fa57d68275f40e82d06c89446886bb18a5c67617cc369b64de0b019bf"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B2.stdout.gpu.jsonl": {
      "bytes": 2086,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/dec8K_B2.stdout.gpu.jsonl",
      "sha256": "bb6802b959b806f20f1c20d24708d8db4b25d903bdb4cc4e1ff384fdacb9e9ee"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A1.stderr": {
      "bytes": 14333,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A1.stderr",
      "sha256": "70fb2296f23e6548385eb740ad9a761601f3c4d5f067f846143cd7b4c48a8da5"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A1.stdout": {
      "bytes": 138852,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A1.stdout",
      "sha256": "327259f65a965613a394c19ffd3877f34127c0f77fe16d0d683ecbef42bbf7fc"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A1.stdout.gpu.jsonl": {
      "bytes": 2249,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A1.stdout.gpu.jsonl",
      "sha256": "2b36a5cc7d44bdfa8a21de5ddcf0a4825f5a9949302f7dd1d0e4a33d32ea3c23"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A2.stderr": {
      "bytes": 14334,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A2.stderr",
      "sha256": "40287141108ee6ea42efc802b1f7dcea33bf748ec0a6e8fbdbd7a2e4b80e02e5"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A2.stdout": {
      "bytes": 138852,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A2.stdout",
      "sha256": "9c472d23c4825ae4f955619f01ff555e666d1fb8a32943573f93dc6cfd140c47"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A2.stdout.gpu.jsonl": {
      "bytes": 2245,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_A2.stdout.gpu.jsonl",
      "sha256": "147719b5698d520fd109bcbaab55bcf39383ac620a855bc3b23633b752ada247"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B1.stderr": {
      "bytes": 14333,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B1.stderr",
      "sha256": "79a7f001eee7d3ea4cbab459ac77ee4e19b0f44721c18d357570cdc2df84a0c2"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B1.stdout": {
      "bytes": 138852,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B1.stdout",
      "sha256": "2e0e088cebb065cc70a5eae3ae0e0454d09dbb1d40d678aec300fae49a05015a"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B1.stdout.gpu.jsonl": {
      "bytes": 2090,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B1.stdout.gpu.jsonl",
      "sha256": "5d87f079337e76ece7df48eec9d23882508a6f3b3941066456f6a39a982d2fc0"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B2.stderr": {
      "bytes": 14333,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B2.stderr",
      "sha256": "bcffcfccf228cea5aae879849e52bf31c2b59cebd1e2a8ed29441fc2c3790fcb"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B2.stdout": {
      "bytes": 138852,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B2.stdout",
      "sha256": "38b9c300428d57c266811c04cf33bac7a58434b9037d462f08e020909b9c1198"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B2.stdout.gpu.jsonl": {
      "bytes": 2087,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-01-cuda133-vs-135-abba/pf32K_B2.stdout.gpu.jsonl",
      "sha256": "98dc880013c59e90707c029cf1e6be590d4c7ecf15fdef48ee3d60b672ffdfa4"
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
  "timestamp": "2026-12-05T02:19:42Z"
}
```

## Entry 2026-12-05T02:20:12Z (consumption)

```json
{
  "authorization_id": "5b134bb4e00345f5bb8e6638cf6a6b7d",
  "authorization_timestamp": "2026-12-05T02:14:41Z",
  "experiment_id": "o-02-spectre-controls",
  "kind": "consumption",
  "plan_sha256": "28613a937fdc768d567809cf48261e97f650956e4b46cf44fcb0e9993f8b34b8",
  "step": "gpu:o-02-spectre-controls",
  "timestamp": "2026-12-05T02:20:12Z"
}
```

## Entry 2026-12-05T02:20:58Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step sp-g-default --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-default.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-default.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step sp-g-lookup-off --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-lookup-off.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-lookup-off.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --suffix-draft 0 --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/firstlight/serve_probe_v2.py --label sp-s-off --prompts results/firstlight/prompts.json --port 18190 --checks tokenize,completion --max-tokens 64 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --server-log-dir /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 0 --prefill 256 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --draft-log /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/firstlight/serve_probe_v2.py --label sp-s-on --prompts results/firstlight/prompts.json --port 18190 --checks tokenize,completion --max-tokens 64 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --server-log-dir /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 2 --prefill 256 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --draft-log /var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.draft.log",
  "duration_s": 45.74,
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
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 3406,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/ab_compare.py",
        "sha256": "e932c193b6f8bb309b609233f36c3bebc09c23b00bd84e1f2c555f180ee7162e"
      },
      {
        "bytes": 7056,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spectre_reconcile.py",
        "sha256": "7a1642ee9e6366b0c4c2ba6dd36cb9ff2b5b90ced9437a684910fcdf004c58ae"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      },
      {
        "bytes": 10092,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/firstlight/serve_probe_v2.py",
        "sha256": "5bddb363b435fe9d8b5526fc46725afc8842d7bdbf2d74b5f86375ba72fa4c48"
      }
    ],
    "plan_sha256": "28613a937fdc768d567809cf48261e97f650956e4b46cf44fcb0e9993f8b34b8"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-default.stderr": {
      "bytes": 14441,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-default.stderr",
      "sha256": "18c63869fa2bd24e5b1e9005138074455a6968cfd20117843d8af03b75633033"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-default.stdout": {
      "bytes": 35223,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-default.stdout",
      "sha256": "a94dec5b6778bda6327f810a1ece1ee82b25ebf99800c60f396e44cd27823b41"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-default.stdout.gpu.jsonl": {
      "bytes": 2399,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-default.stdout.gpu.jsonl",
      "sha256": "b4f01b660c068fd8409e1fab7fd545ff2ee1ce3c5d538116e2fe26607ce76f86"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-lookup-off.stderr": {
      "bytes": 14215,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-lookup-off.stderr",
      "sha256": "b3fc8845eb1341440f9c8e80de036fd000ee948e0ed2bc1d43ca927b1d3f2a9a"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-lookup-off.stdout": {
      "bytes": 35143,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-lookup-off.stdout",
      "sha256": "28a46ac200457094b140fc47fd7c856016ed61385b45e563c1b7b632ade9ad8a"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-lookup-off.stdout.gpu.jsonl": {
      "bytes": 2254,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-g-lookup-off.stdout.gpu.jsonl",
      "sha256": "c4df08ea977359942d3ba7e0140bc08b3e8d44f6ee968080f6ac50648c6fe91c"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.draft.log": {
      "bytes": 2886,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.draft.log",
      "sha256": "7daf2cf308c252bfe5caf44be1fd86298d652744b96854b245ed67347921febc"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.metrics.txt": {
      "bytes": 16604,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.metrics.txt",
      "sha256": "09c4790ac749fc4bb7483b2c9f80e65070f2be1cf09e9b3e8c36af77efd865a7"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.server.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.server.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.server.stdout": {
      "bytes": 1407,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-off.server.stdout",
      "sha256": "c308201a0ad837a3606f8fe94c1319ad175b89390171383f66016eca650b73d7"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.draft.log": {
      "bytes": 1975,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.draft.log",
      "sha256": "c2c82850137eff85b8cdbdb677e6060e535f20f14802eda4139e2bbedddb619f"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.metrics.txt": {
      "bytes": 16267,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.metrics.txt",
      "sha256": "4a4cd73bd7a7a3a2fa4510a80fe55d284e3047322ccaf5b5e476b58e5b286090"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.server.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.server.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.server.stdout": {
      "bytes": 1436,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-02-spectre-controls/sp-s-on.server.stdout",
      "sha256": "b20d9cf66f7edbbcf12273c67d64a58e7624756b6894ae6a75b8baa1a6417b0b"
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
  "timestamp": "2026-12-05T02:20:58Z"
}
```

## Entry 2026-12-05T02:21:29Z (consumption)

```json
{
  "authorization_id": "57351f08d359441782790eb7f0e3a359",
  "authorization_timestamp": "2026-12-05T02:14:41Z",
  "experiment_id": "o-03-ncu-hc8",
  "kind": "consumption",
  "plan_sha256": "39b8fe0132f3fe0af4920ffabcf8690a9819a472b80919899ed1b1f60e353284",
  "step": "gpu:o-03-ncu-hc8",
  "timestamp": "2026-12-05T02:21:29Z"
}
```

## Entry 2026-12-05T02:22:49Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step ncu_probe --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8 --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5/bin/ncu --replay-mode kernel --clock-control none --cache-control all --kernel-name regex:hc8_(down|up|norm)_kernel --kernel-name-base function --launch-skip 0 --launch-count 1 --target-processes all --force-overwrite -o /var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe --metrics gpu__time_duration.sum /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_1K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 2 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step ncu_hc8 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8 --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5/bin/ncu --replay-mode kernel --clock-control none --cache-control all --kernel-name regex:hc8_(down|up|norm)_kernel --kernel-name-base function --launch-skip 300 --launch-count 24 --target-processes all --force-overwrite -o /var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8 --section LaunchStats --section Occupancy --section SpeedOfLight --section MemoryWorkloadAnalysis --section SourceCounters --section WorkloadDistribution --metrics gpu__time_duration.sum,dram__throughput.avg.pct_of_peak_sustained_elapsed,dram__bytes_op_read.sum,dram__bytes_op_write.sum,lts__throughput.avg.pct_of_peak_sustained_elapsed,l1tex__throughput.avg.pct_of_peak_sustained_elapsed,l1tex__t_sector_hit_rate.pct,lts__t_sector_hit_rate.pct,sm__pipe_tensor_cycles_active.avg.pct_of_peak_sustained_elapsed,sm__inst_executed_pipe_tensor_subpipe_imma.sum,sm__inst_executed_pipe_tensor_subpipe_hmma.sum,sm__warps_active.avg.pct_of_peak_sustained_active,l1tex__t_bytes_pipe_lsu_mem_local_op_ld.sum,l1tex__t_bytes_pipe_lsu_mem_local_op_st.sum,smsp__average_warp_latency_issue_stalled_long_scoreboard.ratio,smsp__average_warp_latency_issue_stalled_short_scoreboard.ratio,smsp__average_warp_latency_issue_stalled_barrier.ratio,smsp__average_warp_latency_issue_stalled_math_pipe_throttle.ratio,smsp__average_warp_latency_issue_stalled_wait.ratio,smsp__average_warp_latency_issue_stalled_membar.ratio,smsp__issue_active.avg.pct_of_peak_sustained_active,smsp__thread_inst_executed_per_inst_executed.ratio,smsp__inst_executed.sum /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 64",
  "duration_s": 80.12,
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
        "bytes": 3172,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_1K.txt",
        "sha256": "aa5a7d4d20a7e08b0d4105548ccbbac47c7675c97acc89cbf07c622146855f1c"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 3406,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/ab_compare.py",
        "sha256": "e932c193b6f8bb309b609233f36c3bebc09c23b00bd84e1f2c555f180ee7162e"
      },
      {
        "bytes": 7056,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spectre_reconcile.py",
        "sha256": "7a1642ee9e6366b0c4c2ba6dd36cb9ff2b5b90ced9437a684910fcdf004c58ae"
      },
      {
        "bytes": 1419370740,
        "files": 2328,
        "kind": "tree",
        "path": "/nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5",
        "sha256": "5c9af3586053bf3cf76846da1adc7c4c2b76455ffb14aa21e9c6b8759086b11c"
      }
    ],
    "plan_sha256": "39b8fe0132f3fe0af4920ffabcf8690a9819a472b80919899ed1b1f60e353284"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.ncu-rep": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.ncu-rep"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.stderr"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.stdout"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_hc8.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.ncu-rep": {
      "bytes": 553671,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.ncu-rep",
      "sha256": "3b0ce888b851cd392c3524ff0caf68b6db53853e4b1564a26a5063d8a3f0217a"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.stderr": {
      "bytes": 13991,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.stderr",
      "sha256": "ffc5a6d8e97924a9a73d368af77f63ff01cd17de10684ca7f8e280f4c462ef7c"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.stdout": {
      "bytes": 301,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.stdout",
      "sha256": "d1f9453c48d6d9cf83f23a03564a8cd11eb8c4b7d3c50c0a6b61b73632b3a7a0"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-03-ncu-hc8/ncu_probe.stdout.gpu.jsonl"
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
  "timestamp": "2026-12-05T02:22:49Z"
}
```

## Entry 2026-12-05T02:23:21Z (consumption)

```json
{
  "authorization_id": "8a9f87994e1b4c94aa2a1a486a9fa44b",
  "authorization_timestamp": "2026-12-05T02:14:41Z",
  "experiment_id": "o-04-ncu-decode-kernels",
  "kind": "consumption",
  "plan_sha256": "7c742b95ae352f6ea8ed2be08e733e7d2b97e06398458b81acd993fd538b6cf1",
  "step": "gpu:o-04-ncu-decode-kernels",
  "timestamp": "2026-12-05T02:23:21Z"
}
```

## Entry 2026-12-05T02:26:11Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step ncu_decode --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5/bin/ncu --replay-mode kernel --clock-control none --cache-control all --kernel-name regex:native_gu_multi_kernel|native_down_multi_kernel|dense_tc_tile_kernel|native_small_q80_kernel|gdn_commit_layers_dyn_kernel --kernel-name-base function --launch-skip 200 --launch-count 30 --target-processes all --force-overwrite -o /var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode --section LaunchStats --section Occupancy --section SpeedOfLight --section MemoryWorkloadAnalysis --section SourceCounters --section WorkloadDistribution --metrics gpu__time_duration.sum,dram__throughput.avg.pct_of_peak_sustained_elapsed,dram__bytes_op_read.sum,dram__bytes_op_write.sum,lts__throughput.avg.pct_of_peak_sustained_elapsed,l1tex__throughput.avg.pct_of_peak_sustained_elapsed,l1tex__t_sector_hit_rate.pct,lts__t_sector_hit_rate.pct,sm__pipe_tensor_cycles_active.avg.pct_of_peak_sustained_elapsed,sm__inst_executed_pipe_tensor_subpipe_imma.sum,sm__inst_executed_pipe_tensor_subpipe_hmma.sum,sm__warps_active.avg.pct_of_peak_sustained_active,l1tex__t_bytes_pipe_lsu_mem_local_op_ld.sum,l1tex__t_bytes_pipe_lsu_mem_local_op_st.sum,smsp__average_warp_latency_issue_stalled_long_scoreboard.ratio,smsp__average_warp_latency_issue_stalled_short_scoreboard.ratio,smsp__average_warp_latency_issue_stalled_barrier.ratio,smsp__average_warp_latency_issue_stalled_math_pipe_throttle.ratio,smsp__average_warp_latency_issue_stalled_wait.ratio,smsp__average_warp_latency_issue_stalled_membar.ratio,smsp__issue_active.avg.pct_of_peak_sustained_active,smsp__thread_inst_executed_per_inst_executed.ratio,smsp__inst_executed.sum /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 64",
  "duration_s": 170.12,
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
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 3406,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/ab_compare.py",
        "sha256": "e932c193b6f8bb309b609233f36c3bebc09c23b00bd84e1f2c555f180ee7162e"
      },
      {
        "bytes": 7056,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spectre_reconcile.py",
        "sha256": "7a1642ee9e6366b0c4c2ba6dd36cb9ff2b5b90ced9437a684910fcdf004c58ae"
      },
      {
        "bytes": 1419370740,
        "files": 2328,
        "kind": "tree",
        "path": "/nix/store/z84w409g6h741fy2d0r7jsp1fnnkw4zn-cuda13.3-nsight_compute-2026.2.1.5",
        "sha256": "5c9af3586053bf3cf76846da1adc7c4c2b76455ffb14aa21e9c6b8759086b11c"
      }
    ],
    "plan_sha256": "7c742b95ae352f6ea8ed2be08e733e7d2b97e06398458b81acd993fd538b6cf1"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.ncu-rep": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.ncu-rep"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.stderr": {
      "bytes": 13998,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.stderr",
      "sha256": "214ac23f0b14ba17abb70c36422c1964e2369218e69eac8b3098dccb874ddc6a"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.stdout": {
      "bytes": 236,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.stdout",
      "sha256": "bc352cc0d5790d3b06875cf5de82d0229099bef9c065be49e99a69a20ca5d73c"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-04-ncu-decode-kernels/ncu_decode.stdout.gpu.jsonl"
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
  "timestamp": "2026-12-05T02:26:11Z"
}
```

## Entry 2026-12-05T02:26:44Z (consumption)

```json
{
  "authorization_id": "f1feea6d6a3e4349bcf935f3fe20f307",
  "authorization_timestamp": "2026-12-05T02:14:41Z",
  "experiment_id": "o-05-kv-alloc-and-dispatch",
  "kind": "consumption",
  "plan_sha256": "4d75bb56a953a36dde3f9b5b88e96362700f0a78059336914b85551a1ccfd3c6",
  "step": "gpu:o-05-kv-alloc-and-dispatch",
  "timestamp": "2026-12-05T02:26:44Z"
}
```

## Entry 2026-12-05T02:27:48Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step kv_nvfp4_8192 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_8192.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_8192.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_1K.txt --max-context 8192 --kv nvfp4 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 1 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step kv_nvfp4_32768 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_32768.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_32768.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_1K.txt --max-context 32768 --kv nvfp4 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 1 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step kv_fp16_32768 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_fp16_32768.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_fp16_32768.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_1K.txt --max-context 32768 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 1 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step nsys_dec8K_A --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step nsys_dec8K_B --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B -- /nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 64",
  "duration_s": 64.63,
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
        "bytes": 3172,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_1K.txt",
        "sha256": "aa5a7d4d20a7e08b0d4105548ccbbac47c7675c97acc89cbf07c622146855f1c"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 3406,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/ab_compare.py",
        "sha256": "e932c193b6f8bb309b609233f36c3bebc09c23b00bd84e1f2c555f180ee7162e"
      },
      {
        "bytes": 7056,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spectre_reconcile.py",
        "sha256": "7a1642ee9e6366b0c4c2ba6dd36cb9ff2b5b90ced9437a684910fcdf004c58ae"
      },
      {
        "bytes": 222937011,
        "files": 343,
        "kind": "tree",
        "path": "/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2",
        "sha256": "6f783527ccdae0184bcc2baaadca09158b3dc5dc653ec3e379a82af5a8fcd47b"
      },
      {
        "bytes": 2236,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/cuda135-closure-manifest.txt",
        "sha256": "aae381ef671a881fd2252321a78904227fa91940d06e6c20caeca3827ac47bad"
      },
      {
        "bytes": 1285482920,
        "files": 3425,
        "kind": "tree",
        "path": "/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425",
        "sha256": "327953ca5715c42f25fbf725579c3fdf8a75e93e562d18d0291d84994b6bbb1e"
      }
    ],
    "plan_sha256": "4d75bb56a953a36dde3f9b5b88e96362700f0a78059336914b85551a1ccfd3c6"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_fp16_32768.stderr": {
      "bytes": 13989,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_fp16_32768.stderr",
      "sha256": "2d09c47d79f337b13befb694b745e8e070fed1a72dd1e4b7c4280020aac94fd1"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_fp16_32768.stdout": {
      "bytes": 4490,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_fp16_32768.stdout",
      "sha256": "75414fe698210a133f3f8d32cb73438d411c4f9555045ebf32bd214e6f967730"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_fp16_32768.stdout.gpu.jsonl": {
      "bytes": 1599,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_fp16_32768.stdout.gpu.jsonl",
      "sha256": "e38e2780b7cace6b52494d8f7c002b5652d263c77ba40a2d74ca364d038eb364"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_32768.stderr": {
      "bytes": 13988,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_32768.stderr",
      "sha256": "71073bf3328bc60584c4ab27039724fc3db9f762a1b700a9cca4ed24f76ebc4c"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_32768.stdout": {
      "bytes": 4491,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_32768.stdout",
      "sha256": "03a6526335f8b75ef92604298a35c1f1c10c313d1df097be6b8ca2c0215a64b7"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_32768.stdout.gpu.jsonl": {
      "bytes": 1441,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_32768.stdout.gpu.jsonl",
      "sha256": "e3a1727b4cb3097638529d9cdb90112ff26186429fbd9bcb679aad577e00e4d7"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_8192.stderr": {
      "bytes": 13983,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_8192.stderr",
      "sha256": "97df5cc417c1ad5bbb5ccd50134c35f4bc61dca8a403aa995726cd939cd700f9"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_8192.stdout": {
      "bytes": 4490,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_8192.stdout",
      "sha256": "bc59a6dbc18defd058c605de092f63122330e678202313284d881a5d20668a2f"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_8192.stdout.gpu.jsonl": {
      "bytes": 1593,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/kv_nvfp4_8192.stdout.gpu.jsonl",
      "sha256": "3bf3e0f9f54109d8f63ab5216de9be03d940a5bdc2f0a6e66568527d7c428eff"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.nsys-rep": {
      "bytes": 31823905,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.nsys-rep",
      "sha256": "4cbccc38947f1653d638f02567b55f45e991866a7e3d0a07c92b243201bfa3fb"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.sqlite": {
      "bytes": 102334464,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.sqlite",
      "sha256": "2a43dc6c1515c3914fbf227847ed9ca04ec2af8cfbca9beea3a7a9f087172c81"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.stderr": {
      "bytes": 14337,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.stderr",
      "sha256": "7698c5c32dbc05aa88ba013d7de7909bac933325943bed7b57d484080d1d674b"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.stdout": {
      "bytes": 43471,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.stdout",
      "sha256": "f820e00a39f17410bb93097bb78ec2b37faf0b620e1ef23bf79a1ffff6e9996e"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.stdout.gpu.jsonl": {
      "bytes": 6944,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_A.stdout.gpu.jsonl",
      "sha256": "a0f06124a4871fafce9588d6a06de550191bf6495175678c87e7720d4f9321d2"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.nsys-rep": {
      "bytes": 31833810,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.nsys-rep",
      "sha256": "c2b62d16e81d15431c25a533ac4df8e61aa4945c2a9090e7ddf53e07cee5d61c"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.sqlite": {
      "bytes": 102354944,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.sqlite",
      "sha256": "3ea99901d92c69d92ff6597b827463dff3f946c1f00f397b6b6bcebd081f2659"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.stderr": {
      "bytes": 14337,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.stderr",
      "sha256": "ef63be4265a578dd04a21821bae2c4ce26a535473725002355f881e64f4cf608"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.stdout": {
      "bytes": 43530,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.stdout",
      "sha256": "6e6be43699e4868b23c3f313f0c94d47a6479b7ff8b039fa0b5f3ec53989b178"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.stdout.gpu.jsonl": {
      "bytes": 6936,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-05-kv-alloc-and-dispatch/nsys_dec8K_B.stdout.gpu.jsonl",
      "sha256": "ddb5919e379c005c424fc2b0e47b2a54678a2a1c5582145125678af276ab3b2b"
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
  "timestamp": "2026-12-05T02:27:48Z"
}
```

## Entry 2026-12-05T02:28:21Z (consumption)

```json
{
  "authorization_id": "54527265feeb4e65b0f8112b4a597483",
  "authorization_timestamp": "2026-12-05T02:14:41Z",
  "experiment_id": "o-07-candidate-smoke",
  "kind": "consumption",
  "plan_sha256": "15956b03a394feae976bfd01eb2870009098e4dc9e4123f58bea0c64911579dd",
  "step": "gpu:o-07-candidate-smoke",
  "timestamp": "2026-12-05T02:28:21Z"
}
```

## Entry 2026-12-05T02:29:27Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2/bin/basalt --version && /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step corr_ctrl_8K_c256 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c256.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c256.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step corr_up_8K_c256 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_up_8K_c256.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_up_8K_c256.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step corr_ctrl_8K_c1024 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c1024.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c1024.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 1024 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step corr_gw_8K_c1024 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_gw_8K_c1024.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_gw_8K_c1024.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 1024 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step nsys_up_dec8K --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step nsys_gw_pf16K_c1024 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024 -- /nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_16K.txt --max-context 16384 --kv fp16 --spec 2 --prefill 1024 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 1",
  "duration_s": 66.05,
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
        "bytes": 67279,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_16K.txt",
        "sha256": "6274965070f6e4a149507c576fc63d01dadef463585d222c92fd4bf8bbfff39d"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 3406,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/ab_compare.py",
        "sha256": "e932c193b6f8bb309b609233f36c3bebc09c23b00bd84e1f2c555f180ee7162e"
      },
      {
        "bytes": 7056,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spectre_reconcile.py",
        "sha256": "7a1642ee9e6366b0c4c2ba6dd36cb9ff2b5b90ced9437a684910fcdf004c58ae"
      },
      {
        "bytes": 225965163,
        "files": 343,
        "kind": "tree",
        "path": "/nix/store/z25giglsyc3ylz4v1rdc5f7akk3p6hmk-basalt-qwen4-ghostwire-candidate-0.6.2",
        "sha256": "479e78bc2fa081964f991494caeaa1f0114da1eea61a1162ebfa90613250eb1c"
      },
      {
        "bytes": 2255,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/ghostwire-closure-manifest.txt",
        "sha256": "da30a7d160b0a919ee4d57e3c63ba209bf1580095d3787e6ebfbe21052500696"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 1285482920,
        "files": 3425,
        "kind": "tree",
        "path": "/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425",
        "sha256": "327953ca5715c42f25fbf725579c3fdf8a75e93e562d18d0291d84994b6bbb1e"
      }
    ],
    "plan_sha256": "15956b03a394feae976bfd01eb2870009098e4dc9e4123f58bea0c64911579dd"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c1024.stderr": {
      "bytes": 14218,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c1024.stderr",
      "sha256": "49746c49ba2dd0d33258e0188bdc9498ec75eb65a90efcfbe4edc96c4830ba30"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c1024.stdout": {
      "bytes": 34793,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c1024.stdout",
      "sha256": "401ac8d454b81c2fe20a1e7c2fe6c65e8376d625bf76a626c184e6d494e2cba0"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c1024.stdout.gpu.jsonl": {
      "bytes": 1760,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c1024.stdout.gpu.jsonl",
      "sha256": "928fe8d92e8ad6556b67bc342667b635c773a85815f7aeb7dc36b554945cc18b"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c256.stderr": {
      "bytes": 14386,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c256.stderr",
      "sha256": "49cc7c4b333463487aca4e3761eaf8f92829322cd36e2fe4788a0190fbd01b8f"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c256.stdout": {
      "bytes": 34623,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c256.stdout",
      "sha256": "87752d5a875d71804b132378cf531507eef6343636f794a42d0e83757cefb0bc"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c256.stdout.gpu.jsonl": {
      "bytes": 2239,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_ctrl_8K_c256.stdout.gpu.jsonl",
      "sha256": "ccbce597507f5e1d79f7080dccb3d04ea64ce5c8157b22a8f3dcfce32e90798d"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_gw_8K_c1024.stderr": {
      "bytes": 14216,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_gw_8K_c1024.stderr",
      "sha256": "cbfadf832835800b7fbfdb881cc1229a932da6e04b9be65b386f4c28b8ebb155"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_gw_8K_c1024.stdout": {
      "bytes": 34794,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_gw_8K_c1024.stdout",
      "sha256": "937b98fe5cc6fac01649da818e43e367b86f88d798a46a2ec491b6b8e2b67061"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_gw_8K_c1024.stdout.gpu.jsonl": {
      "bytes": 1759,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_gw_8K_c1024.stdout.gpu.jsonl",
      "sha256": "0814e26773abbede7fbc5bb8756066380d8416672a100d593d88e0631a90b52f"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_up_8K_c256.stderr": {
      "bytes": 14408,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_up_8K_c256.stderr",
      "sha256": "b412362231851b0518932c091f02dd624dcde7692c18da720acf96017599e056"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_up_8K_c256.stdout": {
      "bytes": 34830,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_up_8K_c256.stdout",
      "sha256": "a174ad8235b6daa2cc569a63c0893653e56fa4581a92cd5433d482837e961ae0"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_up_8K_c256.stdout.gpu.jsonl": {
      "bytes": 2084,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/corr_up_8K_c256.stdout.gpu.jsonl",
      "sha256": "c66644ab35da85e31e641afd6340b73544e5ee31582f0fa2d21fbe3bde366b09"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.nsys-rep": {
      "bytes": 10660818,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.nsys-rep",
      "sha256": "450ddcc381abc12e8a86d3a0ed5b640a27e14b5d8778abff1066677b61ae986d"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.sqlite": {
      "bytes": 42668032,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.sqlite",
      "sha256": "f06d8e6aa3bae2a785c728e420b19a4a33aec26d919126f2ac8ec97899b3740a"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.stderr": {
      "bytes": 14002,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.stderr",
      "sha256": "932d6d24a03a5d9d30ab1f65e93cd883118509edc0fa752dc358befdb615dbed"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.stdout": {
      "bytes": 77771,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.stdout",
      "sha256": "0fb0e8e8cf388af142f7e9ceb29f6b8fae81f92701014aab47391ff4fe320534"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.stdout.gpu.jsonl": {
      "bytes": 4277,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_gw_pf16K_c1024.stdout.gpu.jsonl",
      "sha256": "15fe15ab65a5229ce4be4ad83bb34075c42507f422deef349e260092b93f6b56"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.nsys-rep": {
      "bytes": 30575226,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.nsys-rep",
      "sha256": "c6b301307b04fa2409f135f1ff3a4e9011064269f2836647e8ad15ac0e2f540f"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.sqlite": {
      "bytes": 98471936,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.sqlite",
      "sha256": "4d67060cea29a3bdc8d9beedebf514f8b1b984e5697e81063b9e65b5e32a16ac"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.stderr": {
      "bytes": 14359,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.stderr",
      "sha256": "ae4ec87f94a7e45e1c7781c93ce56b076713081334f26af5b61ed0aef8e93ded"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.stdout": {
      "bytes": 43687,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.stdout",
      "sha256": "cd6c3c97a4f5398201f0f8ebc6ccfcbcfd7eb4aa9a44b07f6607f6fbf9ce977d"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.stdout.gpu.jsonl": {
      "bytes": 6793,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-07-candidate-smoke/nsys_up_dec8K.stdout.gpu.jsonl",
      "sha256": "3f2353caecff431068b1601b27873fec9e5465f2e7c597f209c2fe348b412b47"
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
  "timestamp": "2026-12-05T02:29:27Z"
}
```

## Entry 2026-12-05T02:29:57Z (consumption)

```json
{
  "authorization_id": "50daa43b77ea422ab42bbd8a1beb3d6f",
  "authorization_timestamp": "2026-12-05T02:14:41Z",
  "experiment_id": "o-08-prefill-qualification",
  "kind": "consumption",
  "plan_sha256": "d2149296ab85cd51f5b80ab85893c1253a22b6b9d4bed5b783ac9d7af85d9083",
  "step": "gpu:o-08-prefill-qualification",
  "timestamp": "2026-12-05T02:29:57Z"
}
```

## Entry 2026-12-05T02:30:35Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pq_reasoning_8K_c256 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c256.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c256.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/reasoning_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pq_reasoning_8K_c1024 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c1024.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c1024.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/reasoning_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 1024 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pq_reasoning_8K_c4096 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c4096.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c4096.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/reasoning_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 4096 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pq_tool_call_8K_c256 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c256.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c256.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/tool_call_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step pq_tool_call_8K_c4096 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c4096.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c4096.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/tool_call_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 4096 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 32 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step kv_nvfp4_65536 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/co-w1-r1/home --mkdir /var/lib/foxfire/runs/co-w1-r1/tmp --mkdir /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification --stdout-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/kv_nvfp4_65536.stdout --stderr-file /var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/kv_nvfp4_65536.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_1K.txt --max-context 65536 --kv nvfp4 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 1",
  "duration_s": 38.01,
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
        "bytes": 3172,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_1K.txt",
        "sha256": "aa5a7d4d20a7e08b0d4105548ccbbac47c7675c97acc89cbf07c622146855f1c"
      },
      {
        "bytes": 31234,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/reasoning_8K.txt",
        "sha256": "9bbb07ef3692ddfd7da861010a2cb261da63b4da1f436a6165da253afae2ab74"
      },
      {
        "bytes": 33855,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/tool_call_8K.txt",
        "sha256": "52e7c0d4096e27563a61c745b47f3e330400a910113727449c65b42e39e7ce87"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 10699,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "c0bafaffffed1be5c690495ff95f49759b2a57d3c1d9f77069788dae6c5bc243"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 3406,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/ab_compare.py",
        "sha256": "e932c193b6f8bb309b609233f36c3bebc09c23b00bd84e1f2c555f180ee7162e"
      },
      {
        "bytes": 7056,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spectre_reconcile.py",
        "sha256": "7a1642ee9e6366b0c4c2ba6dd36cb9ff2b5b90ced9437a684910fcdf004c58ae"
      }
    ],
    "plan_sha256": "d2149296ab85cd51f5b80ab85893c1253a22b6b9d4bed5b783ac9d7af85d9083"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/kv_nvfp4_65536.stderr": {
      "bytes": 13987,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/kv_nvfp4_65536.stderr",
      "sha256": "d273736247b4a175147894fc54f904de2ab7a7411d7d3b11dfd0d60bbec2e466"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/kv_nvfp4_65536.stdout": {
      "bytes": 4491,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/kv_nvfp4_65536.stdout",
      "sha256": "16bea56a7ce31d528853a6f069559892088f4d4af2c02e949a0679eb3b082250"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/kv_nvfp4_65536.stdout.gpu.jsonl": {
      "bytes": 1440,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/kv_nvfp4_65536.stdout.gpu.jsonl",
      "sha256": "dbd87514b1f0e9f02fa51e331529d19a5445e41be067012cdc3d4981255b504d"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c1024.stderr": {
      "bytes": 14103,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c1024.stderr",
      "sha256": "805ca7cf314e74aa08615bac01f03252ba9da55057facc62ca3d95df367dd536"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c1024.stdout": {
      "bytes": 33301,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c1024.stdout",
      "sha256": "c3df9ff655bce269fcc4738b3561d5c2cb02607692c63ba7454660a555750d48"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c1024.stdout.gpu.jsonl": {
      "bytes": 1765,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c1024.stdout.gpu.jsonl",
      "sha256": "589c2a4fe3103604ce4f6a3850096bd88eb35b802953ac5b796c6a075ad9f3a8"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c256.stderr": {
      "bytes": 14105,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c256.stderr",
      "sha256": "a9eafbda765909076f665f8769ed6227a9077cb60d13292f5612ae55d350f118"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c256.stdout": {
      "bytes": 33307,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c256.stdout",
      "sha256": "cd73b37eb62474ed0fe7ff35c147853b70c66037faba4bb4425652e590a1ca47"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c256.stdout.gpu.jsonl": {
      "bytes": 2081,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c256.stdout.gpu.jsonl",
      "sha256": "3e8eb9c0a01a21e41887e9ff9aea4fffde170e393e998a3506290cb0ca69b3ba"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c4096.stderr": {
      "bytes": 14102,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c4096.stderr",
      "sha256": "84b3ee7ed95561dfb69b9631f435a47c6d204f1fc47e3992edd31bcebce00868"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c4096.stdout": {
      "bytes": 33303,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c4096.stdout",
      "sha256": "6899c09178f1f424a39b4302d1d7d9d2545254fd6b848ef577d711aa8471efae"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c4096.stdout.gpu.jsonl": {
      "bytes": 1601,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_reasoning_8K_c4096.stdout.gpu.jsonl",
      "sha256": "b2deaa73fc428b0bc80438aca5d78a3535c5bbf6f97decf581132ead03f97dfb"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c256.stderr": {
      "bytes": 14218,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c256.stderr",
      "sha256": "236edea8d7c808aadb3f2100333dbe722c5c5d7d9a593ece40ce28a0438b092b"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c256.stdout": {
      "bytes": 35914,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c256.stdout",
      "sha256": "483c1f344d91a754042a8cf4f76c7c9a6c7ab4197331fab48e1cc4849609ff27"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c256.stdout.gpu.jsonl": {
      "bytes": 2086,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c256.stdout.gpu.jsonl",
      "sha256": "14cbea501f3a1cdfb25df4a6eaa02a2f4ff7c1527111c25a97dd8b266e85402b"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c4096.stderr": {
      "bytes": 14216,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c4096.stderr",
      "sha256": "d3ddb715c8b8ba8cc604c894c404f040797191594ef2779a308cca8bb6027e57"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c4096.stdout": {
      "bytes": 35915,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c4096.stdout",
      "sha256": "0681bc84e8d0621853d5c47eec933c82b31876f844ca7b505c6e82118c0fea86"
    },
    "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c4096.stdout.gpu.jsonl": {
      "bytes": 1765,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/co-w1-r1/o-08-prefill-qualification/pq_tool_call_8K_c4096.stdout.gpu.jsonl",
      "sha256": "c1604bfb0ee2ed2937eeb948fe453d976733d8fe21009acf85e7736c3ce2425c"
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
  "timestamp": "2026-12-05T02:30:35Z"
}
```

## Entry 2026-12-05T16:00:34Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "4f9610d3d9f749edae40a1c9cebec75d",
  "experiment_id": "q-01-upstream-correctness",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign Q windows 1 and 2; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=9e914dc9e205dae08fda9ea35181b56532938c842c1668c50e2a4b244f0d8b1d archive=dd72b4c3150bd37cacbc41985d4c11979b8dc3156885caaf7c6c1b526b0fdb66 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/3c730a72",
  "plan_sha256": "1dadc92917b0327ed6b1585d322e30abf939f713c719bc5d3f763f51fd4dde9d",
  "single_use": true,
  "step": "gpu:q-01-upstream-correctness",
  "timestamp": "2026-12-05T16:00:34Z"
}
```

## Entry 2026-12-05T16:00:34Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "5c25043470bd4369818e32c6c6b6e99b",
  "experiment_id": "q-02-dflash2",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign Q windows 1 and 2; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=9e914dc9e205dae08fda9ea35181b56532938c842c1668c50e2a4b244f0d8b1d archive=dd72b4c3150bd37cacbc41985d4c11979b8dc3156885caaf7c6c1b526b0fdb66 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/3c730a72",
  "plan_sha256": "b394d0156820843dd9cda43e07dcb1e314655edeeda6e485646703b5fadbae5e",
  "single_use": true,
  "step": "gpu:q-02-dflash2",
  "timestamp": "2026-12-05T16:00:34Z"
}
```

## Entry 2026-12-05T16:00:34Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "aa1a64b540a14247b8bcd270703f0a5e",
  "experiment_id": "q-03-longctx-speculation-8k",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign Q windows 1 and 2; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=9e914dc9e205dae08fda9ea35181b56532938c842c1668c50e2a4b244f0d8b1d archive=dd72b4c3150bd37cacbc41985d4c11979b8dc3156885caaf7c6c1b526b0fdb66 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/3c730a72",
  "plan_sha256": "829558e8c31487d5afc0bd99a56e09969c73fc8c9fae11d6b97bcab0db4fe2bd",
  "single_use": true,
  "step": "gpu:q-03-longctx-speculation-8k",
  "timestamp": "2026-12-05T16:00:34Z"
}
```

## Entry 2026-12-05T16:00:34Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "d70391e479514d6b8f4f4b6512b4c4dd",
  "experiment_id": "q-04-multisequence-state-cache",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign Q windows 1 and 2; entered by the agent on the owner's explicit instruction (2026-12-04); manifest=9e914dc9e205dae08fda9ea35181b56532938c842c1668c50e2a4b244f0d8b1d archive=dd72b4c3150bd37cacbc41985d4c11979b8dc3156885caaf7c6c1b526b0fdb66 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/3c730a72",
  "plan_sha256": "d33b7a0e723cc68a40f93b1008e73db7edd544fbe0ba768deb919fae269f294c",
  "single_use": true,
  "step": "gpu:q-04-multisequence-state-cache",
  "timestamp": "2026-12-05T16:00:34Z"
}
```

## Entry 2026-12-05T16:02:44Z (consumption)

```json
{
  "authorization_id": "4f9610d3d9f749edae40a1c9cebec75d",
  "authorization_timestamp": "2026-12-05T16:00:34Z",
  "experiment_id": "q-01-upstream-correctness",
  "kind": "consumption",
  "plan_sha256": "1dadc92917b0327ed6b1585d322e30abf939f713c719bc5d3f763f51fd4dde9d",
  "step": "gpu:q-01-upstream-correctness",
  "timestamp": "2026-12-05T16:02:44Z"
}
```

## Entry 2026-12-05T16:02:46Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step gen-up-c256-s0 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/gen-up-c256-s0 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s0.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s0.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 0 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step gen-up-c256-s2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/gen-up-c256-s2 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s2.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-a-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/tf-a-c256-t1 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-a-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-a-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq-w1-r1/tf-a-c256-t1 --timeout 80 -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq-w1-r1/tf-a-c256-t1/tf-a-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-up-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/tf-up-c256-t1 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq-w1-r1/tf-up-c256-t1 --timeout 80 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq-w1-r1/tf-up-c256-t1/tf-up-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-up-c256-t4 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/tf-up-c256-t4 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t4.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t4.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=4 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq-w1-r1/tf-up-c256-t4 --timeout 80 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq-w1-r1/tf-up-c256-t4/tf-up-c256-t4.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-updiag-nohc-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nohc-c256-t1 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohc-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohc-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nohc-c256-t1 --timeout 80 -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nohc-c256-t1/tf-updiag-nohc-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-updiag-nomid-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nomid-c256-t1 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nomid-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nomid-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nomid-c256-t1 --timeout 80 -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nomid-c256-t1/tf-updiag-nomid-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-updiag-nohcmid-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nohcmid-c256-t1 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohcmid-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohcmid-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nohcmid-c256-t1 --timeout 80 -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq-w1-r1/tf-updiag-nohcmid-c256-t1/tf-updiag-nohcmid-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step gen-updiag-unset-c256-s2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/gen-updiag-unset-c256-s2 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-updiag-unset-c256-s2.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-updiag-unset-c256-s2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 128",
  "duration_s": 2.36,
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
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 33292,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt",
        "sha256": "d93155b90e78fb6d0adf43ad453ee0f7ebe65389ff67524ae109c1236dd24c1e"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 14619,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "5b40cb08aa48429dfc0efb456bd83688f8db7690200e47202cb0ed8e7c46f050"
      },
      {
        "bytes": 3465,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "ff8f2c92c388614a2e0b1796824cae2b6bc27c6654a7912e0296dc0e960ccedc"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 247339012,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2",
        "sha256": "e0545006c961099c014b5ec1211207cc92333390530cff3d94ef8ecf912f69db"
      },
      {
        "bytes": 2249,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-diag-closure-manifest.txt",
        "sha256": "061e861f3044302c47b1a11926633a5768b6e6c6d399f7b130d6b22fc85cd48a"
      }
    ],
    "plan_sha256": "1dadc92917b0327ed6b1585d322e30abf939f713c719bc5d3f763f51fd4dde9d"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s0.stderr": {
      "bytes": 659,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s0.stderr",
      "sha256": "89964c7149b771e1dc0aa6d0ec798a22b552d9164c53d1a1bfc5e8870c773120"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s0.stdout": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s0.stdout",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s0.stdout.gpu.jsonl": {
      "bytes": 314,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s0.stdout.gpu.jsonl",
      "sha256": "be74761f78ecdc6732e567a7be6a804c7aa0d39a91c58c7eecbe196e5bca15ba"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s2.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s2.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s2.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s2.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s2.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-up-c256-s2.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-updiag-unset-c256-s2.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-updiag-unset-c256-s2.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-updiag-unset-c256-s2.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-updiag-unset-c256-s2.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-updiag-unset-c256-s2.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/gen-updiag-unset-c256-s2.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-a-c256-t1.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-a-c256-t1.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-a-c256-t1.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-a-c256-t1.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-a-c256-t1.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-a-c256-t1.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t1.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t1.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t1.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t1.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t1.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t1.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t4.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t4.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t4.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t4.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t4.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-up-c256-t4.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohc-c256-t1.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohc-c256-t1.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohc-c256-t1.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohc-c256-t1.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohc-c256-t1.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohc-c256-t1.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohcmid-c256-t1.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohcmid-c256-t1.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohcmid-c256-t1.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohcmid-c256-t1.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohcmid-c256-t1.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nohcmid-c256-t1.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nomid-c256-t1.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nomid-c256-t1.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nomid-c256-t1.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nomid-c256-t1.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nomid-c256-t1.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-01-upstream-correctness/tf-updiag-nomid-c256-t1.stdout.gpu.jsonl"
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
  "timestamp": "2026-12-05T16:02:46Z"
}
```

## Entry 2026-12-05T16:03:47Z (consumption)

```json
{
  "authorization_id": "5c25043470bd4369818e32c6c6b6e99b",
  "authorization_timestamp": "2026-12-05T16:00:34Z",
  "experiment_id": "q-02-dflash2",
  "kind": "consumption",
  "plan_sha256": "b394d0156820843dd9cda43e07dcb1e314655edeeda6e485646703b5fadbae5e",
  "step": "gpu:q-02-dflash2",
  "timestamp": "2026-12-05T16:03:47Z"
}
```

## Entry 2026-12-05T16:04:17Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-tf-up-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/df2-tf-up-c256-t1 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2 --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq-w1-r1/df2-tf-up-c256-t1 --timeout 80 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq-w1-r1/df2-tf-up-c256-t1/df2-tf-up-c256-t1.ppl.tsv --drafter mtp && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-tf-up-c256-t8 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/df2-tf-up-c256-t8 --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2 --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t8.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t8.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=8 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq-w1-r1/df2-tf-up-c256-t8 --timeout 80 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq-w1-r1/df2-tf-up-c256-t8/df2-tf-up-c256-t8.ppl.tsv --drafter dflash2 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0d-s0-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/df2-r0d-s0-coding8K-up --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2 --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-s0-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-s0-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 0 --drafter mtp --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0d-mtp2-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/df2-r0d-mtp2-coding8K-up --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2 --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-mtp2-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-mtp2-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --drafter mtp --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --draft-log /var/lib/foxfire/runs/cq-w1-r1/df2-r0d-mtp2-coding8K-up/df2-r0d-mtp2-coding8K-up.draft.log --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0d-d8-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/df2-r0d-d8-coding8K-up --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2 --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 8 --drafter dflash2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --draft-log /var/lib/foxfire/runs/cq-w1-r1/df2-r0d-d8-coding8K-up/df2-r0d-d8-coding8K-up.draft.log --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0d-d8w4-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/df2-r0d-d8w4-coding8K-up --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2 --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8w4-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8w4-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 8 --drafter dflash2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --dflash2-weights nvfp4 --stats --draft-log /var/lib/foxfire/runs/cq-w1-r1/df2-r0d-d8w4-coding8K-up/df2-r0d-d8w4-coding8K-up.draft.log --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0-mtp2-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq-w1-r1/home --mkdir /var/lib/foxfire/runs/cq-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq-w1-r1/df2-r0-mtp2-coding8K-up --mkdir /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2 --stdout-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0-mtp2-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0-mtp2-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --drafter mtp --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --draft-log /var/lib/foxfire/runs/cq-w1-r1/df2-r0-mtp2-coding8K-up/df2-r0-mtp2-coding8K-up.draft.log --max-new 256",
  "duration_s": 30.36,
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
        "bytes": 33292,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt",
        "sha256": "d93155b90e78fb6d0adf43ad453ee0f7ebe65389ff67524ae109c1236dd24c1e"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 14619,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "5b40cb08aa48429dfc0efb456bd83688f8db7690200e47202cb0ed8e7c46f050"
      },
      {
        "bytes": 3465,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "ff8f2c92c388614a2e0b1796824cae2b6bc27c6654a7912e0296dc0e960ccedc"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 45241546237,
        "kind": "file",
        "path": "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt",
        "sha256": "7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141"
      }
    ],
    "plan_sha256": "b394d0156820843dd9cda43e07dcb1e314655edeeda6e485646703b5fadbae5e"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0-mtp2-coding8K-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0-mtp2-coding8K-up.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0-mtp2-coding8K-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0-mtp2-coding8K-up.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0-mtp2-coding8K-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0-mtp2-coding8K-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8-coding8K-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8-coding8K-up.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8-coding8K-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8-coding8K-up.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8-coding8K-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8-coding8K-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8w4-coding8K-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8w4-coding8K-up.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8w4-coding8K-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8w4-coding8K-up.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8w4-coding8K-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-d8w4-coding8K-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-mtp2-coding8K-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-mtp2-coding8K-up.stderr"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-mtp2-coding8K-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-mtp2-coding8K-up.stdout"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-mtp2-coding8K-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-mtp2-coding8K-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-s0-coding8K-up.stderr": {
      "bytes": 667,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-s0-coding8K-up.stderr",
      "sha256": "989d4806b279abeddb402118d79d6911760617b77a4e5a2299b07c6cf843f46a"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-s0-coding8K-up.stdout": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-s0-coding8K-up.stdout",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-s0-coding8K-up.stdout.gpu.jsonl": {
      "bytes": 317,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-r0d-s0-coding8K-up.stdout.gpu.jsonl",
      "sha256": "7983d9800fa5980fab5353e33d56078039a8913ba65eebe30df0399e495380d5"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t1.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t1.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t1.stdout": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t1.stdout",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t1.stdout.gpu.jsonl": {
      "bytes": 3994,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t1.stdout.gpu.jsonl",
      "sha256": "e5b88043dd3fa52e88a96331af2eb262fd752ddd35c0d9b87c9bf1a8c96b70c8"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t8.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t8.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t8.stdout": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t8.stdout",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t8.stdout.gpu.jsonl": {
      "bytes": 4154,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq-w1-r1/q-02-dflash2/df2-tf-up-c256-t8.stdout.gpu.jsonl",
      "sha256": "e39ae2791d0cef0a06e78831e36237867e00512b0d0f9673d2cc1b0e4877a63d"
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
  "timestamp": "2026-12-05T16:04:17Z"
}
```

## Entry 2026-12-05T16:58:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "016121723b8d4430af435aed871bd2e7",
  "experiment_id": "q-01-upstream-correctness-v2",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign Q v2 windows 1 and 2; entered by the agent on the owner's explicit instruction (2026-12-05); manifest=ac6c812e064bddd7ea6c4a20122aca8e61f73ca4771e592f6f527b38c437bac6 archive=9a2fb47360abadaf82bf6353f13be1914deaa2d598b1b7210eecc492f5be896b controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/3c730a72",
  "plan_sha256": "a09f65a1a4edfe5a76fb84b48df556e6fc41851280f469e0771bad5a513a3e96",
  "single_use": true,
  "step": "gpu:q-01-upstream-correctness-v2",
  "timestamp": "2026-12-05T16:58:41Z"
}
```

## Entry 2026-12-05T16:58:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "6b3073f623614ab2959c6748bb46f09e",
  "experiment_id": "q-02-dflash2-v2",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign Q v2 windows 1 and 2; entered by the agent on the owner's explicit instruction (2026-12-05); manifest=ac6c812e064bddd7ea6c4a20122aca8e61f73ca4771e592f6f527b38c437bac6 archive=9a2fb47360abadaf82bf6353f13be1914deaa2d598b1b7210eecc492f5be896b controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/3c730a72",
  "plan_sha256": "1f511599d77b669a89860c098c612b2d3a6471d73b666f5dbaa5dbf6dda21a8a",
  "single_use": true,
  "step": "gpu:q-02-dflash2-v2",
  "timestamp": "2026-12-05T16:58:41Z"
}
```

## Entry 2026-12-05T16:58:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "57f82652eef4454592ae0cc59bce90a9",
  "experiment_id": "q-03-longctx-speculation-8k-v2",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign Q v2 windows 1 and 2; entered by the agent on the owner's explicit instruction (2026-12-05); manifest=ac6c812e064bddd7ea6c4a20122aca8e61f73ca4771e592f6f527b38c437bac6 archive=9a2fb47360abadaf82bf6353f13be1914deaa2d598b1b7210eecc492f5be896b controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/3c730a72",
  "plan_sha256": "aad33b371ab13c82b7f0b95f6390134511c04b2840d6ab7906e68302cc0f4325",
  "single_use": true,
  "step": "gpu:q-03-longctx-speculation-8k-v2",
  "timestamp": "2026-12-05T16:58:41Z"
}
```

## Entry 2026-12-05T16:58:41Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "6c0450e208a248b7a080d84fb655004d",
  "experiment_id": "q-04-multisequence-state-cache-v2",
  "kind": "authorization",
  "note": "OVERDRIVE Campaign Q v2 windows 1 and 2; entered by the agent on the owner's explicit instruction (2026-12-05); manifest=ac6c812e064bddd7ea6c4a20122aca8e61f73ca4771e592f6f527b38c437bac6 archive=9a2fb47360abadaf82bf6353f13be1914deaa2d598b1b7210eecc492f5be896b controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/3c730a72",
  "plan_sha256": "fdb0236fa29b5c96dbae37968d25bc74fd9d84181d25d1d6ea2b109258e45394",
  "single_use": true,
  "step": "gpu:q-04-multisequence-state-cache-v2",
  "timestamp": "2026-12-05T16:58:41Z"
}
```

## Entry 2026-12-05T17:00:35Z (consumption)

```json
{
  "authorization_id": "016121723b8d4430af435aed871bd2e7",
  "authorization_timestamp": "2026-12-05T16:58:41Z",
  "experiment_id": "q-01-upstream-correctness-v2",
  "kind": "consumption",
  "plan_sha256": "a09f65a1a4edfe5a76fb84b48df556e6fc41851280f469e0771bad5a513a3e96",
  "step": "gpu:q-01-upstream-correctness-v2",
  "timestamp": "2026-12-05T17:00:35Z"
}
```

## Entry 2026-12-05T17:02:57Z (run)

```json
{
  "command": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --version && /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step gen-up-c256-s0 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/gen-up-c256-s0 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s0.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s0.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 128 temperature=0 --ids-file results/wildfire/ids/coding_8K.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/gen-up-c256-s0 --timeout 178 --require-done --require-ids 128 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --spec 0 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step gen-up-c256-s2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/gen-up-c256-s2 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s2.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 128 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-a-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tf-a-c256-t1 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-a-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-a-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/tf-a-c256-t1 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cq2-w1-r1/tf-a-c256-t1/tf-a-c256-t1.ppl.tsv -- /nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq2-w1-r1/tf-a-c256-t1/tf-a-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-up-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tf-up-c256-t1 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/tf-up-c256-t1 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cq2-w1-r1/tf-up-c256-t1/tf-up-c256-t1.ppl.tsv -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq2-w1-r1/tf-up-c256-t1/tf-up-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-up-c256-t4 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tf-up-c256-t4 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t4.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t4.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=4 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/tf-up-c256-t4 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cq2-w1-r1/tf-up-c256-t4/tf-up-c256-t4.ppl.tsv -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq2-w1-r1/tf-up-c256-t4/tf-up-c256-t4.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-updiag-nohc-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nohc-c256-t1 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohc-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohc-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nohc-c256-t1 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nohc-c256-t1/tf-updiag-nohc-c256-t1.ppl.tsv -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nohc-c256-t1/tf-updiag-nohc-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-updiag-nomid-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nomid-c256-t1 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nomid-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nomid-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nomid-c256-t1 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nomid-c256-t1/tf-updiag-nomid-c256-t1.ppl.tsv -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nomid-c256-t1/tf-updiag-nomid-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step tf-updiag-nohcmid-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nohcmid-c256-t1 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohcmid-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohcmid-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nohcmid-c256-t1 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nohcmid-c256-t1/tf-updiag-nohcmid-c256-t1.ppl.tsv -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq2-w1-r1/tf-updiag-nohcmid-c256-t1/tf-updiag-nohcmid-c256-t1.ppl.tsv && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step gen-updiag-unset-c256-s2 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/gen-updiag-unset-c256-s2 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-updiag-unset-c256-s2.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-updiag-unset-c256-s2.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --max-new 128",
  "duration_s": 142.4,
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
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 33292,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt",
        "sha256": "d93155b90e78fb6d0adf43ad453ee0f7ebe65389ff67524ae109c1236dd24c1e"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 14619,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "5b40cb08aa48429dfc0efb456bd83688f8db7690200e47202cb0ed8e7c46f050"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 247339012,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2",
        "sha256": "e0545006c961099c014b5ec1211207cc92333390530cff3d94ef8ecf912f69db"
      },
      {
        "bytes": 2249,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-diag-closure-manifest.txt",
        "sha256": "061e861f3044302c47b1a11926633a5768b6e6c6d399f7b130d6b22fc85cd48a"
      }
    ],
    "plan_sha256": "a09f65a1a4edfe5a76fb84b48df556e6fc41851280f469e0771bad5a513a3e96"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s0.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s0.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s0.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s0.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s0.stdout.gpu.jsonl": {
      "bytes": 8176,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s0.stdout.gpu.jsonl",
      "sha256": "a78f73aecfdf265a432e0d97257e4a9635bec2c922ebe143ed402c40e34e9bbf"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s2.stderr": {
      "bytes": 14408,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s2.stderr",
      "sha256": "e8ac023fffdfd617d4da3c6014d1332cd144de99b7c2fa6616525c1845d94d18"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s2.stdout": {
      "bytes": 34830,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s2.stdout",
      "sha256": "cc09db2cfe71d704bf5aac4b0eb0ee50fdc7af550803cf345d71ad843a474fc7"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s2.stdout.gpu.jsonl": {
      "bytes": 2408,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-up-c256-s2.stdout.gpu.jsonl",
      "sha256": "ba2527866316ef6cc4bcff5fc68b6b01f0866d8afee8a6942a616b8a5d3390eb"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-updiag-unset-c256-s2.stderr": {
      "bytes": 14408,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-updiag-unset-c256-s2.stderr",
      "sha256": "57194df26efae1b147412ed89130b334e2d78e3ba3970920f754f004041b9bd2"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-updiag-unset-c256-s2.stdout": {
      "bytes": 34830,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-updiag-unset-c256-s2.stdout",
      "sha256": "547cacd6edffd559e7ad9666afd4296ed422af34b1a7da381e15029785f4333f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-updiag-unset-c256-s2.stdout.gpu.jsonl": {
      "bytes": 2247,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/gen-updiag-unset-c256-s2.stdout.gpu.jsonl",
      "sha256": "5601c6fb09f356ebb99b58e27a09517f37c07bf475c38a3abbac84653bf0b4fb"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-a-c256-t1.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-a-c256-t1.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-a-c256-t1.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-a-c256-t1.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-a-c256-t1.stdout.gpu.jsonl": {
      "bytes": 4334,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-a-c256-t1.stdout.gpu.jsonl",
      "sha256": "40afd5c9fa6fe07615ab6bb6c88e48e3205b02f32697439c750e434db0a8482a"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t1.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t1.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t1.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t1.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t1.stdout.gpu.jsonl": {
      "bytes": 4653,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t1.stdout.gpu.jsonl",
      "sha256": "20a75e947a6223f01c2658a3b68b4d5ddeb5ef27ec6e52a7466ae83c1b5236f1"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t4.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t4.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t4.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t4.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t4.stdout.gpu.jsonl": {
      "bytes": 4653,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-up-c256-t4.stdout.gpu.jsonl",
      "sha256": "3133aea021d5c0ba5e1d2c6d9392050812d51670ecae87fb197d4a96328ca290"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohc-c256-t1.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohc-c256-t1.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohc-c256-t1.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohc-c256-t1.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohc-c256-t1.stdout.gpu.jsonl": {
      "bytes": 4647,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohc-c256-t1.stdout.gpu.jsonl",
      "sha256": "b652e04530f624221e60cc839e384da7df3c9bcc45b59053e7add58130566152"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohcmid-c256-t1.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohcmid-c256-t1.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohcmid-c256-t1.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohcmid-c256-t1.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohcmid-c256-t1.stdout.gpu.jsonl": {
      "bytes": 4647,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nohcmid-c256-t1.stdout.gpu.jsonl",
      "sha256": "efe4532b9eb9004e4c47502f35a4173f446de01c775cbed42ca68b87a86b2914"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nomid-c256-t1.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nomid-c256-t1.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nomid-c256-t1.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nomid-c256-t1.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nomid-c256-t1.stdout.gpu.jsonl": {
      "bytes": 4649,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-01-upstream-correctness-v2/tf-updiag-nomid-c256-t1.stdout.gpu.jsonl",
      "sha256": "2cfdee1969496cb7ecafcad66bab17982b167969211535676d61160448bacaad"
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
  "timestamp": "2026-12-05T17:02:57Z"
}
```

## Entry 2026-12-05T17:03:54Z (consumption)

```json
{
  "authorization_id": "6b3073f623614ab2959c6748bb46f09e",
  "authorization_timestamp": "2026-12-05T16:58:41Z",
  "experiment_id": "q-02-dflash2-v2",
  "kind": "consumption",
  "plan_sha256": "1f511599d77b669a89860c098c612b2d3a6471d73b666f5dbaa5dbf6dda21a8a",
  "step": "gpu:q-02-dflash2-v2",
  "timestamp": "2026-12-05T17:03:54Z"
}
```

## Entry 2026-12-05T17:05:24Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-tf-up-c256-t1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/df2-tf-up-c256-t1 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t1.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=1 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/df2-tf-up-c256-t1 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cq2-w1-r1/df2-tf-up-c256-t1/df2-tf-up-c256-t1.ppl.tsv -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq2-w1-r1/df2-tf-up-c256-t1/df2-tf-up-c256-t1.ppl.tsv --drafter mtp && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-tf-up-c256-t8 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/df2-tf-up-c256-t8 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t8.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t8.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7662 score_top=256 ppl_t=8 --ids-file results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/df2-tf-up-c256-t8 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cq2-w1-r1/df2-tf-up-c256-t8/df2-tf-up-c256-t8.ppl.tsv -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cq2-w1-r1/df2-tf-up-c256-t8/df2-tf-up-c256-t8.ppl.tsv --drafter dflash2 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0d-s0-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/df2-r0d-s0-coding8K-up --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-s0-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-s0-coding8K-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 256 temperature=0 --ids-file results/wildfire/ids/coding_8K.txt --out-dir /var/lib/foxfire/runs/cq2-w1-r1/df2-r0d-s0-coding8K-up --timeout 100 --require-done --require-ids 256 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --max-context 8192 --kv fp16 --spec 0 --drafter mtp --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0d-mtp2-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/df2-r0d-mtp2-coding8K-up --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-mtp2-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-mtp2-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --drafter mtp --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --draft-log /var/lib/foxfire/runs/cq2-w1-r1/df2-r0d-mtp2-coding8K-up/df2-r0d-mtp2-coding8K-up.draft.log --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0d-d8-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/df2-r0d-d8-coding8K-up --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 8 --drafter dflash2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --draft-log /var/lib/foxfire/runs/cq2-w1-r1/df2-r0d-d8-coding8K-up/df2-r0d-d8-coding8K-up.draft.log --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0d-d8w4-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/df2-r0d-d8w4-coding8K-up --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8w4-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8w4-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 8 --drafter dflash2 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --dflash2-weights nvfp4 --stats --draft-log /var/lib/foxfire/runs/cq2-w1-r1/df2-r0d-d8w4-coding8K-up/df2-r0d-d8w4-coding8K-up.draft.log --max-new 256 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step df2-r0-mtp2-coding8K-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w1-r1/home --mkdir /var/lib/foxfire/runs/cq2-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w1-r1/df2-r0-mtp2-coding8K-up --mkdir /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2 --stdout-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0-mtp2-coding8K-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0-mtp2-coding8K-up.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/ids/coding_8K.txt --max-context 8192 --kv fp16 --spec 2 --drafter mtp --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --stats --draft-log /var/lib/foxfire/runs/cq2-w1-r1/df2-r0-mtp2-coding8K-up/df2-r0-mtp2-coding8K-up.draft.log --max-new 256",
  "duration_s": 90.05,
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
        "bytes": 33292,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/overdrive2/forced_ctrl_8K_c256_128.txt",
        "sha256": "d93155b90e78fb6d0adf43ad453ee0f7ebe65389ff67524ae109c1236dd24c1e"
      },
      {
        "bytes": 32719,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/ids/coding_8K.txt",
        "sha256": "122be2195df3c4b3179a03dddc3102e8edd92d0d8e65541d1334bf0e79229eea"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 14619,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "5b40cb08aa48429dfc0efb456bd83688f8db7690200e47202cb0ed8e7c46f050"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 45241546237,
        "kind": "file",
        "path": "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt",
        "sha256": "7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141"
      }
    ],
    "plan_sha256": "1f511599d77b669a89860c098c612b2d3a6471d73b666f5dbaa5dbf6dda21a8a"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0-mtp2-coding8K-up.stderr": {
      "bytes": 14463,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0-mtp2-coding8K-up.stderr",
      "sha256": "e7fb382ba0823ffb3ad1a133efe5d2f24fcc72b6cb3cccbc635ef76112a2736a"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0-mtp2-coding8K-up.stdout": {
      "bytes": 36018,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0-mtp2-coding8K-up.stdout",
      "sha256": "a1791b69a20d5f040266b60d5dc90051b4eb1cde2f37488f648d262906d8e787"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0-mtp2-coding8K-up.stdout.gpu.jsonl": {
      "bytes": 2570,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0-mtp2-coding8K-up.stdout.gpu.jsonl",
      "sha256": "0623fe5a7e63b625256cf47836121692dedde2188676b34788a8281cae04fd04"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8-coding8K-up.stderr": {
      "bytes": 14477,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8-coding8K-up.stderr",
      "sha256": "c79e92f3a81febebff20b72eb7af99c3a68a6c29ce4702488930a9df220a7ebb"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8-coding8K-up.stdout": {
      "bytes": 35957,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8-coding8K-up.stdout",
      "sha256": "a43dafb5bc4902d31b91a42d342b4cf7637a5af58256205186b6d043baa1b9f8"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8-coding8K-up.stdout.gpu.jsonl": {
      "bytes": 3046,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8-coding8K-up.stdout.gpu.jsonl",
      "sha256": "3730cfe50a18d0578d5f83df9ba54aab5c4a47826a6a07cc0425124a030d2aa1"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8w4-coding8K-up.stderr": {
      "bytes": 14477,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8w4-coding8K-up.stderr",
      "sha256": "78abe055b0edfc07b5c925a5cc10111845d726c2dbff868bc28c155f07569305"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8w4-coding8K-up.stdout": {
      "bytes": 35957,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8w4-coding8K-up.stdout",
      "sha256": "e6ae1790338a2248a22f851a96339dfc83902af95bdb4061417b45f084af5c91"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8w4-coding8K-up.stdout.gpu.jsonl": {
      "bytes": 3052,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-d8w4-coding8K-up.stdout.gpu.jsonl",
      "sha256": "37ec523b710be0fa682b5dbd67d616bbd73d71ec62f404412aa93fc87cfd52bf"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-mtp2-coding8K-up.stderr": {
      "bytes": 14487,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-mtp2-coding8K-up.stderr",
      "sha256": "acfcdc031a1e24ca322c02d8ae79f63ac7742a32769f8193810723e3e0728e5f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-mtp2-coding8K-up.stdout": {
      "bytes": 36018,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-mtp2-coding8K-up.stdout",
      "sha256": "48e4d050db55044351bdbabf52833bcb67ef5c806828e03f43ab6753d3423b86"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-mtp2-coding8K-up.stdout.gpu.jsonl": {
      "bytes": 2245,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-mtp2-coding8K-up.stdout.gpu.jsonl",
      "sha256": "f7e8bc8aa07e0dcbdaf9d0431daf943a76a8c16b41f33e2670f9c87e10d63122"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-s0-coding8K-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-s0-coding8K-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-s0-coding8K-up.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-s0-coding8K-up.stdout",
      "sha256": "5632baa3adc1f89d7e0a27378020f532e6d6f8112fb1bf06d7a94be5fdf7ffda"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-s0-coding8K-up.stdout.gpu.jsonl": {
      "bytes": 4810,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-r0d-s0-coding8K-up.stdout.gpu.jsonl",
      "sha256": "bbb7c7862c5283dd88e927cad53ace1a0533cbb83277002a2ffe15080937390c"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t1.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t1.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t1.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t1.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t1.stdout.gpu.jsonl": {
      "bytes": 5117,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t1.stdout.gpu.jsonl",
      "sha256": "1669447ead89f45c1fb14d07d2cee9e0db4c170cbc191a5b44f455c2f37d8b46"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t8.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t8.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t8.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t8.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t8.stdout.gpu.jsonl": {
      "bytes": 5117,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w1-r1/q-02-dflash2-v2/df2-tf-up-c256-t8.stdout.gpu.jsonl",
      "sha256": "299d8d403cec797f82a0a69cdaaa38bee2e26c39365aa615d36a1e8875765921"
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
  "timestamp": "2026-12-05T17:05:24Z"
}
```

## Entry 2026-12-05T17:07:22Z (consumption)

```json
{
  "authorization_id": "57f82652eef4454592ae0cc59bce90a9",
  "authorization_timestamp": "2026-12-05T16:58:41Z",
  "experiment_id": "q-03-longctx-speculation-8k-v2",
  "kind": "consumption",
  "plan_sha256": "aad33b371ab13c82b7f0b95f6390134511c04b2840d6ab7906e68302cc0f4325",
  "step": "gpu:q-03-longctx-speculation-8k-v2",
  "timestamp": "2026-12-05T17:07:22Z"
}
```

## Entry 2026-12-05T17:09:09Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step spec-srv-ref-8k-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/home --mkdir /var/lib/foxfire/runs/cq2-w2-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-ref-8k-up --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2 --stdout-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-ref-8k-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-ref-8k-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/server_regress.py reference --base-url http://127.0.0.1:18190 --scenarios seq-short-then-long --out /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-ref-8k-up --fresh request --declare-json {\"spec\": 0} --engine-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-ref-8k-up/server.stderr --long-tokens 7680 --max-tokens 256 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 0 --prefill 256 --max-running 2 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step spec-srv-long-8k-s0-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/home --mkdir /var/lib/foxfire/runs/cq2-w2-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-s0-up --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2 --stdout-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-s0-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-s0-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/server_regress.py run --base-url http://127.0.0.1:18190 --scenarios seq-short-then-long --out /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-s0-up --reference /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-ref-8k-up --draft-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-s0-up/spec-srv-long-8k-s0-up.draft.log --engine-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-s0-up/server.stderr --declare-json {\"spec\": 0} --long-tokens 7680 --max-tokens 256 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 0 --prefill 256 --max-running 2 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --draft-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-s0-up/spec-srv-long-8k-s0-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step spec-srv-long-8k-d2-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/home --mkdir /var/lib/foxfire/runs/cq2-w2-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d2-up --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2 --stdout-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d2-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d2-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/server_regress.py run --base-url http://127.0.0.1:18190 --scenarios seq-short-then-long --out /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d2-up --reference /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-ref-8k-up --draft-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d2-up/spec-srv-long-8k-d2-up.draft.log --engine-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d2-up/server.stderr --declare-json {\"prompt_lookup\": true, \"spec\": 2} --long-tokens 7680 --max-tokens 256 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 2 --prefill 256 --max-running 2 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --draft-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d2-up/spec-srv-long-8k-d2-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step spec-srv-long-8k-d4-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/home --mkdir /var/lib/foxfire/runs/cq2-w2-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d4-up --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2 --stdout-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d4-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d4-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/server_regress.py run --base-url http://127.0.0.1:18190 --scenarios seq-short-then-long --out /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d4-up --reference /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-ref-8k-up --draft-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d4-up/spec-srv-long-8k-d4-up.draft.log --engine-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d4-up/server.stderr --declare-json {\"prompt_lookup\": true, \"spec\": 4} --long-tokens 7680 --max-tokens 256 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 4 --prefill 256 --max-running 2 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --draft-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d4-up/spec-srv-long-8k-d4-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step spec-srv-long-8k-d8-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/home --mkdir /var/lib/foxfire/runs/cq2-w2-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d8-up --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2 --stdout-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d8-up.stdout --stderr-file /var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d8-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/server_regress.py run --base-url http://127.0.0.1:18190 --scenarios seq-short-then-long --out /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d8-up --reference /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-ref-8k-up --draft-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d8-up/spec-srv-long-8k-d8-up.draft.log --engine-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d8-up/server.stderr --declare-json {\"prompt_lookup\": true, \"spec\": 8} --long-tokens 7680 --max-tokens 256 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 8 --prefill 256 --max-running 2 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --draft-log /var/lib/foxfire/runs/cq2-w2-r1/spec-srv-long-8k-d8-up/spec-srv-long-8k-d8-up.draft.log",
  "duration_s": 107.01,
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
        "bytes": 240,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress.py",
        "sha256": "a496e129129afb528bb879651ebd1b8a3867862643a281c9de2dc03e2cb53b50"
      },
      {
        "bytes": 9504,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/runner.py",
        "sha256": "5724c78af62845683e40d0abb70bd97ef417a63f6f4d6aa56c07363577d23824"
      },
      {
        "bytes": 14388,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/scenarios.py",
        "sha256": "9485d831be95b1c9cd312e1a9cb4212ad1d57bf0adb0f91d9f1798d86ab9bd97"
      },
      {
        "bytes": 7190,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/client.py",
        "sha256": "1a6244dd257b27c59686e4bf108633596e5e5dc883e25ec4f72233b03b4c649a"
      },
      {
        "bytes": 3932,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/compare.py",
        "sha256": "26e5775f914d0682a535dd60e4ba4435a890083c0026c46de551a05727eecc4a"
      },
      {
        "bytes": 5060,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/workload.py",
        "sha256": "783195241ebc5cb13b445f1f95cc6f1886a7d6e421a8171f083733adec8c09a5"
      },
      {
        "bytes": 14619,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "5b40cb08aa48429dfc0efb456bd83688f8db7690200e47202cb0ed8e7c46f050"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 14619,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "5b40cb08aa48429dfc0efb456bd83688f8db7690200e47202cb0ed8e7c46f050"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "aad33b371ab13c82b7f0b95f6390134511c04b2840d6ab7906e68302cc0f4325"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d2-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d2-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d2-up.stdout": {
      "bytes": 35,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d2-up.stdout",
      "sha256": "4fbf079a0128f11388a4713c9898e79d1cc9dfb3b4e26e72073aae5147962824"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d2-up.stdout.gpu.jsonl": {
      "bytes": 3843,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d2-up.stdout.gpu.jsonl",
      "sha256": "f7c3b9ca96499b5a6794cecdd82352090985ea8f2cc92fe04ad5cc23078bb052"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d4-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d4-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d4-up.stdout": {
      "bytes": 35,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d4-up.stdout",
      "sha256": "4fbf079a0128f11388a4713c9898e79d1cc9dfb3b4e26e72073aae5147962824"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d4-up.stdout.gpu.jsonl": {
      "bytes": 3838,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d4-up.stdout.gpu.jsonl",
      "sha256": "b04d5c3273d8899018e288d7f680741c614dd76db95ca2d0328b222c7b2e2fd8"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d8-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d8-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d8-up.stdout": {
      "bytes": 35,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d8-up.stdout",
      "sha256": "4fbf079a0128f11388a4713c9898e79d1cc9dfb3b4e26e72073aae5147962824"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d8-up.stdout.gpu.jsonl": {
      "bytes": 3842,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-d8-up.stdout.gpu.jsonl",
      "sha256": "207a763ddf60a8ee831cc7c7f8ed1c8d79c4c4362687c1e140e6412606f71492"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-s0-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-s0-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-s0-up.stdout": {
      "bytes": 35,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-s0-up.stdout",
      "sha256": "4fbf079a0128f11388a4713c9898e79d1cc9dfb3b4e26e72073aae5147962824"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-s0-up.stdout.gpu.jsonl": {
      "bytes": 4172,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-long-8k-s0-up.stdout.gpu.jsonl",
      "sha256": "0914e66fbb48cc1aace0f9514d7e71c84e64d97cf5d18b09067b57b33329dcd9"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-ref-8k-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-ref-8k-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-ref-8k-up.stdout": {
      "bytes": 43,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-ref-8k-up.stdout",
      "sha256": "42b235a69c9752e7f5e777179f521ad87107a571589133f5c62830d77c82e791"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-ref-8k-up.stdout.gpu.jsonl": {
      "bytes": 16038,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-03-longctx-speculation-8k-v2/spec-srv-ref-8k-up.stdout.gpu.jsonl",
      "sha256": "0177172f506803972adaf21900c13264bb37024b1ab8d2f8e84757df00eb2a20"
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
  "timestamp": "2026-12-05T17:09:09Z"
}
```

## Entry 2026-12-05T17:09:39Z (consumption)

```json
{
  "authorization_id": "6c0450e208a248b7a080d84fb655004d",
  "authorization_timestamp": "2026-12-05T16:58:41Z",
  "experiment_id": "q-04-multisequence-state-cache-v2",
  "kind": "consumption",
  "plan_sha256": "fdb0236fa29b5c96dbae37968d25bc74fd9d84181d25d1d6ea2b109258e45394",
  "step": "gpu:q-04-multisequence-state-cache-v2",
  "timestamp": "2026-12-05T17:09:39Z"
}
```

## Entry 2026-12-05T17:11:48Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step q04-srv-ref-UP --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/home --mkdir /var/lib/foxfire/runs/cq2-w2-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q04-srv-ref-UP --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2 --stdout-file /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-srv-ref-UP.stdout --stderr-file /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-srv-ref-UP.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/server_regress.py reference --base-url http://127.0.0.1:18190 --scenarios six-sessions,ple-reused-slot --out /var/lib/foxfire/runs/cq2-w2-r1/q04-srv-ref-UP --fresh request --declare-json {\"spec\": 2} --engine-log /var/lib/foxfire/runs/cq2-w2-r1/q04-srv-ref-UP/server.stderr -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 40960 --spec 2 --prefill 256 --max-running 6 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step q04-six-sessions --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/home --mkdir /var/lib/foxfire/runs/cq2-w2-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q04-six-sessions --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2 --stdout-file /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-six-sessions.stdout --stderr-file /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-six-sessions.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/server_regress.py run --base-url http://127.0.0.1:18190 --scenarios six-sessions --out /var/lib/foxfire/runs/cq2-w2-r1/q04-six-sessions --reference /var/lib/foxfire/runs/cq2-w2-r1/q04-srv-ref-UP --draft-log /var/lib/foxfire/runs/cq2-w2-r1/q04-six-sessions/q04-six-sessions.draft.log --engine-log /var/lib/foxfire/runs/cq2-w2-r1/q04-six-sessions/server.stderr --declare-json {\"spec\": 2} -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 40960 --spec 2 --prefill 256 --max-running 6 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --draft-log /var/lib/foxfire/runs/cq2-w2-r1/q04-six-sessions/q04-six-sessions.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step q04-reused-slot-ple-1349 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/home --mkdir /var/lib/foxfire/runs/cq2-w2-r1/tmp --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q04-reused-slot-ple-1349 --mkdir /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2 --stdout-file /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-reused-slot-ple-1349.stdout --stderr-file /var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-reused-slot-ple-1349.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/server_regress.py run --base-url http://127.0.0.1:18190 --scenarios ple-reused-slot --out /var/lib/foxfire/runs/cq2-w2-r1/q04-reused-slot-ple-1349 --reference /var/lib/foxfire/runs/cq2-w2-r1/q04-srv-ref-UP --draft-log /var/lib/foxfire/runs/cq2-w2-r1/q04-reused-slot-ple-1349/q04-reused-slot-ple-1349.draft.log --engine-log /var/lib/foxfire/runs/cq2-w2-r1/q04-reused-slot-ple-1349/server.stderr --declare-json {\"spec\": 2} -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 40960 --spec 2 --prefill 256 --max-running 6 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --draft-log /var/lib/foxfire/runs/cq2-w2-r1/q04-reused-slot-ple-1349/q04-reused-slot-ple-1349.draft.log",
  "duration_s": 128.97,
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
        "bytes": 240,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress.py",
        "sha256": "a496e129129afb528bb879651ebd1b8a3867862643a281c9de2dc03e2cb53b50"
      },
      {
        "bytes": 9504,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/runner.py",
        "sha256": "5724c78af62845683e40d0abb70bd97ef417a63f6f4d6aa56c07363577d23824"
      },
      {
        "bytes": 14388,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/scenarios.py",
        "sha256": "9485d831be95b1c9cd312e1a9cb4212ad1d57bf0adb0f91d9f1798d86ab9bd97"
      },
      {
        "bytes": 7190,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/client.py",
        "sha256": "1a6244dd257b27c59686e4bf108633596e5e5dc883e25ec4f72233b03b4c649a"
      },
      {
        "bytes": 3932,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/compare.py",
        "sha256": "26e5775f914d0682a535dd60e4ba4435a890083c0026c46de551a05727eecc4a"
      },
      {
        "bytes": 5060,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/server_regress/workload.py",
        "sha256": "783195241ebc5cb13b445f1f95cc6f1886a7d6e421a8171f083733adec8c09a5"
      },
      {
        "bytes": 14619,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "5b40cb08aa48429dfc0efb456bd83688f8db7690200e47202cb0ed8e7c46f050"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 14619,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "5b40cb08aa48429dfc0efb456bd83688f8db7690200e47202cb0ed8e7c46f050"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 12301,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/quantize/kv_alloc.py",
        "sha256": "31e7324d9bdbe1be81ad8f612100fd78d01229de0584bad37791e548476cdd47"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "fdb0236fa29b5c96dbae37968d25bc74fd9d84181d25d1d6ea2b109258e45394"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-reused-slot-ple-1349.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-reused-slot-ple-1349.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-reused-slot-ple-1349.stdout": {
      "bytes": 31,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-reused-slot-ple-1349.stdout",
      "sha256": "c2579dcdf5819b5a6883886be6be1ebad9ecf432d5812ac240b1ca2821b23134"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-reused-slot-ple-1349.stdout.gpu.jsonl": {
      "bytes": 3997,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-reused-slot-ple-1349.stdout.gpu.jsonl",
      "sha256": "3fe8c8db27d0ff7fc23997269a763ba7ad4c931307b16d44822d907dc7c56bd5"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-six-sessions.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-six-sessions.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-six-sessions.stdout": {
      "bytes": 28,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-six-sessions.stdout",
      "sha256": "b8bed2ae54659d27938be27c1b8b3ba5c30bb541bc79fa2a8c0c5d6e6eff2d6c"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-six-sessions.stdout.gpu.jsonl": {
      "bytes": 3837,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-six-sessions.stdout.gpu.jsonl",
      "sha256": "fe5f3ec7962c002557549a002dec29ff0f6335f67a1e9148f69454d5b17d445f"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-srv-ref-UP.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-srv-ref-UP.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-srv-ref-UP.stdout": {
      "bytes": 72,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-srv-ref-UP.stdout",
      "sha256": "e8c4d8e81922eef96aaaff4bb5361fae276c879abbd62d7e90805d44e2c5b680"
    },
    "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-srv-ref-UP.stdout.gpu.jsonl": {
      "bytes": 29969,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cq2-w2-r1/q-04-multisequence-state-cache-v2/q04-srv-ref-UP.stdout.gpu.jsonl",
      "sha256": "8d71a30af68094f6ad08902a24c1f661cea036b8a6be542ab4a77214a486ea86"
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
  "timestamp": "2026-12-05T17:11:48Z"
}
```

## Entry 2026-12-05T20:24:53Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "7965827e018243d48e22f9f006a53e94",
  "experiment_id": "f-01-loader-verification-v1",
  "kind": "authorization",
  "note": "FIREBREAK Campaign F window 1; entered by the agent on the owner's explicit instruction (2026-12-05); window 1; manifest=7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896 archive=c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72",
  "plan_sha256": "8a51fd3fc0b71b5cd64747cc1650010b2758a884242be8bf42d7bf1f271f6abc",
  "single_use": true,
  "step": "gpu:f-01-loader-verification-v1",
  "timestamp": "2026-12-05T20:24:53Z"
}
```

## Entry 2026-12-05T20:24:53Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "31d3b834704749dc8dd7cb9f7951c447",
  "experiment_id": "f-02-first-draft-capture-v1",
  "kind": "authorization",
  "note": "FIREBREAK Campaign F window 1; entered by the agent on the owner's explicit instruction (2026-12-05); window 1; manifest=7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896 archive=c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72",
  "plan_sha256": "13a7c1110540df16f8468fffb7f582bbf7b311e605ffa0fcb295d5bc08d7a413",
  "single_use": true,
  "step": "gpu:f-02-first-draft-capture-v1",
  "timestamp": "2026-12-05T20:24:53Z"
}
```

## Entry 2026-12-05T20:27:41Z (consumption)

```json
{
  "authorization_id": "7965827e018243d48e22f9f006a53e94",
  "authorization_timestamp": "2026-12-05T20:24:53Z",
  "experiment_id": "f-01-loader-verification-v1",
  "kind": "consumption",
  "plan_sha256": "8a51fd3fc0b71b5cd64747cc1650010b2758a884242be8bf42d7bf1f271f6abc",
  "step": "gpu:f-01-loader-verification-v1",
  "timestamp": "2026-12-05T20:27:41Z"
}
```

## Entry 2026-12-05T20:28:05Z (run)

```json
{
  "command": "/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2/bin/basalt --version && /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f01-bf16-updf --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/task_eval.py run --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf --tasks co-fizz -- /nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 8 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter dflash2 --dflash2-weights bf16 --draft-log /var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf/f01-bf16-updf.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f01-bf16-updf-repr --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf-repr --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf-repr.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf-repr.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/dflash2_repr_check.py check --stderr /var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf/server.stderr --also /var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf/server.stdout --want bf16 --engine updf --json /var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf-repr/repr.json && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f01-nvfp4-updf --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/task_eval.py run --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf --tasks co-fizz -- /nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 8 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter dflash2 --dflash2-weights nvfp4 --draft-log /var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf/f01-nvfp4-updf.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f01-nvfp4-updf-repr --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf-repr --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf-repr.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf-repr.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/dflash2_repr_check.py check --stderr /var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf/server.stderr --also /var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf/server.stdout --want nvfp4 --engine updf --json /var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf-repr/repr.json && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f01-eq-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f01-eq-up --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/task_eval.py run --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w1-r1/f01-eq-up --tasks co-fizz -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 2 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w1-r1/f01-eq-up/f01-eq-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f01-eq-updf --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f01-eq-updf --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-updf.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-updf.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/task_eval.py run --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w1-r1/f01-eq-updf --tasks co-fizz -- /nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 2 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w1-r1/f01-eq-updf/f01-eq-updf.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f01-eq-compare --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f01-eq-compare --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-compare.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-compare.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/f_gates.py same-outputs --a /var/lib/foxfire/runs/cf-w1-r1/f01-eq-up/outputs.json --b /var/lib/foxfire/runs/cf-w1-r1/f01-eq-updf/outputs.json",
  "duration_s": 23.44,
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
        "bytes": 25117,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/task_eval.py",
        "sha256": "f4db9172b54a92a775414553ab2e0cd3a74f80c005eada69bd4238227fb1341a"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 12983,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/dflash2_repr_check.py",
        "sha256": "4a6be5ce46b1ccdb79e2caef55d72a1eafb7e5d3ef8e2413c72ba6539a6af3d9"
      },
      {
        "bytes": 6382,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/f_gates.py",
        "sha256": "86974bf91a4519ace069a4b4f3129d3a9f30e7e24e5bfa9cf862ac09a1489f3b"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 19636,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "384442b1b9aee3c9f42cec9bc955a96e40136fe464932af0bb96252bc8f80065"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 247378956,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2",
        "sha256": "8ed2b6cd27d881bf1fd64cfb7b5c106f8d6c1225943836f01a18affc0b2cc1f8"
      },
      {
        "bytes": 2252,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-dflash2-closure-manifest.txt",
        "sha256": "b0abbc610c15d28c472aba8eb6da47c27a484da66799fcfa843b0a66c4994771"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 45241546237,
        "kind": "file",
        "path": "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt",
        "sha256": "7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "8a51fd3fc0b71b5cd64747cc1650010b2758a884242be8bf42d7bf1f271f6abc"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf-repr.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf-repr.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf-repr.stdout": {
      "bytes": 282,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf-repr.stdout",
      "sha256": "fed0a5c10968b67579372342ed0512a88ccef8940082c71fcf5a4ad53a74e30b"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf-repr.stdout.gpu.jsonl": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf-repr.stdout.gpu.jsonl",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf.stdout": {
      "bytes": 47,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf.stdout",
      "sha256": "bddc77001854718ca5e49ad3677c6ff72ff98aae816477da1afe89f3e44af0fa"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf.stdout.gpu.jsonl": {
      "bytes": 6880,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-bf16-updf.stdout.gpu.jsonl",
      "sha256": "87891acf090a273bf26dd7a976f35c77d05f36aa01843556f438aee003162248"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-compare.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-compare.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-compare.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-compare.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-compare.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-compare.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-up.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-up.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-updf.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-updf.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-updf.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-updf.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-updf.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-eq-updf.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf-repr.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf-repr.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf-repr.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf-repr.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf-repr.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf-repr.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-01-loader-verification-v1/f01-nvfp4-updf.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf-repr/repr.json": {
      "bytes": 356,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f01-bf16-updf-repr/repr.json",
      "sha256": "baa48e01ddbd64cc13e4c45dec878da56bfc3f0785614ea5c2728a4a8c3f1179"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf-repr/repr.json": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f01-nvfp4-updf-repr/repr.json"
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
  "timestamp": "2026-12-05T20:28:05Z"
}
```

## Entry 2026-12-05T20:29:01Z (consumption)

```json
{
  "authorization_id": "31d3b834704749dc8dd7cb9f7951c447",
  "authorization_timestamp": "2026-12-05T20:24:53Z",
  "experiment_id": "f-02-first-draft-capture-v1",
  "kind": "consumption",
  "plan_sha256": "13a7c1110540df16f8468fffb7f582bbf7b311e605ffa0fcb295d5bc08d7a413",
  "step": "gpu:f-02-first-draft-capture-v1",
  "timestamp": "2026-12-05T20:29:01Z"
}
```

## Entry 2026-12-05T20:29:07Z (run)

```json
{
  "command": "/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f02-dump-short-updf --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1 --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf/dump --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/task_eval.py run --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf --tasks co-fizz -- /nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 8 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter dflash2 --suffix-draft 0 --no-capture --dflash2-weights bf16 --draft-log /var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf/f02-dump-short-updf.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f02-dump-short-updf-repr --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf-repr --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf-repr.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf-repr.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/dflash2_repr_check.py check --stderr /var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf/server.stderr --also /var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf/server.stdout --want bf16 --engine updf --json /var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf-repr/repr.json && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f02-dump-8k-updf --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1 --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf/dump --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm dflash2-bf16-diag --label 8K --items novel_code-8K-0 --out /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf/bench.json --draft-log /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf/f02-dump-8k-updf.draft.log -- /nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 8 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter dflash2 --suffix-draft 0 --no-capture --dflash2-weights bf16 --draft-log /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf/f02-dump-8k-updf.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f02-dump-8k-updf-repr --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf-repr --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf-repr.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf-repr.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/dflash2_repr_check.py check --stderr /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf/bench.server.stderr --also /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf/bench.server.stdout --want bf16 --engine updf --json /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf-repr/repr.json && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f02-dump-8k-chunk1024-updf --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1 --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf/dump --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm dflash2-bf16-diag --label 8K --items novel_code-8K-0 --out /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf/bench.json --draft-log /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf/f02-dump-8k-chunk1024-updf.draft.log -- /nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 8 --prefill 1024 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter dflash2 --suffix-draft 0 --no-capture --dflash2-weights bf16 --draft-log /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf/f02-dump-8k-chunk1024-updf.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f02-dump-8k-chunk1024-updf-repr --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w1-r1/home --mkdir /var/lib/foxfire/runs/cf-w1-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf-repr --mkdir /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1 --stdout-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf-repr.stdout --stderr-file /var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf-repr.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/dflash2_repr_check.py check --stderr /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf/bench.server.stderr --also /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf/bench.server.stdout --want bf16 --engine updf --json /var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf-repr/repr.json",
  "duration_s": 5.95,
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
        "bytes": 25117,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/task_eval.py",
        "sha256": "f4db9172b54a92a775414553ab2e0cd3a74f80c005eada69bd4238227fb1341a"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 12983,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/dflash2_repr_check.py",
        "sha256": "4a6be5ce46b1ccdb79e2caef55d72a1eafb7e5d3ef8e2413c72ba6539a6af3d9"
      },
      {
        "bytes": 9440,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_bench_client.py",
        "sha256": "c2e1a27f2f0409acd9e267c82c02e1ca80691eea2e39fb7155685b48cd8de73f"
      },
      {
        "bytes": 37498,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/gen_spec_workloads.py",
        "sha256": "9cf7bce1f5def72fe9ee1641d0ba0e30bcc39cbe33d84be9b83cf369c04e6900"
      },
      {
        "bytes": 27690,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/workloads.json",
        "sha256": "af008d31909467fb460ef0c030a7978f2726ab3c3558d8cf7e78ebd8ed84ebb4"
      },
      {
        "bytes": 1859,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/novel_code-8K-0.json",
        "sha256": "9a565223347b5be284023089087ee863140edaa3dba18658f6bbf7e12a83d600"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 19636,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "384442b1b9aee3c9f42cec9bc955a96e40136fe464932af0bb96252bc8f80065"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 6382,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/f_gates.py",
        "sha256": "86974bf91a4519ace069a4b4f3129d3a9f30e7e24e5bfa9cf862ac09a1489f3b"
      },
      {
        "bytes": 247378956,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/n16jakycdq8khp5x42zw68j25r4cql7c-basalt-qwen4-upstream-dflash2-0.6.2",
        "sha256": "8ed2b6cd27d881bf1fd64cfb7b5c106f8d6c1225943836f01a18affc0b2cc1f8"
      },
      {
        "bytes": 2252,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-dflash2-closure-manifest.txt",
        "sha256": "b0abbc610c15d28c472aba8eb6da47c27a484da66799fcfa843b0a66c4994771"
      },
      {
        "bytes": 45241546237,
        "kind": "file",
        "path": "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text-dflash2.basalt",
        "sha256": "7782d445f57e83cc30bf918ac26b823394cfed8b81aae50e16941c35a0952141"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "13a7c1110540df16f8468fffb7f582bbf7b311e605ffa0fcb295d5bc08d7a413"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf-repr.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf-repr.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf-repr.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf-repr.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf-repr.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf-repr.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-chunk1024-updf.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf-repr.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf-repr.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf-repr.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf-repr.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf-repr.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf-repr.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf.stderr"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf.stdout"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-8k-updf.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf-repr.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf-repr.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf-repr.stdout": {
      "bytes": 282,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf-repr.stdout",
      "sha256": "fed0a5c10968b67579372342ed0512a88ccef8940082c71fcf5a4ad53a74e30b"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf-repr.stdout.gpu.jsonl": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf-repr.stdout.gpu.jsonl",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf.stdout": {
      "bytes": 47,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf.stdout",
      "sha256": "47e1ed21b47faebb996675c75f82d63fc15777e39e9b369f1527f0c0f20e5dc2"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf.stdout.gpu.jsonl": {
      "bytes": 1573,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f-02-first-draft-capture-v1/f02-dump-short-updf.stdout.gpu.jsonl",
      "sha256": "c10591d223374d9a1373c8373b36c0539067798ede2cd56171e8b013d9c01d26"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf-repr/repr.json": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-chunk1024-updf-repr/repr.json"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf-repr/repr.json": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f02-dump-8k-updf-repr/repr.json"
    },
    "/var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf-repr/repr.json": {
      "bytes": 356,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w1-r1/f02-dump-short-updf-repr/repr.json",
      "sha256": "baa48e01ddbd64cc13e4c45dec878da56bfc3f0785614ea5c2728a4a8c3f1179"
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
  "timestamp": "2026-12-05T20:29:07Z"
}
```

## Entry 2026-12-05T20:42:06Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "fa416ee6094841d0ae3e52f0dc8e3a15",
  "experiment_id": "f-05a-mtp-novel-8k-v1",
  "kind": "authorization",
  "note": "FIREBREAK Campaign F window 3; entered by the agent on the owner's explicit instruction (2026-12-05); window 3; manifest=7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896 archive=c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72",
  "plan_sha256": "d1d075dbec135561876517a8572f289a0b66c2ab23b9c80d31c743eb0131a4f4",
  "single_use": true,
  "step": "gpu:f-05a-mtp-novel-8k-v1",
  "timestamp": "2026-12-05T20:42:06Z"
}
```

## Entry 2026-12-05T20:43:04Z (consumption)

```json
{
  "authorization_id": "fa416ee6094841d0ae3e52f0dc8e3a15",
  "authorization_timestamp": "2026-12-05T20:42:06Z",
  "experiment_id": "f-05a-mtp-novel-8k-v1",
  "kind": "consumption",
  "plan_sha256": "d1d075dbec135561876517a8572f289a0b66c2ab23b9c80d31c743eb0131a4f4",
  "step": "gpu:f-05a-mtp-novel-8k-v1",
  "timestamp": "2026-12-05T20:43:04Z"
}
```

## Entry 2026-12-05T20:43:45Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-8k-s0-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w3-r1/home --mkdir /var/lib/foxfire/runs/cf-w3-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w3-r1/f05-8k-s0-up --mkdir /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1 --stdout-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-s0-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-s0-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm s0 --label 8K --out /var/lib/foxfire/runs/cf-w3-r1/f05-8k-s0-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-s0-up/f05-8k-s0-up.draft.log --items debugging-8K-0,multi_file_edit-8K-0,novel_code-8K-0,reasoning-8K-0,repo_copy-8K-0,structured_json-8K-0,tool_selection-8K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 0 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-8k-mtp2-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w3-r1/home --mkdir /var/lib/foxfire/runs/cf-w3-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp2-up --mkdir /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1 --stdout-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp2-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp2-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm mtp2 --label 8K --out /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp2-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp2-up/f05-8k-mtp2-up.draft.log --items debugging-8K-0,multi_file_edit-8K-0,novel_code-8K-0,reasoning-8K-0,repo_copy-8K-0,structured_json-8K-0,tool_selection-8K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 2 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp2-up/f05-8k-mtp2-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-8k-mtp4-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w3-r1/home --mkdir /var/lib/foxfire/runs/cf-w3-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp4-up --mkdir /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1 --stdout-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp4-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp4-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm mtp4 --label 8K --out /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp4-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp4-up/f05-8k-mtp4-up.draft.log --items debugging-8K-0,multi_file_edit-8K-0,novel_code-8K-0,reasoning-8K-0,repo_copy-8K-0,structured_json-8K-0,tool_selection-8K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 4 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp4-up/f05-8k-mtp4-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-8k-mtp8-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w3-r1/home --mkdir /var/lib/foxfire/runs/cf-w3-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp8-up --mkdir /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1 --stdout-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm mtp8 --label 8K --out /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp8-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp8-up/f05-8k-mtp8-up.draft.log --items debugging-8K-0,multi_file_edit-8K-0,novel_code-8K-0,reasoning-8K-0,repo_copy-8K-0,structured_json-8K-0,tool_selection-8K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 8 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp8-up/f05-8k-mtp8-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-8k-mtp8nl-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w3-r1/home --mkdir /var/lib/foxfire/runs/cf-w3-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp8nl-up --mkdir /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1 --stdout-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8nl-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8nl-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm mtp8-nolookup --label 8K --out /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp8nl-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp8nl-up/f05-8k-mtp8nl-up.draft.log --items debugging-8K-0,multi_file_edit-8K-0,novel_code-8K-0,reasoning-8K-0,repo_copy-8K-0,structured_json-8K-0,tool_selection-8K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 8192 --spec 8 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --suffix-draft 0 --draft-log /var/lib/foxfire/runs/cf-w3-r1/f05-8k-mtp8nl-up/f05-8k-mtp8nl-up.draft.log",
  "duration_s": 41.59,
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
        "bytes": 9440,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_bench_client.py",
        "sha256": "c2e1a27f2f0409acd9e267c82c02e1ca80691eea2e39fb7155685b48cd8de73f"
      },
      {
        "bytes": 37498,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/gen_spec_workloads.py",
        "sha256": "9cf7bce1f5def72fe9ee1641d0ba0e30bcc39cbe33d84be9b83cf369c04e6900"
      },
      {
        "bytes": 27690,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/workloads.json",
        "sha256": "af008d31909467fb460ef0c030a7978f2726ab3c3558d8cf7e78ebd8ed84ebb4"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 1162,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/debugging-8K-0.json",
        "sha256": "e69a6e132059a90ffbf9cc618ee9538bcbecb89d497498095b357f52ca1dd78e"
      },
      {
        "bytes": 1650,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/multi_file_edit-8K-0.json",
        "sha256": "70984505ebf7019580c1b73210864d735518ec16c8aefab073b65f00f0f52d6b"
      },
      {
        "bytes": 1859,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/novel_code-8K-0.json",
        "sha256": "9a565223347b5be284023089087ee863140edaa3dba18658f6bbf7e12a83d600"
      },
      {
        "bytes": 1135,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/reasoning-8K-0.json",
        "sha256": "8e03b88ef37be0b2b72b88f7d592cc6710ea5ee708423a8f9713d7579cdae2e9"
      },
      {
        "bytes": 1843,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/repo_copy-8K-0.json",
        "sha256": "f046fa7f694424de13de9a5a0edeeff6ea2e7af5f5bc7bfb5c655cec3c1df452"
      },
      {
        "bytes": 1280,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/structured_json-8K-0.json",
        "sha256": "89c254e3ce1ab4e30983d9a252b0f494f564f76092973946a7289d073183186e"
      },
      {
        "bytes": 660,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/tool_selection-8K-0.json",
        "sha256": "6fb8a6ed533f7a8f911bf5e7acee7c561e33341cc36844730640ee8808e9af85"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 19636,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "384442b1b9aee3c9f42cec9bc955a96e40136fe464932af0bb96252bc8f80065"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 6382,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/f_gates.py",
        "sha256": "86974bf91a4519ace069a4b4f3129d3a9f30e7e24e5bfa9cf862ac09a1489f3b"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "d1d075dbec135561876517a8572f289a0b66c2ab23b9c80d31c743eb0131a4f4"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp2-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp2-up.stderr"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp2-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp2-up.stdout"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp2-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp2-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp4-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp4-up.stderr"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp4-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp4-up.stdout"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp4-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp4-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8-up.stderr"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8-up.stdout"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8nl-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8nl-up.stderr"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8nl-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8nl-up.stdout"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8nl-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-mtp8nl-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-s0-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-s0-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-s0-up.stdout": {
      "bytes": 73,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-s0-up.stdout",
      "sha256": "0a6e90cf189a393620012ed526b5ab208bede62cd8286aaf9a8a5bf29c8baf46"
    },
    "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-s0-up.stdout.gpu.jsonl": {
      "bytes": 12575,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w3-r1/f-05a-mtp-novel-8k-v1/f05-8k-s0-up.stdout.gpu.jsonl",
      "sha256": "814a5ae365541768c812a0426f8526df4d478767d9b89508780a0f2ff3420813"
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
  "timestamp": "2026-12-05T20:43:45Z"
}
```

## Entry 2026-12-05T20:50:01Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "c470844f962240948d794a5a4a8a128f",
  "experiment_id": "f-05b-mtp-novel-32k-v1",
  "kind": "authorization",
  "note": "FIREBREAK Campaign F window 4; entered by the agent on the owner's explicit instruction (2026-12-05); window 4; manifest=7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896 archive=c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72",
  "plan_sha256": "78f2ec507cfb73e58ffde68d866472ea392761ce809d9774c29a8896b7911ae6",
  "single_use": true,
  "step": "gpu:f-05b-mtp-novel-32k-v1",
  "timestamp": "2026-12-05T20:50:01Z"
}
```

## Entry 2026-12-05T20:51:01Z (consumption)

```json
{
  "authorization_id": "c470844f962240948d794a5a4a8a128f",
  "authorization_timestamp": "2026-12-05T20:50:01Z",
  "experiment_id": "f-05b-mtp-novel-32k-v1",
  "kind": "consumption",
  "plan_sha256": "78f2ec507cfb73e58ffde68d866472ea392761ce809d9774c29a8896b7911ae6",
  "step": "gpu:f-05b-mtp-novel-32k-v1",
  "timestamp": "2026-12-05T20:51:01Z"
}
```

## Entry 2026-12-05T20:54:59Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-32k-s0-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w4-r1/home --mkdir /var/lib/foxfire/runs/cf-w4-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w4-r1/f05-32k-s0-up --mkdir /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1 --stdout-file /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-s0-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-s0-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm s0 --label 32K --out /var/lib/foxfire/runs/cf-w4-r1/f05-32k-s0-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w4-r1/f05-32k-s0-up/f05-32k-s0-up.draft.log --items debugging-32K-0,multi_file_edit-32K-0,novel_code-32K-0,reasoning-32K-0,repo_copy-32K-0,structured_json-32K-0,tool_selection-32K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 32768 --spec 0 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-32k-mtp2-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w4-r1/home --mkdir /var/lib/foxfire/runs/cf-w4-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w4-r1/f05-32k-mtp2-up --mkdir /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1 --stdout-file /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp2-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp2-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm mtp2 --label 32K --out /var/lib/foxfire/runs/cf-w4-r1/f05-32k-mtp2-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w4-r1/f05-32k-mtp2-up/f05-32k-mtp2-up.draft.log --items debugging-32K-0,multi_file_edit-32K-0,novel_code-32K-0,reasoning-32K-0,repo_copy-32K-0,structured_json-32K-0,tool_selection-32K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 32768 --spec 2 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w4-r1/f05-32k-mtp2-up/f05-32k-mtp2-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-32k-mtp8-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w4-r1/home --mkdir /var/lib/foxfire/runs/cf-w4-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w4-r1/f05-32k-mtp8-up --mkdir /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1 --stdout-file /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp8-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp8-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm mtp8 --label 32K --out /var/lib/foxfire/runs/cf-w4-r1/f05-32k-mtp8-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w4-r1/f05-32k-mtp8-up/f05-32k-mtp8-up.draft.log --items debugging-32K-0,multi_file_edit-32K-0,novel_code-32K-0,reasoning-32K-0,repo_copy-32K-0,structured_json-32K-0,tool_selection-32K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 32768 --spec 8 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w4-r1/f05-32k-mtp8-up/f05-32k-mtp8-up.draft.log",
  "duration_s": 237.67,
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
        "bytes": 9440,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_bench_client.py",
        "sha256": "c2e1a27f2f0409acd9e267c82c02e1ca80691eea2e39fb7155685b48cd8de73f"
      },
      {
        "bytes": 37498,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/gen_spec_workloads.py",
        "sha256": "9cf7bce1f5def72fe9ee1641d0ba0e30bcc39cbe33d84be9b83cf369c04e6900"
      },
      {
        "bytes": 27690,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/workloads.json",
        "sha256": "af008d31909467fb460ef0c030a7978f2726ab3c3558d8cf7e78ebd8ed84ebb4"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 1165,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/debugging-32K-0.json",
        "sha256": "998a0cdf7202f3fbf6c127a7d628307d491e871a562793f70c269b6f8ea07ec1"
      },
      {
        "bytes": 1654,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/multi_file_edit-32K-0.json",
        "sha256": "64696f55fb3bfd4373a53f3cfb409166cda55d8401845b65b51bf70030ac1df8"
      },
      {
        "bytes": 1864,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/novel_code-32K-0.json",
        "sha256": "642475c149c79f58e312faf24d70977d180e376071b3a430e63bbd48c3cd3903"
      },
      {
        "bytes": 1141,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/reasoning-32K-0.json",
        "sha256": "e2a578b81d9d953185da7af58b91b2c0861b345efc4b36c3a5563a292dc02e21"
      },
      {
        "bytes": 1836,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/repo_copy-32K-0.json",
        "sha256": "9b647851b95d1e9c5a1484203b83940470a5bf944740308877722c9225f8c07a"
      },
      {
        "bytes": 1371,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/structured_json-32K-0.json",
        "sha256": "de5c7f3084ce95ff5d4333044d01bde5b11227c9e76153b1c01997d89e02ffac"
      },
      {
        "bytes": 664,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/tool_selection-32K-0.json",
        "sha256": "7ab116740f29ec10e13c37a6ab61fbe3f927ecddd7fbbbe11888efbabc79d9b1"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 19636,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "384442b1b9aee3c9f42cec9bc955a96e40136fe464932af0bb96252bc8f80065"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 6382,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/f_gates.py",
        "sha256": "86974bf91a4519ace069a4b4f3129d3a9f30e7e24e5bfa9cf862ac09a1489f3b"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "78f2ec507cfb73e58ffde68d866472ea392761ce809d9774c29a8896b7911ae6"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp2-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp2-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp2-up.stdout": {
      "bytes": 53,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp2-up.stdout",
      "sha256": "77767cf7bebb4a5e6f172f587788dd25166e8596c75464fa5a06334080009145"
    },
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp2-up.stdout.gpu.jsonl": {
      "bytes": 22717,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp2-up.stdout.gpu.jsonl",
      "sha256": "83251eb38f5bc41a2d20dad471d97db585d5e8a4f3775c8a7c625297ae27821d"
    },
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp8-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp8-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp8-up.stdout": {
      "bytes": 53,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp8-up.stdout",
      "sha256": "f0e924dfc2ad41f30b4c98a05048415ac80384f02ae88c84342d5cf6488ddd12"
    },
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp8-up.stdout.gpu.jsonl": {
      "bytes": 22559,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-mtp8-up.stdout.gpu.jsonl",
      "sha256": "86e0aa11436300644fa6e4b1732f83b5e56ddbea38b0dee54fb43d7fb7ef883a"
    },
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-s0-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-s0-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-s0-up.stdout": {
      "bytes": 51,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-s0-up.stdout",
      "sha256": "461598677b634082610b800f25de1d39ff8be7522619d47445a897559c5e8341"
    },
    "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-s0-up.stdout.gpu.jsonl": {
      "bytes": 27214,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w4-r1/f-05b-mtp-novel-32k-v1/f05-32k-s0-up.stdout.gpu.jsonl",
      "sha256": "5b6ad3dc8f3fdde03a3af64a87ac73105c94c4d9d0222343539faf381fa8932f"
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
  "timestamp": "2026-12-05T20:54:59Z"
}
```

## Entry 2026-12-05T21:10:26Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "0580cef74bbe44789ff23e16d64e0eea",
  "experiment_id": "f-05c-mtp-novel-128k-v1",
  "kind": "authorization",
  "note": "FIREBREAK Campaign F window 5; entered by the agent on the owner's explicit instruction (2026-12-05); window 5; manifest=7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896 archive=c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72",
  "plan_sha256": "fbd23bb8f176f3fb38d379448bd665c9c5af42cc3e4a7fd2877e93b38c709211",
  "single_use": true,
  "step": "gpu:f-05c-mtp-novel-128k-v1",
  "timestamp": "2026-12-05T21:10:26Z"
}
```

## Entry 2026-12-05T21:10:26Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "a1a4db8412d54fe8828e243c8657855f",
  "experiment_id": "f-07a-fidelity-v1",
  "kind": "authorization",
  "note": "FIREBREAK Campaign F window 5; entered by the agent on the owner's explicit instruction (2026-12-05); window 5; manifest=7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896 archive=c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72",
  "plan_sha256": "fe2f70d5778c98f29fdbf9e6d1d78d3f93d454eb71957c602d9c4a3f6621bd1c",
  "single_use": true,
  "step": "gpu:f-07a-fidelity-v1",
  "timestamp": "2026-12-05T21:10:26Z"
}
```

## Entry 2026-12-05T21:11:55Z (consumption)

```json
{
  "authorization_id": "0580cef74bbe44789ff23e16d64e0eea",
  "authorization_timestamp": "2026-12-05T21:10:26Z",
  "experiment_id": "f-05c-mtp-novel-128k-v1",
  "kind": "consumption",
  "plan_sha256": "fbd23bb8f176f3fb38d379448bd665c9c5af42cc3e4a7fd2877e93b38c709211",
  "step": "gpu:f-05c-mtp-novel-128k-v1",
  "timestamp": "2026-12-05T21:11:55Z"
}
```

## Entry 2026-12-05T21:13:37Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-128k-s0-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w5-r1/home --mkdir /var/lib/foxfire/runs/cf-w5-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w5-r1/f05-128k-s0-up --mkdir /var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1 --stdout-file /var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-s0-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-s0-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm s0 --label 128K --out /var/lib/foxfire/runs/cf-w5-r1/f05-128k-s0-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w5-r1/f05-128k-s0-up/f05-128k-s0-up.draft.log --items debugging-128K-0,novel_code-128K-0,repo_copy-128K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 131072 --spec 0 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv nvfp4 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f05-128k-mtp8-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w5-r1/home --mkdir /var/lib/foxfire/runs/cf-w5-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w5-r1/f05-128k-mtp8-up --mkdir /var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1 --stdout-file /var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-mtp8-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-mtp8-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/spec_bench_client.py --base-url http://127.0.0.1:18190 --workloads results/wildfire/firebreak/workloads --arm mtp8 --label 128K --out /var/lib/foxfire/runs/cf-w5-r1/f05-128k-mtp8-up/bench.json --draft-log /var/lib/foxfire/runs/cf-w5-r1/f05-128k-mtp8-up/f05-128k-mtp8-up.draft.log --items debugging-128K-0,novel_code-128K-0,repo_copy-128K-0 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 131072 --spec 8 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv nvfp4 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w5-r1/f05-128k-mtp8-up/f05-128k-mtp8-up.draft.log",
  "duration_s": 101.74,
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
        "bytes": 9440,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_bench_client.py",
        "sha256": "c2e1a27f2f0409acd9e267c82c02e1ca80691eea2e39fb7155685b48cd8de73f"
      },
      {
        "bytes": 37498,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/gen_spec_workloads.py",
        "sha256": "9cf7bce1f5def72fe9ee1641d0ba0e30bcc39cbe33d84be9b83cf369c04e6900"
      },
      {
        "bytes": 27690,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/workloads.json",
        "sha256": "af008d31909467fb460ef0c030a7978f2726ab3c3558d8cf7e78ebd8ed84ebb4"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 1168,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/debugging-128K-0.json",
        "sha256": "e411e54ba516a8df12cd8084cae85f7febe77209d4e7ce6ec00fb5622b3498a3"
      },
      {
        "bytes": 1868,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/novel_code-128K-0.json",
        "sha256": "7eae3945b3acfa0aea3f5eb8fb918246bd899a4ea2afd98ecb731322d25d774e"
      },
      {
        "bytes": 1888,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/repo_copy-128K-0.json",
        "sha256": "f442fc4ee89d41547818c698ee9d39f97ea4c4ab99771f2e97150b9fbba957c6"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 19636,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "384442b1b9aee3c9f42cec9bc955a96e40136fe464932af0bb96252bc8f80065"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 6382,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/f_gates.py",
        "sha256": "86974bf91a4519ace069a4b4f3129d3a9f30e7e24e5bfa9cf862ac09a1489f3b"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "fbd23bb8f176f3fb38d379448bd665c9c5af42cc3e4a7fd2877e93b38c709211"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-mtp8-up.stderr": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-mtp8-up.stderr"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-mtp8-up.stdout": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-mtp8-up.stdout"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-mtp8-up.stdout.gpu.jsonl": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-mtp8-up.stdout.gpu.jsonl"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-s0-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-s0-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-s0-up.stdout": {
      "bytes": 70,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-s0-up.stdout",
      "sha256": "b7754ab7a5e2bb97cea8b10b64c6dc86b949a5491cd0ccd00aad211d317c1277"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-s0-up.stdout.gpu.jsonl": {
      "bytes": 30960,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-05c-mtp-novel-128k-v1/f05-128k-s0-up.stdout.gpu.jsonl",
      "sha256": "1318ec45a979654ea0d9ae012dad8f2aa39014337255f01149216bc4cb64fbb6"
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
  "timestamp": "2026-12-05T21:13:37Z"
}
```

## Entry 2026-12-05T21:14:08Z (consumption)

```json
{
  "authorization_id": "a1a4db8412d54fe8828e243c8657855f",
  "authorization_timestamp": "2026-12-05T21:10:26Z",
  "experiment_id": "f-07a-fidelity-v1",
  "kind": "consumption",
  "plan_sha256": "fe2f70d5778c98f29fdbf9e6d1d78d3f93d454eb71957c602d9c4a3f6621bd1c",
  "step": "gpu:f-07a-fidelity-v1",
  "timestamp": "2026-12-05T21:14:08Z"
}
```

## Entry 2026-12-05T21:15:46Z (run)

```json
{
  "command": "/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --version && /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f07a-kmid-on-updiag --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w5-r1/home --mkdir /var/lib/foxfire/runs/cf-w5-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag --mkdir /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1 --stdout-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-on-updiag.stdout --stderr-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-on-updiag.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag/f07a-kmid-on-updiag -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/firebreak/workloads/novel_code-8K-0.ids --max-context 8192 --kv fp16 --spec 2 --drafter mtp --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --diag-logits /var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag/logits.f32 --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f07a-kmid-off-updiag --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w5-r1/home --mkdir /var/lib/foxfire/runs/cf-w5-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag --mkdir /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1 --stdout-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-off-updiag.stdout --stderr-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-off-updiag.stderr --expect experts live in VRAM --expect session is up --expect prompt experts --expect fused flat NVFP4 --expect MMQ|mmq --expect NVFP4|nvfp4 -- /nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys profile --trace=cuda,nvtx,osrt --cuda-graph-trace=node --sample=none --cpuctxsw=none --duration=150 --force-overwrite=true --export=sqlite -o /var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag/f07a-kmid-off-updiag -- /nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2/bin/basalt --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --tokens-file results/wildfire/firebreak/workloads/novel_code-8K-0.ids --max-context 8192 --kv fp16 --spec 2 --drafter mtp --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --diag-logits /var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag/logits.f32 --max-new 64 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f07a-tf-up-w1 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w5-r1/home --mkdir /var/lib/foxfire/runs/cf-w5-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w1 --mkdir /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1 --stdout-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w1.stdout --stderr-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w1.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7667 score_top=256 ppl_t=1 --ids-file results/wildfire/firebreak/workloads/novel_code-8K-0.forced.ids --out-dir /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w1 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w1/f07a-tf-up-w1.ppl.tsv -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w1/f07a-tf-up-w1.ppl.tsv --drafter mtp && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f07a-tf-up-w4 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w5-r1/home --mkdir /var/lib/foxfire/runs/cf-w5-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w4 --mkdir /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1 --stdout-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w4.stdout --stderr-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w4.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7667 score_top=256 ppl_t=4 --ids-file results/wildfire/firebreak/workloads/novel_code-8K-0.forced.ids --out-dir /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w4 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w4/f07a-tf-up-w4.ppl.tsv -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w4/f07a-tf-up-w4.ppl.tsv --drafter mtp && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f07a-tf-up-w8 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w5-r1/home --mkdir /var/lib/foxfire/runs/cf-w5-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w8 --mkdir /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1 --stdout-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w8.stdout --stderr-file /var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w8.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/serve_stdin.py --gen GEN 1 temperature=0 score=7667 score_top=256 ppl_t=8 --ids-file results/wildfire/firebreak/workloads/novel_code-8K-0.forced.ids --out-dir /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w8 --timeout 80 --require-done --require-file /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w8/f07a-tf-up-w8.ppl.tsv -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --serve --model /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --max-context 8192 --kv fp16 --prefill 256 --greedy --gpu 0 --vram-reserve-mib 1024 --expert-profile results/firstlight/expert-profile-qwen4exp-40x256.prof --ppl-out /var/lib/foxfire/runs/cf-w5-r1/f07a-tf-up-w8/f07a-tf-up-w8.ppl.tsv --drafter mtp",
  "duration_s": 98.65,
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
        "bytes": 32475,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/novel_code-8K-0.ids",
        "sha256": "614838423a85160c8b75585b0d76c3d96737c4860cd4200bc5e89d959810b928"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 6421,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/logits_compare.py",
        "sha256": "9e31dd3577fb2582be3c9e95b6925c492658d2dbfadd81316b23af3e009bdb68"
      },
      {
        "bytes": 33038,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/novel_code-8K-0.forced.ids",
        "sha256": "a0fd931aff7644024750fba4c6a7b67f0379b7ee91bb40b486a675ecfc9a6378"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 19636,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "384442b1b9aee3c9f42cec9bc955a96e40136fe464932af0bb96252bc8f80065"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 6382,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/f_gates.py",
        "sha256": "86974bf91a4519ace069a4b4f3129d3a9f30e7e24e5bfa9cf862ac09a1489f3b"
      },
      {
        "bytes": 247339012,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/ysbdnjbczs17ym7d8ndfp4hv73dcn07f-basalt-qwen4-upstream-diag-0.6.2",
        "sha256": "e0545006c961099c014b5ec1211207cc92333390530cff3d94ef8ecf912f69db"
      },
      {
        "bytes": 2249,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-diag-closure-manifest.txt",
        "sha256": "061e861f3044302c47b1a11926633a5768b6e6c6d399f7b130d6b22fc85cd48a"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 1285482920,
        "files": 3425,
        "kind": "tree",
        "path": "/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425",
        "sha256": "327953ca5715c42f25fbf725579c3fdf8a75e93e562d18d0291d84994b6bbb1e"
      }
    ],
    "plan_sha256": "fe2f70d5778c98f29fdbf9e6d1d78d3f93d454eb71957c602d9c4a3f6621bd1c"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-off-updiag.stderr": {
      "bytes": 14247,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-off-updiag.stderr",
      "sha256": "23be43f81500611015c7e23d4599e50c6087b7b71c0406c301259ad78a7f0f38"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-off-updiag.stdout": {
      "bytes": 44749,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-off-updiag.stdout",
      "sha256": "d230fd5c3941dfdb83504bfa7d114e010f4c6e47909a1d01e54f86ecec1c93de"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-off-updiag.stdout.gpu.jsonl": {
      "bytes": 7259,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-off-updiag.stdout.gpu.jsonl",
      "sha256": "140294aeebe824a96a0c521ed6a49047f4f32947091b66892400b32c66de9f04"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-on-updiag.stderr": {
      "bytes": 14246,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-on-updiag.stderr",
      "sha256": "14675976914eec393b554bebfd6a29429151720918d3e674451ebed6512e4475"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-on-updiag.stdout": {
      "bytes": 44590,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-on-updiag.stdout",
      "sha256": "2c833be8c37c4f8c633c8b9eb7edab8b9b85db0eb51ee34d05ee17e497382223"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-on-updiag.stdout.gpu.jsonl": {
      "bytes": 7273,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-kmid-on-updiag.stdout.gpu.jsonl",
      "sha256": "df3de34deaaef58bdf3c7e6783a609cba9307097fdb215b8341e3b1b84fd76d1"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w1.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w1.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w1.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w1.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w1.stdout.gpu.jsonl": {
      "bytes": 4645,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w1.stdout.gpu.jsonl",
      "sha256": "5ab7fe91a100dbf9a3716a17ef833eb3d3704c3fc1f3213c3dea4b8fb99aace0"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w4.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w4.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w4.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w4.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w4.stdout.gpu.jsonl": {
      "bytes": 4488,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w4.stdout.gpu.jsonl",
      "sha256": "cadec1e4d5d10fa0e3411724c1d9ce0e28f2a1097117f56568e3d953fb777f35"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w8.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w8.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w8.stdout": {
      "bytes": 81,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w8.stdout",
      "sha256": "2f54c54fc6c6d83ad4e3e2ad7cfd799656e50594f4e85e8d55f7f7ac1a1c302f"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w8.stdout.gpu.jsonl": {
      "bytes": 4489,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f-07a-fidelity-v1/f07a-tf-up-w8.stdout.gpu.jsonl",
      "sha256": "40c5677191258fc62d5ff14f48d9f2bd328a8ef531044cf2bab284ffc8d82a45"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag/f07a-kmid-off-updiag.nsys-rep": {
      "bytes": 32027511,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag/f07a-kmid-off-updiag.nsys-rep",
      "sha256": "5de2e6a124d7d42153a248ff1c59cb3cbe614b1f6e40011d0f36652d0c65c6b6"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag/f07a-kmid-off-updiag.sqlite": {
      "bytes": 105402368,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag/f07a-kmid-off-updiag.sqlite",
      "sha256": "a34576ffe65e76aa48efed7115e594b36af4df5610a4df99a43d177f72a7c247"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag/logits.f32": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-off-updiag/logits.f32"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag/f07a-kmid-on-updiag.nsys-rep": {
      "bytes": 31932875,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag/f07a-kmid-on-updiag.nsys-rep",
      "sha256": "9dfdddf102e4fd0bea37e75b304f32edb0f0fb481ae18e103bfe1efbfb32aab3"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag/f07a-kmid-on-updiag.sqlite": {
      "bytes": 105164800,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag/f07a-kmid-on-updiag.sqlite",
      "sha256": "6c8bff95811fbc13a94a71fc605d018c0d5d0af937bb356ec654f10d9acc836b"
    },
    "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag/logits.f32": {
      "kind": "missing",
      "path": "/var/lib/foxfire/runs/cf-w5-r1/f07a-kmid-on-updiag/logits.f32"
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
  "timestamp": "2026-12-05T21:15:46Z"
}
```

## Entry 2026-12-05T21:26:49Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "bab7148ccec94155bd9068ecd156a865",
  "experiment_id": "f-06-six-agent-sustained-v1",
  "kind": "authorization",
  "note": "FIREBREAK Campaign F window 6; entered by the agent on the owner's explicit instruction (2026-12-05); window 6; manifest=7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896 archive=c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72",
  "plan_sha256": "bf63526bed7938c4a87d2446756e36c2c0dc20dac9fa7587a4028e0ae7002c99",
  "single_use": true,
  "step": "gpu:f-06-six-agent-sustained-v1",
  "timestamp": "2026-12-05T21:26:49Z"
}
```

## Entry 2026-12-05T21:27:49Z (consumption)

```json
{
  "authorization_id": "bab7148ccec94155bd9068ecd156a865",
  "authorization_timestamp": "2026-12-05T21:26:49Z",
  "experiment_id": "f-06-six-agent-sustained-v1",
  "kind": "consumption",
  "plan_sha256": "bf63526bed7938c4a87d2446756e36c2c0dc20dac9fa7587a4028e0ae7002c99",
  "step": "gpu:f-06-six-agent-sustained-v1",
  "timestamp": "2026-12-05T21:27:49Z"
}
```

## Entry 2026-12-05T21:41:59Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f06-agents6-s0-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w6-r1/home --mkdir /var/lib/foxfire/runs/cf-w6-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-s0-up --mkdir /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1 --stdout-file /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-s0-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-s0-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/agent_load.py --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-s0-up --agents 6 --seed 20260101 --warmup 30 --measure 240 --drain 30 --draft-log /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-s0-up/f06-agents6-s0-up.draft.log --workloads results/wildfire/firebreak/workloads -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 16384 --spec 0 --prefill 256 --max-running 6 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv nvfp4 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f06-agents6-mtp2-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w6-r1/home --mkdir /var/lib/foxfire/runs/cf-w6-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-mtp2-up --mkdir /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1 --stdout-file /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp2-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp2-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/agent_load.py --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-mtp2-up --agents 6 --seed 20260101 --warmup 30 --measure 240 --drain 30 --draft-log /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-mtp2-up/f06-agents6-mtp2-up.draft.log --workloads results/wildfire/firebreak/workloads --speculative -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 16384 --spec 2 --prefill 256 --max-running 6 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv nvfp4 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-mtp2-up/f06-agents6-mtp2-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f06-agents6-mtp4-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w6-r1/home --mkdir /var/lib/foxfire/runs/cf-w6-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-mtp4-up --mkdir /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1 --stdout-file /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp4-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp4-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/agent_load.py --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-mtp4-up --agents 6 --seed 20260101 --warmup 30 --measure 240 --drain 30 --draft-log /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-mtp4-up/f06-agents6-mtp4-up.draft.log --workloads results/wildfire/firebreak/workloads --speculative -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 16384 --spec 4 --prefill 256 --max-running 6 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv nvfp4 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w6-r1/f06-agents6-mtp4-up/f06-agents6-mtp4-up.draft.log",
  "duration_s": 849.65,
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
        "bytes": 12069,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agent_load.py",
        "sha256": "60aa16426a681417adfba5b543cb99fc9b5eb3b58ac38c4c0b258585c7cee412"
      },
      {
        "bytes": 9440,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_bench_client.py",
        "sha256": "c2e1a27f2f0409acd9e267c82c02e1ca80691eea2e39fb7155685b48cd8de73f"
      },
      {
        "bytes": 25117,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/task_eval.py",
        "sha256": "f4db9172b54a92a775414553ab2e0cd3a74f80c005eada69bd4238227fb1341a"
      },
      {
        "bytes": 27690,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/workloads/workloads.json",
        "sha256": "af008d31909467fb460ef0c030a7978f2726ab3c3558d8cf7e78ebd8ed84ebb4"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 19636,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "384442b1b9aee3c9f42cec9bc955a96e40136fe464932af0bb96252bc8f80065"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 6382,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/f_gates.py",
        "sha256": "86974bf91a4519ace069a4b4f3129d3a9f30e7e24e5bfa9cf862ac09a1489f3b"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "bf63526bed7938c4a87d2446756e36c2c0dc20dac9fa7587a4028e0ae7002c99"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp2-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp2-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp2-up.stdout": {
      "bytes": 194,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp2-up.stdout",
      "sha256": "b9589beb0aea6b8864f975fa38f675f70421d64d16c33583bfb3c411f4829e34"
    },
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp2-up.stdout.gpu.jsonl": {
      "bytes": 86821,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp2-up.stdout.gpu.jsonl",
      "sha256": "31613cedef89c0c68be2a33537740af26ad9c75ad73e66e8fe01dce7cebc3d3d"
    },
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp4-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp4-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp4-up.stdout": {
      "bytes": 194,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp4-up.stdout",
      "sha256": "b600837b0e40432522b79c50ada67e0c82fb8ef55b3443e834cbf9963b9811e0"
    },
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp4-up.stdout.gpu.jsonl": {
      "bytes": 85687,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-mtp4-up.stdout.gpu.jsonl",
      "sha256": "745bbf13e1a4d97140915536cc77e3cb090f6871da2198a74757729d65b56d53"
    },
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-s0-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-s0-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-s0-up.stdout": {
      "bytes": 189,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-s0-up.stdout",
      "sha256": "b8ec91b634ea3f9f60cbcf0da802f55c536333f81f74c825f2d23752c9684ce3"
    },
    "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-s0-up.stdout.gpu.jsonl": {
      "bytes": 89361,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w6-r1/f-06-six-agent-sustained-v1/f06-agents6-s0-up.stdout.gpu.jsonl",
      "sha256": "d00a7ade252ad4c52509b3774439726f047d975e0e6ad6ba9a8922af593125c3"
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
  "timestamp": "2026-12-05T21:41:59Z"
}
```

## Entry 2026-12-05T21:44:07Z (authorization)

```json
{
  "approved_by": "celes (owner)",
  "auth_id": "a684d0184e434e2d9ac8ee07cb1bb18a",
  "experiment_id": "f-07b-task-quality-v1",
  "kind": "authorization",
  "note": "FIREBREAK Campaign F window 7; entered by the agent on the owner's explicit instruction (2026-12-05); window 7; manifest=7f6d5086dce140361048b83f0e07af5c5d9ad4f0a31d605e3c78b161a25ba896 archive=c9c991c57526a6d56fd5c9014848b31f161840c99fbaaf8dfa64044e7df1e5e7 controller=d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5 packs=6dd4272a/7782d445 engines=2a4a5a79/91d60ed1/1aa0d213/3c730a72",
  "plan_sha256": "487b05ead1ba785670efaed60e4f1e232507a55a1c6b626069026e126aa1f27a",
  "single_use": true,
  "step": "gpu:f-07b-task-quality-v1",
  "timestamp": "2026-12-05T21:44:07Z"
}
```

## Entry 2026-12-05T21:45:07Z (consumption)

```json
{
  "authorization_id": "a684d0184e434e2d9ac8ee07cb1bb18a",
  "authorization_timestamp": "2026-12-05T21:44:07Z",
  "experiment_id": "f-07b-task-quality-v1",
  "kind": "consumption",
  "plan_sha256": "487b05ead1ba785670efaed60e4f1e232507a55a1c6b626069026e126aa1f27a",
  "step": "gpu:f-07b-task-quality-v1",
  "timestamp": "2026-12-05T21:45:07Z"
}
```

## Entry 2026-12-05T21:46:29Z (run)

```json
{
  "command": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt --version && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f07b-tasks-s0-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w7-r1/home --mkdir /var/lib/foxfire/runs/cf-w7-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w7-r1/f07b-tasks-s0-up --mkdir /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1 --stdout-file /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-s0-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-s0-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/task_eval.py run --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w7-r1/f07b-tasks-s0-up --tasks st-person,st-invoice,st-ticket,tc-weather,tc-stock,tc-event,co-fizz,co-merge,co-roman,co-wordfreq,rt-8k-d25,rt-8k-d75,rt-32k-d25,rt-32k-d75 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 40960 --spec 0 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f07b-tasks-mtp2-up --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w7-r1/home --mkdir /var/lib/foxfire/runs/cf-w7-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w7-r1/f07b-tasks-mtp2-up --mkdir /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1 --stdout-file /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up.stdout --stderr-file /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/task_eval.py run --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w7-r1/f07b-tasks-mtp2-up --tasks st-person,st-invoice,st-ticket,tc-weather,tc-stock,tc-event,co-fizz,co-merge,co-roman,co-wordfreq,rt-8k-d25,rt-8k-d75,rt-32k-d25,rt-32k-d75 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 40960 --spec 2 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv fp16 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w7-r1/f07b-tasks-mtp2-up/f07b-tasks-mtp2-up.draft.log && /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/baseline_harness.py run --step f07b-tasks-mtp2-up-kvnvfp4 --smi-interval 0.5 --mkdir /var/lib/foxfire/runs/cf-w7-r1/home --mkdir /var/lib/foxfire/runs/cf-w7-r1/tmp --mkdir /var/lib/foxfire/runs/cf-w7-r1/f07b-tasks-mtp2-up-kvnvfp4 --mkdir /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1 --stdout-file /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up-kvnvfp4.stdout --stderr-file /var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up-kvnvfp4.stderr -- /nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3 tools/wildfire/task_eval.py run --base-url http://127.0.0.1:18190 --out /var/lib/foxfire/runs/cf-w7-r1/f07b-tasks-mtp2-up-kvnvfp4 --tasks st-person,st-invoice,st-ticket,tc-weather,tc-stock,tc-event,co-fizz,co-merge,co-roman,co-wordfreq,rt-8k-d25,rt-8k-d75,rt-32k-d25,rt-32k-d75 -- /nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2/bin/basalt serve /var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt --python /nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3 --port 18190 --max-context 40960 --spec 2 --prefill 256 --max-running 1 --gpu 0 --vram-reserve-mib 1024 --expert-profile /var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof --kv nvfp4 --drafter mtp --draft-log /var/lib/foxfire/runs/cf-w7-r1/f07b-tasks-mtp2-up-kvnvfp4/f07b-tasks-mtp2-up-kvnvfp4.draft.log",
  "duration_s": 81.23,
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
        "bytes": 25117,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/task_eval.py",
        "sha256": "f4db9172b54a92a775414553ab2e0cd3a74f80c005eada69bd4238227fb1341a"
      },
      {
        "bytes": 1249,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/firebreak/f07-task-subset.json",
        "sha256": "f2d767f2af1b49625bdb31b24fc54c94a75cf2da6a9db5d0f52712b2d8a74a72"
      },
      {
        "bytes": 81940,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/firstlight/expert-profile-qwen4exp-40x256.prof",
        "sha256": "bcefd99cd398ce35a8ca88db25bb6dc51027aa7fbb75e0968984f90eccf56b02"
      },
      {
        "bytes": 13686,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/baseline_harness.py",
        "sha256": "b87099d5bb7677f15372bdafc74afb89c57bbba69d28bcabd7fa96a088aec51a"
      },
      {
        "bytes": 19636,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/spec_counters.py",
        "sha256": "384442b1b9aee3c9f42cec9bc955a96e40136fe464932af0bb96252bc8f80065"
      },
      {
        "bytes": 7511,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/serve_stdin.py",
        "sha256": "90ae1788012909ba5935e95f7b890b448b4e0bde1560fb62bf46e4ae06dbebb7"
      },
      {
        "bytes": 5208,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/agreement_parse.py",
        "sha256": "e111c74c4a94b0a967f6e675ffcdcbff63464986e91e32133eb54b90f9a467c9"
      },
      {
        "bytes": 10826,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/divergence.py",
        "sha256": "f2eea1d19d551f7c928d4b85dfbfb7c60e75f9b32a79f2a822ae1417bdce5605"
      },
      {
        "bytes": 6382,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/tools/wildfire/f_gates.py",
        "sha256": "86974bf91a4519ace069a4b4f3129d3a9f30e7e24e5bfa9cf862ac09a1489f3b"
      },
      {
        "bytes": 247334860,
        "files": 361,
        "kind": "tree",
        "path": "/nix/store/3wvf43i6l1j0qi4wxds6wc2hlydy0aik-basalt-qwen4-upstream-assimilation-0.6.2",
        "sha256": "ea49a3af44862129b9afab5594a4eaad4d1d15642985d3ea00ee19222080582a"
      },
      {
        "bytes": 2257,
        "kind": "file",
        "path": "/var/lib/foxfire/repo/results/wildfire/closure/upstream-assimilation-closure-manifest.txt",
        "sha256": "054e07d3067076c1ec2391a530a594892e3366803c46849f45fef6e183ff9109"
      },
      {
        "bytes": 20983015,
        "files": 189,
        "kind": "tree",
        "path": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
        "sha256": "8cf58cc27b02676a8b0a18c819cb7b972c6bc352843a3292d53c20a99bf8b5d8"
      }
    ],
    "plan_sha256": "487b05ead1ba785670efaed60e4f1e232507a55a1c6b626069026e126aa1f27a"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up-kvnvfp4.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up-kvnvfp4.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up-kvnvfp4.stdout": {
      "bytes": 195,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up-kvnvfp4.stdout",
      "sha256": "213ef39cef0a068d4df6261cbb4529b8ab07080cd9b33441738fb96854a92d64"
    },
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up-kvnvfp4.stdout.gpu.jsonl": {
      "bytes": 6928,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up-kvnvfp4.stdout.gpu.jsonl",
      "sha256": "faff18d64dedd275ac2504b94a8d9167312489b9a713f2fc6f3c650ebb6fe5f9"
    },
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up.stdout": {
      "bytes": 195,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up.stdout",
      "sha256": "213ef39cef0a068d4df6261cbb4529b8ab07080cd9b33441738fb96854a92d64"
    },
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up.stdout.gpu.jsonl": {
      "bytes": 6774,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-mtp2-up.stdout.gpu.jsonl",
      "sha256": "e85446d42f85ac537257b49a8562ed4ed97fc55f762de04acdc04b93adae2902"
    },
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-s0-up.stderr": {
      "bytes": 0,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-s0-up.stderr",
      "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
    },
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-s0-up.stdout": {
      "bytes": 195,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-s0-up.stdout",
      "sha256": "213ef39cef0a068d4df6261cbb4529b8ab07080cd9b33441738fb96854a92d64"
    },
    "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-s0-up.stdout.gpu.jsonl": {
      "bytes": 10627,
      "kind": "file",
      "path": "/var/lib/foxfire/runs/cf-w7-r1/f-07b-task-quality-v1/f07b-tasks-s0-up.stdout.gpu.jsonl",
      "sha256": "912f77c3d82b000eb00317df00198b5d189d4fb1b1c74f7e5f7da22bfffbe654"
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
  "timestamp": "2026-12-05T21:46:29Z"
}
```

## Entry 2026-12-05T22:52:47Z (run)

```json
{
  "command": "test-invariant correction (CPU only, no GPU, no engine): tests/wildfire/test_campaign_f.py pre-execution ledger invariants restated for the post-Campaign-F ledger, approved by the owner (2026-12-05)",
  "duration_s": 0.0,
  "inputs": {
    "base_commit_of_change": "56e4141",
    "freeze_commit": "b87b441",
    "test_file": {
      "path": "tests/wildfire/test_campaign_f.py",
      "sha256": "a533ab3c2563e29678a78c605bf8561f9881b2f6b643f1aa1d841abf763ca42b"
    }
  },
  "kind": "run",
  "outcome": "test-invariant correction",
  "outputs": {
    "change": "three tests asserted the ledger as of the Campaign F freeze (manifest ledger_untouched equal to the current ledger; no ledger authorization matching an F plan). f945ad3 appended the Campaign F windows' authorizations, consumptions and runs, so they failed on d526533. Now: the ledger at b87b441 equals the manifest's ledger_untouched and is a byte prefix of the current ledger (its entries unchanged and first); every authorization matching an F plan is recorded after the freeze, binds that plan's experiment id and step, is single_use, and is consumed at most once; no pre-freeze authorization names an F plan. Every other invariant is unchanged; the v1-unused check now also reads consumption.authorization_id. No existing ledger entry was edited.",
    "verification": "bash tools/wildfire/run_checks.sh exit 0 before this entry (pytest exit 0, deploy 18/18)"
  },
  "revisions": {
    "python": "3.14 (.venv)"
  },
  "timestamp": "2026-12-05T22:52:47Z"
}
```

## Entry 2026-12-05T23:13:56Z (run)

```json
{
  "command": "FOXFIRE Phase 2 (CPU only, no GPU, no ssh, no engine): upstream audit, designs, Campaign G plans frozen and certified, owner authorization request generated (not authorized, not recorded)",
  "duration_s": 0.0,
  "inputs": {
    "base_commit": "f3d3a3d",
    "generator": {
      "path": "tools/wildfire/gen_campaign_g.py",
      "sha256": "7a58077af37b29f435206e19e2328fdb5c714e1870598cb2a964c5de14085758"
    },
    "identities": {
      "path": "results/wildfire/gridlock/frozen-identities.json",
      "sha256": "80fe2b9c07a8a8686b7d8de14715ce5ba0a8a39f3070559b7ca74df4e199f649"
    },
    "manifest": {
      "path": "results/wildfire/gridlock/frozen-plans.json",
      "sha256": "4e9b202fef1cc3faf2ac31227820f200a54e7369a6e0c2cfed6c4f6aee7e7604"
    }
  },
  "kind": "run",
  "outcome": "prepared, not authorized",
  "outputs": {
    "authorizations_recorded": 0,
    "dflash2_performance_window": "HELD (Campaign F window 2)",
    "docs": [
      "docs/FOXFIRE_UPSTREAM_BATCHING_AUDIT.md",
      "docs/FOXFIRE_INKLING_MATCHED_DESIGN.md",
      "docs/FOXFIRE_SCHEDULING_CANDIDATES.md",
      "docs/FOXFIRE_FINDINGS_PRESERVED.md",
      "docs/FOXFIRE_OWNER_AUTHORIZATION_REQUEST.md",
      "docs/FOXFIRE_GRIDLOCK_PREP_RESULTS.md"
    ],
    "gpu_or_ssh_actions": 0,
    "plans": 12,
    "verification": "bash tools/wildfire/run_checks.sh exit 0 before this entry (pytest 1339 passed, 2 skipped; deploy 18/18); preflight.py exit 0; gen_campaign_g.py --check 0",
    "windows": 6,
    "worst_case_window_s": "2078 to 2614 of 2700 (includes the 210 s reserve and 30 s start margin)"
  },
  "revisions": {
    "ledger_base_commit": "f3d3a3d",
    "python": "3.14 (.venv)"
  },
  "timestamp": "2026-12-05T23:13:56Z"
}
```

## Entry 2026-12-06T01:02:05Z (run)

```json
{
  "command": "FOXFIRE Campaign G host-frozen authorization request (CPU doc and test; read-only ssh inspection only; no GPU, no engine, no production stop, no chat request)",
  "duration_s": 0.0,
  "inputs": {
    "archive_sha256": "6d70cd718770a44e73b3a57510d3112690c48e8a9400f10bed06ce4a86758f96",
    "host_manifest_copy": {
      "path": "results/wildfire/campaign-g/host/cg-host-frozen-plans.json",
      "sha256": "c8b18204dd1734d8c5aa4f5c2acc66c6e0e8194afcd511d627086a45b5539a8b"
    },
    "host_manifest_sha256": "c8b18204dd1734d8c5aa4f5c2acc66c6e0e8194afcd511d627086a45b5539a8b",
    "host_staging": {
      "path": "results/wildfire/campaign-g/host/host-staging.json",
      "sha256": "f58a7e7ddaa6a7b5cb46e5468f5c3ce49ebaab4990d83d09e9f3b58775b318f3"
    },
    "staged_source_commit": "768d4029a0ab4ed161b32df066987fa874881ad3"
  },
  "kind": "run",
  "outcome": "requested, not authorized",
  "outputs": {
    "authorizations_recorded": 0,
    "dflash2_performance_window": "HELD (Campaign F window 2: F-03, F-04)",
    "doc": {
      "path": "docs/FOXFIRE_CAMPAIGN_G_HOST_FROZEN_AUTHORIZATION_REQUEST.md",
      "sha256": "209a5df6cb5034fef99936109ad8020d4ebcf42673acc4ea48e12a4b039d40b0"
    },
    "note": "staging entry; this commit is not staged on the host (host repo is 768d402)",
    "plans": 12,
    "test": {
      "path": "tests/wildfire/test_foxfire_host_frozen_request.py",
      "sha256": "006cc6cd8eaba398c15562542d9c35ccef20cbb1879cb1ac977f7d4df1e6f4f0"
    },
    "windows": 6
  },
  "revisions": {
    "python": "3.13 (.venv)"
  },
  "timestamp": "2026-12-06T01:02:05Z"
}
```
## Entry 2026-12-06T06:41:26Z (run)
```json
{
  "command": "FOXFIRE Stage E: Campaign H prepared, host-frozen on esnixi and a NOT AUTHORIZED request written (CPU generator and tests; read-only and staging ssh to esnixi: archive install, UPGL nix copy from gremlin-1, campaign.env UPGL lines, campaign.py freeze, bound stage scripts, validate; no GPU, no engine run, no production stop or traffic, no chat request)",
  "duration_s": 0.0,
  "inputs": {
    "archive_sha256": "02b90956dddd1212cf258f6c228c1d7e2e7d04acd8240af20a2ca1b8c6742797",
    "controller_sha256": "d37f3addceaf14b94efe5fdaec69e62baed60a2f730ee98cda844f0ec5fe02f5",
    "generator": {
      "path": "tools/wildfire/gen_campaign_h.py",
      "sha256": "1a2b6138e7a0bbbc542174d1ad095a758b5205723e8ee544d07c7f05866b9b01"
    },
    "host_manifest_copy": {
      "path": "results/wildfire/campaign-h/host/ch-host-frozen-plans.json",
      "sha256": "149abbd64db8e7b8c107c4081b8a6b09cf4659866fb9db1837dc89c7b86ab135"
    },
    "host_staging": {
      "path": "results/wildfire/campaign-h/host/host-staging.json",
      "sha256": "300a9606c41226847fcafb5e0294fcfb341547aeeca30f6128bad5e1a79cbe8b"
    },
    "manifest": {
      "path": "results/wildfire/gridlock-h/frozen-plans.json",
      "sha256": "a73534fb411b98858c93acad46e6de54360dc85dcbd7b599975bb9622ebced2f"
    },
    "staged_source_commit": "7a7ea9f3ed3ebdd32c2f7ddbfad0ab8e4069c395"
  },
  "kind": "run",
  "outcome": "prepared, host-frozen, requested, not authorized",
  "outputs": {
    "authorizations_recorded": 0,
    "campaign": "foxfire-gridlock-h-v1",
    "dflash2_performance_window": "HELD (Campaign F window 2: F-03, F-04)",
    "doc": {
      "path": "docs/FOXFIRE_CAMPAIGN_H_HOST_FROZEN_AUTHORIZATION_REQUEST.md",
      "sha256": "1b1f1ccc62e11cff211c9eafae91f713d360026beb9cad35be12329e58dc3a92"
    },
    "gpu_actions": 0,
    "host_ledger_decision": "the live host ledger (743,621 B, 153 entries incl. Campaign G authorizations and runs, sha256 e8e88e0f...) was carried forward byte for byte into the new repository; this CPU ledger lacks those entries and was not merged; neither is a prefix of the other",
    "host_plan_sha256": {
      "h-01-instrumentation-validation-v1": "cad6f8a6d3c68ad8ad3e5ce1c9c6fdd76dd95577145a8bc14e212d52d5fab9f8",
      "h-02-dflash2-natural-gate-v1": "6882b175997b578309794982b4078936761139a45bd6fc46cbd3be157947026e",
      "h-03-first-draft-capture-v1": "a723f3316a3f40ce3be1690c48bf0334a5806201c10c3c9afff6c3f67a7a8124",
      "h-04-concurrency-s0-v1": "bc59f5323dee1bed1763da556fc89a299c8ec6eb6c8cc160e5e3c7f2bd7364a9",
      "h-05-concurrency-mtp2-v1": "03b9ca83e983e8395a806d2b3607e38018076dc5c5b5d895f1f4c476ae89daca",
      "h-06-mtp-8k-corrected-v1": "7acafe070808879feec83a0e83940f681fc8737c8011ded8df09b0871af80e70",
      "h-07-mtp-128k-corrected-v1": "1230367e9ee0e3c2670a093bf2213141f9f058d3d0a2bcbbc656f5dbf9e66a1c",
      "h-08-level6-confirmation-v1": "7b1d84bcc2df89115cb88e7540a14b53a2d820e96fed614d100547a66b6f7d28"
    },
    "note": "staging entry; this commit is not staged on the host (host repo is 7a7ea9f). It records no authorization.",
    "plans": 8,
    "single_window_cap_s": 11200,
    "test": {
      "path": "tests/wildfire/test_foxfire_campaign_h_request.py",
      "sha256": "c61506a8e220211d69de1ce5d0196d8cb5798bc5a8d21bda7ebdfc38857481c1"
    },
    "windows": 1
  },
  "revisions": {
    "ledger_base_commit": "fa1f797",
    "python": "3.13 (.venv)"
  },
  "timestamp": "2026-12-06T06:41:26Z"
}
```
## Entry 2026-12-06T10:26:19Z (run)
```json
{
  "command": "FOXFIRE Campaign H final write-up: offline analysis and results document for window ch-w1-r1 (CPU only; no GPU, no host change; no repo code touched, run_checks.sh not run)",
  "duration_s": 0.0,
  "gpu_actions": 0,
  "inputs": {
    "approved_host_manifest_sha256": "1d31542c70fa8afcb95da33fbba4335198d772d13bdd1bc61a614507ffd6797a",
    "campaign_result_sha256": "529833c9f543c50f710ca607e8d5fb36ad8e7546d0b7ca7a6d4547b128288972",
    "host_ledger_final": {
      "appended_entries": 24,
      "bytes": 934471,
      "preserved_prefix_bytes": 743621,
      "preserved_prefix_sha256": "e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703",
      "sha256": "75eaf7e04919bb4bcdb0c9430265486f465b0dcce5b200f7fed75b34785c5282"
    },
    "host_plan_sha256": {
      "h-01-instrumentation-validation-v1": "e272c773018bf22aacfbb4fa7bdb0a5b46928b624d13c54d9d9fdac5a25428d4",
      "h-02-dflash2-natural-gate-v1": "5236eef5fb10babaf1fa7bd51d78d0d3a2085dfbf624be337698738b9fe4d14c",
      "h-03-first-draft-capture-v1": "7df12246b7f245b31b86492bc9d5f19edee0f484414862ccccc6e2f5e59b4426",
      "h-04-concurrency-s0-v1": "5ddeb09ede913573424f4a7c17a6298afa667ee01fe4a67afb1c169c83a07040",
      "h-05-concurrency-mtp2-v1": "8228ecd7bd126de42f16d7caf8f5b14275a02d146ad4f314620edf823105f103",
      "h-06-mtp-8k-corrected-v1": "eec1eb0f9ff84c37bf7a75688619b919c16c720b7c6d88becb5a07ec2b8a4c38",
      "h-07-mtp-128k-corrected-v1": "ecc311cf6440c4da17310a377e00f56e2d0383d1938d5865e51f9f3891cb285a",
      "h-08-level6-confirmation-v1": "8d567ab7728b8d3d0ece66b0c4a92f7a7d7ee5b820ef6479d10b65b9b59ba698"
    },
    "raw_manifest_sha256": "a134a479bf1487af6bfe97e7748269894982ca4b8ad21411d3dead7dfc8c5b4d",
    "verifier_verdict": {
      "failed_check": "no_experimental_process (observer polling shell, pid 3625675)",
      "path": "/var/lib/foxfire/stage/ch-verdict-w1.json",
      "sha256": "b1169b49b20d3788a3084f1e5ac1cb118ce26b0e57234670a3a6253dba1e2eb2",
      "verdict": "RESTORE_FAILED"
    }
  },
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 1074,
    "authorizations_consumed": 8,
    "note": "host ledger is the execution authority; this entry appends to the CPU ledger only; both histories preserved; raw evidence stays gitignored",
    "plan_outcomes": {
      "H-01": "evidence_complete",
      "H-02": "failed",
      "H-03": "evidence_complete",
      "H-04": "failed",
      "H-05": "failed",
      "H-06": "evidence_complete",
      "H-07": "evidence_complete",
      "H-08": "evidence_complete"
    },
    "results_doc": {
      "path": "docs/CAMPAIGN_H_RESULTS.md",
      "sha256": "cd610dc3cdd5cb45bdce4b640257bca0dc566da82f2f0d02e814bfe401f98a00"
    }
  },
  "revisions": {
    "ledger_base_commit": "841b20d"
  },
  "timestamp": "2026-12-06T10:26:19Z"
}
```

## Entry 2026-12-06T20:00:13Z (run)

```json
{
  "command": "WILDFIRE II plan A1 (wf2-a1-repro-c1-c2-v1) executed on host; CPU ledger record (host ledger is the authorization authority; offline analysis only, no GPU action here)",
  "duration_s": 147.0,
  "inputs": {
    "authorization_id": "49c922dfe9a744ac9860bb594700e508",
    "experiment_id": "wf2-a1-repro-c1-c2-v1",
    "host_frozen_manifest_sha256": "2350921180b1437ab91ea4e74c69572ab8e9325b063ca169aada3826e6727e52",
    "host_ledger_immutable_copy_sha256": "e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703",
    "plan_sha256": "826a27b6a2b6bfd68abfc8645e9d103757b2e142843495f4d158a312049bb9a7",
    "raw_manifest_sha256": "c2bb0eb953dda60a55ff4c1151f1fd8832899c1362e8e53677944ee0d0d6d93b",
    "restoration_verdict_sha256": "c65f0931eff28d919fe4e9772dbd3444704aed7fd62884edcb8de3eeda9f83ea"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 147,
    "ceiling_s": 1200,
    "plan_status": "evidence_complete",
    "restoration_verdict": "VERIFIED",
    "results_doc": {
      "path": "docs/WILDFIRE2_RESULTS.md",
      "sha256": "00098cda011f108c9ec2d6cf2d4ea447ac49ec97ed40582e17407ed213f8582a"
    }
  },
  "revisions": {
    "approved_integration_head": "2993a8b",
    "ledger_base_commit": "d5bc43f"
  },
  "timestamp": "2026-12-06T20:00:13Z"
}
```

## Entry 2026-12-06T20:00:13Z (run)

```json
{
  "command": "WILDFIRE II plan C (wf2-c-proposal-reconcile-v1) executed on host; CPU ledger record (host ledger is the authorization authority; offline analysis only, no GPU action here)",
  "duration_s": 115.0,
  "inputs": {
    "authorization_id": "d9c8eaee66fc4296832611bfe4540c3d",
    "experiment_id": "wf2-c-proposal-reconcile-v1",
    "host_frozen_manifest_sha256": "9f3e60ab7cbfc601340b32f4cd50ec09d5fed4228da04d4053edfa7df2b7f5a1",
    "host_ledger_immutable_copy_sha256": "e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703",
    "plan_sha256": "db525aa7fbc5a1c50948858d67111b31158cc66387569391223d179d18877748",
    "raw_manifest_sha256": "6a62cba36dec49ea487b00330eaeca0788727b8ab2ec50a24c6d77e7f1aa8dc3",
    "restoration_verdict_sha256": "1cd7ae4b7ecbfeb62eddda4eaccd79112e07b0aa9222f58381cc5e00e043998f"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 115,
    "ceiling_s": 1300,
    "plan_status": "experimental_failed_no_proceed",
    "restoration_verdict": "VERIFIED",
    "results_doc": {
      "path": "docs/WILDFIRE2_RESULTS.md",
      "sha256": "00098cda011f108c9ec2d6cf2d4ea447ac49ec97ed40582e17407ed213f8582a"
    }
  },
  "revisions": {
    "approved_integration_head": "2993a8b",
    "ledger_base_commit": "d5bc43f"
  },
  "timestamp": "2026-12-06T20:00:13Z"
}
```

## Entry 2026-12-06T20:00:13Z (run)

```json
{
  "command": "WILDFIRE II plan E-A (wf2-e1a-prefill-32k-v1) executed on host; CPU ledger record (host ledger is the authorization authority; offline analysis only, no GPU action here)",
  "duration_s": 90.0,
  "inputs": {
    "authorization_id": "b04451838ef143f28461ee0dc63255ca",
    "experiment_id": "wf2-e1a-prefill-32k-v1",
    "host_frozen_manifest_sha256": "e79f5b07cebe59d1e2a3e1ba9674aa890f5ef0a757b6b4b79fca2ae41a017f33",
    "host_ledger_immutable_copy_sha256": "e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703",
    "plan_sha256": "0e84ee5e2287f8f66631deb1cff777477e605e52d0cd4fba5078eeba6fc96db8",
    "raw_manifest_sha256": "4e7d1cf1d81d5f7458acba0ecf5cb96b7d425d2ab7b37658cd70355f272affa4",
    "restoration_verdict_sha256": "f730cf2bc8b1c23ee086831fd3e327398b0217a891ba382fe1a96bfc15c39c25"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 90,
    "ceiling_s": 5100,
    "plan_status": "experimental_failed",
    "restoration_verdict": "VERIFIED",
    "results_doc": {
      "path": "docs/WILDFIRE2_RESULTS.md",
      "sha256": "00098cda011f108c9ec2d6cf2d4ea447ac49ec97ed40582e17407ed213f8582a"
    }
  },
  "revisions": {
    "approved_integration_head": "2993a8b",
    "ledger_base_commit": "d5bc43f"
  },
  "timestamp": "2026-12-06T20:00:13Z"
}
```

## Entry 2026-12-06T20:00:13Z (run)

```json
{
  "command": "WILDFIRE II plan B1 (wf2-b1-gridlock-traces-h-config-v1) executed on host; CPU ledger record (host ledger is the authorization authority; offline analysis only, no GPU action here)",
  "duration_s": 265.0,
  "inputs": {
    "authorization_id": "125e7aaabc294f9d809312168bc35684",
    "experiment_id": "wf2-b1-gridlock-traces-h-config-v1",
    "host_frozen_manifest_sha256": "cc55c5a5165f0b37fa6a1f75731219d5c35f393d68f005c4ec487a97a8bf4747",
    "host_ledger_immutable_copy_sha256": "e8e88e0fc7ebe1d8b7ae6d110c6385cde5524457d553a39eb7078722eae42703",
    "plan_sha256": "02bf04e09949dde3c30d25e46328f1148b40568da2d2ed9b85c94227046e544b",
    "raw_manifest_sha256": "413fb44720fb361f462efd24228aa375bcd20ab09b45b544316efc98f7c22788",
    "restoration_verdict_sha256": "47fa609efcb143c6a0e35539cf4d6c3f622544e4aa885d7d0cc26fcb70ab3728"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 265,
    "ceiling_s": 3400,
    "plan_status": "experimental_failed_release_failed",
    "restoration_verdict": "VERIFIED",
    "results_doc": {
      "path": "docs/WILDFIRE2_RESULTS.md",
      "sha256": "00098cda011f108c9ec2d6cf2d4ea447ac49ec97ed40582e17407ed213f8582a"
    }
  },
  "revisions": {
    "approved_integration_head": "2993a8b",
    "ledger_base_commit": "d5bc43f"
  },
  "timestamp": "2026-12-06T20:00:13Z"
}
```

## Entry 2026-12-06T20:00:13Z (run)

```json
{
  "command": "WILDFIRE II plan D1-A (BF16 DFlash2 performance qualification) SKIPPED: Plan C gave no PROCEED; no authorization recorded or consumed, no window",
  "duration_s": 0.0,
  "inputs": {
    "gate": "authorization.md section 1 (D1-A conditional on Plan C PROCEED)",
    "plan_sha256": "5aecaf17d2f557f6693b3e0a5cd0dd6ab3cc1149d9ca443e602a1520e51306c3"
  },
  "kind": "run",
  "outcome": "skipped",
  "outputs": {
    "authorization_recorded": false,
    "consumed": false,
    "gpu_actions": 0,
    "results_doc": {
      "path": "docs/WILDFIRE2_RESULTS.md",
      "sha256": "00098cda011f108c9ec2d6cf2d4ea447ac49ec97ed40582e17407ed213f8582a"
    }
  },
  "revisions": {
    "approved_integration_head": "2993a8b",
    "ledger_base_commit": "d5bc43f"
  },
  "timestamp": "2026-12-06T20:00:13Z"
}
```

## Entry 2026-12-07T14:48:44Z (run)

```json
{
  "command": "FLIGHTCHECK window a3 (wf2-a3-repro-config-v2) executed on host; CPU ledger record (host ledger is authorization authority; this entry only records the pulled evidence)",
  "duration_s": 217.0,
  "inputs": {
    "authorization_id": "2221305d31c2401895a9c0427137e6f0",
    "authorization_text": ".agents/tasks/foxfire-convergence/directive.md Part A (sha256 60e153df09569bad1c3ce487ddf3720d27bc27e6b8076a86fb6ba7b6b3ee94ab)",
    "experiment_id": "wf2-a3-repro-config-v2",
    "host_ledger_start_sha256": "63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a",
    "plan_sha256": "7ecba9f352014f4dee99c13c4d461ddddf09008467c14f7ed1344f93eafa217a",
    "raw_manifest_sha256": "f50e0656d9e88588dd2861c1cc2d8030ec265dc77cefbe507ecdc0bad36624e7",
    "restoration_verdict_sha256": "aa8acdcc859078df3620f2742c9bb2077a92d1b6b4140e7aa4c864c1ffd0e2f4"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 217,
    "ceiling_s": 1200,
    "host_ledger_final_sha256": "16c2802f90ad57d9e89bec2832e4d25320e4b923ccc8143aba9bcf83f3174c74",
    "plan_status": "evidence_complete",
    "restoration_verdict": "VERIFIED",
    "results_doc": {
      "path": "docs/FLIGHTCHECK_RESULTS.md",
      "sha256": "35f7795f131d0e4d083673ec7d895cf912b19c1b076e712d341d3032a98f6680"
    }
  },
  "revisions": {
    "analysis_commit": "316acc4",
    "approved_integration_head": "5926c37"
  },
  "timestamp": "2026-12-07T14:48:44Z"
}
```

## Entry 2026-12-07T14:48:44Z (run)

```json
{
  "command": "FLIGHTCHECK window c (wf2-c-proposal-reconcile-v2) executed on host; CPU ledger record (host ledger is authorization authority; this entry only records the pulled evidence)",
  "duration_s": 114.0,
  "inputs": {
    "authorization_id": "612380056e564f4c931ba3dc2ce4bfc1",
    "authorization_text": ".agents/tasks/foxfire-convergence/directive.md Part A (sha256 60e153df09569bad1c3ce487ddf3720d27bc27e6b8076a86fb6ba7b6b3ee94ab)",
    "experiment_id": "wf2-c-proposal-reconcile-v2",
    "host_ledger_start_sha256": "63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a",
    "plan_sha256": "ead0dc6e9482c09a69fadab53f4e98d6b21dfeb3fad4f5295fe7bf65f9a16b1e",
    "raw_manifest_sha256": "e61cc538ef6afe9604ce3f7afaaf48a2bbcdc5742f860bed81fbdf591edd0186",
    "restoration_verdict_sha256": "66c7688f057f940d8bf3185cbe9f065e53f57353405202982e31357af7cd5ac2"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 114,
    "ceiling_s": 1400,
    "host_ledger_final_sha256": "16c2802f90ad57d9e89bec2832e4d25320e4b923ccc8143aba9bcf83f3174c74",
    "plan_status": "evidence_complete; Plan C verdict proceed",
    "restoration_verdict": "VERIFIED",
    "results_doc": {
      "path": "docs/FLIGHTCHECK_RESULTS.md",
      "sha256": "35f7795f131d0e4d083673ec7d895cf912b19c1b076e712d341d3032a98f6680"
    }
  },
  "revisions": {
    "analysis_commit": "316acc4",
    "approved_integration_head": "5926c37"
  },
  "timestamp": "2026-12-07T14:48:44Z"
}
```

## Entry 2026-12-07T14:48:44Z (run)

```json
{
  "command": "FLIGHTCHECK window ea (wf2-e1a-prefill-32k-v2) executed on host; CPU ledger record (host ledger is authorization authority; this entry only records the pulled evidence)",
  "duration_s": 353.0,
  "inputs": {
    "authorization_id": "3fc0aae3bca34a10b0f0d1da7428c086",
    "authorization_text": ".agents/tasks/foxfire-convergence/directive.md Part A (sha256 60e153df09569bad1c3ce487ddf3720d27bc27e6b8076a86fb6ba7b6b3ee94ab)",
    "experiment_id": "wf2-e1a-prefill-32k-v2",
    "host_ledger_start_sha256": "63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a",
    "plan_sha256": "c6f5cfafb10776185dc902bd56c494963db330d190e08b470efb5fe0cf6393f2",
    "raw_manifest_sha256": "b0cbb66bd7c93555a7a0fab4700c7e2af6178537cc994656a883c1907a4a1993",
    "restoration_verdict_sha256": "4235534a092c642f92b9a0c9d1596bf64a64889ed129d0c53d55d2ec2bccb497"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 353,
    "ceiling_s": 5100,
    "host_ledger_final_sha256": "16c2802f90ad57d9e89bec2832e4d25320e4b923ccc8143aba9bcf83f3174c74",
    "plan_status": "evidence_complete",
    "restoration_verdict": "VERIFIED",
    "results_doc": {
      "path": "docs/FLIGHTCHECK_RESULTS.md",
      "sha256": "35f7795f131d0e4d083673ec7d895cf912b19c1b076e712d341d3032a98f6680"
    }
  },
  "revisions": {
    "analysis_commit": "316acc4",
    "approved_integration_head": "5926c37"
  },
  "timestamp": "2026-12-07T14:48:44Z"
}
```

## Entry 2026-12-07T14:48:44Z (run)

```json
{
  "command": "FLIGHTCHECK window b1 (wf2-b1-gridlock-traces-h-config-v2) executed on host; CPU ledger record (host ledger is authorization authority; this entry only records the pulled evidence)",
  "duration_s": 271.0,
  "inputs": {
    "authorization_id": "cd601146e615412a97babe017d299760",
    "authorization_text": ".agents/tasks/foxfire-convergence/directive.md Part A (sha256 60e153df09569bad1c3ce487ddf3720d27bc27e6b8076a86fb6ba7b6b3ee94ab)",
    "experiment_id": "wf2-b1-gridlock-traces-h-config-v2",
    "host_ledger_start_sha256": "63487a7c51661dade37d288da7fd888904d6b9906d4e2cac359048c417c5665a",
    "plan_sha256": "fee5145d6bb8c2119a5a662c883824967682034ae6e0c649b52dfebf0e363ef2",
    "raw_manifest_sha256": "6897eeb16ebee9b245dbd87e70e8a35c4a8dd781d043760e1a8f5f23508a0b61",
    "restoration_verdict_sha256": "ff79892eca90f23d5ffa93a4f971642f67acb242c523ce97bbc0566cadb0bdfa"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "actual_outage_s": 271,
    "ceiling_s": 3900,
    "host_ledger_final_sha256": "16c2802f90ad57d9e89bec2832e4d25320e4b923ccc8143aba9bcf83f3174c74",
    "plan_status": "experimental_failure: wf2b-b1-node-s0-l1-upgl rc 1",
    "restoration_verdict": "VERIFIED",
    "results_doc": {
      "path": "docs/FLIGHTCHECK_RESULTS.md",
      "sha256": "35f7795f131d0e4d083673ec7d895cf912b19c1b076e712d341d3032a98f6680"
    }
  },
  "revisions": {
    "analysis_commit": "316acc4",
    "approved_integration_head": "5926c37"
  },
  "timestamp": "2026-12-07T14:48:44Z"
}
```

## Entry 2026-12-07T14:48:44Z (run)

```json
{
  "command": "FLIGHTCHECK plan D1-A (BF16 DFlash2 performance qualification) SKIPPED: BF16 numerical qualification and staged bound verdict missing on host; no authorization recorded or consumed, no window",
  "duration_s": 0.0,
  "inputs": {
    "authorization_text": ".agents/tasks/foxfire-convergence/directive.md Part A (sha256 60e153df09569bad1c3ce487ddf3720d27bc27e6b8076a86fb6ba7b6b3ee94ab)",
    "d1a_not_executed_sha256": "d511e4c048493bf241892c4b0cd543ecabd0698695eeac2777076078385e1d34",
    "gate": "directive Part A1 D1-A conditional",
    "plan_sha256": "9d3ebbc02c3b813c16ce1ba7d22cf1d447a141751098878c7420558bb3d5051d"
  },
  "kind": "run",
  "outcome": "skipped",
  "outputs": {
    "actual_outage_s": 0,
    "authorization_recorded": false,
    "consumed": false,
    "gpu_actions": 0,
    "results_doc": {
      "path": "docs/FLIGHTCHECK_RESULTS.md",
      "sha256": "35f7795f131d0e4d083673ec7d895cf912b19c1b076e712d341d3032a98f6680"
    }
  },
  "revisions": {
    "analysis_commit": "316acc4",
    "approved_integration_head": "5926c37"
  },
  "timestamp": "2026-12-07T14:48:44Z"
}
```

## Entry 2026-12-08T04:45:19Z (run)

```json
{
  "command": "FOXFIRE BREAKOUT W1 (gpu:foxfire-breakout-w1-v1) executed on esnixi; local CPU record of pulled evidence (host ledger is the authorization authority and was not touched)",
  "duration_s": 426.8,
  "inputs": {
    "authorization_id": "2f1a11a99b244ccaa489c19c7d1bba53",
    "authorization_text": "execute-directive.md (sha256 58ad58be05aef710f356b00db93a90cd3891f469f695996503698416b4778d89)",
    "campaign_result_sha256": "92f34db6bd868aeb225ab2bcf856763bed1d0c6d6342e00b7ff66b1b565897f0",
    "engine_u7_sha256": "8ca943963fa98714222b98fc0c8e514b99b30cb58d94ea4b788dc21846991297",
    "manifest_sha256": "cec5ae1e7c39b83fe9abde3b30c53e32aa46f56a103efbda9200d1ae700e3773",
    "plan_sha256": "f01b059ea22d6432fe53f4ebb4a32ee941fdc6f28b827a279bbcfad45aeac87c"
  },
  "kind": "run",
  "outcome": "failed",
  "outputs": {
    "actual_outage_s": 436,
    "ceiling_s": 5800,
    "plan_status": "failed at gate-B (frozen 10 s timeout, needs 42.5 s); all experiment cells rc 0; BO-PF-128K not run in W1",
    "qualification": "UNQUALIFIED",
    "restoration_verdict": "VERIFIED (13 of 13)",
    "results_doc": {
      "path": "docs/phoenix/BREAKOUT_RESULTS.md",
      "sha256": "25b9c5908f3df27b6642e02eb53de761f0282014d2b32b2b67dd2a8ca959f590"
    }
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "424cb72",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T04:45:19Z"
}
```

## Entry 2026-12-08T04:45:19Z (run)

```json
{
  "command": "UP07-HAWKEYE2 engine build (CPU) from series.up07-hawkeye2; CPU tests 117/117; esnixi import",
  "duration_s": 0.0,
  "inputs": {
    "finding": "0040 already carries the four follow-up commits; 0041 adds docs only",
    "patch_0040_sha256": "02107a85d3d9394ca3731df5eadbeb5823ef3161c55bac6c75119eb5c3cd3ffa",
    "pr_1739_head": "7a3cd03d5f808405e2a478617f3e6c776e3898dc"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "bin_basalt_sha256": "dda21214b154f6be8a1aaaddd9536341ba06d29f0cdfba7760be5bef06b546ae",
    "drv": "/nix/store/8z24k3qy3n03kn5k3q4dgaxabc3j33i2-basalt-qwen4-up07-hawkeye2-0.7.0.drv",
    "gc_roots": "gremlin-1:/home/celes/gcroots-hawkeye2/",
    "gpu_labelled_tests_run": false,
    "narhash": "sha256-YkauWz5DafNEZMv+vH8crx85zahz9oae8R7iJlq454w=",
    "out": "/nix/store/f684c4asqqcb8cfsmi0j92xniqwz81i6-basalt-qwen4-up07-hawkeye2-0.7.0",
    "results_doc": {
      "path": "docs/phoenix/BREAKOUT_RESULTS.md",
      "sha256": "25b9c5908f3df27b6642e02eb53de761f0282014d2b32b2b67dd2a8ca959f590"
    }
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "424cb72",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T04:45:19Z"
}
```

## Entry 2026-12-08T04:45:19Z (run)

```json
{
  "command": "FOXFIRE BREAKOUT W2 (foxfire-breakout-w2-v1, HAWKEYE2) executed on esnixi; local CPU record of pulled evidence (host ledger not touched)",
  "duration_s": 443.36,
  "inputs": {
    "authorization_id": "29e9fff98f8a4cf3bcff4e21dd7f7338",
    "authorization_text": "execute-directive.md (sha256 58ad58be05aef710f356b00db93a90cd3891f469f695996503698416b4778d89)",
    "campaign_result_sha256": "ae0d8b9373e9f7ccfe13c775cec2ad9c6f2b63fcd97dc91c9c03480af12e7b93",
    "engine_ba_sha256": "12e78e2b2dca11b6836c6b6623108d2f4259708b1db0f7953180666f3b15650b",
    "engine_hw_sha256": "dda21214b154f6be8a1aaaddd9536341ba06d29f0cdfba7760be5bef06b546ae",
    "manifest_sha256": "7e8b3bc71a7b73fbf8ccab6890bb72e5e8131776d4a959be523cc803e7d9422d",
    "plan_sha256": "23680a659ac8c19a370618fac51915cee2940c2f738c9986808c4ad5922ca797",
    "summary_sha256": "298979d62cbd16c6ed3598e31a714d7c02f27dbc897b8c162c3403552a10b993",
    "tree_archive_sha256": "1160b6caa91b9926965b3e00e89e95a7f58966a872a81b3eae31da4abfb0a64f"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "actual_outage_s": 452,
    "ceiling_s": 6000,
    "combined_ceiling_s": 11800,
    "combined_outage_s": 888,
    "failed_cells": [
      "BO-GL-parity-ba-n2",
      "BO-GL-parity-u7-fp16-n2"
    ],
    "plan_status": "failed only at gate-final (exit 1 on cell fail)",
    "qualification": "UNQUALIFIED",
    "restoration_verdict": "VERIFIED (13 of 13)",
    "results_doc": {
      "path": "docs/phoenix/BREAKOUT_RESULTS.md",
      "sha256": "25b9c5908f3df27b6642e02eb53de761f0282014d2b32b2b67dd2a8ca959f590"
    }
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "424cb72",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T04:45:19Z"
}
```

## Entry 2026-12-08T04:45:19Z (run)

```json
{
  "command": "MTP1207 section replacement tool and candidate pack (CPU only, no engine load)",
  "duration_s": 0.0,
  "inputs": {
    "base_pack_r0_sha256": "6dd4272abd94d718be6436c9ebd5400fd3cc23f45afe9d4b64b940a0303f45aa",
    "changed_tensors": 31,
    "tool": "tools/mtp1207/section_replace.py"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "ab_measured": false,
    "bytes": 44442524060,
    "loaded_in_engine": false,
    "new_pack": "work/packs/r0-mtp1207/qwen4-radixark-nvfp4-text.r0-mtp1207.basalt",
    "new_pack_sha256": "fa593c1366296a09ea2da6ed4e88204ce690db321bc402bf13c95dd6327ed34f",
    "r0_unchanged": true,
    "results_doc": {
      "path": "docs/phoenix/BREAKOUT_RESULTS.md",
      "sha256": "25b9c5908f3df27b6642e02eb53de761f0282014d2b32b2b67dd2a8ca959f590"
    }
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "424cb72",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T04:45:19Z"
}
```

## Entry 2026-12-08T04:45:19Z (run)

```json
{
  "command": "BREAKOUT_RESULTS.md written (directive section 9) from W1, W2, HAWKEYE2 and MTP1207 evidence; CPU only, local analysis on the Mac, no GPU action",
  "duration_s": 0.0,
  "inputs": {
    "hawkeye2_record_sha256": "944496b5e7ad712d1f0b74d0e1cdcd712b8688b85c8ed996327485ac7b3b6db7",
    "local_vs_host_verdict_hashes": "W1 11 of 11 and W2 18 of 18 identical",
    "mtp1207_status_sha256": "0b94ccb67a9c14f1762e75c9771a116aac0d61f759c13ab421975bd984f46825",
    "w1_result_sha256": "0377865fc44ee10b8e9933be0fadb561ce2d4462963b084e11e2706bef79ee3c"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "corrections": [
      "pooled probe ran in generate mode where --max-running is off",
      "HAWKEYE2 is not a behavioural fix",
      "GRIDLOCK context is configured not occupied"
    ],
    "results_doc": {
      "path": "docs/phoenix/BREAKOUT_RESULTS.md",
      "sha256": "25b9c5908f3df27b6642e02eb53de761f0282014d2b32b2b67dd2a8ca959f590"
    }
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "424cb72",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T04:45:19Z"
}
```

## Entry 2026-12-08T16:20:37Z (run)

```json
{
  "command": "offline analysis of executed CONVERGENCE window W1 on the Mac (CPU only, 16 workers, SQLite index copies; no GPU action, no esnixi write, host ledger untouched)",
  "duration_s": 0.0,
  "inputs": {
    "analysis_sha256": "a9eb1e97697b118bea4be5fab706946e70f85bb413f0cafea23e0ed9c9bdc692",
    "auth_id": "aa7781264c1d421490e34a82a658ab8d",
    "evidence_dir": ".agents/tasks/foxfire-convergence2/exec/w1",
    "outage_s": 325,
    "plan": "foxfire-convergence-w1-v1",
    "plan_sha256": "1fcb1a673a1933a1e471b69778e800dcc122e4104c9f0d8b99c40cef6fd0d4b0",
    "power_limit_w": 575,
    "restoration": "VERIFIED 13/13"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "mtp1207_acceptance": [
      0.786,
      0.831,
      0.775
    ],
    "mtp1207_committed_per_window": [
      1.98,
      2.97,
      3.66
    ],
    "mtp1207_committed_per_window_ms": [
      0.428,
      0.502,
      0.512
    ],
    "old_acceptance": [
      0.835,
      0.727,
      0.719
    ],
    "old_committed_per_window": [
      2.01,
      2.39,
      2.4
    ],
    "old_committed_per_window_ms": [
      0.443,
      0.431,
      0.429
    ],
    "question": "MTP1207 against old MTP, spec 2/4/8",
    "results_doc": {
      "path": "docs/phoenix/CONVERGENCE_RESULTS.md",
      "sha256": "94d8fbf8350a1ef43c9d8eb18f18dbe5de02d03f2345ee01b53a8f90e09d129f"
    },
    "target_side_drafter_only": true,
    "texts_identical_old_new": "12 of 12",
    "winner": "MTP1207 spec 8 (co-leader spec 4)"
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "c52b73f",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T16:20:37Z"
}
```

## Entry 2026-12-08T16:20:37Z (run)

```json
{
  "command": "offline analysis of executed CONVERGENCE window W2 on the Mac (CPU only, 16 workers, SQLite index copies; no GPU action, no esnixi write, host ledger untouched)",
  "duration_s": 0.0,
  "inputs": {
    "analysis_sha256": "a9eb1e97697b118bea4be5fab706946e70f85bb413f0cafea23e0ed9c9bdc692",
    "auth_id": "ae1f4993ff2f4065abb7d8796aa06b93",
    "evidence_dir": ".agents/tasks/foxfire-convergence2/exec/w2",
    "outage_s": 1207,
    "plan": "foxfire-convergence-w2-v1",
    "plan_sha256": "34b54178dc3be2985f1a001276c24cdd32e69644482aa85b75b3a2ea79c455d2",
    "power_limit_w": 575,
    "restoration": "VERIFIED 13/13"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "accounting": "common-saturation interval, recomputed offline, 34 cell-levels x 6 figures identical to host verdicts",
    "batch_a_16k_tok_s_4_6": [
      666.3,
      887.1
    ],
    "batch_a_64k_tok_s_4_6": [
      627.4,
      820.1
    ],
    "int8_16k_tok_s_4_6": [
      731.3,
      899.8
    ],
    "int8_64k_tok_s_4_6": [
      626.8,
      791.0
    ],
    "question": "GRIDLOCK U7 vs BATCH-A vs INT8, occupied 16K/64K, 1/2/4/6 sessions",
    "results_doc": {
      "path": "docs/phoenix/CONVERGENCE_RESULTS.md",
      "sha256": "94d8fbf8350a1ef43c9d8eb18f18dbe5de02d03f2345ee01b53a8f90e09d129f"
    },
    "text_identical_u7_vs_batch_a": "52 of 52",
    "u7_16k_tok_s_4_6": [
      329.9,
      73.6
    ],
    "u7_64k_tok_s_4_6": [
      304.9,
      75.3
    ],
    "winner": "BATCH-A NVFP4, --max-running 6"
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "c52b73f",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T16:20:37Z"
}
```

## Entry 2026-12-08T16:20:37Z (run)

```json
{
  "command": "offline analysis of executed CONVERGENCE window W3 on the Mac (CPU only, 16 workers, SQLite index copies; no GPU action, no esnixi write, host ledger untouched)",
  "duration_s": 0.0,
  "inputs": {
    "analysis_sha256": "a9eb1e97697b118bea4be5fab706946e70f85bb413f0cafea23e0ed9c9bdc692",
    "auth_id": "b9c724c4ef694bf0b8f0cc71ff032dd9",
    "controller": "failed at gate-final (cell CV-GL-chk-bf-nvfp4-n4: prompt too short for 4 sessions)",
    "evidence_dir": ".agents/tasks/foxfire-convergence2/exec/w3",
    "outage_s": 677,
    "plan": "foxfire-convergence-w3-v1",
    "plan_sha256": "db489237046f20c830f741cf428e592569192aa881362d905cf0f6b1734685a3",
    "power_limit_w": 575,
    "restoration": "VERIFIED 13/13"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "ba_128k_tok_s_1_2": [
      339.4,
      371.6
    ],
    "batch_check_bk_bf_n2": "0 of 192 windows differ, 0 not repeatable, 0 control-pass differences, NVFP4 and FP16 control",
    "question": "GRIDLOCK speculation, 128K, packed-kernel trace, discriminating batch check with and without the settle fix",
    "results_doc": {
      "path": "docs/phoenix/CONVERGENCE_RESULTS.md",
      "sha256": "94d8fbf8350a1ef43c9d8eb18f18dbe5de02d03f2345ee01b53a8f90e09d129f"
    },
    "segment_table_kernel_instantiations_found": 13,
    "segment_table_launch_share_n6": 0.111,
    "settle_fix_discriminated": false,
    "spec_ba_16k_tok_s_1_2_4_6": [
      469.7,
      612.2,
      768.9,
      795.0
    ],
    "spec_ba_64k_tok_s_4_6": [
      640.4,
      784.3
    ]
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "c52b73f",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T16:20:37Z"
}
```

## Entry 2026-12-08T16:20:37Z (run)

```json
{
  "command": "offline analysis of executed CONVERGENCE window W4 on the Mac (CPU only, 16 workers, SQLite index copies; no GPU action, no esnixi write, host ledger untouched)",
  "duration_s": 0.0,
  "inputs": {
    "analysis_sha256": "a9eb1e97697b118bea4be5fab706946e70f85bb413f0cafea23e0ed9c9bdc692",
    "auth_id": "0445e91e6208422c8d48d10aab3d0a42",
    "controller": "failed at gate-final (e2e-L20, state, routing)",
    "evidence_dir": ".agents/tasks/foxfire-convergence2/exec/w4",
    "outage_s": 96,
    "plan": "foxfire-convergence-w4-v1",
    "plan_sha256": "ec8ea218d8a1d8c53ba5a805c9493032686183882e020cabcadea5a2dacafeee",
    "power_limit_w": 575,
    "restoration": "VERIFIED 13/13"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "dump_files": "all zeros: BREAKOUT identical-dump claim carries no information",
    "e2e_failure_cause": "routing case M x K above the harness limit of 1024",
    "max_flip_margin_nats": 0.53,
    "paired_dnll_vs_c8192": {
      "c1024": "+0.0058 +/- 0.0159",
      "c256": "+0.0065 +/- 0.0115"
    },
    "question": "S1-09 numerical investigation (TENSORFIRE stage-boundary cells not in this freeze)",
    "results_doc": {
      "path": "docs/phoenix/CONVERGENCE_RESULTS.md",
      "sha256": "94d8fbf8350a1ef43c9d8eb18f18dbe5de02d03f2345ee01b53a8f90e09d129f"
    },
    "routing_dump": "0 bytes (experts all resident)",
    "s1_09_verdict": "SUSPECT retained",
    "state_cell": "chunk-256 arm SIGSEGV in decode",
    "teacher_forced_target_top1_of_64": {
      "c1024": 62,
      "c256": 60,
      "c8192": 63
    }
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "c52b73f",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T16:20:37Z"
}
```

## Entry 2026-12-08T16:20:37Z (run)

```json
{
  "command": "offline analysis of executed CONVERGENCE window W5 on the Mac (CPU only, 16 workers, SQLite index copies; no GPU action, no esnixi write, host ledger untouched)",
  "duration_s": 0.0,
  "inputs": {
    "analysis_sha256": "a9eb1e97697b118bea4be5fab706946e70f85bb413f0cafea23e0ed9c9bdc692",
    "auth_id": "1642c5314fe44423a86f11ac3ba96555",
    "evidence_dir": ".agents/tasks/foxfire-convergence2/exec/w5",
    "outage_s": 1269,
    "plan": "foxfire-convergence-w5-v1",
    "plan_sha256": "1535d59acdb8d2b37e0d8635e3f58bb1a820922b4ddd5b269dc2e614a46df27b",
    "power_limit_w": 575,
    "restoration": "VERIFIED 13/13"
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "acceptance_32k": {
      "2k": 0.8874,
      "4k": 0.8892,
      "8k": 0.8878,
      "unbounded": 0.8908
    },
    "conversation_snapshot_test": "PASSED 3463 checks",
    "draft_bytes_128k": {
      "2k": 1360352,
      "4k": 2540000,
      "8k": 4899296,
      "unbounded": 92278240
    },
    "qsa_scores_parity": "OK",
    "question": "HAWKEYE2 FP32 vs FP8, 64K/128K/256K retrieval, GPU tests, bounded MTP 2K/4K/8K",
    "results_doc": {
      "path": "docs/phoenix/CONVERGENCE_RESULTS.md",
      "sha256": "94d8fbf8350a1ef43c9d8eb18f18dbe5de02d03f2345ee01b53a8f90e09d129f"
    },
    "retrieval_fp32": "9 of 9",
    "retrieval_fp8": "6 of 9 (misses are refusals at 128K 10/50 % and 256K 10 %)",
    "rollback_and_prefix_reuse": "pass",
    "winner": "FP32 indexer; --mtp-window 8192"
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "c52b73f",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T16:20:37Z"
}
```

## Entry 2026-12-08T16:20:37Z (run)

```json
{
  "command": "CONVERGENCE_RESULTS.md written from W1 to W5 evidence (CPU only, local analysis on the Mac, no GPU action)",
  "duration_s": 0.0,
  "inputs": {
    "analysis_output": "results/phoenix/convergence/convergence-analysis.json",
    "analysis_sha256": "a9eb1e97697b118bea4be5fab706946e70f85bb413f0cafea23e0ed9c9bdc692",
    "analysis_tool": "tools/phoenix/convergence_results_analysis.py",
    "skipped_or_aborted_windows": [],
    "windows": [
      "W1",
      "W2",
      "W3",
      "W4",
      "W5"
    ]
  },
  "kind": "run",
  "outcome": "completed",
  "outputs": {
    "combined_candidate_built": false,
    "corrections": [
      "dump-residual and dump-mixed dumps are all zeros",
      "validator listed 1 of 13 packed kernel instantiations",
      "old DIFFERS check was not a BATCH-A defect on this path"
    ],
    "results_doc": {
      "path": "docs/phoenix/CONVERGENCE_RESULTS.md",
      "sha256": "94d8fbf8350a1ef43c9d8eb18f18dbe5de02d03f2345ee01b53a8f90e09d129f"
    },
    "winning_engine_configurations": [
      "BATCH-A NVFP4 --max-running 6 (native decode at 4 to 6 sessions; --spec 2 at 1 to 2)",
      "MTP1207 pack at --spec 8 (co-leader --spec 4)",
      "FP32 indexer (FP8 not eligible)",
      "--mtp-window 8192 (patch 0051)",
      "settle-fix patches 0052 to 0055 not carried",
      "chunk 8192 preferred diagnostic prefill, S1-09 SUSPECT"
    ]
  },
  "revisions": {
    "hawkeye2_branch_head": "b20e4d3",
    "mtp1207_tool_head": "e1d8aa6",
    "phoenix_head": "c52b73f",
    "w2_branch_head": "02148d3"
  },
  "timestamp": "2026-12-08T16:20:37Z"
}
```
