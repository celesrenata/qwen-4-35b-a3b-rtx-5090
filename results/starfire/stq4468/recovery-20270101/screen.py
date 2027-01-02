"""Compile-only SM120 spill screen. Supply campaign root and a new scratch path."""
from pathlib import Path
import hashlib, os, re, subprocess, sys

os.environ["CUDA_VISIBLE_DEVICES"] = ""
root, out = map(lambda x: Path(x).resolve(), sys.argv[1:])
wide = root / "long/shared120/wide"
src = root / "port/src/kernels/cuda"
out.mkdir()
binary = wide / "bin/basalt"
if hashlib.file_digest(binary.open("rb"), "sha256").hexdigest() != "b8c10e558b968f7c5738d8f1fc31d36b58dd5776c4c977b0549ee05746030265":
    raise ValueError("Unexpected shared N64 build")
original = (wide / "exl3_band_pair.cuh").read_text()
anchor = "NWARP == 4 ? 6 : (NWARP == 5 ? 4 : 3))\nexl3_pair_bands_v8_dev_kernel"
if original.count(anchor) != 1:
    raise ValueError("Shared kernel changed")
print("blocks,registers,stack,spill_stores,spill_loads,shared")
for blocks in [6,5,4]:
    d = out / str(blocks)
    d.mkdir()
    for file in ["exl3_pair_launch.cuh","exl3_pair_w4.cu"]:
        (d/file).write_bytes((wide/file).read_bytes())
    (d/"exl3_band_pair.cuh").write_text(original.replace(anchor,anchor.replace("? 6",f"? {blocks}")))
    cmd = ["nvcc","-std=c++20","-O3","-DNDEBUG","-DBASALT_CUDA_CC=120",
           "-D_CG_LIMIT_INCLUDED_DEPENDENCIES","-I"+str(root/"port/include"),"-I"+str(src),
           "-arch=sm_120","-Xptxas=-v","-c","exl3_pair_w4.cu","-o","w4.o"]
    with (d/"compile.log").open("w") as log:
        subprocess.run(cmd,cwd=d,check=True,stderr=log)
    props = (d/"compile.log").read_text().split("Function properties for ")
    row, = [p for p in props if "exl3_pair_bands_v8_dev_kernel" in p.splitlines()[0]]
    fields = [int(re.search(r"(\d+) "+label,row)[1]) for label in
              ["registers","bytes stack frame","bytes spill stores","bytes spill loads","bytes smem"]]
    print(blocks,*fields,sep=",",flush=True)
