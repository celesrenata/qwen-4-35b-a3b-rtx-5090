set -euo pipefail
for j in s017 s017w;do
 python3 -B assess.py "$j/data" > "$j/report.txt"
 tail -3 "$j/report.txt"
done
python3 -B compare.py > comparison.txt
python3 -B scale.py > scale.txt
python3 -B check_source.py > isolated-source.txt
python3 -B verify_receipts.py > restoration.txt
sha256sum -c *.sha256
sha256sum patches/* *.diff *.cpp *.py *.sh *.txt *.log *.md *.apply *.sha256 *.path s017{,w}/*.sh s017{,w}/*.txt s017{,w}/data/* ../S0.14/s014/data/c4_spec_a_4096.jsonl > SHA256SUMS
sha256sum -c SHA256SUMS > checked.out
wc -l checked.out
sha256sum SHA256SUMS
