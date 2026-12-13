#!/usr/bin/env python3
"""CR11 retrieval E4: failure characterization per arm, and the engine-equivalence control.
  cr11_e4_failures.py report --arm NAME=DIR[,DIR..] [--arm ...] --ref REF[,..] [--ref-override OV[,..]] [--factorial DIR] [--out F.json] [--md F.md]
  cr11_e4_failures.py control CAND_DIR[,..] --stored DIR[,..] --seeds 0,12,19 --ctx 32768 [--arm cand] [--out F.json]
`report`: the arm directories hold one directory a context with `cand/result.json` (lv05_ctxprobe.py run). For each arm the pass or fail against 705/720, the one-sided
exact McNemar p against the corrected reference (cr02_e4.compare; the reference is the stored fp32 arm with --ref-override rows), and for every failed slot: context
length, prompt tokens, the needle's position (fraction of the prompt and approximate token offset, recovered by rebuilding the prompt with lv05_ctxprobe.build until
its project name and code equal the slot's recorded `want`), the miss kind (decoy, missing, other), whether the reference also failed that slot, and for 32K slots the
dense-versus-KV split from the CR06 factorial retrieval cells (R0 and dense packs at nvfp4 and int8, run 1 of each cell): `dense` when both dense cells miss and both R0
cells pass, `int8` when both int8 cells miss and both nvfp4 cells pass, `all cells`, `none` (no cell missed it), `mixed` otherwise. 128K and 256K slots have no factorial cell.
`control`: slot-for-slot comparison of the cand rows of the given seeds and context with stored rows (ok, prompt_tokens, and the reply's `got` per slot); exit 0 always,
`matches` is the finding."""
import argparse
import json
import pathlib
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cr02_e4 as E
THRESHOLD = 705
CELLS = {"R0/nvfp4": "R0-nvfp4-1", "R0/int8": "R0-int8-1", "dense/nvfp4": "D-nvfp4-1", "dense/int8": "D-int8-1"}
def load_full(dirs, arm):
    """rows by (context, seed, project) with ok, prompt_tokens, kind, got, want, plus the run.json haystack_lines of each (context, seed)"""
    rows, hay = {}, {}
    for root in dirs:
        for cdir in sorted(p for p in pathlib.Path(root).iterdir() if p.is_dir()):
            f = cdir / arm / "result.json"
            if not f.exists():
                continue
            r = json.load(open(f))
            rj = cdir / "run.json"
            if rj.exists():
                m = json.load(open(rj))
                for s in range(m["seed_start"], m["seed_start"] + m["seeds"]):
                    hay[(cdir.name, s)] = m.get("haystack_lines")
            for it in r["items"]:
                for g in it["slots"]:
                    key = (cdir.name, it["seed"], g["name"])
                    if key in rows:
                        raise SystemExit(f"{arm}: slot {key} appears twice")
                    rows[key] = {"ok": bool(g["ok"]), "prompt_tokens": it["prompt_tokens"], "kind": g.get("kind"), "got": g.get("got"), "want": g.get("want")}
    return rows, hay
def needle_positions(build, ctx, seed, hint, decoys, wants, span=0.4):
    """{project: pos fraction} for the slots of one prompt. `build(n, seed, ctx, decoys)` is lv05_ctxprobe.build; the per-seed line count is not stored, so n is searched
    outward from the run's haystack_lines hint (within +-span) until every wanted (project, code) is among the build's slots. {} when none matches."""
    if not hint:
        return {}
    order = [hint]
    for d in range(1, int(hint * span) + 1):
        order += [hint + d, hint - d]
    for n in order:
        if n < 50:
            continue
        _t, slots = build(n, seed, int(ctx), decoys)
        by = {s["name"]: s for s in slots}
        if all(p in by and by[p]["code"] == c for p, c in wants.items()):
            return {p: by[p]["pos"] for p in wants}
    return {}
