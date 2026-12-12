#!/usr/bin/env python3
"""CROWN CR-06 full-vocabulary scoring repair (protocol section 6). Runs on esnixi next to the Gate v2 scripts (v2_engine.py, gate_report.py, score_v2.py; the job copies them unchanged).
DIAGNOSIS. The Gate v2 probe failed with `ERR score: the scored position is not inside the stream` for every score_top=0 request. The message comes from
include/basalt/program/ppl_gate.hpp (crown-acc) `PplGate::begin_stream`: `if (first < 0 || first >= n - 1) err = "score: the scored position is not inside the stream"`, with the comment
"rows first .. n-2 scored": the row at source position p predicts ids[p+1], so a request that scores position p needs at least p+2 ids. The harness (run_v2_tf.py `run_fv` line
`ids = items[key]["ids"][: s["pos"] + 1]` and `run_probe` `it["ids"][: pos + 1]`) sends only p+1 ids, so first == n-1 and the engine refuses. The same bound holds for score_top=256 (the primary
rows use scored_from=1 on the whole item, whose row label is the source position: row 1 of item i0000 has the target ids[2]). The defect is in the harness (an off-by-one in the stream
slice), the engine behaves as documented, and no engine change is made. Repair: `stream_for(ids, pos) = ids[:pos+2]`, everything else (record format, vocabulary, sample) unchanged.
MODES (all CPU-side logic is in pure functions that tools/crown/test_cr06_fv.py tests):
  unit    --pack R0|KV --kv KV --ids IDS.json --out DIR --engine ENG   short-stream checks of the repaired call against independent routes (see UNIT CHECKS)
  fv      --tag T --pack R0|KV --kv KV --ids IDS.json --sample S.json --out DIR --engine ENG   full-vocabulary rows (one binary record per sampled position), resumable
  report  --ref DIR --cand DIR --sample S.json --label L --out F   full-vocabulary KLD(ref||cand) (frozen shared-top-256 estimate on the same rows beside it), flips, dNLL, missing rows
UNIT CHECKS for a 40-token stream at several positions p (stream = ids[:p+2], first = p):
  size       the record is 12 + 4*vocab bytes with the int64 position p and the int32 target ids[p+1]
  normalised sum(exp(row)) = 1 within 1e-3, recomputed in float64 (independent log-sum-exp)
  top256     the score_top=256 text row of the same stream (a different engine route: top-k writer) lists exactly the 256 largest entries of the full row with equal log-probabilities (1e-4)
  target     the text row's log-prob of the target equals the full row's entry
  greedy     argmax of the full row equals the token a plain `GEN 1 temperature=0 <ids[:p+1]>` returns (the sampler route, no scoring code involved)
  repeat     the same request twice gives identical bytes
  boundary   a request with p+1 ids (the old harness call) still gets the engine's ERR (documents the bound; the engine is not the defect)
Written to DIR/unit.json; exit 0 only when every check holds at every position."""
import argparse, json, math, pathlib, sys, time
HERE = pathlib.Path(__file__).resolve().parent
FV_VOCAB = 248320
def record_size(vocab=FV_VOCAB): return 12 + 4 * vocab
def stream_for(ids, pos):
    """The request stream that scores source position `pos` (row pos predicts ids[pos+1]): ids[:pos+2]. ValueError when the item has no token after `pos`."""
    if pos < 0 or pos + 2 > len(ids): raise ValueError(f"position {pos} has no following token in a stream of {len(ids)} ids")
    return list(ids[:pos + 2])
def parse_record(raw, vocab=FV_VOCAB):
    import numpy as np
    if len(raw) != record_size(vocab): raise ValueError(f"record of {len(raw)} bytes, expected {record_size(vocab)}")
    return int(np.frombuffer(raw[:8], np.int64)[0]), int(np.frombuffer(raw[8:12], np.int32)[0]), np.frombuffer(raw[12:], np.float32)
def parse_text_row(line):
    p = line.rstrip("\n").split("\t")
    return dict(pos=int(p[0]), tok=int(p[1]), lp=float(p[2]), top={int(a): float(b) for a, b in (f.split(":") for f in p[4:] if ":" in f)})
