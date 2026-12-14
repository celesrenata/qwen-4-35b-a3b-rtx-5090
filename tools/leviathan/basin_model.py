#!/usr/bin/env python3
"""CROWN CR-07: the BASIN VRAM/host memory model, parameterized by the indexer and K/V representation, and its fit from boot probes.

What the engine does (read from load/cache_size.cpp, not guessed): after everything is loaded it prints
  expert cache auto: X GiB free, R MiB reserved (+D MiB for the draft head, +L MiB for what the start loads after, +F MiB for the first requests) -> S slots
and S = min(10240, floor((X - R - D - L - F) / blob)). So a configuration keeps every expert iff
  X - R - D - L - F >= 10240 * blob.                                                                   (the feasibility rule)
Each term is modelled separately and fitted from the engine's own lines (tools/leviathan/data/basin_probes.json):
  X (free VRAM when the cache is sized)   = x0[spec] - d[spec] * N - c_solo * max_ctx - c_sess * sum(ctx) - k_pin * pinned host GiB - sum(slot bytes)
        (page-locked host memory takes device memory per GiB mapped: the host K/V pool backs on demand, so with the pool on the card has more free)
        slot bytes = fixed_state + indexer_bytes_per_token[idx] * ctx + hot_cells * (layers * kv_bytes_per_cell_layer + hot_meta)
  D (draft head)                          = min(draft_cap, draft_per_session * N)           (DFlash2 only)
  L + F (later allocations + first requests) = fixed + per_session * N + per_session_mtok * sum(ctx) + graph_mib_per_count * counts(rows(N))
        rows(N) = min(256, max(2, spec_rows * N)) (kVerifyMaxT), counts(r) = r if r <= 64 else 64 + (r - 64) // 16 (cache_size.cpp)
The graph term is why the old two-point line (437 + 37 MiB/slot, fitted at 2 and 16 slots) under-predicted at 32 DFlash2 sessions:
the window rows reach their cap of 256 and the captured graphs take the rest of the card.
Host: committed K/V = sum(committed tokens) * layers * bytes_per_cell_layer (pool on), or the ceilings (pool off, LV-01 pinning)."""
import json, math, pathlib, sys

MIB = 1 << 20
GIB = 1 << 30
HERE = pathlib.Path(__file__).resolve().parent
DEFAULT_MODEL = HERE / "data_gpu_model.json"
DEFAULT_PROBES = HERE / "data" / "basin_probes.json"
SPEC_ROWS = {"native": 1, "dflash8": 8, "dflash4": 4}
VERIFY_MAX_ROWS = 256        # kVerifyMaxT
GRAPH_MIB_PER_COUNT = 8      # kGraphBytesPerCount (cache_size.cpp)
EXPERTS = 10240


def load(path=None):
    return json.load(open(path or DEFAULT_MODEL))


def counts(rows):
    return rows if rows <= 64 else 64 + (rows - 64) // 16


def window_rows(spec, n):
    return min(VERIFY_MAX_ROWS, max(2, SPEC_ROWS[spec] * n))


def spec_family(spec):
    return "native" if spec == "native" else "dflash"


def slot_bytes(m, ctx, hot, indexer="fp8", kv="nvfp4"):
    """VRAM of one session slot: fixed state + indexer rows (grow with the ceiling) + the hot K/V cells (kv_resident, 0 = resident)."""
    r = m["representations"]; k = r["kv"][kv]
    hot_b = k["layers"] * k["bytes_per_cell_layer"] + k["hot_meta_bytes_per_cell"]
    cells = hot if hot > 0 else ctx
    return m["terms"]["fixed_state_bytes"] + r["indexer"][indexer]["bytes_per_token"] * ctx + cells * hot_b