def split(cells_ok):
    """dense-versus-KV label of one 32K slot from the four CR06 cells (True = ok)"""
    f = {k: not v for k, v in cells_ok.items()}
    if not any(f.values()):
        return "none"
    if all(f.values()):
        return "all cells"
    if f["dense/nvfp4"] and f["dense/int8"] and not f["R0/nvfp4"] and not f["R0/int8"]:
        return "dense"
    if f["R0/int8"] and f["dense/int8"] and not f["R0/nvfp4"] and not f["dense/nvfp4"]:
        return "int8"
    return "mixed"
def factorial_cells(root):
    out = {}
    for cell, run in CELLS.items():
        rows, _ = load_full([str(pathlib.Path(root) / run / "a"), str(pathlib.Path(root) / run / "b")], "cand")
        out[cell] = rows
    return out
def characterize(cand, ref, hay, cells, build=None, decoys=4):
    failed = []
    posc = {}
    for key in sorted(k for k, v in cand.items() if not v["ok"]):
        ctx, seed, name = key
        v = cand[key]
        pos = None
        if build is not None:
            if (ctx, seed) not in posc:
                wants = {k[2]: c["want"] for k, c in cand.items() if k[0] == ctx and k[1] == seed and c.get("want")}
                posc[(ctx, seed)] = needle_positions(build, ctx, seed, hay.get((ctx, seed)), decoys, wants)
            pos = posc[(ctx, seed)].get(name)
        r = ref.get(key)
        row = {"context": int(ctx), "seed": seed, "project": name, "prompt_tokens": v["prompt_tokens"], "kind": v["kind"], "got": v["got"], "want": v["want"],
               "needle_pos_fraction": pos, "needle_token_offset_approx": None if pos is None else round(pos * v["prompt_tokens"]),
               "reference_also_failed": None if r is None else not r["ok"]}
        if cells and ctx == "32768":
            oks = {c: rows[key]["ok"] for c, rows in cells.items() if key in rows}
            row["factorial_cells_ok"] = oks if len(oks) == 4 else None
            row["split"] = split(oks) if len(oks) == 4 else "not in the factorial seeds"
        else:
            row["split"] = "no factorial cell at this context" if ctx != "32768" else "no factorial given"
        failed.append(row)
    return failed
def tally(failed):
    def count(f):
        out = {}
        for r in failed:
            k = f(r)
            out[k] = out.get(k, 0) + 1
        return dict(sorted(out.items(), key=lambda x: str(x[0])))
    third = lambda r: None if r["needle_pos_fraction"] is None else min(2, int(r["needle_pos_fraction"] * 3))
    return {"failed_slots": len(failed), "by_context": count(lambda r: r["context"]), "by_kind": count(lambda r: r["kind"]),
            "reference_also_failed": count(lambda r: r["reference_also_failed"]), "split": count(lambda r: r["split"]),
            "needle_third_of_prompt": count(lambda r: {0: "first", 1: "middle", 2: "last", None: "unknown"}[third(r)])}
def report(args):
    ref_dirs = args.ref.split(",")
    ref, _ = E.load(ref_dirs, "fp32")
    if args.ref_override:
        ov, _ = E.load(args.ref_override.split(","), "fp32")
        ref, _seeds = E.override(ref, ov)
    cells = factorial_cells(args.factorial) if args.factorial else None
    build = None
    if not args.no_positions:
        sys.path.insert(0, str(HERE.parent / "leviathan"))
        import lv05_ctxprobe as P
        build = P.build
    res = {"threshold": THRESHOLD, "reference_slots": len(ref), "reference_ok": sum(v["ok"] for v in ref.values()), "arms": {}}
    for spec in args.arm:
        name, dirs = spec.split("=", 1)
        cand, hay = load_full(dirs.split(","), "cand")
        cmp = E.compare(ref, cand)
        failed = characterize(cand, ref, hay, cells, build)
        res["arms"][name] = {"slots_answered": len(cand), "candidate_ok": cmp["candidate_ok"], "slots_paired": cmp["slots"], "meets_705": cmp["candidate_ok"] >= THRESHOLD,
                             "reference_only_ok": cmp["reference_only_ok"], "candidate_only_ok": cmp["candidate_only_ok"],
                             "mcnemar_one_sided_p": cmp["mcnemar_one_sided_p"], "prompt_token_mismatch": cmp["prompt_token_mismatch"],
                             "fp32_level": cmp["fp32_level"], "summary": tally(failed), "failed": failed}
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(res, indent=1) + "\n")
    if args.md:
        pathlib.Path(args.md).write_text(markdown(res))
    print(markdown(res))
    return 0
