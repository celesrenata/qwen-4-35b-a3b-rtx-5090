. /var/lib/foxfire/aftershock/jobs/a06/job_a06_common.sh
# AS-06 numerical fidelity: the BF16 reference (jesdga/basalt-quality-v2 qwen4-35b-a3b assistant, sha256 6ad492ae...), suite estimator
# (top-256 + leftover KLD, assistant rows, 5120 context, spec 0, 2000 bootstrap), --kv nvfp4, rows kept for paired comparisons against A.
# A runs twice (determinism of the harness). Verdict: pass when every arm produced a result with kld_mean.
Q=/var/lib/foxfire/quality/qwen4-35b-a3b; ( cd $Q && sha256sum -c SHA256SUMS ) || { echo "reference hash" >&2; exit 2; }
B=$A6/qual; rm -rf $B; mkdir -p $B
for a in A A2 D E128 Fbal Fmax; do
  arm=${a%2}; mkdir -p $B/$a/home
  ( V="$(arm_env $arm)"; [ -n "$V" ] && export $V
    HOME=$B/$a/home $(arm_engine $arm)/bin/basalt-bench --model $KVP --quality $Q/ref_qwen4_35b_assistant.safetensors --quality-role assistant \
      --quality-max-context 5120 --quality-boot 2000 --logs $B/$a/logs -o json -- --kv nvfp4 --spec 0 --max-context 5120 $(arm_extra $arm) \
      > $B/$a/result.json 2> $B/$a/stderr ) || true
done
ok=pass; for a in A A2 D E128 Fbal Fmax; do grep -q kld_mean $B/$a/result.json 2>/dev/null || ok=fail; done
echo $ok > $GPUQ_JOB_DIR/verdict
exit 0
