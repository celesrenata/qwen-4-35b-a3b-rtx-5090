#!/usr/bin/env python3
"""CROWN CR-03 Stage 0: per layer and row, how each indexer representation's block scores and selections differ from the FP32 arm's, from the trace
runs of lv05_trace_run.py on the crown-idx-dbg engine (BASALT_QWEN4_QSA_TRACE "QTR1" selections, BASALT_QWEN4_QSA_SCORE_TRACE "QSC1" block scores of the
scorers' own output, dequantized whatever the key format).  The N-arm version of tools/leviathan/lv05_selmatch.py (its readers and its per-row maths).
  cr03_selmatch.py compare RUN --task T [--task T ...] --arms fp32,e4m3,... [--ref fp32] [--rep 0] [--ref-rep R] [--out FILE]      (numpy)
      --ref-rep R (default: --rep) reads the reference arm at rep R; with R != rep the reference arm is also compared with itself (rep vs R: the noise floor)
  cr03_selmatch.py grade RUN --arms NAME,... --tasks T,T --reps N [--fp32-layers L,L,L] [--out FILE]      structural grade: the engine's own evidence per run
      (--fp32-layers: the QSA ordinals the selective arm's flags list)
  cr03_selmatch.py selftest
Windows of an arm pair by the position of their first row; pairing stops at the first window whose first row decorrelates from the reference's (the two
runs then hold different tokens).  Per arm vs the reference, over the paired (window, layer, row)s: selection overlap |S_ref & S_arm| / |S_ref| over
blocks, near-cutoff flips (changed blocks within 3 sigma of the reference cutoff, sigma the arm's rms score error in the row's own std), the score
error in units of the row's std(s_ref), and per layer the mean overlap and the mean number of changed blocks.  `layer_divergence` ranks the QSA layers
by 1 - mean overlap of the arm named by --rank-arm (default e4m3), the list the selective-FP32 arm takes its three layers from."""
import argparse, importlib.util, json, pathlib, struct, sys, tempfile
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cr03_arms as arms
def _lv05():
    for cand in (HERE / "lv05_selmatch.py", HERE.parent / "leviathan" / "lv05_selmatch.py"):
        if cand.exists():
            spec = importlib.util.spec_from_file_location("lv05_selmatch", cand)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
    raise SystemExit("lv05_selmatch.py not found beside this tool or in tools/leviathan")
BLK = 4
FORCED = 1e8   # |score| at or above: a block the select kernels force in (they pin it at 1e9), not a dot product
def _wmean(v):
    tot = sum(k for _, k in v)
    return sum(x * k for x, k in v) / tot if tot else None
