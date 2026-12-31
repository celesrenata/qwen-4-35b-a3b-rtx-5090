{ pkgs, engine, serveEnv }:
let
  # The two arms share the same binary and pause clock.
  server = mode: pkgs.runCommand "foxfire64-${mode}" { nativeBuildInputs = [ pkgs.patch ]; } ''
    mkdir -p "$out"
    cp -r ${engine}/serve "$out/"
    chmod -R u+w "$out/serve"
    cd "$out"
    patch --fuzz=0 -p1 < ${../patches/foxfire64 + "/${mode}.patch"}
  '';
  assisted = server "assisted";
  raw = server "raw";
  narrow = pkgs.writeShellScript "foxfire64-four-row" ''
    if [[ "$1" == --serve || " $* " == *" --gpu-plan "* ]]; then
      set -- "$@" --suffix-draft 0
    fi
    exec ${engine}/bin/basalt "$@"
  '';
in
pkgs.writeShellScriptBin "foxfire" ''
  set -eu
  if [[ $# != 1 || "$1" == --help ]]; then
    echo 'Usage: foxfire PACK.basalt   [FOXFIRE_PROFILE=16x256k|12x1m FOXFIRE_MODE=assisted|raw FOXFIRE_PORT=18083]'
    if [[ $# == 1 && "$1" == --help ]]; then exit 0; fi
    exit 2
  fi
  engine=${engine}/bin/basalt
  case "''${FOXFIRE_PROFILE:-16x256k}" in
    16x256k) flags=(--max-context 262144 --max-running 16 --slot-contexts 262144x16
      --kv-resident 40960 --kv-ram-pool-mib 49152 --spec 8 --vision dynamic) ;;
    12x1m) engine=${narrow}
      flags=(--max-context 1048576 --max-running 12 --slot-contexts 1048576x12
      --kv-resident 24576 --kv-ram-pool-mib 70000 --spec 4) ;;
    *) echo 'Unknown FOXFIRE_PROFILE' >&2; exit 2 ;;
  esac
  case "''${FOXFIRE_MODE:-assisted}" in
    assisted) tree=${assisted}; export FOXFIRE_RECALL=compact FOXFIRE_ADAPTIVE_MIXED=1 ;;
    raw) tree=${raw}; unset FOXFIRE_RECALL FOXFIRE_ADAPTIVE_MIXED ;;
    *) echo 'Unknown FOXFIRE_MODE' >&2; exit 2 ;;
  esac
  export PYTHONPATH="$tree:${engine}:${engine}/tools" PYTHONDONTWRITEBYTECODE=1
  export LD_LIBRARY_PATH=/run/opengl-driver/lib CUDA_MODULE_LOADING=LAZY CUDA_VISIBLE_DEVICES=0
  export BASALT_QWEN4_AS04_GRAPH_MIB=0 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_LANE1_WS=1
  export BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 BASALT_QWEN4_OWN_MIN_RING=1 BASALT_QWEN4_PROMPT_WHOLE=1
  exec ${serveEnv}/bin/python3 -PBu -m serve.server --engine-bin "$engine" --model "$1" \
    --host 127.0.0.1 --port "''${FOXFIRE_PORT:-18083}" --alias "''${FOXFIRE_ALIAS:-qwen4-35b-a3b}" \
    "''${flags[@]}" --kv nvfp4 --drafter dflash2 --greedy --gpu 0 --vram-reserve-mib 128 \
    --prefill 8192 --indexer-fp8 --expert-profile "''${FOXFIRE_EXPERT_PROFILE:-${engine}/data/profiles/qwen4exp-40x256.prof}" --health-loading 503
''