def kv_auto_pick(sessions, rows, selection_cells=2051, page=4, min_cells=20480):
    """The Python port of serve/kv_auto.hpp (the engine's --kv-resident auto): cells per layer, or None with the refusal."""
    union = (rows * (selection_cells // page + 2)) * page
    floor = max(union, -(-min_cells // page) * page)
    limit = 81920 if sessions <= 4 else 20480
    return (None, floor) if floor > limit else (limit, floor)


def pinned_gib_at_boot(m, ctxs, pool_mib=0, kv="nvfp4"):
    """Host K/V the engine has pinned when the cache is sized: every ceiling in full (LV-01 pinning), or the pool's base chunks (pool on: ~0)."""
    k = m["representations"]["kv"][kv]
    return 0.0 if pool_mib > 0 else sum(ctxs) * k["layers"] * k["bytes_per_cell_layer"] / GIB


def predict(m, sessions, spec="native", indexer="fp8", reserve_mib=128, kv="nvfp4", pool_mib=0):
    """sessions: list of (ctx, hot_cells). Returns the engine's expected 'expert cache auto' accounting."""
    n = len(sessions); t = m["terms"]; fam = spec_family(spec)
    ctxs = [c for c, _ in sessions]; mt = sum(ctxs) / MIB
    slots_mib = sum(slot_bytes(m, c, h, indexer, kv) for c, h in sessions) / MIB
    xf = t["x_free"][fam]
    x = xf["x0_mib"] - xf["per_session_mib"] * n - xf["per_ctx_max_mib_per_mtok"] * (max(ctxs) / MIB) - xf["per_ctx_sum_mib_per_mtok"] * mt - xf["per_pinned_gib_mib"] * pinned_gib_at_boot(m, ctxs, pool_mib, kv) - slots_mib
    lf = t["late_first"][fam]
    graph = GRAPH_MIB_PER_COUNT * counts(window_rows(spec, n)) if n >= 2 else 0
    late_first = lf["fixed_mib"] + lf["per_session_mib"] * n + lf["per_session_mtok_mib"] * mt + graph
    if n < 2: late_first = lf["solo_mib"] + lf["per_session_mtok_mib"] * mt
    draft = min(t["draft"]["cap_mib"], t["draft"]["per_session_mib"] * n) if fam == "dflash" else 0.0
    need = EXPERTS * t["expert_blob_mib"]
    surplus = x - reserve_mib - draft - late_first - need
    return {"sessions": n, "free_at_sizing_mib": round(x, 1), "slots_mib": round(slots_mib, 1), "draft_mib": round(draft, 1), "late_first_mib": round(late_first, 1),
            "graph_mib": graph, "reserve_mib": reserve_mib, "experts_need_mib": round(need, 1), "surplus_mib": round(surplus, 1),
            "expert_slots_pred": int(max(0, min(EXPERTS, (x - reserve_mib - draft - late_first) / t["expert_blob_mib"]))),
            "feasible": surplus >= t["margin_mib"], "margin_mib": t["margin_mib"]}


def host(m, ctxs, committed=None, pool_mib=0, kv="nvfp4"):
    """Host K/V bytes: pool on = committed tokens (+ the window slack per session), pool off = the full ceilings pinned."""
    k = m["representations"]["kv"][kv]; per_tok = k["layers"] * k["bytes_per_cell_layer"]
    slack = m["terms"]["host"]["window_slack_tokens"]
    if pool_mib > 0:
        toks = sum(min(c, (cm if cm is not None else c) + slack) for c, cm in zip(ctxs, committed or [None] * len(ctxs)))
        b = toks * per_tok
        return {"pinned_kv_bytes": b, "pool_budget_bytes": pool_mib * MIB, "pool_fits": b <= pool_mib * MIB, "committed_tokens": toks}
    b = sum(ctxs) * per_tok
    return {"pinned_kv_bytes": b, "pool_budget_bytes": 0, "pool_fits": True, "committed_tokens": sum(ctxs)}


# ------------------------------------------------------------------ fit
def _solve(A, b):
    n = len(A[0])
    M = [[sum(A[k][i] * A[k][j] for k in range(len(A))) for j in range(n)] + [sum(A[k][i] * b[k] for k in range(len(A)))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i])); M[i], M[p] = M[p], M[i]
        if abs(M[i][i]) < 1e-12: raise ValueError("fit is under-determined: the probes do not vary every regressor")
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]; M[r] = [x - f * y for x, y in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def fit(rows, base):
    """rows: probe records (see data/basin_probes.json). Returns a model dict (base supplies the representations and host terms)."""
    m = json.loads(json.dumps(base)); t = m["terms"]
    for fam in ("native", "dflash"):
        R = [x for x in rows if spec_family(x["spec"]) == fam and x.get("fit", True)]
        # X: x0 - d N - c_max * max_ctx - c_sum * sum_ctx = X + sum(slot bytes)
        pin = lambda x: x["pinned_gib"] if "pinned_gib" in x else pinned_gib_at_boot(base, x["ctx_list"], x.get("pool_mib", 0))
        A = [[1, -len(x["ctx_list"]), -max(x["ctx_list"]) / MIB, -sum(x["ctx_list"]) / MIB, -pin(x)] for x in R]
        b = [x["free_gib"] * 1024 + sum(x["slot_bytes"]) / MIB for x in R]
        x0, d, cmax, csum, kpin = _solve(A, b)
        t["x_free"][fam] = {"x0_mib": round(x0, 2), "per_session_mib": round(d, 3), "per_ctx_max_mib_per_mtok": round(cmax, 3), "per_ctx_sum_mib_per_mtok": round(csum, 3), "per_pinned_gib_mib": round(kpin, 3),
                            "fit_rows": len(R)}
        spec0 = "native" if fam == "native" else "dflash8"
        R2 = [x for x in R if len(x["ctx_list"]) >= 2]
        A = [[1, len(x["ctx_list"]), sum(x["ctx_list"]) / MIB] for x in R2]
        b = [x["late_mib"] + x["first_mib"] - GRAPH_MIB_PER_COUNT * counts(window_rows(x["spec"], len(x["ctx_list"]))) for x in R2]
        f0, p, pm = _solve(A, b)
        R1 = [x for x in R if len(x["ctx_list"]) == 1]
        solo = sum(x["late_mib"] + x["first_mib"] - pm * x["ctx_list"][0] / MIB for x in R1) / len(R1) if R1 else f0 + p
        t["late_first"][fam] = {"fixed_mib": round(f0, 2), "per_session_mib": round(p, 3), "per_session_mtok_mib": round(pm, 3), "solo_mib": round(solo, 2), "fit_rows": len(R2)}
    return m


def residuals(m, rows):
    """Per probe: predicted vs engine free-at-sizing, later+first, expert slots."""
    out = []
    for x in rows:
        sess = [(c, x["kv_resident"]) for c in x["ctx_list"]]
        p = predict(m, sess, x["spec"], x["indexer"], x["reserve_mib"], pool_mib=x.get("pool_mib", 0))
        out.append({"job": x["job"], "sessions": len(sess), "ctx": max(x["ctx_list"]), "spec": x["spec"], "engine_slots": x["expert_slots"], "pred_slots": p["expert_slots_pred"],
                    "free_err_mib": round(p["free_at_sizing_mib"] - x["free_gib"] * 1024, 1),
                    "late_first_err_mib": round(p["late_first_mib"] - (x["late_mib"] + x["first_mib"]), 1)})
    return out


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "fit":
        probes = json.load(open(sys.argv[2])); base = load(sys.argv[3])
        m = fit([x for x in probes["rows"] if x.get("fit", True)], base); json.dump(m, open(sys.argv[4], "w"), indent=1); print("fitted ->", sys.argv[4])
        for r in residuals(m, probes["rows"]): print(r)
    else:
        print(__doc__)
