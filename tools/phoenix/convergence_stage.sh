#!/bin/bash
# FOXFIRE CONVERGENCE host staging and double freeze in an ISOLATED directory (no authorization, no GPU, no change to /var/lib/foxfire/stage, runs, repo or the ledger). Runs ON esnixi as root:
#   ssh root@192.168.133.3 'bash -s' < tools/phoenix/convergence_stage.sh   with STAGE and ARCHIVE exported in the environment line below
# Refuses when a campaign window looks armed. The staging directory holds: the archive of the commit, tree/ (extracted, ledger symlinked), cv-campaign.env, freeze/freeze-{a,b}.json (must be byte identical),
# cv-host-frozen-plans.json, validate logs (only `no unconsumed authorization` may fail), the stage1 contracts and the restoration scan-experimental result.
set -u
S=${STAGE:?}; A=${ARCHIVE:?}
if pgrep -af 'campaign.py|window.sh|run-sequence|nsys ' | grep -v pgrep | grep -q .; then echo "A WINDOW LOOKS ARMED: refusing"; exit 3; fi
[ -f "$S/$A" ] && [ -f "$S/cv-campaign.env" ] || { echo "archive or env missing in $S"; exit 2; }
rm -rf "$S/tree"; mkdir -p "$S/tree" "$S/freeze"; cd "$S/tree" && tar -xf "../$A" || exit 2
rm -f docs/QUANTIZATION_EXECUTION_LEDGER.md; ln -s /var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md docs/QUANTIZATION_EXECUTION_LEDGER.md
chown -R root:vllm "$S/tree"; find "$S/tree" -type d -exec chmod 0750 {} +; find "$S/tree" -type f -exec chmod 0640 {} +; chown vllm:vllm "$S/freeze"
ENVV="$(tr '\n' ' ' < "$S/cv-campaign.env")"
for x in a b; do
  runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 $ENVV nice -n 19 python3 tools/wildfire/campaign.py freeze --manifest results/phoenix/convergence/frozen/convergence-frozen-plans.json --root "$S/tree" --out "$S/freeze/freeze-$x.json" > "$S/freeze/freeze-$x.log" 2>&1
  echo "freeze $x rc $?"
done
cmp "$S/freeze/freeze-a.json" "$S/freeze/freeze-b.json" && echo "freeze IDENTICAL"
install -o root -g vllm -m 0640 "$S/freeze/freeze-a.json" "$S/cv-host-frozen-plans.json"; sha256sum "$S/cv-host-frozen-plans.json"; cat "$S/freeze/freeze-a.log"
for w in 1 2 3 4 5; do
  runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 $ENVV FOXFIRE_RUN_ROOT=/var/lib/foxfire/runs/convergence-w$w-r1 python3 tools/wildfire/campaign.py validate --manifest "$S/cv-host-frozen-plans.json" --root "$S/tree" --ledger /var/lib/foxfire/repo/docs/QUANTIZATION_EXECUTION_LEDGER.md --window $w > "$S/freeze/validate-w$w.log" 2>&1
  echo "validate w$w rc $?: $(grep -c FAIL "$S/freeze/validate-w$w.log") FAIL line(s); $(cut -c1-200 "$S/freeze/validate-w$w.log" | head -1)"
done
runuser -u vllm -- env -i PATH=/run/current-system/sw/bin PYTHONDONTWRITEBYTECODE=1 python3 tools/phoenix/stage1_contracts.py check "$S/cv-host-frozen-plans.json" --root "$S/tree" 2>&1 | tail -2
bash tools/deploy/foxfire-restoration-verify.sh scan-experimental 2>&1 | tail -2; echo "scan rc ${PIPESTATUS[0]}"
systemctl show inkling2-rtx -p MainPID -p ActiveState
