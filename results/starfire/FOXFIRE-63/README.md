# FOXFIRE 63 · FP8 working set for twelve 1,048,576-token lanes

The trial uses a Nix override of the pinned FP8H build. The only engine changes are in window.patch. Neither the model pack nor the production unit is modified. The original engine is still the production target.

The prior FP8 build clamped both 24,576 and 20,480 cells to 40,960. The new path is restricted to explicit trial sizes, 12 slots, FP8 and native or four-row speculation. With a 4,096-cell selection and four-cell pages, the upper bound is 4,104 cells per row. The existing verifier checks actual geometry and the device checks overflow. The launcher disables suffix draft expansion. This may affect speed. No change to numerical precision or selection width is intended.

Both arms use the same experimental engine. Raw uses the original Python server. Enhanced adds history and excerpt assistance. Their difference does not isolate the effect of the C++ change. Results from FOXFIRE 61 and 62 are historical comparisons only.

Offline checks exercise window bounds, real harness preflight, launch flags and simulated controller branches. Hardware qualification requires a successful engine probe, 10,240 experts, exact occupancy of 1,048,568 tokens on all twelve lanes concurrently, and no overflow. Check actual hot cells, per-lane errors, host and device minima, ticket accuracy, speed, cancellation and restoration independently. A completed process alone does not qualify a profile.

The worker is launched by gpuq only. The 512 MiB device and 3,072 MiB host memory cutoffs and 300-second cooldown above 90°C are inherited unchanged. The queue handles normal restoration. restore.sh observes production after the job and verifies the original service identity and streamed reply. Run python3 report.py here to refresh summary.json.
