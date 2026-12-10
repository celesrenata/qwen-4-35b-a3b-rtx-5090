#!/usr/bin/env python3
"""LV-05: per layer and row, how the FP8 indexer's block scores and selection differ from FP32's, from two trace runs of the same
prompt (lv05_trace_run.py: BASALT_QWEN4_QSA_TRACE "QTR1" selections and BASALT_QWEN4_QSA_SCORE_TRACE "QSC1" block scores).
Windows are paired by the position of their first row; pairing stops at the first window whose first row's scores decorrelate
(the two runs then hold different tokens: the comparison is no longer like for like).
Per paired (window, layer, row):
  - selection overlap |S32 & S8| / |S32| over blocks (a cell's block is cell // 4), and the symmetric difference;
  - score error of the FP8 key rounding: |s8 - s32| in units of the row's own std(s32) (z), and relative to |s32|;
  - where the changed blocks sit: the rank of each dropped / added block in the FP32 score order against K = |S32|, and its score
    distance to the FP32 cutoff in units of the measured rounding noise (z / sigma_z). Near-tie share = changed blocks within
    3 sigma of the cutoff, against the share of ALL blocks within 3 sigma (what chance alone would give).
Usage: lv05_selmatch.py RUN_DIR --task T [--rep 0] [--fp32 fp32] [--fp8 fp8] --out OUT.json   (numpy)"""
import argparse, json, pathlib, struct
import numpy as np

STEP_POS, STEP_NKV, STEP_NBID, STEP_WIDTH, STEP_N = 0, 1, 2, 3, 4
BLK = 4


def read_scores(path):
    f = open(path, "rb")
    while True:
        m = f.read(4)
        if len(m) < 4:
            return
        assert m == b"QSC1", m
        tag, rows = struct.unpack("<ii", f.read(8)); (pos0,) = struct.unpack("<q", f.read(8)); (n,) = struct.unpack("<i", f.read(4))
        layers = {}
        for _ in range(n):
            l, mb = struct.unpack("<ii", f.read(8))
            step = np.frombuffer(f.read(4 * rows * STEP_N), dtype="<i4").reshape(rows, STEP_N)
            sc = []
            for _r in range(rows):
                (nb,) = struct.unpack("<i", f.read(4))
                sc.append(np.frombuffer(f.read(4 * nb), dtype="<f4"))
            layers[l] = (step, sc)
        yield tag, rows, pos0, layers


def read_sel(path):
    f = open(path, "rb")
    while True:
        m = f.read(4)
        if len(m) < 4:
            return
        assert m == b"QTR1", m
        tag, rows = struct.unpack("<ii", f.read(8)); (pos0,) = struct.unpack("<q", f.read(8)); (n,) = struct.unpack("<i", f.read(4))
        layers = {}
        for _ in range(n):
            l, cap = struct.unpack("<ii", f.read(8))
            f.read(4 * rows)   # the trace's step words (not the full step rows; the score trace holds those)
            layers[l] = np.frombuffer(f.read(4 * rows * cap), dtype="<i4").reshape(rows, cap)
        yield tag, rows, pos0, layers


