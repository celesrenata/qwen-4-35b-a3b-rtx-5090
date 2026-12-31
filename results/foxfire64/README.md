# FOXFIRE 64 · December 30, 2026

## Running the release

Use the [NVFP4 model pack and hardware described in the main README](../../README.md#what-you-need). The weights are unchanged. With the GPU available, choose one invocation from the repository root. The server listens on loopback port 18083. Set FOXFIRE_PORT to change it.

```bash
nix build
./result/bin/foxfire /path/to/Qwen4-35B-A3B-NVFP4.basalt
# Alternative extreme-context configuration
FOXFIRE_PROFILE=12x1m ./result/bin/foxfire /path/to/Qwen4-35B-A3B-NVFP4.basalt
```

The default assisted mode enables adaptive mixed scheduling and compact retrieval. It may quote matching lines from long inputs or repeat relevant earlier tool observations inside the last tool response. Use it with trusted, read-only histories. Repeating untrusted text can amplify prompt injection or confuse attribution. Set `FOXFIRE_MODE=raw` for untrusted tool histories or unassisted comparisons. Usage can include inserted tokens.

The production NixOS module is `foxfire.nixosModules.foxfire`. It includes the homelab proxy, telemetry and GPU queue. Review network bindings before enabling it. Set `my.foxfire.pack` to the local pack and `my.foxfire.enable = true;`. The profile defaults to `foxfire64-16x256k`. Select `foxfire64-12x1m` for extreme context, or `f8h-hc16x256k` for the December 14 rollback with its pinned engine. Set `my.foxfire.mode64 = "raw";` to disable assistance. Existing explicit profile settings take precedence. The experimental qwen4-api module still uses the separate `.#qwen4` package.

## What was measured

The 16 × 262,144 deployment verified 4,194,304 logical tokens, 40,960 hot KV cells, 10,240 expert slots, DFlash2 window 8 and a 49,152 MiB host budget. Direct and proxy streaming checks returned HTTP 200, OK, stop and DONE. The final FOXFIRE 64 full occupancy and corpus results are now available in the [headless 16-lane benchmark](C16-HEADLESS.md) and [machine-readable data](c16-headless.json). Both arms held 4,194,176 tokens with 16 decoders and all 10,240 expert slots. Assisted/raw accuracy was 165/185 vs 148/185; overlap rates were 1,484.46 vs 1,494.30 tok/s. The earlier [selected FOXFIRE 61 stages](paired-61.json) remain historical evidence. The 61 campaign later failed its 12 × 1M attempt; its enhanced 16-lane serving code carried forward with watchdog changes.

The 12 × 1,048,576 campaign ran both arms on the same patched Basalt binary (SHA-256 `3d5224e8a29c3988a2bc00f48856e36344addee1a6107d4cfd4825548fafa06f`). The derivation keeps the FOXFIRE 63 name for reproducibility. Explicit 12-lane four-row verification uses 24,576 hot cells and disables suffix drafting. This profile reserves a 70,000 MiB host pool and needs substantial RAM headroom. Each lane held 1,042,568 prompt tokens and 6,000 generated tokens, eight below its ceiling. All 12 decoded concurrently with 10,240 expert slots. Boot probes only measured startup.

See [all 14 stage exits](stages.jsonl) and [metrics by stage](summary.json). Speed tests use shorter inputs than capacity tests. Each arm ran once. Differences include scheduling as well as retrieval.

| Test | Compact retrieval | Raw |
|---|---:|---:|
| Aggregate decode during capacity overlap, tokens/s | 686.49 | 679.19 |
| Cold prefill at 1M target, tokens/s | 16,824 | 16,905.1 |
| Speculative decode, 1 stream, tokens/s | 457.7 | 467.1 |
| Speculative decode, 12 streams, tokens/s | 1,712 | 1,743 |
| Native decode, 12 streams, tokens/s | 1,468.7 | 1,493.4 |
| Ticket fields | 18/18 | 18/18 |
| Concurrent long-context needles | 36/36 | 30/36 |
| Replayed prompts | 6/6 | 4/6 |
| Cold and warm pairs | 12/12 | 12/12 |
| Shorter requests | 12/12 | 10/12 |
| Surviving requests after cancellation | 30/30 | 28/30 |
| Reused slots | 6/6 | 5/6 |

Compact retrieval scored 102/102 across concurrency and cancellation, raw 89/102. These counts include repeated prompts and short requests. No cross-session matches or request errors were recorded in those verdicts. Compact retrieval assists the model. The raw column measures unassisted behavior. Neither score establishes general accuracy.

GPU peak 81.64 °C, CPU Tctl peak 82.375 °C, hottest CCD 87 °C. Minimum free VRAM 1178 MiB and available host RAM 22069 MiB. Zero cooldowns, so live pause accounting remains untested in this run.

Two cancellations were deliberate. The trial guard froze the whole worker by design above 90 °C for at least 300 seconds before rechecking. The watchdog reads cumulative paused seconds from an optional eight-byte little-endian double via FF64_PAUSE_FILE. The launcher does not install a thermal guard. Without a guard file, the watchdog uses monotonic time.

## CPU checks

Run `python3 tests/foxfire64/check.py ./result` after building. This checks both launch profiles and serving modes, simulated pauses, real silence timeout and recorded capacity outcomes. Compile `tests/foxfire64/window.cpp` with C++17 and the patched Basalt include directory to check the FP8 selection bounds.
