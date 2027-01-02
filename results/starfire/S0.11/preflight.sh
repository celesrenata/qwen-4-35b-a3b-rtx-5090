set -eu
s=/nix/store/gc5v7mh8clrlgv53jpdbcl31xgrv9ka5-foxfire-restore-supervisor.py
p=/nix/store/6dvkv756hljw5dnccc3q43n5s66xz32h-foxfire-omniroute-probe.py
a=/nix/store/jw5gakqxsqm4qqbqhr4gc5c20g9z8brv-expected-argv.json
flags=$(python3 -I -c 'import json,sys; print(json.dumps(json.load(open(sys.argv[1]))[1:]))' "$a")
systemd-run --unit=starfire-verify-s011 --collect --wait --pipe --property=RuntimeMaxSec=240 --property=Nice=12 --property=ProtectSystem=strict --property=ReadOnlyPaths=/home --property=RuntimeDirectory=starfire-verify-s011 --property=RuntimeDirectoryMode=0700 --property=PrivateTmp=yes --setenv=PATH=/run/current-system/sw/bin /run/current-system/sw/bin/python3 -I "$s" run --verify-only --state-dir /run/starfire-verify-s011 --engine-binary /nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2/bin/basalt --engine-sha256 14b9ff527b01aedc89ba93de775f85a227b3022d721e174355aa97bbd159f32b --pack-sha256 713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c --expected-flags "$flags" --route-probe "$p" --health-timeout-s 5