def q(x, ps=(50, 90, 99, 100)):
    x = np.asarray(x, dtype=np.float64)
    return {f"p{p}": float(np.percentile(x, p)) for p in ps} if x.size else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run"); ap.add_argument("--task", required=True); ap.add_argument("--rep", type=int, default=0)
    ap.add_argument("--fp32", default="fp32"); ap.add_argument("--fp8", default="fp8"); ap.add_argument("--out", required=True)
    ap.add_argument("--max-windows", type=int, default=10 ** 9)
    a = ap.parse_args()
    run = pathlib.Path(a.run)
    d32 = run / a.fp32 / a.task / f"rep{a.rep}"
    d8 = run / a.fp8 / a.task / f"rep{a.rep}"
    S32 = list(read_scores(d32 / "score.trace")); S8 = list(read_scores(d8 / "score.trace"))
    T32 = list(read_sel(d32 / "qsa.trace")); T8 = list(read_sel(d8 / "qsa.trace"))
    res = {"task": a.task, "windows_fp32": len(S32), "windows_fp8": len(S8), "sel_windows_fp32": len(T32), "sel_windows_fp8": len(T8)}
    by8 = {w[3][next(iter(w[3]))][0][0, STEP_POS]: i for i, w in enumerate(S8) if w[3]}
    z_all, rel_all, ov, symd, spear = [], [], [], [], []
    dropped_rank, added_rank, dropped_gap, added_gap = [], [], [], []
    band_changed = band_all = n_changed = n_blocks_all = 0
    per_window = []
    decor_at = None
    paired = 0
    for i, (tag, rows, pos0, layers) in enumerate(S32[: a.max_windows]):
        if not layers:
            continue
        l0 = next(iter(layers))
        pos = int(layers[l0][0][0, STEP_POS])
        j = by8.get(pos)
        if j is None:
            continue
        tag8, rows8, _p8, layers8 = S8[j]
        if rows8 != rows:
            continue
        # decorrelation test on the first row of the first layer
        s32 = layers[l0][1][0].astype(np.float64); s8 = layers8[l0][1][0].astype(np.float64)
        ok0 = np.isfinite(s32) & np.isfinite(s8)
        c = float(np.corrcoef(s32[ok0], s8[ok0])[0, 1]) if ok0.sum() > 8 else 0.0
        if c < 0.95:
            decor_at = pos if decor_at is None else decor_at
            break
        paired += 1
        w = {"window": i, "pos": pos, "row0_layer0_corr": round(c, 5), "layers": 0, "min_overlap": 1.0}
        sel32 = T32[i][3] if i < len(T32) else None
        sel8 = T8[j][3] if j < len(T8) else None
        for l, (step, sc32) in layers.items():
            if l not in layers8 or sel32 is None or sel8 is None or l not in sel32 or l not in sel8:
                continue
            for r in range(rows):
                nbid = int(step[r, STEP_NBID])
                x = sc32[r].astype(np.float64); y = layers8[l][1][r].astype(np.float64)
                n = min(len(x), len(y), nbid + 1)   # complete blocks and the current one
                x, y = x[:n], y[:n]
                fin = np.isfinite(x) & np.isfinite(y)
                if fin.sum() < 16:
                    continue
                sd = float(np.std(x[fin])) or 1.0
                z = np.abs(y[fin] - x[fin]) / sd
                z_all.append(z); rel_all.append(np.abs(y[fin] - x[fin]) / (np.abs(x[fin]) + 1e-12))
                sa = {int(c_) // BLK for c_ in sel32[l][r] if c_ >= 0}; sb = {int(c_) // BLK for c_ in sel8[l][r] if c_ >= 0}
                if not sa:
                    continue
                o = len(sa & sb) / len(sa)
                ov.append(o); symd.append(len(sa ^ sb)); w["min_overlap"] = min(w["min_overlap"], o); w["layers"] += 1
                order = np.argsort(-np.where(np.isfinite(x), x, -np.inf))
                rank = np.empty(n, dtype=np.int64); rank[order] = np.arange(n)
                K = min(len(sa), n)
                cut = x[order[K - 1]] if K >= 1 else 0.0
                sigma = float(np.sqrt(np.mean(z ** 2)))   # rms rounding noise in units of std(s32)
                band = np.abs(x - cut) / sd <= 3 * sigma
                for blk in (sa - sb):
                    if blk < n:
                        dropped_rank.append(int(rank[blk]) - K); dropped_gap.append(abs(x[blk] - cut) / sd / max(sigma, 1e-12))
                for blk in (sb - sa):
                    if blk < n:
                        added_rank.append(int(rank[blk]) - K); added_gap.append(abs(x[blk] - cut) / sd / max(sigma, 1e-12))
                ch = [b for b in (sa ^ sb) if b < n]
                n_changed += len(ch); band_changed += int(sum(band[b] for b in ch)); n_blocks_all += n; band_all += int(band.sum())
        per_window.append(w)
    zc = np.concatenate(z_all) if z_all else np.array([])
    rc = np.concatenate(rel_all) if rel_all else np.array([])
    res.update({
        "paired_windows": paired, "first_decorrelated_pos": decor_at,
        "rows_layers_compared": len(ov),
        "selection_overlap": q(ov, (0, 1, 10, 50)) | {"mean": float(np.mean(ov)) if ov else None, "share_identical": float(np.mean(np.array(ov) == 1.0)) if ov else None},
        "symmetric_difference_blocks": q(symd, (50, 90, 99, 100)) | {"mean": float(np.mean(symd)) if symd else None},
        "score_error_z_of_std": q(zc, (50, 90, 99, 99.9, 100)), "score_error_rel_to_abs": q(rc, (50, 90, 99, 99.9)),
        "rounding_sigma_z_rms": float(np.sqrt(np.mean(zc ** 2))) if zc.size else None,
        "changed_blocks": n_changed, "changed_blocks_within_3sigma_of_cutoff": band_changed,
        "share_changed_within_3sigma": band_changed / n_changed if n_changed else None,
        "share_all_blocks_within_3sigma": band_all / n_blocks_all if n_blocks_all else None,
        "dropped_rank_minus_K": q(dropped_rank, (1, 10, 50, 90, 99)), "added_rank_minus_K": q(added_rank, (1, 10, 50, 90, 99)),
        "dropped_gap_sigmas": q(dropped_gap, (50, 90, 99)), "added_gap_sigmas": q(added_gap, (50, 90, 99)),
        "per_window_head": per_window[:12],
    })
    pathlib.Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps({k: res[k] for k in ("task", "paired_windows", "first_decorrelated_pos", "rows_layers_compared", "share_changed_within_3sigma", "share_all_blocks_within_3sigma", "rounding_sigma_z_rms")}))


if __name__ == "__main__":
    main()
