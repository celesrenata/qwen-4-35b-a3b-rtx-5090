export B=/nix/store/rz4xlqhchivq1b85z0kmv9icxlb9l794-basalt-qwen4-phx-fp8h-0.7.2 py=/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env/bin/python3; export PYTHONPATH="$B:$B/tools:$PWD/../../S0.21";
set -eo pipefail
bash ../../S0.21/pack.sh | "$py" -B "$@"
