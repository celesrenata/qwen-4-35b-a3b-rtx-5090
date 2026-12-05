"""cd tools/wildfire && python -m expert_e2e <command> ...
  gen-routing --out FILE [--profile PROF] [--occ-log LOG] [--seed N] [--zipf-s S] [--k 8] [--n-expert 256] [--layer L]   write the harness's routing file and a sidecar .json
  report --result RESULT.json --dir DIR [--pack PACK --routing FILE --layer L] [--out REPORT.json]   validate, error vs float64, crossover curve
Nothing here uses a GPU."""
import argparse
import json
import pathlib
import sys
import numpy as np
from . import pack, results, routing
def gen_routing(a):
    E, K = a.n_expert, a.k
    sources = {"uniform": (routing.probs_uniform(E), "control: uniform, an assumption")}
    sources["zipf"] = (routing.probs_zipf(E, a.zipf_s, a.seed), f"assumed Zipf skew s={a.zipf_s}, not data")
    side = {"seed": a.seed, "zipf_s": a.zipf_s, "k": K, "n_expert": E}
    if a.profile:
        prof = routing.read_profile(a.profile)
        info = routing.profile_info(prof)
        side["profile"] = {"path": a.profile, **info}
        tag = "profile ranking is the plain index order: no routing information" if info["identity_order"] else "profile ranking, Zipf weights over its ranks: an assumption on top of a ranking"
        sources["profile_rank"] = (routing.probs_profile_rank(prof, a.layer, a.zipf_s), tag)
    if a.occ_log:
        logs = routing.parse_occupancy_log(open(a.occ_log).read())
        layer_counts = [c for (l, _p, c) in logs if l == a.layer] or [c for (_l, _p, c) in logs]
        if not layer_counts:
            raise SystemExit("the occupancy log has no `route occupancy counts` lines (run the engine with BASALT_QWEN4_ROUTE_OCC=2)")
        sources["occupancy_log"] = (routing.probs_from_counts(np.sum(layer_counts, axis=0)), "measured: engine patch 0007 counts")
        side["occupancy_log"] = {"path": a.occ_log, "lines_used": len(layer_counts)}
    cases = routing.generate_cases(sources, E, K, a.seed)
    routing.write_routing(a.out, E, K, cases)
    side["cases"] = [{k: c[k] for k in ("label", "source", "evidence", "M", "occupancy")} for c in cases]
    pathlib.Path(str(a.out) + ".json").write_text(json.dumps(side, indent=1) + "\n")
def report(a):
    doc = json.loads(pathlib.Path(a.result).read_text())
    blob_of = None
    if a.pack:
        p = pack.ExpertPack(a.pack)
        blob_of = lambda e: p.blob(a.layer, e)  # noqa: E731
    rep = results.report(doc, a.dir, a.routing, blob_of)
    text = json.dumps(rep, indent=1) + "\n"
    if a.out:
        pathlib.Path(a.out).write_text(text)
    else:
        sys.stdout.write(text)
def main(argv):
    ap = argparse.ArgumentParser(prog="expert_e2e")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gen-routing")
    g.add_argument("--out", required=True)
    g.add_argument("--profile")
    g.add_argument("--occ-log")
    g.add_argument("--seed", type=int, default=1)
    g.add_argument("--zipf-s", type=float, default=1.0)
    g.add_argument("--k", type=int, default=8)
    g.add_argument("--n-expert", type=int, default=256)
    g.add_argument("--layer", type=int, default=20)
    r = sub.add_parser("report")
    r.add_argument("--result", required=True)
    r.add_argument("--dir", required=True)
    r.add_argument("--pack")
    r.add_argument("--routing")
    r.add_argument("--layer", type=int, default=20)
    r.add_argument("--out")
    a = ap.parse_args(argv)
    {"gen-routing": gen_routing, "report": report}[a.cmd](a)
    return 0
if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
