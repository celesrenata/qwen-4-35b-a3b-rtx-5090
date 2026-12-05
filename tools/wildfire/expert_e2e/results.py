"""Result schema and comparator for qwen4exp_expert_e2e_bench's JSON (schema foxfire.expert_e2e.v1): validation, error against the float64 reference of the
NVFP4 format, and the dispatch crossover curve (M versus complete latency per arm). Evidence classes stay separate: latency and error are measured values of a
GPU run, `source`/`evidence` of a case say whether its routing is measured or an assumption."""
import json
import pathlib
import numpy as np
from . import nvfp4, routing
SCHEMA = "foxfire.expert_e2e.v1"
ARMS = {"1": "dp4a_decode_native_expert_grouped", "2": "int8_mmq_prompt", "3": "native_nvfp4_prefill_fp4", "4": "small_batch_native_fp4_candidate"}
ARM_PATHS = {   # what each arm launches: engine code or a harness port, recorded in every report
    "1": "engine: quantize_q8_1_rows + native_expert_grouped; harness: plan kernel, accumulate",
    "2": "engine: mmq::quantize/Context::run/swiglu; harness: plan kernel, accumulate",
    "3": "engine: fp4::quantize_tokens, fused::group, fp4::plan_blocks, fp4::run_batch; harness: accumulate",
    "4": "harness kernels (new CUDA): small_gu_kernel, small_dn_kernel on the engine's mma tile; engine: fp4::quantize_tokens; harness: plan kernel, accumulate",
}
DECODE_EXPERT_SHARE = 0.26   # decode experts with router and shared expert, share of the verify window (Campaign R, docs/TENSORFIRE_E2E_PLAN.md)
def validate_result(doc):
    errs = []
    if doc.get("schema") != SCHEMA:
        errs.append(f"schema {doc.get('schema')!r} != {SCHEMA}")
    for k in ("harness", "option", "gpu", "layer", "n_expert", "k", "n_embd", "ff", "reps", "cases"):
        if k not in doc:
            errs.append(f"missing {k}")
    if errs:
        return errs
    reps = doc["reps"]
    seen = set()
    for c in doc["cases"]:
        lab = c.get("label", "?")
        if lab in seen:
            errs.append(f"{lab}: duplicate case")
        seen.add(lab)
        try:
            routing.parse_label(lab)
        except ValueError as e:
            errs.append(str(e))
        if c.get("rows") != c.get("M", 0) * doc["k"]:
            errs.append(f"{lab}: rows != M * k")
        if not c.get("arms"):
            errs.append(f"{lab}: no arms")
        for a, r in c.get("arms", {}).items():
            if a not in ARMS:
                errs.append(f"{lab}: unknown arm {a}")
                continue
            lat = r.get("latency_us", {})
            s = lat.get("samples", [])
            if len(s) != reps or not all(isinstance(v, (int, float)) and v > 0 for v in s):
                errs.append(f"{lab} arm {a}: latency samples must be {reps} positive numbers")
            elif not lat["min"] <= lat["p10"] <= lat["median"] <= lat["p90"]:
                errs.append(f"{lab} arm {a}: min/p10/median/p90 out of order")
            if not r.get("stages_us_median"):
                errs.append(f"{lab} arm {a}: no stage breakdown")
    return errs
def error_metrics(out, ref):
    out, ref = np.asarray(out, np.float64).ravel(), np.asarray(ref, np.float64).ravel()
    if out.shape != ref.shape:
        raise ValueError("shape mismatch")
    if not np.isfinite(out).all():
        return {"finite": False, "rel_l2": None, "max_abs": None, "rel_max": None}
    d = out - ref
    rn = float(np.linalg.norm(ref))
    return {"finite": True, "rel_l2": float(np.linalg.norm(d) / rn) if rn > 0 else None, "max_abs": float(np.abs(d).max()),
            "rel_max": float(np.abs(d).max() / np.abs(ref).max()) if np.abs(ref).max() > 0 else None}
