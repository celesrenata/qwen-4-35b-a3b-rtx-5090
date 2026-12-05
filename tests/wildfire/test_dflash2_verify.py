"""dflash2_verify on a tiny synthetic safetensors (header only matters), and on the real checkpoint when work/dflash2 exists."""
import hashlib
import json
import pathlib
import struct
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import dflash2_verify as dv  # noqa: E402

CFG = {"hidden_size": 4, "num_hidden_layers": 1, "num_key_value_heads": 2, "head_dim": 128,
       "dflash_config": {"target_layer_ids": [1, 2]}}


def make(tmp_path, drop=None, dtype="BF16"):
    shapes = {n: [2, 3] for n in dv.wanted(1)}
    shapes["fc.weight"] = [4, 8]
    if drop:
        del shapes[drop]
    head, off = {}, 0
    for n, s in shapes.items():
        nbytes = s[0] * s[1] * 2
        head[n] = {"dtype": dtype, "shape": s, "data_offsets": [off, off + nbytes]}
        off += nbytes
    raw = json.dumps(head).encode()
    st = tmp_path / "model.safetensors"
    st.write_bytes(struct.pack("<Q", len(raw)) + raw + b"\0" * off)
    (tmp_path / "config.json").write_text(json.dumps(CFG))
    params = sum(a * b for a, b in shapes.values())
    lock = {"tensors": str(len(dv.wanted(1))), "params": str(params), "draft_kv_bytes_per_token": "1024",
            "model_safetensors_bytes": str(st.stat().st_size),
            "model_safetensors_sha256": hashlib.sha256(st.read_bytes()).hexdigest(),
            "config_json_sha256": hashlib.sha256((tmp_path / "config.json").read_bytes()).hexdigest()}
    return lock


def test_fixture_verifies(tmp_path):
    assert len(dv.wanted(5)) == 81
    assert dv.verify(tmp_path, make(tmp_path)) == []


def test_missing_tensor_wrong_dtype_and_wrong_hash(tmp_path):
    lock = make(tmp_path, drop="norm.weight")
    errs = dv.verify(tmp_path, lock)
    assert any("tensors" in e for e in errs) and any("names differ" in e for e in errs)
    lock = make(tmp_path, dtype="F16")
    assert any("dtypes" in e for e in dv.verify(tmp_path, lock))
    lock = make(tmp_path)
    lock["model_safetensors_sha256"] = "0" * 64
    assert dv.verify(tmp_path, lock) == ["model.safetensors sha256 differs from the lock"]


def test_kv_bytes_formula():
    assert dv.kv_bytes_per_token({"num_hidden_layers": 5, "num_key_value_heads": 2, "head_dim": 128}) == 5120


def test_committed_lock_and_real_checkpoint():
    lock = dv.parse_lock((ROOT / "pins" / "dflash2.lock").read_text())
    assert lock["tensors"] == "81" and lock["params"] == "395158784" and lock["draft_kv_bytes_per_token"] == "5120"
    assert len(lock["model_safetensors_sha256"]) == 64 and len(lock["revision"]) == 40
    main_root = ROOT.parent.parent
    real = next((p for p in (ROOT / "work" / "dflash2", main_root / "work" / "dflash2") if (p / "model.safetensors").is_file()), None)
    if real is None:
        pytest.skip("work/dflash2 not downloaded")
    assert dv.verify(real, lock, do_hash=False) == []
def test_json_output_records_hashes(tmp_path):
    lock = make(tmp_path)
    lockfile = tmp_path / "lock"
    lockfile.write_text("\n".join(f"{k}={v}" for k, v in lock.items()))
    out = tmp_path / "v.json"
    assert dv.main(["verify", str(tmp_path), "--lock", str(lockfile), "--json", str(out)]) == 0
    rec = json.loads(out.read_text())
    assert rec["verdict"] == "VERIFIED" and rec["model_safetensors_sha256"] == lock["model_safetensors_sha256"] and rec["errors"] == []
def test_committed_verify_record():
    rec = json.loads((ROOT / "results" / "wildfire" / "overdrive2" / "dflash2-verify.json").read_text())
    lock = dv.parse_lock((ROOT / "pins" / "dflash2.lock").read_text())
    assert rec["verdict"] == "VERIFIED" and rec["tensors"] == 81 and rec["params"] == 395158784 and rec["hashed"]
    assert rec["model_safetensors_sha256"] == lock["model_safetensors_sha256"] and rec["config_json_sha256"] == lock["config_json_sha256"]
