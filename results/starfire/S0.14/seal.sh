set -euo pipefail
python3 -B verify.py > verified.txt
python3 -B native_stats.py > native_stats.txt
python3 -B timing.py > timing.txt
sha256sum *.diff *.apply *.upstream *.dryrun *.py *.cpp *.json *.txt *.log *.exit *.path *.sha256 *.sh *.patch base/LICENSE s016/verified/* RETURN.md s01*/*.sh s01*/data/* ../S0.13/data/c4_spec_{fwd,again}.jsonl > SHA256SUMS
sha256sum -c SHA256SUMS > seal.out
wc -l SHA256SUMS
sha256sum SHA256SUMS