def check_row(rec, text, greedy, pos, target, tol_top=1e-4, tol_sum=1e-3, k=256):
    """The unit checks of one position: rec = (pos, target, row) from parse_record, text = parse_text_row result, greedy = token of a plain greedy request."""
    import numpy as np
    p, t, row = rec; r64 = row.astype(np.float64); lse = float(np.logaddexp.reduce(r64))
    order = np.argsort(-r64, kind="stable")[:k]; want = {int(i): float(r64[i]) for i in order}
    sym = set(text["top"]) ^ set(want)                                                      # a tie at the cut of the top 256 may swap one id on each side
    same_ids = len(sym) <= 2 and len(text["top"]) == k
    shared = set(text["top"]) & set(want); close = len(shared) >= k - 1 and all(abs(text["top"][i] - want[i]) <= tol_top for i in shared)
    return dict(position_and_target=(p == pos and t == target), normalised=abs(math.exp(lse) - 1.0) <= tol_sum, normalised_sum=math.exp(lse),
                top256_ids=same_ids, top256_values=close,
                target_equal=abs(text["lp"] - float(r64[target])) <= tol_top and text["tok"] == target, greedy=int(np.argmax(r64)) == greedy)
class FvEngine:
    """Thin wrapper over v2_engine.EngineProc that knows the exact record size (no 'file stopped growing' guess)."""
    def __init__(self, E, engine, pack, out, kv, max_context=16384):
        self.E = E; out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
        self.eng = E.EngineProc(engine + "/bin/basalt", pack, out, kv=kv, max_context=max_context, ppl_out=out / "ppl.tsv", extra=["--spec", "0"])
        self.ppl = out / "ppl.tsv"
    def score(self, ids, first, top, expect=None, timeout=90):
        off = self.ppl.stat().st_size if self.ppl.exists() else 0
        toks, done, _ = self.eng.req(f"GEN 1 temperature=0 score={first} score_top={top} {','.join(map(str, ids))}")
        if done.startswith("ERR"): return done, b""
        t0 = time.time(); last = -1
        while time.time() - t0 < timeout:
            sz = self.ppl.stat().st_size if self.ppl.exists() else 0
            if expect is not None and sz - off >= expect: break
            if expect is None and sz == last and sz > off: break
            last = sz; time.sleep(0.05 if expect is not None else 0.25)
        return done, self.ppl.read_bytes()[off:]
    def greedy(self, ids):
        toks, done, _ = self.eng.req(f"GEN 1 temperature=0 {','.join(map(str, ids))}")
        return toks[0] if toks else None, done
    def close(self): self.eng.close()
def load_json(p): return json.loads(pathlib.Path(p).read_text())
def import_v2(scripts):
    sys.path.insert(0, str(scripts))
    import v2_engine as E
    return E
def cmd_unit(a):
    E = import_v2(a.scripts); items = load_json(a.ids)["items"]; ids = items[0]["ids"][:40]; out = pathlib.Path(a.out); out.mkdir(parents=True, exist_ok=True)
    res = dict(pack=a.pack, kv=a.kv, stream_tokens=len(ids), positions={}); ok = True
    eng = FvEngine(E, a.engine, E.PACKS[a.pack], out / "engine", a.kv)
    try:
        for p in (3, 20, 37):
            s = stream_for(ids, p); tgt = ids[p + 1]
            done, raw = eng.score(s, p, 0, expect=record_size())
            done2, raw2 = eng.score(s, p, 0, expect=record_size())
            dt, rawt = eng.score(s, p, 256)
            g, _ = eng.greedy(ids[:p + 1])
            old_done, old_raw = eng.score(ids[:p + 1], p, 0, expect=None, timeout=2)
            row = dict(done=done, bytes=len(raw), repeat_identical=raw == raw2 and len(raw) > 0, old_call_error=old_done if old_done.startswith("ERR") else None, old_call_bytes=len(old_raw), greedy_token=g)
            try:
                rec = parse_record(raw); text = parse_text_row(rawt.decode().splitlines()[0])
                row.update(check_row(rec, text, g, p, tgt)); row["size"] = True
            except Exception as e:  # noqa: BLE001
                row.update(size=False, error=str(e))
            row["boundary"] = bool(old_done.startswith("ERR") and "not inside the stream" in old_done)
            res["positions"][str(p)] = row
            ok = ok and all(row.get(k) is True for k in ("size", "position_and_target", "normalised", "top256_ids", "top256_values", "target_equal", "greedy", "repeat_identical", "boundary"))
    finally:
        eng.close()
    res["all_checks_hold"] = ok
    (out / "unit.json").write_text(json.dumps(res, indent=1) + "\n"); print(json.dumps(res)); return 0 if ok else 1
