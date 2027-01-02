set -eo pipefail
test "$(cat selector.exit)" = 0
for t in qsa_topk_parity qsa_topk_active_parity qsa_two_pass_parity qsa_seg_parity; do nix-store --add obj/$t > $t.path; done
sha256sum engine/bin/basalt > selector.sha256
python3 prepare2.py s015
