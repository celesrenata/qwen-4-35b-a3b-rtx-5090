"""Real-tensor qualification of the CPU NVFP4 reference (IGNITION-01).

For selected (layer, expert) pairs it range-fetches the BF16 source tensors from the immutable Qwen4 revision,
reads the RadixArk NVFP4 tensors from the local checkpoint, and records:
  * our RTN quantization error against BF16 (the control experiment);
  * RadixArk's error against BF16 (it is calibrated, not plain max-RTN, see docs/REAL_TENSOR_QUALIFICATION.md);
  * whether scale2 / block scales / codes agree with plain RTN;
  * the exact fixed-point check: decoding RadixArk codes and re-encoding on RadixArk's grid reproduces its codes.
Fused source layout: gate_up_proj [E, 2*ff, h] (gate rows first, then up) and down_proj [E, h, ff].
RadixArk shares one weight_scale_2 between gate_proj and up_proj of an expert; down_proj has its own.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

import numpy as np

_T = pathlib.Path(__file__).resolve().parent.parent
if str(_T) not in sys.path:
    sys.path.insert(0, str(_T))
import foxfire_env  # noqa: E402,F401
from foxfire_quantize import nvfp4_ref as nf  # noqa: E402
from foxfire_quantize.hf_range import LocalSafetensors, RemoteSafetensors  # noqa: E402

ROOT = _T.parent
SRC_REPO, SRC_REV = "Qwen/Qwen4-35B-A3B", "c06f0c19d9411aba77f8d5948f69ae825c7161cb"
LOCAL = ROOT / "work" / "models" / "radixark-nvfp4"
PFX = "model.language_model.layers.{l}.mlp.experts."


def _local_index() -> dict:
    return json.loads((LOCAL / "model.safetensors.index.json").read_text())["weight_map"]


def _remote_index() -> dict:
    import urllib.request
    url = f"https://huggingface.co/{SRC_REPO}/resolve/{SRC_REV}/model.safetensors.index.json"
    return json.load(urllib.request.urlopen(url, timeout=60))["weight_map"]


class Sources:
    def __init__(self):
        self.lidx, self.ridx = _local_index(), _remote_index()
        self._l, self._r = {}, {}

    def local(self, name):
        f = self.lidx[name]
        return self._l.setdefault(f, LocalSafetensors(LOCAL / f))

    def remote(self, name):
        f = self.ridx[name]
        return self._r.setdefault(f, RemoteSafetensors(SRC_REPO, SRC_REV, f))


def _radix(src: Sources, base: str):
    f = src.local(base + ".weight")
    shape = f.info(base + ".weight")["shape"]
    codes = np.frombuffer(f.read_raw(base + ".weight")[0], np.uint8).reshape(shape)
    scales = np.frombuffer(f.read_raw(base + ".weight_scale")[0], np.uint8).reshape(f.info(base + ".weight_scale")["shape"])
    s2 = np.float32(f.read(base + ".weight_scale_2").reshape(-1)[0])
    return codes, scales, s2


def _cmp(name, w, rcodes, rscales, rs2, rtn):
    dec_r = nf.dequantize_arrays(rcodes, rscales, rs2)
    dec_o = nf.dequantize(rtn)
    re = nf.encode_with_scales(dec_r, rscales, rs2)
    return {
        "tensor": name, "shape": list(w.shape),
        "rtn_vs_bf16": nf.error_metrics(w, dec_o),
        "radixark_vs_bf16": nf.error_metrics(w, dec_r),
        "rtn_stats": {k: v for k, v in rtn.stats.items()},
        "rtn_scales": nf.scale_distribution(rtn),
        "scale2_equal": bool(rtn.scale2 == rs2), "scale2_rtn": float(rtn.scale2), "scale2_radixark": float(rs2),
        "block_scale_agreement": float((rtn.scales == rscales).mean()),
        "code_agreement": float((rtn.codes == rcodes).mean()),
        "radixark_median_scale_over_rtn": float(np.median(nf.E4M3[rscales].astype(np.float64) * float(rs2) /
                                                          (nf.E4M3[rtn.scales].astype(np.float64) * float(rtn.scale2)))),
        "radixark_fixed_point_exact": bool(np.array_equal(nf.dequantize_arrays(re, rscales, rs2), dec_r)),
        "radixark_negative_zero_codes": int((nf.unpack_codes(rcodes) == 8).sum()),
        "radixark_vs_rtn_decoded": nf.error_metrics(dec_r, dec_o),
    }


def run(layers, experts, out: pathlib.Path):
    src = Sources()
    results = []
    for l in layers:
        pre = PFX.format(l=l)
        gu_r, dn_r = src.remote(pre + "gate_up_proj"), src.remote(pre + "down_proj")
        for e in experts:
            gu = gu_r.read(pre + "gate_up_proj", e, e + 1)[0]
            dn = dn_r.read(pre + "down_proj", e, e + 1)[0]
            ff = gu.shape[0] // 2
            s2_gu = nf.global_scale(np.abs(gu).max(), "recip")      # gate and up share one global scale
            rows = []
            for nm, w, s2 in (("gate_proj", gu[:ff], s2_gu), ("up_proj", gu[ff:], s2_gu), ("down_proj", dn, None)):
                base = f"{pre}{e}.{nm}"
                rc, rs, rs2 = _radix(src, base)
                rtn = nf.quantize(w, scale2=None if s2 is None else float(s2), s2_rule="recip")
                rows.append(_cmp(base, w, rc, rs, rs2, rtn))
            results.append({"layer": l, "expert": e, "tensors": rows})
    out.parent.mkdir(parents=True, exist_ok=True)
    doc = {"source": {"repo": SRC_REPO, "revision": SRC_REV}, "radixark_local": str(LOCAL.relative_to(ROOT)),
           "results": results}
    out.write_text(json.dumps(doc, indent=1))
    return doc


def summarize(doc) -> dict:
    t = [r for e in doc["results"] for r in e["tensors"]]
    f = lambda k, sub: float(np.mean([x[k][sub] for x in t]))
    return {"n_tensors": len(t),
            "mean_rel_l2_rtn": f("rtn_vs_bf16", "rel_l2"), "mean_rel_l2_radixark": f("radixark_vs_bf16", "rel_l2"),
            "mean_cos_rtn": f("rtn_vs_bf16", "cosine"), "mean_cos_radixark": f("radixark_vs_bf16", "cosine"),
            "scale2_equal_all": all(x["scale2_equal"] for x in t),
            "mean_block_scale_agreement": float(np.mean([x["block_scale_agreement"] for x in t])),
            "fixed_point_exact_all": all(x["radixark_fixed_point_exact"] for x in t)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--layers", type=int, nargs="+", default=[0, 19, 39])
    ap.add_argument("--experts", type=int, nargs="+", default=[0, 1, 100, 255])
    ap.add_argument("--out", default=str(ROOT / "results" / "ignition01" / "real_tensor_qualification.json"))
    a = ap.parse_args()
    d = run(a.layers, a.experts, pathlib.Path(a.out))
    print(json.dumps(summarize(d), indent=1))
