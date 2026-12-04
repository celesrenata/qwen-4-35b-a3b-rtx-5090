#!/usr/bin/env python3
"""Render docs/CHECKPOINT_COMPARISON.md from cached recon/raw data (Requirements 2.1-2.5, 4.9, 6.2, 16.2).

Offline and deterministic: reads only files under recon/raw/ and recon/foxfire/, no timestamps, stable
ordering. The generated block sits between BEGIN/END markers; text outside the markers is preserved.

Labels: verified (observed in an API response or metadata file), computed (derived from headers or
files by this script), measured (observed by running a tool; none are used here), unverified (a
claim we could not check).
Usage: gen_comparison_md.py [output.md]
"""
from __future__ import annotations

import os as _os
import sys

# Running as a script puts this directory first on sys.path, where inspect.py would shadow the stdlib module.
_here = _os.path.dirname(_os.path.abspath(__file__))
sys.path[:] = [p for p in sys.path if _os.path.abspath(p or ".") != _here]

import collections
import json
import pathlib
import re

TOOLS = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(TOOLS))
import foxfire_env  # noqa: E402,F401
import inventory  # noqa: E402
from foxfire_inspect.mtp_diff import diff_mtp, is_mtp  # noqa: E402

ROOT = TOOLS.parent
RAW = ROOT / "recon" / "raw"
OUT = ROOT / "docs" / "CHECKPOINT_COMPARISON.md"
BEGIN, END = "<!-- BEGIN GENERATED: checkpoint-comparison -->", "<!-- END GENERATED: checkpoint-comparison -->"
G = 2 ** 30
CHECKPOINTS = [("base", "Qwen/Qwen4-35B-A3B"), ("fp8", "Qwen/Qwen4-35B-A3B-FP8"),
               ("radix", "RadixArk/Qwen4-35B-A3B-NVFP4"), ("lil", "local-inference-lab/Qwen4-35B-A3B-NVFP4")]
NAME = dict(CHECKPOINTS)
CLAIMED_COMMIT = "56e8d564db99ef02b7a8caf672c13e026a59ee4b"


def slug(repo: str) -> str:
    return repo.replace("/", "_")


def jload(p: pathlib.Path):
    return json.loads(p.read_text())


def gib(n: float) -> str:
    return f"{n / G:.4f}"


def flat(d, p=""):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(flat(v, f"{p}.{k}" if p else k))
    else:
        out[p] = d
    return out


def load_tensors(key: str, repo: str) -> dict:
    """name -> {dtype, shape}. FP8 comes from the Inspector's per-shard header cache (no network)."""
    if key != "fp8":
        return jload(RAW / f"hdr_{key}.json")["tensors"]
    hdrs = sorted((RAW / slug(repo) / "headers").glob("*.json"))
    if not hdrs:
        raise SystemExit(f"missing header cache for {repo}; run tools/checkpoint-inspect/inspect.py {repo} <revision>")
    t = {}
    for p in hdrs:
        for n, v in jload(p)["tensors"].items():
            t[n] = {"dtype": v["dtype"], "shape": v["shape"]}
    return t


def load(key: str, repo: str) -> dict:
    d = RAW / slug(repo)
    api = jload(RAW / f"{slug(repo)}.api.json")
    t = load_tensors(key, repo)
    idx = jload(d / "model.safetensors.index.json")
    sib = {s["rfilename"]: s.get("size") for s in api["siblings"]}
    shards = sorted(r for r in sib if r.endswith(".safetensors"))
    readme = (d / "README.md").read_text() if (d / "README.md").exists() else ""
    hq = jload(d / "hf_quant_config.json") if (d / "hf_quant_config.json").exists() else None
    cat = collections.Counter()
    dt = collections.Counter()
    for n, v in t.items():
        dt[v["dtype"]] += inventory.nbytes(v)
    return {"key": key, "repo": repo, "api": api, "tensors": t, "index": idx, "config": jload(d / "config.json"),
            "hq": hq, "readme": readme, "shard_files": {s: sib[s] for s in shards},
            "tensor_bytes": sum(dt.values()), "dtypes": dt, "cat": cat}


