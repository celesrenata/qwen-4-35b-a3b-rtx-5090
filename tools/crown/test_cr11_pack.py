"""cr11_dflash2_graft.py and cr11_verify_pack.py on synthetic small packs built with basalt's ModelWriter: graft, verifier ok, a flipped
tensor byte (and a flipped dflash2 byte) fail it, the refusals, and the rollback (undo_append restores the base bit for bit)."""
import hashlib
import json
import os
import pathlib
import sys

import pytest

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cr11_dflash2_graft as G  # noqa: E402
import cr11_verify_pack as V  # noqa: E402

TOOLS = next((p for p in (os.environ.get("BASALT_TOOLS"), "/private/tmp/wt-crown-rc/tools", "/Users/celes/work/basalt-up/tools",
                          "/var/lib/foxfire/crown/basalt-tools-acc/tools") if p and os.path.isfile(os.path.join(p, "model_file.py"))), None)
pytestmark = pytest.mark.skipif(TOOLS is None, reason="basalt tools/model_file.py not found (set BASALT_TOOLS)")
if TOOLS:
    mf = G.load_tools(TOOLS)

VOCAB = [f"t{i}" for i in range(16)]
ARCH = dict(V.ARCH)
NT = 3


def kv():
    return {"general.architecture": "qwen4exp", "qwen4exp.embedding_length": 8, "qwen4exp.block_count": 4, "tokenizer.ggml.tokens": VOCAB,
            "tokenizer.ggml.merges": ["a b"], "tokenizer.ggml.eos_token_id": 1, "tokenizer.ggml.model": "gpt2"}


def make_base(path, tensors=None, mtp=b"M" * 100):
    tensors = tensors or {"w0": b"\x01" * 4096, "w1": b"\x02" * 8192}
    meta_t, blob, off = {}, b"", 0
    for k, v in tensors.items():
        meta_t[k] = {"type": "Q8_0", "type_id": 8, "shape": [len(v)], "bytes": len(v), "offset": off}
        blob += v
        off += len(v)
    meta = {"format": "basalt", "version": "2", "sources": [{"path": "s0"}], "gguf_kv": kv(), "tensors": meta_t, "mtp": {"from": "x"}}
    w = mf.ModelWriter(str(path))
    w.add_bytes("tokenizer/vocab.json", b"{}")
    w.add_bytes("dense", b"D" * 5000)
    w.add_bytes("gguf", blob)
    w.add_bytes("mtp/dense", mtp)
    w.add_bytes("meta", json.dumps(meta).encode())
    w.close()


def make_drafter(path):
    sec = bytes(range(256)) * 64
    rec = dict(ARCH, section="dflash2", format="tensors", bytes=len(sec), tensors={f"t{i}": {"shape": [4], "offset": i * 16, "bytes": 16, "type": "BF16"} for i in range(NT)})
    meta = {"format": "basalt", "version": "2", "sources": [{"path": "d0"}], "gguf_kv": kv(), "dflash2": rec, "tensors": {}}
    w = mf.ModelWriter(str(path))
    w.add_bytes("dense", b"X" * 777)
    w.add_bytes("dflash2", sec)
    w.add_bytes("meta", json.dumps(meta).encode())
    w.close()


@pytest.fixture
def packs(tmp_path):
    base, dr = tmp_path / "base.basalt", tmp_path / "dr.basalt"
    make_base(base)
    make_drafter(dr)
    return base, dr, tmp_path


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def do_graft(base, dr, tmp, name="out.basalt"):
    return G.graft(str(base), str(dr), str(tmp / name), str(tmp / ("undo-" + name)), TOOLS, base_sha256=sha(base), drafter_sha256=sha(dr))


def do_verify(base, dr, out):
    return V.verify(str(out), str(base), str(dr), TOOLS, base_sha256=sha(base), drafter_sha256=sha(dr), dflash2_bytes=16384, dflash2_tensors=NT)


