#!/usr/bin/env python3
"""AS-03: write the int8-row GDN projection tensors of four spread layers of a .basalt pack as raw files for
`mid_chain_parity --a3b-bench-i8 --weights DIR`.

Per layer N: L<N>_qkv.bin (attn_qkv, 8192 x 2048), L<N>_gate.bin (attn_gate, 4096 x 2048), L<N>_out.bin (ssm_out, 2048 x 4096),
each the codes [out][in] (int8, as in the pack's dense_i8 section) followed by the FP32 scale per row.  DIR also gets layers.txt
(one layer number per line) and SHA256SUMS.json (sha256 of every file and the pack's dense_i8 section offset, size).

    python3 as03_extract_tensors.py PACK DIR [--model-file /path/to/model_file.py]
"""
import argparse, hashlib, json, os, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pack")
    ap.add_argument("out")
    ap.add_argument("--model-file", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "model_file.py"))
    a = ap.parse_args()
    sys.path.insert(0, os.path.dirname(os.path.abspath(a.model_file)))
    from model_file import ModelFile
    m = ModelFile(a.pack)
    meta = json.loads(m.read("meta"))
    tens = meta["dense_i8"]["tensors"]
    sec_off, sec_size = m.section("dense_i8")
    want = {"qkv": ("attn_qkv", 8192, 2048), "gate": ("attn_gate", 4096, 2048), "out": ("ssm_out", 2048, 4096)}
    layers = sorted(int(k.split(".")[1]) for k in tens if k.endswith(".attn_qkv.weight") and k.startswith("blk."))
    ok = []
    for n in layers:
        if all(f"blk.{n}.{w[0]}.weight" in tens and tens[f"blk.{n}.{w[0]}.weight"]["out"] == w[1] and tens[f"blk.{n}.{w[0]}.weight"]["in"] == w[2]
               for w in want.values()):
            ok.append(n)
    if len(ok) < 4:
        sys.exit(f"only {len(ok)} GDN layers with the expected shapes")
    pick = [ok[0], ok[len(ok) // 3], ok[2 * len(ok) // 3], ok[-1]]
    os.makedirs(a.out, exist_ok=True)
    sums = {"pack": os.path.basename(a.pack), "dense_i8_offset": sec_off, "dense_i8_bytes": sec_size, "layers": pick, "files": {}}
    fd = os.open(a.pack, os.O_RDONLY)
    def rd(off, n):
        buf = bytearray()
        while len(buf) < n:
            b = os.pread(fd, min(n - len(buf), 64 << 20), sec_off + off + len(buf))
            if not b:
                raise IOError("short read")
            buf += b
        return bytes(buf)
    for n in pick:
        for short, (nm, o, i) in want.items():
            t = tens[f"blk.{n}.{nm}.weight"]
            data = rd(t["offset"], o * i) + rd(t["scales_offset"], o * 4)
            name = f"L{n}_{short}.bin"
            with open(os.path.join(a.out, name), "wb") as f:
                f.write(data)
            sums["files"][name] = {"sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data), "tensor": f"blk.{n}.{nm}.weight",
                                   "codes_offset": t["offset"], "scales_offset": t["scales_offset"]}
    with open(os.path.join(a.out, "layers.txt"), "w") as f:
        f.write("\n".join(str(n) for n in pick) + "\n")
    with open(os.path.join(a.out, "SHA256SUMS.json"), "w") as f:
        json.dump(sums, f, indent=1)
    print("layers", pick)
    for k, v in sums["files"].items():
        print(v["sha256"], k, v["bytes"])

if __name__ == "__main__":
    main()