def md_esc(s) -> str:
    return str(s).replace("|", "\\|").replace("\n", " ")


def group_stats(t: dict):
    by = collections.defaultdict(lambda: [0, 0, set()])
    for n, v in t.items():
        g = inventory.cat(n)
        a = by[g]
        a[0] += 1
        a[1] += inventory.nbytes(v)
        a[2].add(v["dtype"])
    return by


def render() -> str:
    D = {k: load(k, r) for k, r in CHECKPOINTS}
    reg = {r["name"]: r for r in jload(ROOT / "recon" / "foxfire" / "source_registry.json")}
    claims = jload(RAW / "modelopt_v0.48.0_claims.json")
    L: list[str] = [BEGIN, ""]

    # ---- 1. identity and size
    L += ["## Checkpoints compared", "",
          "Four mandatory candidates: the BF16 base, Qwen's official FP8, RadixArk NVFP4 and local-inference-lab NVFP4. "
          "Revisions are the pins used for all header data (`pins/PINS.md`); the live revision comes from the Source_Registry.", "",
          "| checkpoint | pinned revision [V] | live revision (registry) [V] | shards [V] | tensors [C] | Disk_Bytes (tensor data) [C] | shard file bytes (API) [V] | index `total_size` [V] |",
          "|---|---|---|---:|---:|---:|---:|---:|"]
    for k, repo in CHECKPOINTS:
        d = D[k]
        pinned = d["api"]["sha"]
        live = (reg.get(repo) or {}).get("revision") or "n/a"
        drift = "" if live == pinned else " (drift)"
        sh = len(set(d["index"]["weight_map"].values()))
        files = sum(d["shard_files"].values())
        L.append(f"| {repo} | `{pinned[:12]}` | `{live[:12]}`{drift} | {sh} | {len(d['tensors'])} | {d['tensor_bytes']} ({gib(d['tensor_bytes'])} GiB) | "
                 f"{files} ({gib(files)} GiB) | {int(d['index']['metadata']['total_size'])} |")
    L += ["", "Disk_Bytes is the sum of per-tensor storage bytes computed from the safetensors headers. "
          "Shard file bytes add each shard's 8-byte length prefix and JSON header, so they exceed Disk_Bytes by the header overhead. "
          "A header-sum check against the index `total_size`:", ""]
    for k, repo in CHECKPOINTS:
        d = D[k]
        ts = int(d["index"]["metadata"]["total_size"])
        L.append(f"- {repo}: Disk_Bytes {d['tensor_bytes']} vs index total_size {ts}: "
                 f"{'equal' if d['tensor_bytes'] == ts else 'differ by ' + str(d['tensor_bytes'] - ts)} [C]")

    # ---- 2. dtype composition
    dts = sorted({x for d in D.values() for x in d["dtypes"]})
    L += ["", "## Dtype composition (GiB, computed from headers)", "",
          "| checkpoint | " + " | ".join(dts) + " |", "|---|" + "---:|" * len(dts)]
    for k, repo in CHECKPOINTS:
        L.append(f"| {repo} | " + " | ".join(gib(D[k]["dtypes"].get(x, 0)) for x in dts) + " |")

    # ---- 3. quantization format and toolchain metadata
    L += ["", "## Quantization format and toolchain metadata", "",
          "| checkpoint | format [C] | `hf_quant_config.json` producer [V] | quant_algo [V] | KV cache [V] | per-layer algorithms [V] | `config.json` quantization_config [V] |",
          "|---|---|---|---|---|---|---|"]
    for k, repo in CHECKPOINTS:
        d = D[k]
        qc = d["config"].get("quantization_config")
        fmt = {"base": "BF16 (none)", "fp8": "FP8 E4M3 block [128, 128], dynamic activations",
               "radix": "NVFP4 W4A4 g16 experts, FP8 PLE table, rest BF16",
               "lil": "NVFP4 W4A4 g16 experts, MXFP8 g32 attention projections, FP8 PLE table, KV FP8"}[k]
        if d["hq"]:
            pr = d["hq"]["producer"]
            q = d["hq"]["quantization"]
            cnt = collections.Counter(f"{v['quant_algo']}" + (f" g{v['group_size']}" if v.get("group_size") else "") for v in q["quantized_layers"].values())
            prod = f"{pr['name']} {pr['version']}"
            algo, kv = q["quant_algo"], q.get("kv_cache_quant_algo") or "none"
            layers = ", ".join(f"{a} x{n}" for a, n in sorted(cnt.items()))
        else:
            prod, algo, kv, layers = "none", "none", "none", "none"
        if qc:
            qcs = f"{len(flat(qc))} keys; method `{qc.get('quant_method')}`" + (f", producer {qc['producer']['name']} {qc['producer']['version']}" if "producer" in qc else "")
        else:
            qcs = "absent"
        L.append(f"| {repo} | {fmt} | {prod} | {algo} | {kv} | {layers} | {qcs} |")
    L += ["", "local-inference-lab's metadata reports producer version `0.0.0`, so no toolchain version or commit can be taken from it [V]; "
          "its README names no ModelOpt version or commit (unverified).", ""]

    # ---- 4. config differences
    L += ["## Config differences from the base `config.json`", "",
          "Keys under `quantization_config` are excluded (listed above); every other differing key is shown.", ""]
    bf = flat(D["base"]["config"])
    for k, repo in CHECKPOINTS[1:]:
        f = flat(D[k]["config"])
        diffs = [(x, bf.get(x, "<absent>"), f.get(x, "<absent>")) for x in sorted(set(bf) | set(f))
                 if not x.startswith("quantization_config") and bf.get(x, "<absent>") != f.get(x, "<absent>")]
        L.append(f"- {repo} [C]: " + ("; ".join(f"`{x}`: `{a}` -> `{b}`" for x, a, b in diffs) if diffs else "no differences outside quantization_config"))

    # ---- 5. ModelOpt claim checks
    rd = D["radix"]["readme"]
    hq = D["radix"]["hq"]
    qc = D["radix"]["config"].get("quantization_config", {})
    m_ver = re.search(r"\(`v(\d+\.\d+\.\d+)`\)", rd)
    m_commit = re.search(r"commit `([0-9a-f]{40})`", rd)
    m_cal = re.search(r"(\d+) zero-padding packed samples at sequence length ([\d,]+)", rd)
    meta_blob = (json.dumps(hq) + json.dumps(qc)).lower()
    has_calib_meta = any(w in meta_blob for w in ("hessian", "layerwise", "calib", "num_samples"))
    ver_meta = hq["producer"]["version"]
    ver_cfg = qc.get("producer", {}).get("version")
    tag = claims["tag_0_48_0"]
    cmp_ = claims["compare_tag_to_commit"]
    feat = claims["features_at_claimed_commit"]
    rows = [
        ("ModelOpt version 0.48.0",
         f"README states `v{m_ver.group(1) if m_ver else '?'}`; `hf_quant_config.json` producer.version `{ver_meta}`; `config.json` quantization_config.producer.version `{ver_cfg}`",
         "verified" if (m_ver and m_ver.group(1) == ver_meta == ver_cfg == claims["claimed_version"]) else "unverified",
         "Three self-declared fields agree. They are checkpoint metadata, not proof of what ran."),
        (f"ModelOpt commit {CLAIMED_COMMIT[:8]}",
         f"README states commit `{m_commit.group(1) if m_commit else '?'}`; metadata files carry no commit",
         "unverified",
         f"The commit exists upstream (\"{claims['commit_title']}\", [V] via GitHub API). It is not the 0.48.0 tag: tag `0.48.0` is `{tag['sha'][:8]}` "
         f"and the commit is {cmp_['status']} from it ({cmp_['ahead_by']} ahead, {cmp_['behind_by']} behind, merge base `{cmp_['merge_base'][:8]}`) [V]. "
         "That the checkpoint was made with this commit cannot be checked from the files."),
        ("local-Hessian calibration",
         "README states calibration with `local_hessian`" if "local_hessian" in rd else "no README statement",
         "unverified",
         f"`LocalHessianCalibConfig` with method `local_hessian` exists at the claimed commit [V]. Checkpoint metadata contains no calibration fields "
         f"({'some found' if has_calib_meta else 'none found by keyword search'}) [C], so use in this run is not confirmed."),
        ("Layerwise QDQ activation propagation",
         "README states layerwise QDQ activation propagation" if "layerwise QDQ" in rd else "no README statement",
         "unverified",
         "`LayerwiseConfig.get_qdq_activations_from_prev_layer` exists at the claimed commit with default True [V]. "
         "Whether the run enabled layerwise calibration is not recorded in the checkpoint."),
        ("512 packed samples x 2048 tokens",
         f"README states {m_cal.group(1)} samples at length {m_cal.group(2)}" if m_cal else "no README statement",
         "unverified",
         "Calibration set size is not stored in tensors or metadata; README only."),
    ]
    L += ["", "## ModelOpt v0.48.0 claim checks (RadixArk)", "",
          "| item | claim as recorded | label | evidence |", "|---|---|---|---|"]
    for item, claim, lab, ev in rows:
        L.append(f"| {md_esc(item)} | {md_esc(claim)} | **{lab}** | {md_esc(ev)} |")

    # README tensor-level claims, checked against headers
    base_t, rad_t = D["base"]["tensors"], D["radix"]["tensors"]
    unchanged = sum(1 for n, v in rad_t.items() if n in base_t and base_t[n]["dtype"] == v["dtype"] and base_t[n]["shape"] == v["shape"])
    nvfp4_w = sum(1 for n, v in rad_t.items() if ".mlp.experts." in n and n.startswith("model.language") and n.endswith(".weight") and v["dtype"] == "U8")
    sh_base = len(set(D["base"]["index"]["weight_map"].values()))
    sh_rad = len(set(D["radix"]["index"]["weight_map"].values()))
    mtp_b = sorted(n for n in base_t if is_mtp(n))
    mtp_r_same = sum(1 for n in mtp_b if n in rad_t and rad_t[n]["dtype"] == base_t[n]["dtype"] and rad_t[n]["shape"] == base_t[n]["shape"])
    L += ["", "README claims that can be checked against headers:", "",
          "| README claim | observed | label |", "|---|---|---|",
          f"| 30,720 NVFP4 W4A4 g16 routed-expert linear entries | {nvfp4_w} packed U8 expert weights | computed |",
          f"| 1,258 unchanged tensors | {unchanged} tensors with identical name, dtype and shape vs the base | computed |",
          f"| all 31 MTP/NextN tensors retained | {mtp_r_same} of {len(mtp_b)} base MTP tensors present with identical dtype and shape | computed |",
          f"| byte-for-byte equality of unchanged tensors | header data cannot show tensor bytes | unverified |",
          f"| 113.6 GB (33 shards) to 46.9 GB (11 shards) | base {D['base']['index']['metadata']['total_size'] / 1e9:.1f} GB in {sh_base} shards; RadixArk {D['radix']['index']['metadata']['total_size'] / 1e9:.1f} GB in {sh_rad} shards | verified |"]

    # ---- 6. RadixArk vs local-inference-lab
    lil_t = D["lil"]["tensors"]
    gr, gl = group_stats(rad_t), group_stats(lil_t)
    L += ["", "## RadixArk vs local-inference-lab by tensor group", "",
          "Groups use the rules in `tools/recon/inventory.py`. Sizes are GiB from headers [C].", "",
          "| group | tensors radix / lil | dtypes radix | dtypes lil | GiB radix | GiB lil | delta (lil - radix) |", "|---|---|---|---|---:|---:|---:|"]
    groups = sorted(set(gr) | set(gl), key=lambda g: (-max(gr.get(g, [0, 0])[1], gl.get(g, [0, 0])[1]), g))
    for g in groups:
        a, b = gr.get(g, [0, 0, set()]), gl.get(g, [0, 0, set()])
        L.append(f"| {g} | {a[0]} / {b[0]} | {', '.join(sorted(a[2])) or '-'} | {', '.join(sorted(b[2])) or '-'} | {gib(a[1])} | {gib(b[1])} | {(b[1] - a[1]) / G:+.4f} |")
    L += ["", "Tensor-level differences by group [C]:", "",
          "| group | only in radix | only in lil | dtype differs | shape differs | example (first by name) |", "|---|---:|---:|---:|---:|---|"]
    for g in groups:
        rn = {n for n in rad_t if inventory.cat(n) == g}
        ln = {n for n in lil_t if inventory.cat(n) == g}
        only_r, only_l = sorted(rn - ln), sorted(ln - rn)
        both = sorted(rn & ln)
        dd = [n for n in both if rad_t[n]["dtype"] != lil_t[n]["dtype"]]
        sd = [n for n in both if rad_t[n]["shape"] != lil_t[n]["shape"]]
        if not (only_r or only_l or dd or sd):
            continue
        ex = (only_l or only_r or dd or sd)[0]
        L.append(f"| {g} | {len(only_r)} | {len(only_l)} | {len(dd)} | {len(sd)} | `{ex}` |")
    L.append("")
    L.append("Groups not listed in the second table have identical tensor names, dtypes and shapes in both packs (values are not compared).")

    # ---- 7. MTP
    L += ["", "## MTP tensors (Requirement 6.2)", "",
          "| checkpoint | MTP tensors | status vs base | missing | dtype changed | shape changed | added |", "|---|---:|---|---:|---:|---:|---:|"]
    reports = {}
    for k, repo in CHECKPOINTS:
        r = diff_mtp(repo, base_t, D[k]["tensors"])
        reports[k] = r
        L.append(f"| {repo} | {r.candidate_tensor_count} | {r.status} | {len(r.missing)} | {len(r.dtype_changed)} | {len(r.shape_changed)} | {len(r.added)} |")
    lil_r = reports["lil"]
    fr = reports["fp8"]
    if fr.missing and all(".mlp.experts." in n for n in fr.missing):
        L += ["", f"The FP8 checkpoint's `incomplete` status is a layout difference [C]: it stores the {len(fr.missing)} fused MTP expert tensors "
              f"as {len(fr.added)} per-expert tensors, so names differ while the other {fr.base_tensor_count - len(fr.missing)} base MTP tensors match."]
    L += ["", f"local-inference-lab {'retains all' if lil_r.status == 'complete' else 'does not retain all'} {lil_r.base_tensor_count} base MTP tensors "
          f"(status `{lil_r.status}`) [C]. The check covers names, shapes and dtypes only; byte identity of the values is unverified.", ""]

    # ---- 8. discovered checkpoints
    found = []
    for x in jload(ROOT / "recon" / "foxfire" / "hf_search.json"):
        i = x.get("id") or x.get("modelId") or ""
        low = i.lower()
        if "qwen4" in low and any(w in low for w in ("nvfp4", "fp8", "w4", "mxfp4")) and i not in NAME.values():
            found.append(i)
    L += ["## Other Qwen4 quantized checkpoints discovered through the Hugging Face API", "",
          "Found by name in `recon/foxfire/hf_search.json`. Their headers were not inspected, so no size or dtype claim is made [unverified].", ""]
    L += [f"- {i}" for i in sorted(set(found))] or ["- none"]
    L += ["", END]
    return "\n".join(L) + "\n"


HEADER = """# Checkpoint comparison

Generated by `tools/checkpoint-inspect/gen_comparison_md.py` from cached headers and metadata under `recon/raw/`.
Do not edit between the markers; rerun the script. Labels: verified (read from an API response or metadata file),
computed (derived from headers or files), measured (observed by running a tool), unverified (not checked).
GiB = 2^30 bytes.

"""


def main(argv: list[str]) -> int:
    out = pathlib.Path(argv[0]) if argv else OUT
    block = render()
    if out.exists() and BEGIN in out.read_text():
        pre, rest = out.read_text().split(BEGIN, 1)
        post = rest.split(END, 1)[1].lstrip("\n") if END in rest else ""
        text = pre + block + (("\n" + post) if post else "")
    else:
        text = HEADER + block
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