def cmd_fv(a):
    E = import_v2(a.scripts); items = {i["key"]: i for i in load_json(a.ids)["items"]}; sample = load_json(a.sample)["positions"]
    d = pathlib.Path(a.out) / a.tag / "fv"; d.mkdir(parents=True, exist_ok=True)
    fn = lambda s: d / f"fv_{s['key']}@{s['pos']}.bin"
    todo = [s for s in sample if not fn(s).exists() or fn(s).stat().st_size != record_size()]
    print(f"fv {a.tag}: sample {len(sample)}, {len(sample) - len(todo)} done, {len(todo)} to score", flush=True)
    if not todo: return 0
    eng = FvEngine(E, a.engine, E.PACKS[a.pack], d / "engine", a.kv); errors = 0
    try:
        for n, s in enumerate(todo):
            ids = stream_for(items[s["key"]]["ids"], s["pos"])
            done, raw = eng.score(ids, s["pos"], 0, expect=record_size())
            if len(raw) != record_size():
                errors += 1; (d / "errors.txt").open("a").write(f"{s['key']}@{s['pos']}: {done} bytes={len(raw)}\n")
                if errors >= 25: raise SystemExit("25 refused or short records: stopping (the repair is not working)")
                continue
            fn(s).write_bytes(raw)
            if n % 200 == 0: print(f"  {n}/{len(todo)}", flush=True)
    finally:
        eng.close()
    return 0
def cmd_report(a):
    import numpy as np
    sys.path.insert(0, str(a.scripts)); import gate_report as GR, score_v2 as S2
    sample = load_json(a.sample)["positions"]; rows, missing = [], []
    for s in sample:
        fa, fb = pathlib.Path(a.ref) / f"fv_{s['key']}@{s['pos']}.bin", pathlib.Path(a.cand) / f"fv_{s['key']}@{s['pos']}.bin"
        if not (fa.exists() and fb.exists()) or fa.stat().st_size != record_size() or fb.stat().st_size != record_size(): missing.append(f"{s['key']}@{s['pos']}"); continue
        pa, ta, la = parse_record(fa.read_bytes()); pb, tb, lb = parse_record(fb.read_bytes())
        if (pa, ta) != (pb, tb) or pa != s["pos"]: raise SystemExit(f"position or target mismatch at {s['key']}@{s['pos']}")
        m = GR.fv_position(la, lb, ta); rows.append(dict(s, **m))
    out = dict(label=a.label, sample_positions=len(sample), scored=len(rows), missing_rows=len(missing), missing_examples=missing[:5], provisional=bool(missing) or len(rows) == 0, ref=str(a.ref), cand=str(a.cand))
    if rows:
        out["kld_full_mean"] = sum(r["full"] for r in rows) / len(rows); out["kld_full_max"] = max(r["full"] for r in rows); out["kld_shared_top256_same_rows_mean"] = sum(r["t256"] for r in rows) / len(rows)
        out["flips"] = sum(bool(r["flip"]) for r in rows); out["flip_rate"] = out["flips"] / len(rows); out["max_abs_dnll"] = max(abs(r["dnll"]) for r in rows)
        out["bit_identical_rows"] = sum(1 for s in sample if (pathlib.Path(a.ref) / f"fv_{s['key']}@{s['pos']}.bin").exists() and (pathlib.Path(a.cand) / f"fv_{s['key']}@{s['pos']}.bin").exists() and
                                        (pathlib.Path(a.ref) / f"fv_{s['key']}@{s['pos']}.bin").read_bytes() == (pathlib.Path(a.cand) / f"fv_{s['key']}@{s['pos']}.bin").read_bytes())
        out["by_category"] = {}
        for c in sorted({r["category"] for r in rows}):
            rc = [r for r in rows if r["category"] == c]; f = S2.boot(S2.cluster_stats([dict(x, kld=x["full"]) for x in rc], "kld"), "position")
            out["by_category"][c] = dict(n=len(rc), kld_full=dict(mean=f["mean"], lo95=f["lo95"], hi95=f["hi95"]), flips=sum(bool(x["flip"]) for x in rc), meets_200=len(rc) >= 200)
        allf = S2.boot(S2.cluster_stats([dict(x, kld=x["full"]) for x in rows], "kld"), "position"); out["kld_full_boot"] = dict(mean=allf["mean"], lo95=allf["lo95"], hi95=allf["hi95"], seed=allf["seed"], n_boot=allf["n_boot"])
        out["outliers_scored"] = sum(r["why"] == "outlier" for r in rows)
    pathlib.Path(a.out).write_text(json.dumps(out, indent=1) + "\n"); print(json.dumps({k: v for k, v in out.items() if k != "by_category"})); return 0
def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["unit", "fv", "report"]); ap.add_argument("--scripts", default="scripts", type=pathlib.Path)
    ap.add_argument("--pack", choices=["R0", "KV"]); ap.add_argument("--kv", default="int8"); ap.add_argument("--ids"); ap.add_argument("--sample"); ap.add_argument("--out", required=True)
    ap.add_argument("--engine"); ap.add_argument("--tag"); ap.add_argument("--ref"); ap.add_argument("--cand"); ap.add_argument("--label", default="")
    a = ap.parse_args(argv)
    return {"unit": cmd_unit, "fv": cmd_fv, "report": cmd_report}[a.mode](a)
if __name__ == "__main__":
    sys.exit(main())
