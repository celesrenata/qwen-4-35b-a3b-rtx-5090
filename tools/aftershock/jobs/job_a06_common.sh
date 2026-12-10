# sourced by the AS-06 measurement jobs: engines (hash-checked), arm environments and flags
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
export BASALT_QWEN4_PROMPT_WHOLE=1
KVP=/var/lib/foxfire/packs-candidates/kaushikvira-3d7ac372/Qwen4-35B-A3B-NVFP4.basalt
E_A=/nix/store/gwhkwybh9kp07q4585b5fz79j5vg5lkg-basalt-qwen4-oc-c072w-0.7.2
E_B=/nix/store/axk3slkrb2bvh2pxaxbbbj04g67lmirb-basalt-qwen4-as-hk-0.7.2
E_D=/nix/store/fg0jwpvbc6bccfgvd0zpmlla176s4sws-basalt-qwen4-as03-eng-0.7.2
E_E=/nix/store/a28a987wqbh3s6m609a4cnnxlkcwak1d-basalt-qwen4-as04-0.7.2
E_F=/nix/store/7yi0zzqvnbqyqcbnhn8z6hsjzn885gpq-basalt-qwen4-as06-f-0.7.2
chk() { [ "$(sha256sum $1/bin/basalt | cut -d" " -f1)" = $2 ] || { echo "hash $1" >&2; exit 2; }; }
chk $E_A 9450ff8aceb5086230654e7d0724700e9d8cabdb9072bc9ac616744f052cd7e5
chk $E_B 3e3040f9a345fa469a0260ed82845e61fa6b62ce945cf9bc8b260fe68833c702
chk $E_D e2e03f19f2bcea38f5964f0b6eb6d347983122c64f07bb4918d1a0b408d6c73e
chk $E_E 102da19f1467cd9dd3ad4cdb87a8a9c47a08c99b20145c6700e96b33d0e963eb
chk $E_F dcf154e893d83193d1327252237d97392bad4ccd2055e0b9dd3a441086f3c619
SW="BASALT_QWEN4_AS04_LANE1_WS=1 BASALT_QWEN4_AS04_LANE1_VMM=1 BASALT_QWEN4_AS04_SPEC_ROWS=1 BASALT_QWEN4_AS04_GRAPH_MIB=0"
# arm -> engine, env, extra engine flags
arm_engine() { case $1 in A) echo $E_A;; B) echo $E_B;; D) echo $E_D;; E700|E128) echo $E_E;; Fbal|Fmax) echo $E_F;; esac; }
arm_env() { case $1 in B) echo BASALT_QWEN4_NATIVE_WINDOW_ROWS=1;; E700|E128) echo $SW;; Fbal|Fmax) echo BASALT_QWEN4_NATIVE_WINDOW_ROWS=1 $SW;; *) echo "";; esac; }
arm_extra() { case $1 in B) echo --indexer-fp8;; E700) echo --vram-reserve-mib 700;; E128) echo --vram-reserve-mib 128;; Fmax) echo --indexer-fp8 --vram-reserve-mib 128;; *) echo "";; esac; }
A6=/var/lib/foxfire/aftershock/a06
