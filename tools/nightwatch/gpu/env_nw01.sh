# Shared environment for the NW-01 smoke window on esnixi (root). R0, R0D and R0M-KV are read only.
export PATH=/run/current-system/sw/bin:/run/wrappers/bin:$PATH
S=/var/lib/foxfire/nw01
ENGINE=/nix/store/6inkjaawc0b8m87fh6s1w7ck49wjq5il-basalt-qwen4-integrated-0.7.0
ENGINE_BIN_SHA256=430c86247ef03fe404245e8d183da8b896ad50b2216ab85f296717ed0ae1df9c
SERVE_PY=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env
UP=/nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2
PROF=$UP/data/profiles/qwen4exp-40x256.prof
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
KV_SHA256=713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c
MTP=/var/lib/foxfire/packs-candidates/r0mkv-mtp1207/Qwen4-35B-A3B-NVFP4.r0mkv-mtp1207.basalt
MTP_SHA256=9feaeed81a3b8cdf3eb8b825d17d2099748994b4e3ab90d2f2781b32e612b805
DATA=/var/lib/foxfire/r0mkv/data/r0mkv-prompts.json
IDENT=d1d79869788401f4
