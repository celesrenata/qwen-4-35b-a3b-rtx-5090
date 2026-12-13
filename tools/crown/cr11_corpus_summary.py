#!/usr/bin/env python3
"""CR11 corpus summary: one row per arm run from the collected raw dir (tools/ascend/a01_collect.sh) and its analysis JSON.
  cr11_corpus_summary.py RAWDIR OUT.json   (RAWDIR/a01/<run>/{analysis-<arm>.json,<arm>/})
Per arm it records validated count, wall seconds, validated tasks/GPU-hour, rows in responses.jsonl, and the identity read from the run's own files:
the engine banner's kv= and drafter= (server.stdout), the pack and engine sha256 files written by the job, and the verdict from the expected values."""
import json, pathlib, re, sys

EXPECT = {"crown-D": ("nvfp4", "713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c"), "crown-A": ("int8", "28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a"),
          "crown-B": ("k8v5", "28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a"), "crown-C": ("nvfp4", "28e5f8419d2d33c81317f5789a2bcec57a83b5e9c82a331c1cb1dee3d21b509a")}
ENGINE_SHA = "7ff2705fb42f298d84bdee155f89421a7b8f712403123a506ee8fc6a471c62c4"


def rows(raw):
    out = []
    for a in sorted(pathlib.Path(raw, "a01").glob("*/analysis-*.json")):
        run = a.parent.name; arm = a.stem[len("analysis-"):]; d = json.loads(a.read_text())[arm]["passes"]["L6-full"]; ad = a.parent / arm
        banner = (ad / "server.stdout").read_text(errors="replace") if (ad / "server.stdout").exists() else ""
        line = next((l for l in banner.splitlines() if " drafter=" in l and " spec=" in l), "")   # the engine's own banner line; field order varies
        f = {k: (re.search(rf"\b{k}=(\S+)", line) or [None, None])[1] for k in ("drafter", "kv", "spec")}; m = line and f
        kv, psha = EXPECT[arm]
        r = {"run": run, "arm": arm, "validated": d["validated"], "of": d["n_requests"], "wall_s": round(d["wall_s"], 1), "validated_tasks_per_gpu_hour": round(d["validated_tasks_per_gpu_hour"], 1),
             "by_test": d["validated_by_test"], "tok_s_per_decode_active_s": round(d["tok_s_per_decode_active_s"], 1), "responses_rows": sum(1 for _ in open(ad / "L6-full" / "responses.jsonl")),
             "banner": f,
             "pack_sha256": (ad / "pack.sha256").read_text().split()[0], "engine_sha256": (ad / "engine.sha256").read_text().split()[0]}
        r["identity_ok"] = bool(m) and r["banner"] == {"drafter": "dflash2", "kv": kv, "spec": "8"} and r["pack_sha256"] == psha and r["engine_sha256"] == ENGINE_SHA and r["responses_rows"] == 185 == r["of"]
        out.append(r)
    return out


if __name__ == "__main__":
    r = rows(sys.argv[1]); pathlib.Path(sys.argv[2]).write_text(json.dumps(r, indent=1))
    for x in r: print(x["run"], x["arm"], f"{x['validated']}/{x['of']}", f"{x['wall_s']} s", f"{x['validated_tasks_per_gpu_hour']} tasks/GPU-h", "identity_ok" if x["identity_ok"] else "IDENTITY MISMATCH", x["banner"])
