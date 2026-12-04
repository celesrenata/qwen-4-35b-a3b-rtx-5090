"""Synthetic KV fidelity sweep (CPU). SYNTHETIC DATA: channel-outlier Gaussian keys, Gaussian values. It orders the
profiles and rotations under a stated model; it is NOT evidence about Qwen4 activations. Real K/V capture needs a model
forward pass and is listed in docs/SM120_EXPERIMENT_PROPOSAL.md."""
import json, pathlib, sys
import numpy as np
_T = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_T))
import foxfire_env  # noqa: F401
from foxfire_quantize import kv_profiles as kv

def run(seeds=(0, 1, 2, 3, 4), T=1024, outlier_sigma=0.7):
    out = []
    for pid in ("KV-1", "KV-2", "KV-3"):
        for rot in (kv.ROTATIONS if pid != "KV-1" else ("r0",)):
            vals = []
            for s in seeds:
                rng = np.random.default_rng(s)
                k = (rng.standard_normal((T, 256)) * rng.lognormal(0, outlier_sigma, 256)).astype(np.float32)
                v = rng.standard_normal((T, 256)).astype(np.float32)
                q = (rng.standard_normal((32, 256)) * rng.lognormal(0, outlier_sigma, 256)).astype(np.float32)
                vals.append(kv.attention_fidelity(q, k, v, pid, rotation=rot))
            f = lambda g: [g(x) for x in vals]
            out.append({"profile": pid, "rotation": rot, "n_seeds": len(seeds),
                        "out_rel_l2_mean": float(np.mean(f(lambda x: x["output"]["rel_l2"]))),
                        "out_rel_l2_sd": float(np.std(f(lambda x: x["output"]["rel_l2"]), ddof=1)),
                        "attn_kl_mean": float(np.mean(f(lambda x: x["attn_kl"]))),
                        "top1_mean": float(np.mean(f(lambda x: x["top1_agreement"])))})
    return out

if __name__ == "__main__":
    res = {"data": "synthetic", "rows": run(), "capacity_theoretical": kv.capacity_matrix()}
    p = _T.parent / "results" / "ignition_kv" / "synthetic_fidelity.json"
    p.write_text(json.dumps(res, indent=1))
    for r in res["rows"]:
        print(f'{r["profile"]} {r["rotation"]:5s} out_relL2={r["out_rel_l2_mean"]:.4f}±{r["out_rel_l2_sd"]:.4f} KL={r["attn_kl_mean"]:.5f} top1={r["top1_mean"]:.3f}')
    print()
    for r in res["capacity_theoretical"]:
        if r["profile"] in ("KV-1","KV-3") or r["positions"] in (131072,1048576): print(r["profile"], r["positions"], round(r["total_gib"],2))
