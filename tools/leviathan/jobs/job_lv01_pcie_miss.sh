# LV-01 FEAT-002: mapped zero-copy gather vs DMA staging for the NVFP4 KV miss path, idle and under host load (pcie_miss_bench.cu,
# built on esnixi with nvcc 13.5, binary hash-gated). Verdict pass = the bench ran to completion, every variant's device bytes equal the
# host source (the bench's own memcmp count `bad` is 0) and all 3 miss counts x idle/loaded x all variants have positive measured times.
# The decision (mapped vs dma) is computed from the measured medians and written to decision.json; it is not part of pass/fail.
B=/var/lib/foxfire/leviathan/lv01/bench
O=/var/lib/foxfire/leviathan/lv01/pcie-$(basename $GPUQ_JOB_DIR); mkdir -p $O
. /var/lib/foxfire/nw01/scripts/env_nw01.sh
echo fail > $GPUQ_JOB_DIR/verdict
EXPECT=1ddbedd065bbce089f531f04fe9d5bcf06080940c05f53684f4e365e3c902c8d
got=$(sha256sum $B/pcie_miss_bench | cut -d" " -f1)
[ "$got" = "$EXPECT" ] || { echo "bench hash mismatch $got" | tee $O/hash.txt; exit 2; }
nvidia-smi -q | grep -A3 "PCIe Generation\|Link Width" > $O/link.txt
$B/pcie_miss_bench > $O/pcie_miss.json 2> $O/stderr.txt; RC=$?
echo "bench exit $RC"; head $O/stderr.txt
$SERVE_PY/bin/python3 - $O/pcie_miss.json $RC > $O/verdict.txt <<'PY'
import json, sys
rc = int(sys.argv[2])
try: d = json.load(open(sys.argv[1]))
except Exception as e: print("fail", e); sys.exit(0)
keys = ["a_gather_us_med", "a_graph_round_per_layer_us_med", "b1_dma_gpu_us_med", "b1_dma_issue_cpu_us_med", "b2_graph_nodes_us_med", "c_compact_poll_dma_wall_us_med"]
r = d["results"]
ok = rc == 0 and d["bad"] == 0 and len(r) == 6 and all(x[k] > 0 for x in r for k in keys)
dec = {}
for x in r:
    # legal in-graph, data-dependent DMA forms cost at least the compaction round trip (c); a vs c decides, b1/b2 are context
    dec["loaded%d_M%d" % (x["loaded"], x["misses_per_layer"])] = {"mapped_us": x["a_gather_us_med"], "dma_wall_us": x["c_compact_poll_dma_wall_us_med"],
        "dma_over_mapped": round(x["c_compact_poll_dma_wall_us_med"] / x["a_gather_us_med"], 2),
        "dma_gpu_only_over_mapped": round(x["b1_dma_gpu_us_med"] / x["a_gather_us_med"], 2)}
mapped_loses_clearly = all(v["mapped_us"] > 2 * v["dma_wall_us"] for v in dec.values())
json.dump({"decision": "implement dma" if mapped_loses_clearly else "keep mapped gather", "cases": dec}, open(sys.argv[1].replace("pcie_miss.json", "decision.json"), "w"), indent=1)
print("pass" if ok else "fail")
PY
head -60 $O/decision.json
head -1 $O/verdict.txt > $GPUQ_JOB_DIR/verdict
echo "job verdict: $(cat $GPUQ_JOB_DIR/verdict)"
exit 0
