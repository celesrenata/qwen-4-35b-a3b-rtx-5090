"""Build the isolated FP32-prompt / fused-E4M3 candidate against existing N64 and 0008 artifacts."""
import hashlib
import os
from pathlib import Path
import shlex
import subprocess
import sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
root, output = [Path(v).resolve() for v in sys.argv[1:]]
here = Path(__file__).resolve().parent
long = root / "long"
output.mkdir(parents=True, exist_ok=False)

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def build(family):
    shared = family == "shared"
    tree = root / "port" if shared else root.parent / "overnight31/src"
    build_dir = tree / "build" if shared else tree.parent / "build31"
    kernels = tree / "src/models/qwen4exp/kernels"
    dst = output / family
    dst.mkdir()
    cu = "qsa_dec_fused.cu"
    body = "qsa_dec_fused_body.inc"
    (dst / cu).write_bytes((kernels / cu).read_bytes())
    subprocess.run(["patch", "--batch", "--fuzz=0", "-o", str(dst / body),
                    str(kernels / body), str(here / (family + "-protected.patch"))], cwd=dst, check=True)
    commands = subprocess.check_output(["ninja", "-t", "commands", "basalt"], cwd=build_dir, text=True).splitlines()
    cmd = shlex.split(next(c for c in commands if " -c " + str(kernels / cu) + " " in c))
    obj = dst / "qsa_dec_fused.o"
    subprocess.run(cmd[:cmd.index("-MD")] + ["-I" + str(kernels), "-c", str(dst / cu), "-o", str(obj)],
                   cwd=build_dir, check=True)
    link = shlex.split(commands[-1].split(" && ")[1])
    j = link.index("--dependency-file=CMakeFiles/basalt.dir/link.d")
    assert link[j-1] == "-Xlinker"
    del link[j-1:j+1]
    exe = dst / "protected"
    link[link.index("-o")+1] = str(exe)
    objects = [obj]
    if shared:
        tile = long / "gather120/tile4Limit"
        link[link.index("libprefill_stq.a")] = str(tile / "kernel.o")
        link.insert(link.index("libprefill_i8.a"), str(long / "isolate/dense/i8.o"))
        link[link.index("libmodel_qwen4exp_prefill.a")] = str(long / "combine120/tile4Limit/model.a")
        objects.extend([long / "shared120/wide/w4.o", long / "confidence120/slot_window.cpp.o",
                        long / "adapt120/v2/session_request.cpp.o", long / "motion/pagehc6144/layout.cpp.o",
                        tile / "expert_stq.cpp.o", long / "motion/fastinter/qsa.o"])
    i = next(i for i,k in enumerate(link) if k.endswith(".a"))
    link[i:i] = map(str, objects)
    subprocess.run(link, cwd=build_dir, check=True)
    for f in (dst / body, obj, exe):
        print(digest(f), family + "/" + f.name, flush=True)

for family in ("shared", "nv"):
    build(family)
