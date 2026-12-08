# #1963 unity-scale mxf8f6f4 MMA (postint)

- `identity_cpu.cpp` + `unity_ref.hpp`: CPU-only identity checks. `./build.sh && out/identity_cpu`.
- `mma_unity_bench.cu`: sm_120a instruction-throughput benchmark (plain e4m3, unity-scale mxf8f6f4, bf16, f16, s8) and a GPU
  bit-identity test (plain vs unity, plus a double reference). Build needs no GPU; running needs an sm_120 device and an authorized GPU window.
- `sass_mma_summary.txt`: opcode summary from the CUDA 13.5 build (see `.agents/tasks/foxfire-postint/unity-findings.md`).

Run (in a GPU window, one process, nothing else on the card):

    out/mma_unity_bench --identity > unity_result.json
    out/mma_unity_bench --blocks-per-sm 1 --no-bench --identity-only   # identity only
    for b in 1 2 4 8; do out/mma_unity_bench --blocks-per-sm $b --reps 11; done   # occupancy sweep
