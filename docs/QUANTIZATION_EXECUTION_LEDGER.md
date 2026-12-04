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
