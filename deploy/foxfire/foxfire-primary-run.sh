#!/run/current-system/sw/bin/bash
# foxfire-qwen4 ExecStart: checks the engine binary's hash, then runs `basalt serve` on loopback ENGINE_PORT. The compat front (foxfire-front) owns 18081.
set -eu
export PATH=/run/current-system/sw/bin:$PATH LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY CUDA_VISIBLE_DEVICES=0 HOME=/var/lib/foxfire/service-home
. /var/lib/foxfire/primary.env
mkdir -p "$HOME"
[ "$(sha256sum "$ENGINE/bin/basalt" | cut -d' ' -f1)" = "$ENGINE_BIN_SHA256" ] || { echo "foxfire: engine hash differs from primary.env" >&2; exit 2; }
if [ -n "${EXTRA_ENV:-}" ]; then export $EXTRA_ENV; fi
exec "$ENGINE/bin/basalt" serve "$PACK" --python "$SERVE_PY/bin/python3" --host 127.0.0.1 --port "$ENGINE_PORT" --alias "$ALIAS" $FLAGS
