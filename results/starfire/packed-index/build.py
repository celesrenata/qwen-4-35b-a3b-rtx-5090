"""Build a separate SM120 binary from the frozen N64 overlays and packed.patch."""
import concurrent.futures
import os
from pathlib import Path
import shlex
import shutil
import subprocess as sp
import sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
root, out = [Path(p).resolve() for p in sys.argv[1:]]
here = Path(__file__).resolve().parent
long = root / "long"
tree = root / "port"
src = tree / "src/models/qwen4exp"
build_dir = tree / "build"
dst = out / "src"
out.mkdir(parents=True, exist_ok=False)
patch = here / "packed.patch"
sp.run(["git", "apply", "--check", "--whitespace=error", patch], cwd=tree, check=True)
# Copy the dispatch header as well, so nested quoted includes resolve locally.
files = [s.split("qwen4exp/")[1] for s in patch.read_text().splitlines() if s.startswith("+++ b/")]
for rel in files + ["kernels/qsa_select_entry.cuh"]:
    path = dst / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if rel != "kernels/pool28.cuh":
        shutil.copyfile(src / rel, path)
sp.run(["patch", "-p4", "--batch", "--fuzz=0", "-i", patch], cwd=dst, check=True)
assert (dst / "kernels/pool28.cuh").read_bytes() == (here / "pool28.cuh").read_bytes()
commands = sp.check_output(["ninja", "-t", "commands", "basalt"], cwd=build_dir, text=True).splitlines()

def compile_one(rel):
    obj = dst / (rel + ".o")
    cmd = shlex.split(next(c for c in commands if " -c " + str(src / rel) in c))
    flags = cmd[:cmd.index("-MD")]
    sp.run(flags + ["-I" + str((src / rel).parent), "-c", dst / rel, "-o", obj], cwd=build_dir, check=True)
    return obj

units = [f for f in files if f.endswith((".cu", ".cpp"))]
with concurrent.futures.ThreadPoolExecutor(4) as pool:
    objects = list(pool.map(compile_one, units))
exe = out / "shared/packed"
exe.parent.mkdir()
link = shlex.split(commands[-1].split(" && ")[1])
j = link.index("--dependency-file=CMakeFiles/basalt.dir/link.d")
assert link[j-1] == "-Xlinker"
del link[j-1:j+1]
link[link.index("-o")+1] = str(exe)
tile = long / "gather120/tile4Limit"
link[link.index("libprefill_stq.a")] = str(tile / "kernel.o")
link.insert(link.index("libprefill_i8.a"), str(long / "isolate/dense/i8.o"))
link[link.index("libmodel_qwen4exp_prefill.a")] = str(long / "combine120/tile4Limit/model.a")
objects.extend([long / "shared120/wide/w4.o", long / "confidence120/slot_window.cpp.o",
                long / "adapt120/v2/session_request.cpp.o", long / "motion/pagehc6144/layout.cpp.o",
                tile / "expert_stq.cpp.o", long / "motion/fastinter/qsa.o"])
i = next(i for i,k in enumerate(link) if k.endswith(".a"))
link[i:i] = map(str, objects)
sp.run(link, cwd=build_dir, check=True)