def test_graft_and_verify_ok(packs):
    base, dr, tmp = packs
    before = (sha(base), sha(dr))
    r = do_graft(base, dr, tmp)
    assert "dflash2" in r["sections"]
    rep = do_verify(base, dr, tmp / "out.basalt")
    assert rep["ok"], json.dumps(rep, indent=1)
    assert set(rep["checks"]) >= {"a_inputs_sha256", "b_tensors", "c_dflash2_section", "c_meta_dflash2", "d_vocab_tokenizer", "e_modelfile_verify", "f_mtp"}
    assert (sha(base), sha(dr)) == before
    m = json.loads(mf.ModelFile(str(tmp / "out.basalt")).read("meta"))
    assert m["sources"][0] == {"path": "s0"} and len(m["sources"]) == 2 and m["dflash2"]["target_layers"] == [19, 23, 27, 31, 35]


def test_flipped_tensor_byte_fails(packs):
    base, dr, tmp = packs
    do_graft(base, dr, tmp)
    out = tmp / "out.basalt"
    goff, _ = mf.ModelFile(str(out)).section("gguf")
    with open(out, "r+b") as f:
        f.seek(goff + 4096 + 5)
        b = f.read(1)
        f.seek(goff + 4096 + 5)
        f.write(bytes([b[0] ^ 1]))
    rep = do_verify(base, dr, out)
    assert not rep["ok"]
    assert not rep["checks"]["b_tensors"]["ok"] and rep["checks"]["b_tensors"]["bad"] == ["w1"]
    assert not rep["checks"]["e_modelfile_verify"]["ok"]
    assert V.main(["--pack", str(out), "--base", str(base), "--drafter-pack", str(dr), "--tools", TOOLS, "--base-sha256", sha(base), "--drafter-sha256", sha(dr)]) == 1


def test_flipped_dflash2_byte_fails(packs):
    base, dr, tmp = packs
    do_graft(base, dr, tmp)
    out = tmp / "out.basalt"
    off, _ = mf.ModelFile(str(out)).section("dflash2")
    with open(out, "r+b") as f:
        f.seek(off + 10)
        f.write(b"\xff")
    rep = do_verify(base, dr, out)
    assert not rep["ok"] and not rep["checks"]["c_dflash2_section"]["ok"]


def test_changed_architecture_or_vocab_fails(packs):
    base, dr, tmp = packs
    do_graft(base, dr, tmp)
    out = tmp / "out.basalt"
    rep = V.verify(str(out), str(base), str(dr), TOOLS, base_sha256=sha(base), drafter_sha256=sha(dr), dflash2_bytes=16384, dflash2_tensors=NT,
                   arch=dict(ARCH, block=16))
    assert not rep["ok"] and not rep["checks"]["c_meta_dflash2"]["ok"]
    rep = V.verify(str(out), str(base), str(dr), TOOLS, base_sha256="0" * 64, drafter_sha256=sha(dr), dflash2_bytes=16384, dflash2_tensors=NT)
    assert not rep["ok"] and not rep["checks"]["a_inputs_sha256"]["ok"]


def test_refusals(packs, tmp_path):
    base, dr, tmp = packs
    do_graft(base, dr, tmp)
    with pytest.raises(SystemExit, match="exists"):
        do_graft(base, dr, tmp)                                     # --out exists
    with pytest.raises(SystemExit, match="is an input"):
        G.graft(str(base), str(dr), str(base), str(tmp / "u1"), TOOLS, base_sha256=sha(base), drafter_sha256=sha(dr))
    with pytest.raises(SystemExit, match="base sha256"):
        G.graft(str(base), str(dr), str(tmp / "o2"), str(tmp / "u2"), TOOLS, base_sha256="0" * 64, drafter_sha256=sha(dr))
    with pytest.raises(SystemExit, match="drafter pack sha256"):
        G.graft(str(base), str(dr), str(tmp / "o3"), str(tmp / "u3"), TOOLS, base_sha256=sha(base), drafter_sha256="0" * 64)
    out = tmp / "out.basalt"                                        # a base that already has dflash2
    with pytest.raises(SystemExit, match="already has a dflash2"):
        G.graft(str(out), str(dr), str(tmp / "o4"), str(tmp / "u4"), TOOLS, base_sha256=sha(out), drafter_sha256=sha(dr))
    assert not (tmp / "o2").exists() and not (tmp / "o3").exists() and not (tmp / "o4").exists()