def compare(L, ref, arm, max_windows=10 ** 9):
    """ref and arm: (score windows, selection windows) as lv05_selmatch's readers yield them"""
    S0, T0 = ref
    S1, T1 = arm
    STEP_POS, STEP_NBID = L.STEP_POS, L.STEP_NBID
    by1 = {w[3][next(iter(w[3]))][0][0, STEP_POS]: i for i, w in enumerate(S1) if w[3]}
    z_all, ov, symd = [], [], []
    layer_ov, layer_sym = {}, {}
    band_changed = band_all = n_changed = n_blocks = 0
    paired = 0
    decor = None
    first_layer = None
    for i, (tag, rows, pos0, layers) in enumerate(S0[:max_windows]):
        if not layers:
            continue
        l0 = next(iter(layers))
        pos = int(layers[l0][0][0, STEP_POS])
        j = by1.get(pos)
        if j is None:
            continue
        tag1, rows1, _p, layers1 = S1[j]
        if rows1 != rows:
            continue
        x0 = layers[l0][1][0].astype(np.float64)
        y0 = layers1[l0][1][0].astype(np.float64)
        n0 = min(len(x0), len(y0)); x0, y0 = x0[:n0], y0[:n0]
        ok0 = np.isfinite(x0) & np.isfinite(y0) & (np.abs(x0) < FORCED) & (np.abs(y0) < FORCED)   # forced blocks would make any pair correlate
        c = float(np.corrcoef(x0[ok0], y0[ok0])[0, 1]) if ok0.sum() > 8 else 0.0
        if c < 0.95:
            decor = pos if decor is None else decor
            break
        paired += 1
        sel0 = T0[i][3] if i < len(T0) else None
        sel1 = T1[j][3] if j < len(T1) else None
        if paired == 1 and sel0 is not None and sel1 is not None:
            # the key format's own effect: the first QSA layer of the first paired window; its query and its keys come from layers no
            # indexer selection has touched yet, so the arms differ there only by the stored key rows (later layers carry every earlier flip)
            lf = min(layers)
            if lf in layers1 and lf in sel0 and lf in sel1:
                io, iz = [], []
                for r in range(rows):
                    x = layers[lf][1][r].astype(np.float64); y = layers1[lf][1][r].astype(np.float64)
                    n = min(len(x), len(y)); x, y = x[:n], y[:n]
                    m = np.isfinite(x) & np.isfinite(y) & (np.abs(x) < FORCED) & (np.abs(y) < FORCED)
                    if m.sum() >= 16:
                        iz.append(np.abs(y[m] - x[m]) / (float(np.std(x[m])) or 1.0))
                    sa = {int(c_) // BLK for c_ in sel0[lf][r] if c_ >= 0}
                    sb = {int(c_) // BLK for c_ in sel1[lf][r] if c_ >= 0}
                    if sa:
                        io.append(len(sa & sb) / len(sa))
                izc = np.concatenate(iz) if iz else np.array([])
                first_layer = {"layer": int(lf), "rows": len(io), "mean_overlap": float(np.mean(io)) if io else None,
                               "score_error_z_rms": float(np.sqrt(np.mean(izc ** 2))) if izc.size else None,
                               "score_error_z_p99": float(np.percentile(izc, 99)) if izc.size else None}
        for l, (step, sc0) in layers.items():
            if l not in layers1 or sel0 is None or sel1 is None or l not in sel0 or l not in sel1:
                continue
            for r in range(rows):
                nbid = int(step[r, STEP_NBID])
                x = sc0[r].astype(np.float64)
                y = layers1[l][1][r].astype(np.float64)
                n = min(len(x), len(y), nbid + 1)
                x, y = x[:n], y[:n]
                fin = np.isfinite(x) & np.isfinite(y)
                if fin.sum() < 16:
                    continue
                # the row's spread over its scored blocks: the forced blocks (1e9) would otherwise set it (std ~5e6 on a 128K row) and
                # make every score error look like 1e-7
                ordn = fin & (np.abs(x) < FORCED) & (np.abs(y) < FORCED)
                if ordn.sum() < 16:
                    continue
                sd = float(np.std(x[ordn])) or 1.0
                z = np.abs(y[ordn] - x[ordn]) / sd
                z_all.append(z)
                sa = {int(c_) // BLK for c_ in sel0[l][r] if c_ >= 0}
                sb = {int(c_) // BLK for c_ in sel1[l][r] if c_ >= 0}
                if not sa:
                    continue
                o = len(sa & sb) / len(sa)
                ov.append(o)
                symd.append(len(sa ^ sb))
                layer_ov.setdefault(l, []).append(o)
                layer_sym.setdefault(l, []).append(len(sa ^ sb))
                order = np.argsort(-np.where(np.isfinite(x), x, -np.inf))
                K = min(len(sa), n)
                cut = x[order[K - 1]] if K >= 1 else 0.0
                sigma = float(np.sqrt(np.mean(z ** 2)))
                band = np.abs(x - cut) / sd <= 3 * sigma
                ch = [b for b in (sa ^ sb) if b < n]
                n_changed += len(ch)
                band_changed += int(sum(band[b] for b in ch))
                n_blocks += n
                band_all += int(band.sum())
    zc = np.concatenate(z_all) if z_all else np.array([])
    def pct(v, ps):
        v = np.asarray(v, dtype=np.float64)
        return {f"p{p}": float(np.percentile(v, p)) for p in ps} if v.size else {}
    return {"paired_windows": paired, "first_decorrelated_pos": decor, "rows_layers": len(ov), "first_layer": first_layer,
            "mean_overlap": float(np.mean(ov)) if ov else None, "min_overlap": float(np.min(ov)) if ov else None,
            "share_identical": float(np.mean(np.array(ov) == 1.0)) if ov else None,
            "mean_changed_blocks": float(np.mean(symd)) if symd else None,
            "score_error_z_of_std": pct(zc, (50, 90, 99, 100)), "rounding_sigma_z_rms": float(np.sqrt(np.mean(zc ** 2))) if zc.size else None,
            "changed_blocks": n_changed, "changed_within_3sigma_of_cutoff": band_changed,
            "share_changed_within_3sigma": band_changed / n_changed if n_changed else None,
            "share_all_within_3sigma": band_all / n_blocks if n_blocks else None,
            "per_layer": {str(l): {"mean_overlap": float(np.mean(v)), "mean_changed_blocks": float(np.mean(layer_sym[l])), "rows": len(v)} for l, v in sorted(layer_ov.items())}}
def compare_cmd(a):
    L = _lv05()
    run = pathlib.Path(a.run)
    names = a.arms.split(",")
    if a.ref not in names:
        raise SystemExit(f"--ref {a.ref} is not among --arms")
    ref_rep = a.rep if getattr(a, "ref_rep", None) is None else a.ref_rep
    self_cmp = ref_rep != a.rep   # the reference arm against its own other rep
    res = {"ref": a.ref, "rep": a.rep, "ref_rep": ref_rep, "tasks": {}, "arms": {}}
    per_task = {}
    def load(d):
        return (list(L.read_scores(d / "score.trace")), list(L.read_sel(d / "qsa.trace")))
    for t in a.task:
        loaded = {nm: load(run / nm / t / f"rep{a.rep}") for nm in names}
        refl = load(run / a.ref / t / f"rep{ref_rep}") if self_cmp else loaded[a.ref]
        per_task[t] = {nm: compare(L, refl, loaded[nm]) for nm in names if nm != a.ref or self_cmp}
        res["tasks"][t] = {"windows": {nm: len(loaded[nm][0]) for nm in names}, "arms": per_task[t]}
    for nm in names:
        if nm == a.ref and not self_cmp:
            continue
        rows = [per_task[t][nm] for t in a.task]
        n = sum(r["rows_layers"] for r in rows)
        w = [(r["mean_overlap"], r["rows_layers"]) for r in rows if r["mean_overlap"] is not None]
        res["arms"][nm] = {"rows_layers": n, "mean_overlap": sum(o * k for o, k in w) / max(1, sum(k for _, k in w)) if w else None,
                           "min_task_mean_overlap": min((o for o, _ in w), default=None),
                           "changed_blocks": sum(r["changed_blocks"] for r in rows), "changed_within_3sigma_of_cutoff": sum(r["changed_within_3sigma_of_cutoff"] for r in rows),
                           "tasks_with_decorrelation": [t for t in a.task if per_task[t][nm]["first_decorrelated_pos"] is not None],
                           "score_error_z_rms": _wmean([(r["rounding_sigma_z_rms"], r["rows_layers"]) for r in rows if r["rounding_sigma_z_rms"] is not None]),
                           "first_layer_mean_overlap": _wmean([(r["first_layer"]["mean_overlap"], r["first_layer"]["rows"]) for r in rows
                                                               if r["first_layer"] and r["first_layer"]["mean_overlap"] is not None]),
                           "first_layer_score_error_z_rms": _wmean([(r["first_layer"]["score_error_z_rms"], 1) for r in rows
                                                                    if r["first_layer"] and r["first_layer"]["score_error_z_rms"] is not None])}
    if a.rank_arm in res["arms"]:   # the layers that diverge most under the rank arm, over all tasks (row-weighted)
        acc = {}
        for t in a.task:
            for l, v in per_task[t][a.rank_arm]["per_layer"].items():
                s = acc.setdefault(l, [0.0, 0.0, 0])
                s[0] += v["mean_overlap"] * v["rows"]; s[1] += v["mean_changed_blocks"] * v["rows"]; s[2] += v["rows"]
        rank = sorted(((1 - s[0] / s[2], s[1] / s[2], int(l)) for l, s in acc.items() if s[2]), reverse=True)
        res["layer_divergence"] = {"rank_arm": a.rank_arm, "ranking": [{"layer": l, "one_minus_overlap": round(d, 6), "mean_changed_blocks": round(c, 4)} for d, c, l in rank],
                                   "top3": [l for _, _, l in rank[:3]]}
    txt = json.dumps(res, indent=1)
    if a.out:
        pathlib.Path(a.out).write_text(txt)
    print(json.dumps({"arms": res["arms"], "layer_divergence_top3": res.get("layer_divergence", {}).get("top3")}))
    return 0
def grade_cmd(a):
    """structural grade of a trace tree (the engine's own evidence, not file names): each planned run's response has a finish and a reply, the arm's
    server.out startup line shows exactly the indexer tokens its flags print, the recorded command has them, and both trace files start with the engine's magic"""
    root = pathlib.Path(a.run)
    bad, runs = [], []
    sel_layers = [int(x) for x in (getattr(a, "fp32_layers", "") or "").split(",") if x]
    for nm in a.arms.split(","):
        if nm == "selective" and not sel_layers:
            raise SystemExit("grade: the selective arm needs --fp32-layers")
        want = arms.expected_tokens(nm, sel_layers if nm == "selective" else [])
        for t in a.tasks.split(","):
            for k in range(a.reps):
                d = root / nm / t / f"rep{k}"
                rec = {"arm": nm, "task": t, "rep": k}
                try:
                    r = json.load(open(d / "response.json"))
                    msg = r.get("message") or {}
                    if not r.get("finish") or not (msg.get("content") or msg.get("tool_calls") or msg.get("reasoning_content") or msg.get("reasoning")):
                        bad.append(f"{nm}/{t}/{k}: empty reply")
                    banner = [l.rstrip() for l in open(d / "server.out", errors="replace") if l.startswith("[server]") and " ctx=" in l]
                    got, cmd = arms.banner_tokens(banner), arms.cmd_tokens(r["cmd"])
                    rec["banner"] = banner[0] if banner else None
                    if not banner or got != want or cmd != want:
                        bad.append(f"{nm}/{t}/{k}: expected indexer tokens {sorted(want)}, banner {sorted(got)}, command {sorted(cmd)}")
                    for fn, magic in (("qsa.trace", b"QTR1"), ("score.trace", b"QSC1")):
                        p = d / fn
                        head = open(p, "rb").read(4) if p.exists() else b""
                        rec[fn] = p.stat().st_size if p.exists() else 0
                        if head != magic:
                            bad.append(f"{nm}/{t}/{k}: {fn} lacks the engine magic {magic!r}")
                except Exception as e:
                    bad.append(f"{nm}/{t}/{k}: {e!r}")
                runs.append(rec)
    res = {"runs": len(runs), "problems": bad, "detail": runs}
    if a.out:
        pathlib.Path(a.out).write_text(json.dumps(res, indent=1))
    print("pass" if not bad and runs else "fail")
    for b in bad[:20]:
        print("grader:", b, file=sys.stderr)
    return 0
def _write_scores(path, windows):
    with open(path, "wb") as f:
        for tag, rows, pos0, layers in windows:
            f.write(b"QSC1" + struct.pack("<ii", tag, rows) + struct.pack("<q", pos0) + struct.pack("<i", len(layers)))
            for l, (step, sc) in layers.items():
                f.write(struct.pack("<ii", l, 100) + step.astype("<i4").tobytes())
                for r in range(rows):
                    f.write(struct.pack("<i", len(sc[r])) + sc[r].astype("<f4").tobytes())
def _write_sel(path, windows):
    with open(path, "wb") as f:
        for tag, rows, pos0, layers in windows:
            f.write(b"QTR1" + struct.pack("<ii", tag, rows) + struct.pack("<q", pos0) + struct.pack("<i", len(layers)))
            for l, sel in layers.items():
                f.write(struct.pack("<ii", l, sel.shape[1]) + np.zeros(rows, "<i4").tobytes() + sel.astype("<i4").tobytes())
def selftest():
    """a synthetic trace tree: the identical arm matches exactly, a perturbed arm loses the overlap it should, the layer ranking finds the layer
    perturbed most, and grade fails when the arm's banner token is missing"""
    rng = np.random.default_rng(3)
    root = pathlib.Path(tempfile.mkdtemp(prefix="cr03_sel_"))
    nb, K, rows = 80, 16, 2
    def make(noise_by_layer, seed):
        r = np.random.default_rng(seed)
        windows_s, windows_t = [], []
        base = {l: r.normal(size=(rows, nb)) for l in (0, 1, 2, 3)}
        for w in range(3):
            step = np.zeros((rows, 4), "<i4"); step[:, 0] = 1000 + w * 4 + np.arange(rows); step[:, 2] = nb - 2
            layers_s, layers_t = {}, {}
            for l in (0, 1, 2, 3):
                x = base[l] + 0.01 * w
                sc = x + noise_by_layer.get(l, 0.0) * np.random.default_rng(seed + l + w).normal(size=x.shape)
                layers_s[l] = (step.copy(), [sc[i].astype("<f4") for i in range(rows)])
                sel = np.full((rows, K * BLK), -1, "<i4")
                for i in range(rows):
                    top = np.argsort(-sc[i][: nb - 1])[:K]
                    sel[i] = np.repeat(top, BLK)[: K * BLK] * BLK + np.tile(np.arange(BLK), K)
                layers_t[l] = sel
            windows_s.append((0, rows, 1000 + w * 4, layers_s)); windows_t.append((0, rows, 1000 + w * 4, layers_t))
        return windows_s, windows_t
    def put(arm, task, noise, seed=5):
        d = root / arm / task / "rep0"
        d.mkdir(parents=True)
        s, t = make(noise, seed)
        _write_scores(d / "score.trace", s); _write_sel(d / "qsa.trace", t)
    put("fp32", "t1", {}); put("same", "t1", {}); put("e4m3", "t1", {0: 0.25, 1: 1.2, 2: 0.6}); put("clean", "t1", {})
    L = _lv05()
    loaded = {nm: (list(L.read_scores(root / nm / "t1/rep0/score.trace")), list(L.read_sel(root / nm / "t1/rep0/qsa.trace"))) for nm in ("fp32", "same", "e4m3")}
    same = compare(L, loaded["fp32"], loaded["same"])
    assert same["mean_overlap"] == 1.0 and same["share_identical"] == 1.0 and same["changed_blocks"] == 0, same
    noisy = compare(L, loaded["fp32"], loaded["e4m3"])
    assert noisy["mean_overlap"] < 1.0 and noisy["paired_windows"] >= 1, noisy
    ov = {int(l): v["mean_overlap"] for l, v in noisy["per_layer"].items()}
    assert ov[1] < ov[2] < ov[0] and ov[3] == 1.0, ov
    # the first layer of the first window: layer 0 carries noise 0.25; its overlap is the per-layer one of window 0, and the score error is in the
    # row's own spread (about 0.25 over unit-variance scores), not in a spread a forced 1e9 block would set
    fl = noisy["first_layer"]
    assert fl["layer"] == 0 and fl["rows"] == rows and 0.15 < fl["score_error_z_rms"] < 0.4, fl
    assert same["first_layer"]["mean_overlap"] == 1.0 and same["first_layer"]["score_error_z_rms"] == 0.0, same["first_layer"]
    forced = [(w[0], w[1], w[2], {l: (st, [np.where(np.arange(len(v)) == 0, np.float32(1e9), v).astype("<f4") for v in sc]) for l, (st, sc) in w[3].items()})
              for w in loaded["e4m3"][0]]
    forced_ref = [(w[0], w[1], w[2], {l: (st, [np.where(np.arange(len(v)) == 0, np.float32(1e9), v).astype("<f4") for v in sc]) for l, (st, sc) in w[3].items()})
                  for w in loaded["fp32"][0]]
    fz = compare(L, (forced_ref, loaded["fp32"][1]), (forced, loaded["e4m3"][1]))
    assert abs(fz["rounding_sigma_z_rms"] - noisy["rounding_sigma_z_rms"]) < 0.1 * noisy["rounding_sigma_z_rms"], (fz["rounding_sigma_z_rms"], noisy["rounding_sigma_z_rms"])
    ns = argparse.Namespace(run=str(root), task=["t1"], arms="fp32,same,e4m3", ref="fp32", rep=0, out=str(root / "o.json"), rank_arm="e4m3")
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        compare_cmd(ns)
    o = json.load(open(root / "o.json"))
    assert o["layer_divergence"]["top3"] == [1, 2, 0] and o["arms"]["same"]["mean_overlap"] == 1.0, o["layer_divergence"]
    # the noise floor: the reference arm's rep 1 against its rep 0 (a copy here gives 1.0, a noisy rep 1 less)
    import shutil
    shutil.copytree(root / "fp32" / "t1" / "rep0", root / "fp32" / "t1" / "rep1"); shutil.copytree(root / "e4m3" / "t1" / "rep0", root / "e4m3" / "t1" / "rep1")
    ns = argparse.Namespace(run=str(root), task=["t1"], arms="fp32,e4m3", ref="fp32", rep=1, ref_rep=0, out=str(root / "f.json"), rank_arm="e4m3")
    with contextlib.redirect_stdout(io.StringIO()):
        compare_cmd(ns)
    f = json.load(open(root / "f.json"))
    assert f["arms"]["fp32"]["mean_overlap"] == 1.0 and f["arms"]["e4m3"]["mean_overlap"] < 1.0 and f["ref_rep"] == 0, f["arms"]
    shutil.rmtree(root / "fp32" / "t1" / "rep1"); shutil.rmtree(root / "e4m3" / "t1" / "rep1")
    d1 = root / "fp32" / "t1" / "rep1"; d1.mkdir(parents=True)
    s1, t1 = make({0: 0.25}, 5); _write_scores(d1 / "score.trace", s1); _write_sel(d1 / "qsa.trace", t1)
    ns = argparse.Namespace(run=str(root), task=["t1"], arms="fp32", ref="fp32", rep=1, ref_rep=0, out=str(root / "f.json"), rank_arm="e4m3")
    with contextlib.redirect_stdout(io.StringIO()):
        compare_cmd(ns)
    assert json.load(open(root / "f.json"))["arms"]["fp32"]["mean_overlap"] < 1.0
    shutil.rmtree(d1)
    # grade: the engine's own evidence per run
    for arm, cmd, banner in (("fp32", [], ""), ("e4m3", ["--indexer-fp8"], "indexer-fp8")):
        d = root / arm / "t1" / "rep0"
        (d / "response.json").write_text(json.dumps({"finish": "stop", "message": {"content": "x"}, "cmd": ["basalt", "serve"] + cmd}))
        (d / "server.out").write_text("[server] m  ctx=1 kv=nvfp4 greedy " + banner + " max-running=1\n")
    ns = argparse.Namespace(run=str(root), arms="fp32,e4m3", tasks="t1", reps=1, out=None)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        grade_cmd(ns)
    assert buf.getvalue().strip() == "pass", buf.getvalue()
    (root / "e4m3" / "t1" / "rep0" / "server.out").write_text("[server] m  ctx=1 kv=nvfp4 greedy max-running=1\n")   # the arm's own banner token missing
    buf = io.StringIO()
    with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(buf):
        grade_cmd(ns)
    assert buf.getvalue().strip() == "fail", "a missing banner token did not fail the grade"
    # the selective arm: its banner must list exactly the layers given
    d = root / "selective" / "t1" / "rep0"; shutil.copytree(root / "fp32" / "t1" / "rep0", d)
    (d / "response.json").write_text(json.dumps({"finish": "stop", "message": {"content": "x"},
                                                 "cmd": ["basalt", "serve", "--indexer-repr", "e4m3", "--indexer-fp32-layers", "8,7,9"]}))
    (d / "server.out").write_text("[server] m  ctx=1 kv=nvfp4 greedy indexer-repr=e4m3 indexer-fp32-layers=8,7,9 max-running=1\n")
    for lay, want in (("8,7,9", "pass"), ("8,7", "fail")):
        ns = argparse.Namespace(run=str(root), arms="fp32,selective", tasks="t1", reps=1, out=None, fp32_layers=lay)
        buf = io.StringIO()
        with contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(buf):
            grade_cmd(ns)
        assert buf.getvalue().strip() == want, (lay, buf.getvalue())
    print("selftest ok: identical arm overlap 1.0; the perturbed arm's per-layer overlap and layer ranking follow the injected error; grade fails on a missing banner token")
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="c", required=True)
    c = sub.add_parser("compare"); c.add_argument("run"); c.add_argument("--task", action="append", required=True); c.add_argument("--arms", required=True)
    c.add_argument("--ref", default="fp32"); c.add_argument("--rep", type=int, default=0); c.add_argument("--ref-rep", type=int); c.add_argument("--rank-arm", default="e4m3"); c.add_argument("--out")
    g = sub.add_parser("grade"); g.add_argument("run"); g.add_argument("--arms", required=True); g.add_argument("--tasks", required=True); g.add_argument("--reps", type=int, default=1); g.add_argument("--fp32-layers", default=""); g.add_argument("--out")
    sub.add_parser("selftest")
    a = ap.parse_args()
    sys.exit({"compare": compare_cmd, "grade": grade_cmd, "selftest": lambda _a: (selftest(), 0)[1]}[a.c](a))
