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
