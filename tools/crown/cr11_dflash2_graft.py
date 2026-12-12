#!/usr/bin/env python3
"""CR11: graft the `dflash2` section of one pack (R0M-KV) onto an independent copy of another (R0-dense-q8).

The base is copied to --out (cp --reflink=auto), then basalt's tools/model_file.py append_section adds the drafter's section bytes and a
new meta (base meta + meta.dflash2 + one `sources` entry). No other section moves or changes; --undo-dir keeps what undo_append needs.
Refuses: a base that already has a dflash2 section, input packs whose sha256 differ from the expected ones, an --out that exists,
an --out equal to an input. Never run --roll-back on a real pack; the rollback is exercised by test_cr11_pack.py.

  cr11_dflash2_graft.py --base R0-dense-q8.basalt --drafter-pack R0M-KV.basalt --out OUT.basalt --undo-dir DIR --tools basalt/tools --record graft.json
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile

BASE_SHA256 = "def0a9161a3766cfaf92e0ccdc69d4c8b02c78b4438d3c3912bc11ddde0389c8"       # R0-dense-q8
DRAFTER_PACK_SHA256 = "713ac2fbcf8e6a97d252fa55feba7a2c21fd347e4c315ddcbc547cddcd8f646c"   # R0M-KV (kaushikvira 3d7ac372)
CHUNK = 64 << 20


def load_tools(tools: str):
    if tools not in sys.path:
        sys.path.insert(0, tools)
    import model_file
    return model_file


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(CHUNK):
            h.update(b)
    return h.hexdigest()


def meta_json(meta: dict) -> bytes:
    return json.dumps(meta, ensure_ascii=False, separators=(",", ":")).encode("utf-8")


def graft(base: str, drafter_pack: str, out: str, undo_dir: str, tools: str, *, base_sha256: str = BASE_SHA256,
          drafter_sha256: str = DRAFTER_PACK_SHA256, record: str | None = None) -> dict:
    mf = load_tools(tools)
    real = os.path.realpath
    if real(out) in (real(base), real(drafter_pack)):
        raise SystemExit("refusing: --out is an input")
    if os.path.lexists(out):
        raise SystemExit(f"refusing: {out} exists")
    if os.path.lexists(undo_dir):
        raise SystemExit(f"refusing: {undo_dir} exists")
    got_base = sha256_file(base)
    if got_base != base_sha256:
        raise SystemExit(f"refusing: base sha256 {got_base} != expected {base_sha256}")
    got_dr = sha256_file(drafter_pack)
    if got_dr != drafter_sha256:
        raise SystemExit(f"refusing: drafter pack sha256 {got_dr} != expected {drafter_sha256}")
    b, d = mf.ModelFile(base), mf.ModelFile(drafter_pack)
    if "dflash2" in b.names():
        raise SystemExit("refusing: the base already has a dflash2 section")
    if "dflash2" not in d.names():
        raise SystemExit("refusing: the drafter pack has no dflash2 section")
    bmeta, dmeta = json.loads(b.read("meta")), json.loads(d.read("meta"))
    if bmeta.get("dflash2"):
        raise SystemExit("refusing: the base meta already has dflash2")
    rec = dmeta.get("dflash2")
    if not rec:
        raise SystemExit("refusing: the drafter pack meta has no dflash2")
    if not d.verify("dflash2"):
        raise SystemExit("refusing: the drafter pack's dflash2 section does not match its table hash")
    if bmeta["gguf_kv"]["tokenizer.ggml.tokens"] != dmeta["gguf_kv"]["tokenizer.ggml.tokens"]:
        raise SystemExit("refusing: vocabularies differ")
    d_off, d_size = d.section("dflash2")
    d_digest = d.sections["dflash2"][2].hex()
    if rec.get("bytes") not in (None, d_size):
        raise SystemExit(f"refusing: meta.dflash2.bytes {rec.get('bytes')} != section size {d_size}")

    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    try:
        subprocess.run(["cp", "--reflink=auto", base, out], check=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        shutil.copyfile(base, out)
    try:
        if mf.ModelFile(out).sections != b.sections or os.path.getsize(out) != os.path.getsize(base):
            raise SystemExit("copy does not carry the base's section table")
        new_meta = dict(bmeta)
        new_meta.setdefault("sources", []).append({
            "path": "dflash2 section of the R0M-KV pack", "size": d_size, "sha256": d_digest, "from_pack_sha256": drafter_sha256,
            "note": "grafted by tools/crown/cr11_dflash2_graft.py; target tensors untouched"})
        new_meta["dflash2"] = rec
        with tempfile.NamedTemporaryFile(dir=os.path.dirname(os.path.abspath(out)), prefix=".dflash2-", delete=True) as tmp:
            with open(drafter_pack, "rb") as s:
                s.seek(d_off)
                left = d_size
                while left:
                    chunk = s.read(min(CHUNK, left))
                    if not chunk:
                        raise SystemExit("short read of the drafter section")
                    tmp.write(chunk)
                    left -= len(chunk)
            tmp.flush()
            os.fsync(tmp.fileno())
            mf.append_section(out, "dflash2", tmp.name, meta_json(new_meta), undo_dir)
        n = mf.ModelFile(out)
        if not (n.verify("dflash2") and n.verify("meta")):
            raise SystemExit("the new sections do not read back as written")
    except BaseException:
        if os.path.exists(out):
            os.remove(out)      # our own copy
        raise
    result = {"tool": "cr11_dflash2_graft", "base": os.path.abspath(base), "base_sha256": base_sha256,
              "drafter_pack": os.path.abspath(drafter_pack), "drafter_pack_sha256": drafter_sha256, "out": os.path.abspath(out),
              "dflash2_section_sha256": d_digest, "dflash2_bytes": d_size, "undo_dir": os.path.abspath(undo_dir),
              "out_size": os.path.getsize(out), "sections": n.names()}
    if record:
        with open(record, "w") as f:
            json.dump(result, f, indent=1)
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", required=True)
    ap.add_argument("--drafter-pack", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--undo-dir", required=True)
    ap.add_argument("--tools", required=True, help="basalt tools/ directory holding model_file.py")
    ap.add_argument("--record")
    ap.add_argument("--base-sha256", default=BASE_SHA256)
    ap.add_argument("--drafter-sha256", default=DRAFTER_PACK_SHA256)
    a = ap.parse_args(argv)
    r = graft(a.base, a.drafter_pack, a.out, a.undo_dir, a.tools, base_sha256=a.base_sha256, drafter_sha256=a.drafter_sha256, record=a.record)
    print(json.dumps(r, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