def test_rollback_restores_base_bit_for_bit(packs):
    base, dr, tmp = packs
    do_graft(base, dr, tmp)
    out, undo = tmp / "out.basalt", tmp / "undo-out.basalt"
    assert sha(out) != sha(base)
    mf.undo_append(str(out), str(undo))
    assert sha(out) == sha(base)
    assert "dflash2" not in mf.ModelFile(str(out)).names()
    # and the same pack grafts again after the rollback
    (tmp / "sec.bin").write_bytes(b"Z" * 10)
    mf.append_section(str(out), "dflash2", str(tmp / "sec.bin"), b'{"x":1}', str(tmp / "undo2"))
    assert "dflash2" in mf.ModelFile(str(out)).names()
RESTORE_PY = os.environ.get("BASALT_RESTORE_PY") or next((os.path.join(p, "convert", "restore.py") for p in (TOOLS,) if p and os.path.isfile(os.path.join(p, "convert", "restore.py"))), None)
@pytest.mark.skipif(RESTORE_PY is None, reason="basalt tools/convert/restore.py not found")
def test_family_e_specs_load_with_the_converter_parser():
    import importlib.util
    sp = importlib.util.spec_from_file_location("restore", RESTORE_PY)
    R = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(R)
    names = [f"blk.{l}.{p}" for l in range(40) for p in R.FAMILIES["dense"]]
    got = {}
    for f in ("restore_e1_revert_gdn.json", "restore_e2_revert_shared_expert.json", "restore_dense_q8.json"):
        got[f] = R.load(json.load(open(HERE / "specs" / f)), 40, names)
    e1, e2, dense = (set(got[f]) for f in got)
    gdn = {f"blk.{l}.{p}" for l in range(40) for p in R.FAMILIES["gdn"]}
    shx = {f"blk.{l}.{p}" for l in range(40) for p in R.FAMILIES["shared_expert"]}
    assert e1 | gdn == dense and not (e1 & gdn)
    assert e2 | shx == dense and not (e2 & shx)
    assert all(v == "q8_0" for f in got for v in got[f].values())
def test_e_pack_diff_reports_which_tensors_differ(tmp_path):
    import cr11_e_pack_diff as D
    a, b = tmp_path / "a.basalt", tmp_path / "b.basalt"
    make_base(a, {"blk.0.attn_qkv.weight": b"\x01" * 512, "blk.0.attn_q.weight": b"\x02" * 512, "blk.0.ffn_up_shexp.weight": b"\x03" * 512, "token_embd.weight": b"\x04" * 512})
    make_base(b, {"blk.0.attn_qkv.weight": b"\x01" * 512, "blk.0.attn_q.weight": b"\x09" * 512, "blk.0.ffn_up_shexp.weight": b"\x03" * 512, "token_embd.weight": b"\x04" * 512})
    ha, hb = D.tensor_hashes(str(a), mf), D.tensor_hashes(str(b), mf)
    r = D.compare(ha, hb)
    assert r["differ"] == {"qsa": 1} and r["equal"] == {"gdn": 1, "shared_expert": 1, "other": 1} and not r["only_in_candidate"]
    assert D.family("blk.12.ssm_out.weight") == "gdn" and D.family("blk.3.ffn_down_shexp.weight") == "shared_expert" and D.family("output.weight") == "other"
