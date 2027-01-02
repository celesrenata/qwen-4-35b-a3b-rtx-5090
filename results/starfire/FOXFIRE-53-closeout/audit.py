"""Read-only replay of FOXFIRE 53. Run with Python 3 and GNU sha256sum."""
import json
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent.parent / "FOXFIRE-53"
def read(name):
    return (root / name).read_text()
def require(ok, label):
    if not ok:
        raise ValueError(label)
for manifest in ("inputs.sha256", "evidence.sha256"):
    subprocess.run(["sha256sum", "--quiet", "-c", manifest], cwd=root, check=True)
    print(manifest, len(read(manifest).splitlines()), "verified")
runs = {}
reference = []
env0 = None
shapes = {}
for tag in "A1 B1 B2 A2 B3 A3 A4 B4".split():
    env = json.loads(read(tag+".env"))
    warm = list(map(int, env.pop("SF31_WARM").split()))
    require(len(set(warm)) == len(warm) == 30, tag)
    require(shapes.setdefault(tag[0], warm) == warm, tag)
    if env0 is None:
        env0 = env
    require(env == env0 and read(tag+".args") == read("A1.args"), tag+" config")
    early, late = read(tag+".log").split("sf31: warm ")
    def captures(log):
        return list(map(int, re.findall(r"sf46: capture rows=(\d+) batch=1\b", log)))
    require(captures(early) == warm, tag+" warmup")
    rows = list(map(json.loads, read(tag+".jsonl").splitlines()))
    keys = "c k r warm prompt_hash ids count admission_tokens limit".split()
    data = [[r[k] for k in keys] for r in rows]
    if tag == "A1":
        reference = data
    require(data == reference, tag+" parity")
    require(all(len(r["ids"]) == r["c"] for r in rows), tag+" sequences")
    runs[tag] = rows
    print(tag, sum(len(r["ids"]) for r in rows), "sequences, late captures", captures(late))
for c in (4, 8, None):
    def metric(tag):
        group = [r for r in runs[tag] if c is None or c == r["c"]]
        timed = [r for r in group if not r["warm"]]
        return (sum(r["count"] for r in timed), sum(r["sec"] for r in timed),
                sum(r["wall"] for r in timed), sum(r["wall"] for r in group if r["warm"]))
    def pool(tags):
        n, sec, wall, warm = map(sum, zip(*(metric(t) for t in tags)))
        return n/sec, wall, warm*1000/len(tags)
    print(c or "all", "streams")
    a,b = [pool([t for t in runs if t.startswith(x)]) for x in "AB"]
    for j, name in enumerate(("decode tok/s","timed wall s","mean warm wave total ms")):
        pairs = [100*(pool(["B"+i])[j]/pool(["A"+i])[j]-1) for i in "1234"]
        print(name, round(a[j],3), round(b[j],3), "pooled %", round(100*(b[j]/a[j]-1),3),
              "paired %", [round(x,3) for x in pairs])