def markdown(res):
    L = [f"Reference (corrected): {res['reference_ok']}/{res['reference_slots']}. Threshold {res['threshold']}/720 and one-sided McNemar p >= 0.05.", "",
         "| Arm | ok/720 | vs 705 | paired | only ref ok (b) | only cand ok (c) | p | token mismatches |", "|---|---|---|---|---|---|---|---|"]
    for n, a in res["arms"].items():
        L.append(f"| {n} | {a['candidate_ok']} | {'met' if a['meets_705'] else 'not met'} | {a['slots_paired']} | {a['reference_only_ok']} | {a['candidate_only_ok']} | "
                 f"{a['mcnemar_one_sided_p']:.4f} | {a['prompt_token_mismatch']} |")
    for n, a in res["arms"].items():
        s = a["summary"]
        L += ["", f"### {n}: {s['failed_slots']} failed slots", "", f"- by context: {json.dumps(s['by_context'])}", f"- miss kind: {json.dumps(s['by_kind'])}",
              f"- reference also failed the slot: {json.dumps(s['reference_also_failed'])}", f"- needle in the prompt's third: {json.dumps(s['needle_third_of_prompt'])}",
              f"- dense versus KV split (CR06 factorial cells, 32K only): {json.dumps(s['split'])}", "",
              "| ctx | seed | project | tokens | needle pos | ~token offset | kind | ref also failed | split |", "|---|---|---|---|---|---|---|---|---|"]
        for r in a["failed"]:
            L.append(f"| {r['context']} | {r['seed']} | {r['project']} | {r['prompt_tokens']} | {r['needle_pos_fraction']} | {r['needle_token_offset_approx']} | {r['kind']} | "
                     f"{r['reference_also_failed']} | {r['split']} |")
    return "\n".join(L) + "\n"
def control(args):
    seeds = {int(s) for s in args.seeds.split(",")}
    new, _ = load_full(args.cand.split(","), args.arm)
    old, _ = load_full(args.stored.split(","), args.arm)
    diff, n = [], 0
    for k in sorted(k for k in new if k[0] == args.ctx and k[1] in seeds):
        n += 1
        o = old.get(k)
        if o is None:
            diff.append({"slot": list(k), "why": "no stored row"})
        elif (o["ok"], o["prompt_tokens"], o["got"]) != (new[k]["ok"], new[k]["prompt_tokens"], new[k]["got"]):
            diff.append({"slot": list(k), "stored": [o["ok"], o["prompt_tokens"], o["got"]], "new": [new[k]["ok"], new[k]["prompt_tokens"], new[k]["got"]]})
    out = {"context": args.ctx, "seeds": sorted(seeds), "slots_compared": n, "matches": n == 3 * len(seeds) and not diff, "differences": diff}
    print(json.dumps(out, indent=1))
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(out, indent=1) + "\n")
    return 0
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("report")
    r.add_argument("--arm", action="append", required=True)
    r.add_argument("--ref", required=True)
    r.add_argument("--ref-override")
    r.add_argument("--factorial")
    r.add_argument("--no-positions", action="store_true")
    r.add_argument("--out")
    r.add_argument("--md")
    c = sub.add_parser("control")
    c.add_argument("cand")
    c.add_argument("--stored", required=True)
    c.add_argument("--seeds", required=True)
    c.add_argument("--ctx", default="32768")
    c.add_argument("--arm", default="cand")
    c.add_argument("--out")
    a = ap.parse_args()
    return report(a) if a.cmd == "report" else control(a)
if __name__ == "__main__":
    sys.exit(main())
