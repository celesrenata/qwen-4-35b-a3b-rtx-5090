# sourced by every POSTINT comparison command (esnixi, root). Adds the candidate engines to tools/integrated/env.sh (which pins EI = INTEGRATED, KVP = R0M-KV, PY, ports).
# The candidate stores must be imported on esnixi first (the owner's step, docs: .agents/tasks/foxfire-postint/build-identities.md). Nothing here starts an engine.
. /root/integ/tools/integrated/env.sh
export PU=/nix/store/4iw0fxsj29bi7q9brriyssp48f0dg0hz-basalt-qwen4-pi-unity-0.7.0
export PD1=/nix/store/d6vav58s7m7v19z32g27lshkmijgmibi-basalt-qwen4-pi-df2-solo-0.7.0
export PD2=/nix/store/108yyhb7vh9qhvhnk7rkwzi41ksc73zw-basalt-qwen4-pi-df2-batched-0.7.0
export PI8=/nix/store/n0i5fsh6ybq3z4vqx98v850jcj7asb57-basalt-qwen4-pi-i8head-0.7.0
export P2=$T/postint
export MTPW=${MTPW:-0}   # --mtp-window of the integrated baseline cells: set it to the value the baseline used (0 = unbounded)
for e in "$EI" "$PU" "$PD1" "$PD2" "$PI8"; do [ -x "$e/bin/basalt" ] || { echo "missing engine $e" >&2; return 1 2>/dev/null || exit 1; }; done
export SM=${SM:-4}   # --spec of the MTP arms: set to the value the integrated baseline's MTP cell used (default is only a placeholder)
export SD=${SD:-8}   # --spec of the DFlash2 arms (engine default 8)
