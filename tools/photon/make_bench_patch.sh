#!/usr/bin/env bash
# Regenerate patches/basalt/0061-qwen4exp-photon-attn-bench.patch from tools/photon/photon_attn_bench.cpp.
# The patch adds the program to the engine tree as a GPU test (built by the withTests derivation, never run by the build).
set -euo pipefail
W="$(cd "$(dirname "$0")/../.." && pwd)"; SRC="$W/tools/photon/photon_attn_bench.cpp"
OUT="$W/patches/basalt/0061-qwen4exp-photon-attn-bench.patch"
T=tests/models/qwen4exp/kernels/photon_attn_bench.cpp
{
  echo "diff --git a/$T b/$T"; echo "new file mode 100644"; echo "--- /dev/null"; echo "+++ b/$T"
  echo "@@ -0,0 +1,$(wc -l < "$SRC") @@"; sed 's/^/+/' "$SRC"
  cat <<'CM'
diff --git a/CMakeLists.txt b/CMakeLists.txt
--- a/CMakeLists.txt
+++ b/CMakeLists.txt
@@ -894,3 +894,8 @@
   set_tests_properties(qsa_prompt_attn_parity PROPERTIES SKIP_RETURN_CODE 77 TIMEOUT 300)
 endif()
+if(BUILD_TESTING)
+  add_executable(photon_attn_bench tests/models/qwen4exp/kernels/photon_attn_bench.cpp)
+  target_include_directories(photon_attn_bench PRIVATE ${CMAKE_CUDA_TOOLKIT_INCLUDE_DIRECTORIES})
+  target_link_libraries(photon_attn_bench PRIVATE model_qwen4exp_kernels model_qwen4exp_prefill CUDA::cudart)
+endif()
 # the top-k's active-block bound against
CM
} > "$OUT"
echo "wrote $OUT"