def reference_output(x, ids, weights, blob_of, n_embd=nvfp4.N_EMBD, ff=nvfp4.FF):
    """float64 reference: out[t] = sum_j w[t, j] * expert(ids[t, j])(x[t]); blob_of(e) -> blob bytes. Decodes each distinct expert once."""
    dec = {}
    out = np.zeros(x.shape, np.float64)
    for t in range(x.shape[0]):
        for j in range(ids.shape[1]):
            e = int(ids[t, j])
            if e not in dec:
                dec[e] = nvfp4.decode_blob(blob_of(e), n_embd, ff)
            out[t] += weights[t, j] * nvfp4.expert_forward(x[t], dec[e])
    return out
def compare_outputs(doc, out_dir, routing_path, blob_of):
    """Per case and arm the error of the dumped output against the float64 reference of the same routing and activations."""
    E, K, cases = routing.read_routing(routing_path)
    by = {c["label"]: c for c in cases}
    res = {}
    for c in doc["cases"]:
        r = by[c["label"]]
        x = np.fromfile(pathlib.Path(out_dir) / f"{c['label']}_x.f32", np.float32).reshape(c["M"], doc["n_embd"]).astype(np.float64)
        ref = reference_output(x, r["ids"], np.full(r["ids"].shape, 1.0 / K), blob_of, doc["n_embd"], doc["ff"])
        res[c["label"]] = {}
        for a, arm in c["arms"].items():
            f = arm.get("output")
            if not f:
                continue
            res[c["label"]][a] = error_metrics(np.fromfile(pathlib.Path(out_dir) / f, np.float32), ref)
    return res
def latency_table(doc, stat="median"):
    """{source: {arm: {M: latency_us}}} from the stream-launch latencies (graph latencies, when present, under key 'graph:<arm>')."""
    t = {}
    for c in doc["cases"]:
        src, M = routing.parse_label(c["label"])
        for a, r in c["arms"].items():
            t.setdefault(src, {}).setdefault(a, {})[M] = r["latency_us"][stat]
            if "median" in r.get("graph", {}):
                t[src].setdefault("graph:" + a, {})[M] = r["graph"][stat]
    return t
def crossover(doc):
    """Per source and M the fastest arm, and for each arm pair (candidate, baseline '1') the smallest M from which the candidate stays faster. Arms compared by median
    stream-launch latency of the whole path; arms missing at some M (an unavailable arm) are skipped at that M."""
    out = {}
    for src, arms in latency_table(doc).items():
        plain = {a: v for a, v in arms.items() if not a.startswith("graph:")}
        Ms = sorted({m for v in plain.values() for m in v})
        winner = {m: min((a for a in plain if m in plain[a]), key=lambda a: plain[a][m]) for m in Ms}
        cross = {}
        for a in plain:
            if a == "1" or "1" not in plain:
                continue
            ms = [m for m in Ms if m in plain[a] and m in plain["1"]]
            beats = [plain[a][m] < plain["1"][m] for m in ms]
            first = next((ms[i] for i in range(len(ms)) if all(beats[i:])), None)
            cross[a] = {"faster_than_arm1_from_M": first, "faster_at": [m for m, b in zip(ms, beats) if b]}
        out[src] = {"fastest_by_M": winner, "crossover_vs_arm1": cross}
    return out
def recoverable_share(t_baseline_us, t_winner_us, share=DECODE_EXPERT_SHARE):
    """Share of the verify window a faster expert path could recover: share * (1 - t_winner / t_baseline). Derived arithmetic, not a measurement of the window."""
    if t_baseline_us <= 0 or t_winner_us <= 0:
        raise ValueError("latencies must be positive")
    return share * max(0.0, 1.0 - t_winner_us / t_baseline_us)
def report(doc, out_dir=None, routing_path=None, blob_of=None):
    errs = validate_result(doc)
    if errs:
        raise ValueError("; ".join(errs))
    rep = {"schema": "foxfire.expert_e2e.report.v1", "gpu": doc["gpu"], "layer": doc["layer"], "arm_paths": ARM_PATHS,
           "latency_us_median": latency_table(doc), "crossover": crossover(doc)}
    if out_dir and routing_path and blob_of:
        rep["error_vs_float64"] = compare_outputs(doc, out_dir, routing_path, blob_of)
    return rep
