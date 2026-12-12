#!/bin/sh
# CPU job on esnixi (no GPU, no gpuq slot): run the held-out dedup against the discovery sets. Staged inputs under STAGE (see README line in dedup_heldout.py):
#   STAGE/heldout (this directory with corpus/), STAGE/tier1_subset.json, STAGE/tier2_prompts.jsonl.gz (git show 00ed812:results/phoenix/ascension-c/corpus/qwen4-corpus-prompts.jsonl.gz),
#   STAGE/streams (git archive of the qwen repo: docs/*.md docs/phoenix tools/wildfire). Usage: run_dedup.sh STAGE > dedup_run.txt
STAGE=${1:-/var/lib/foxfire/crown/cr06/heldout-stage}
cd "$STAGE" && python3 heldout/dedup_heldout.py --corpus heldout/corpus --out heldout/manifest.json \
  --pack /var/lib/foxfire/packs-candidates/crown-acc/R0-dense-q8.basalt --up-tools /nix/store/r0sqhl7xdhhmy74r6wqcd78vqwr7cpay-basalt-qwen4-upstream-ref-0.6.2/tools \
  --gate2-corpus /var/lib/foxfire/crown/gate2/g1/corpus --corpus-jsonl /var/lib/foxfire/quality/qwen4-35b-a3b/corpus.jsonl --tier1-subset tier1_subset.json \
  --tier2-prompts tier2_prompts.jsonl.gz --streams-root streams --e3-sums /var/lib/foxfire/quality/qwen4-35b-a3b/SHA256SUMS --sources heldout/build_sources.json
