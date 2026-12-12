#!/usr/bin/env python3
"""CROWN step 3: the sweep table from the tuning jobs' run directories (fetched with rsync to RAW/<job>/{corpus,mt}/<arm>).
  rc_tune_report.py RAW [--json OUT]
Corpus: validated count from the AS-01 grader (analyze.grade_one through tools/crown/t2_taskdiff.py: a task validates only when every item scores 1.0),
tasks/GPU-hour = validated / (L6-full wall_s / 3600) as in CR02. mtbench: validated tasks and validated_tasks_per_gpu_hour from result.json's own metrics.
An arm counts only when its arm.verdict file says ok (flags matched the server's own line). Run from the repository root."""
import json
import multiprocessing
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import t2_taskdiff as T


def main() -> int:
    raw = pathlib.Path(sys.argv[1])
    out = {}
    an = T.load_analyze()
    pkl = str(raw / "work/cases-qwen4.pkl")
    arms = []
    for job in sorted(p for p in raw.iterdir() if p.is_dir() and p.name not in ("work",)):
        for kind in ("corpus", "mt"):
            for d in sorted((job / kind).glob("*")) if (job / kind).is_dir() else []:
                arms.append((job.name, kind, d))
    with multiprocessing.Pool(8) as pool:
        for job, kind, d in arms:
            row = out.setdefault(d.name, {"job": job})
            v = (d / "arm.verdict").read_text().strip() if (d / "arm.verdict").exists() else "missing"
            row[kind + "_verdict"] = v
            row["flags"] = (d / "flags.txt").read_text().strip() if (d / "flags.txt").exists() else ""
            if v != "ok":
                continue
            if kind == "corpus":
                recs = [json.loads(l) for l in (d / "L6-full/responses.jsonl").read_text().splitlines() if l.strip()]
                g = pool.map(an.grade_one, [(pkl, r["id"], r) for r in recs])
                ok = {r["id"]: (1 if x and x["score"] == 1.0 else 0) for r, x in zip(recs, g)}
                wall = json.loads((d / "L6-full/pass.json").read_text())["wall_s"]
                n = sum(ok.values())
                row.update(corpus_validated=n, corpus_n=len(ok), corpus_wall_s=round(wall, 1), corpus_tasks_per_gpu_h=round(n / (wall / 3600), 1), corpus_ids=sorted(i for i, x in ok.items() if x))
            else:
                r = json.loads((d / "result.json").read_text())["metrics"]
                gr = json.loads((d / "graded.json").read_text())
                row.update(mt_validated=r["validated_tasks"], mt_tasks=r["tasks"], mt_wall_s=r["run_wall_s"], mt_tasks_per_gpu_h=r["validated_tasks_per_gpu_hour"],
                           mt_failed=[t["name"] for t in gr["tasks"] if not t["validated"]], mt_decode_tok_s=r["decode_tok_s"], mt_vram_peak_mib=r["vram_peak_mib"])
    for name, row in out.items():
        print(name, {k: v for k, v in row.items() if k not in ("corpus_ids", "flags")})
    if "--json" in sys.argv:
        pathlib.Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(out, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
