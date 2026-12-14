# Shared environment for FEAT-002 payloads (esnixi). R0 and R0D are read only.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
R=/var/lib/foxfire/r0mkv; SC=$R/scripts; DATA=$R/data/r0mkv-prompts.json; CONT=$R/data/cont-R0.json
UP=/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2
FX=/nix/store/srg316fy5xkj8ydvpnqjmya4hhjmi14y-basalt-qwen4-up07-r0d-cuda135-0.7.0
PK=/var/lib/foxfire/packs-candidates
R0P=/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt
KVP=$PK/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
VAR=$PK/r0mkv-variants
SERVE_PY=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
MANIFEST=$R/corpus/qwen4-corpus-manifest.json; ARCHIVE=$R/corpus/qwen4-corpus-prompts.jsonl.gz
MSHA=708865c8e66d61aaa42414053a148e91628881a77bf6fb96cb0b47d4e3720c08
