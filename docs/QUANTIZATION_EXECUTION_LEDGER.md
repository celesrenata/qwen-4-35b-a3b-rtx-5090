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
