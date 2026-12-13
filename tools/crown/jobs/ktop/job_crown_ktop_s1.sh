# CROWN KTOP-NORM stage 1 (pilot), gpuq job crown-ktop-s1 (submit with --cap 5400). Arms K8 (KTOP unset, control) and K12n (BASALT_QWEN4_KTOP=12 BASALT_QWEN4_KTOP_NORM=token_alpha) on
# basalt-crown-ktop, R0-dense-q8, --kv int8 --spec 0. Per arm: probe (boot, banner and ktop line, finite logprobs, two greedy requests per kind equal), native speed at c1 and c6,
# ledger workspace and peak VRAM, DFlash2 acceptance at depth 8 (R0-dense-q8-dflash2 when its sha256 matches the graft record, else the R0M-KV DFlash2 pack, labelled).
# Verdict (measured fields only, aggregate.py verdict): pass when every arm booted with its own banner lines, was deterministic and finite, and the probes produced numbers;
# partial when only the DFlash2 numbers are missing; else fail. The G1 gate decision is too# partial when only the DFlash2 numbers are missing; else fail. The G1 gate decisiktop/jobs/ktop_lib.sh
hash_gates $KTOP_ENGINE $KTOP_ENGINE_SHA256
for a in K8 K12n; do
  mkarm $a $KTOP_ENGINE $KTOP_ENGINE_SHA256
  part_probe; part_speed; part_dflash
done
finish s1 K8,K12n
exit 0
