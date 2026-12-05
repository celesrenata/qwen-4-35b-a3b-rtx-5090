#!/usr/bin/env python3
"""Verify the DFlash 2 drafter checkpoint against pins/dflash2.lock (CPU only; reads the safetensors header, hashes the file).
  dflash2_verify.py verify <dir> [--lock pins/dflash2.lock] [--no-hash] [--json OUT]
Checks: file sha256 and size equal the lock, 81 tensors, all BF16, 395,158,784 parameters, the 81 names are exactly those the upstream
converter reads (tools/convert/dflash2_attach.py `wanted`), fc.weight shape, and the draft KV bytes per token."""
import argparse
import hashlib
import json
import math
import pathlib
import struct
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHUNK = 64 << 20
LAYER_TENSORS = ("input_layernorm.weight", "post_attention_layernorm.weight", "self_attn.q_proj.weight", "self_attn.k_proj.weight",
                 "self_attn.v_proj.weight", "self_attn.o_proj.weight", "self_attn.q_norm.weight", "self_attn.k_norm.weight",
                 "mlp.gate_proj.weight", "mlp.up_proj.weight", "mlp.down_proj.weight", "attention_conv.base_kernel",
                 "attention_conv.kernel_projection.weight", "mlp_conv.base_kernel", "mlp_conv.kernel_projection.weight")


def read_header(path):
    with open(path, "rb") as f:
        (n,) = struct.unpack("<Q", f.read(8))
        if n <= 0 or n > (100 << 20):
            raise ValueError(f"{path}: implausible safetensors header length {n}")
        head = json.loads(f.read(n))
    head.pop("__metadata__", None)
    return head


def wanted(layers):
    """Tensor names upstream's converter reads (mirrors dflash2_attach.wanted)."""
    names = {"fc.weight", "hidden_norm.weight", "norm.weight", "candidate_selector.hidden_projection.weight",
             "candidate_selector.predecessor_codebook", "candidate_selector.successor_codebook"}
    names |= {f"layers.{i}.{s}" for i in range(layers) for s in LAYER_TENSORS}
    return names


def kv_bytes_per_token(cfg):
    """K and V, BF16, per layer: 2 * kv_heads * head_dim * 2 bytes."""
    return int(cfg["num_hidden_layers"]) * 2 * int(cfg["num_key_value_heads"]) * int(cfg["head_dim"]) * 2


def summarize(head):
    return {"tensors": len(head), "params": sum(math.prod(t["shape"]) for t in head.values()),
            "dtypes": sorted({t["dtype"] for t in head.values()})}


def parse_lock(text):
    rows = {}
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            k, _, v = line.partition("=")
            rows[k] = v
    return rows


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(CHUNK):
            h.update(b)
    return h.hexdigest()


def verify(path_dir, lock, do_hash=True):
    """Returns a list of error strings (empty = verified)."""
    d = pathlib.Path(path_dir)
    st, cfgp = d / "model.safetensors", d / "config.json"
    errs = []
    head = read_header(st)
    s = summarize(head)
    if s["tensors"] != int(lock["tensors"]):
        errs.append(f"tensors {s['tensors']} != {lock['tensors']}")
    if s["params"] != int(lock["params"]):
        errs.append(f"params {s['params']} != {lock['params']}")
    if s["dtypes"] != ["BF16"]:
        errs.append(f"dtypes {s['dtypes']} != ['BF16']")
    cfg = json.loads(cfgp.read_text())
    want = wanted(int(cfg["num_hidden_layers"]))
    if set(head) != want:
        errs.append(f"names differ from the converter's list: missing {sorted(want - set(head))[:3]}, extra {sorted(set(head) - want)[:3]}")
    fc = head.get("fc.weight")
    targets = cfg["dflash_config"]["target_layer_ids"]
    if fc and fc["shape"] != [cfg["hidden_size"], cfg["hidden_size"] * len(targets)]:
        errs.append(f"fc.weight shape {fc['shape']}")
    if kv_bytes_per_token(cfg) != int(lock["draft_kv_bytes_per_token"]):
        errs.append(f"draft KV {kv_bytes_per_token(cfg)} B/token != {lock['draft_kv_bytes_per_token']}")
    if st.stat().st_size != int(lock["model_safetensors_bytes"]):
        errs.append(f"size {st.stat().st_size} != {lock['model_safetensors_bytes']}")
    if do_hash:
        if sha256_file(st) != lock["model_safetensors_sha256"]:
            errs.append("model.safetensors sha256 differs from the lock")
        if sha256_file(cfgp) != lock["config_json_sha256"]:
            errs.append("config.json sha256 differs from the lock")
    return errs


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("verify")
    v.add_argument("dir")
    v.add_argument("--lock", default=str(ROOT / "pins" / "dflash2.lock"))
    v.add_argument("--no-hash", action="store_true")
    v.add_argument("--json", metavar="OUT", help="write the verdict, counts and file hashes as JSON")
    a = ap.parse_args(argv)
    errs = verify(a.dir, parse_lock(pathlib.Path(a.lock).read_text()), do_hash=not a.no_hash)
    s = summarize(read_header(pathlib.Path(a.dir) / "model.safetensors"))
    print(f"dflash2_verify: {s['tensors']} tensors, {s['params']} params, dtypes {s['dtypes']}")
    for e in errs:
        print("ERROR:", e)
    print("dflash2_verify:", "VERIFIED" if not errs else "FAILED")
    if a.json:
        d = pathlib.Path(a.dir)
        rec = {"verdict": "VERIFIED" if not errs else "FAILED", "errors": errs, "hashed": not a.no_hash, **s,
               "lock": str(pathlib.Path(a.lock).relative_to(ROOT)) if pathlib.Path(a.lock).is_absolute() and ROOT in pathlib.Path(a.lock).parents else a.lock,
               "model_safetensors_bytes": (d / "model.safetensors").stat().st_size}
        if not a.no_hash:
            rec["model_safetensors_sha256"] = sha256_file(d / "model.safetensors")
            rec["config_json_sha256"] = sha256_file(d / "config.json")
        pathlib.Path(a.json).write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n")
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
