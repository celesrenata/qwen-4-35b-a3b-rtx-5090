"""Native Basalt export adapter: real converter subprocess on a tiny Qwen4 checkpoint, atomicity, interruption recovery,
no-overwrite, forbidden flags, and bit-exact expert preservation (task 3 of IGNITION).
The real-converter tests use the pinned Basalt tree under third_party/ and skip when it is absent."""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import textwrap

import pytest

from foxfire_quantize import export as ex

ROOT = pathlib.Path(__file__).resolve().parents[2]
PRISTINE = ROOT / "third_party" / "basalt"
PATCHED = ROOT / "third_party" / "basalt-patched"
BASE_REV = "53aa09a656f1d754ac9bdcc9ed01a174c100c1ac"
# the control series (patches/basalt/series): third_party/basalt-patched is the pin plus these. The WILDFIRE candidate patches
# (0002-0004, series.*) touch files outside tools/convert, and `patch` prompts on /dev/tty for a file it cannot find.
PATCHES = [ROOT / "patches" / "basalt" / l.split()[0] for l in (ROOT / "patches" / "basalt" / "series").read_text().splitlines()
           if l.strip() and not l.startswith("#")]
have_basalt = (PRISTINE / "tools" / "convert" / "convert.py").exists() and (PATCHED / "tools" / "convert" / "convert.py").exists()
needs_basalt = pytest.mark.skipif(not have_basalt, reason="pinned Basalt trees not present under third_party/")


def tiny_checkpoint(tmp_path):
    sys.path.insert(0, str(PRISTINE / "tools" / "convert"))
    try:
        import test_checkpoint_qwen4moe as T  # noqa: PLC0415
    finally:
        sys.path.pop(0)
    d = tmp_path / "ck"
    d.mkdir()
    spec, _ = T.build(d)
    T.tokenizer_files(d, spec.vocab)
    return d


def fake_tree(tmp_path, body):
    t = tmp_path / "fake"
    (t / "tools" / "convert").mkdir(parents=True)
    (t / "tools" / "convert" / "convert.py").write_text(textwrap.dedent(body))
    return t


def fake_checkpoint(tmp_path):
    d = tmp_path / "fck"
    d.mkdir()
    (d / "config.json").write_text("{}")
    (d / "model-00001-of-00001.safetensors").write_bytes(b"x" * 1000)
    return d


OK_CONVERTER = """
    import sys
    out = sys.argv[sys.argv.index("--out") + 1]
    open(out, "wb").write(b"PACK" * 100)
"""


def run(tmp_path, tree, ck, out, **kw):
    return ex.convert_to_basalt(ck, out, converter_tree=tree, tools_dir=PRISTINE / "tools", name="t", run_dir=tmp_path / "run",
                                verify=False, **kw)


# ---------------------------------------------------------------------------- real converter
@needs_basalt
def test_real_converter_produces_verified_pack_with_exact_experts(tmp_path):
    ck = tiny_checkpoint(tmp_path)
    out = tmp_path / "packs" / "tiny.basalt"
    out.parent.mkdir()
    prov = ex.convert_to_basalt(ck, out, converter_tree=PATCHED, tools_dir=PRISTINE / "tools", name="tiny", run_dir=tmp_path / "run",
                                pristine_tree=PRISTINE, base_rev=BASE_REV, patch_files=PATCHES, workers=2)
    assert out.exists() and prov["returncode"] == 0
    assert prov["sha256"] == ex.sha256_file(out) and prov["bytes"] == out.stat().st_size
    assert prov["preflight"]["converter_identity"]["ok"] is True
    v = prov["verification"]
    assert v["ok"], v
    assert v["checks"]["routed_experts_preserved_bit_exact"] == "passed"
    assert not list(out.parent.glob("*.partial-*"))                       # atomic: no partial left behind
    assert json.loads((out.parent / "tiny.basalt.provenance.json").read_text())["sha256"] == prov["sha256"]
    assert pathlib.Path(prov["log"]).exists()


@needs_basalt
def test_expert_substitution_is_detected(tmp_path):
    """Flip one byte in the experts section: the bit-exact preservation check must fail (an RTN-requantized expert would)."""
    ck = tiny_checkpoint(tmp_path)
    out = tmp_path / "tiny.basalt"
    ex.convert_to_basalt(ck, out, converter_tree=PATCHED, tools_dir=PRISTINE / "tools", name="tiny", run_dir=tmp_path / "run", workers=2)
    sys.path.insert(0, str(PRISTINE / "tools"))
    from model_file import ModelFile  # noqa: PLC0415
    off = ModelFile(str(out)).sections["experts"][0] + 40            # inside a code byte of expert 0, layer 0
    with open(out, "r+b") as f:
        f.seek(off)
        b = f.read(1)
        f.seek(off)
        f.write(bytes([b[0] ^ 0x11]))
    v = ex.verify_native_artifact(out, tools_dir=PRISTINE / "tools", source_dir=ck, deep=False, ple_rows=0, out_json=tmp_path / "i.json")
    assert not v["ok"] and "routed_experts_preserved_bit_exact" in v["failed_checks"]


@needs_basalt
def test_converter_identity_detects_unpinned_edit(tmp_path):
    tree = tmp_path / "t"
    shutil.copytree(PATCHED, tree, symlinks=True, ignore=shutil.ignore_patterns(".git", "__pycache__", "build", "*.o"))
    assert ex.converter_tree_identity(tree, PRISTINE, BASE_REV, PATCHES)["ok"]
    f = tree / "tools" / "convert" / "checkpoint.py"
    f.write_text(f.read_text() + "\n# local edit\n")
    r = ex.converter_tree_identity(tree, PRISTINE, BASE_REV, PATCHES)
    assert not r["ok"] and any("checkpoint.py" in p for p in r["problems"])
    assert not ex.converter_tree_identity(PATCHED, PRISTINE, "0" * 40, PATCHES)["ok"]


# ---------------------------------------------------------------------------- adapter mechanics (fake converter)
def test_success_is_atomic_and_records_provenance(tmp_path):
    out = tmp_path / "p.basalt"
    prov = run(tmp_path, fake_tree(tmp_path, OK_CONVERTER), fake_checkpoint(tmp_path), out)
    assert out.read_bytes() == b"PACK" * 100 and prov["sha256"] == ex.sha256_file(out)
    assert not list(tmp_path.glob("*.partial-*"))
    assert json.loads((tmp_path / "p.basalt.export-journal.json").read_text())["state"] == "completed"
    assert prov["argv"][prov["argv"].index("--checkpoint") + 1].endswith("fck")


def test_failure_leaves_no_partial_and_no_final(tmp_path):
    tree = fake_tree(tmp_path, """
        import sys
        open(sys.argv[sys.argv.index("--out") + 1], "wb").write(b"half")
        sys.exit(3)
    """)
    out = tmp_path / "p.basalt"
    with pytest.raises(ex.ConversionError, match="exited 3"):
        run(tmp_path, tree, fake_checkpoint(tmp_path), out)
    assert not out.exists() and not list(tmp_path.glob("*.partial-*"))
    assert json.loads((tmp_path / "p.basalt.export-journal.json").read_text())["state"] == "failed"
    assert list((tmp_path / "run").glob("convert-*.log"))


def test_existing_artifact_is_never_overwritten(tmp_path):
    out = tmp_path / "p.basalt"
    out.write_bytes(b"precious")
    with pytest.raises(ex.ExportPreflightError, match="never overwrites"):
        run(tmp_path, fake_tree(tmp_path, OK_CONVERTER), fake_checkpoint(tmp_path), out)
    assert out.read_bytes() == b"precious"


def test_artifact_appearing_during_conversion_is_not_replaced(tmp_path):
    tree = fake_tree(tmp_path, f"""
        import sys, pathlib
        out = sys.argv[sys.argv.index("--out") + 1]
        open(out, "wb").write(b"NEW")
        pathlib.Path(out.split(".partial-")[0]).write_bytes(b"raced")
    """)
    out = tmp_path / "p.basalt"
    with pytest.raises(ex.ConversionError, match="not replaced"):
        run(tmp_path, tree, fake_checkpoint(tmp_path), out)
    assert out.read_bytes() == b"raced" and not list(tmp_path.glob("*.partial-*"))


@pytest.mark.parametrize("flag", ["--experts-mxfp8", "--mlp-nvfp4", "--requant-dense-q6k"])
def test_flags_that_alter_experts_are_refused(tmp_path, flag):
    with pytest.raises(ex.ExportPreflightError, match="forbidden"):
        run(tmp_path, fake_tree(tmp_path, OK_CONVERTER), fake_checkpoint(tmp_path), tmp_path / "p.basalt", argv_extra=[flag, "x"])


def test_preflight_reports_every_failure(tmp_path):
    with pytest.raises(ex.ExportPreflightError) as e:
        ex.preflight(tmp_path / "nockpt", tmp_path / "nodir" / "p.basalt", converter_tree=tmp_path / "notree")
    msgs = " ".join(e.value.failures)
    assert "converter" in msgs and "config.json" in msgs and "does not exist" in msgs


def test_preflight_manifest_size_and_hash(tmp_path):
    ck = fake_checkpoint(tmp_path)
    good = ex.sha256_file(ck / "model-00001-of-00001.safetensors")
    man = tmp_path / "m"
    man.write_text(f"sha256:{good} 1000 model-00001-of-00001.safetensors\n")
    tree = fake_tree(tmp_path, OK_CONVERTER)
    ex.preflight(ck, tmp_path / "p.basalt", converter_tree=tree, manifest=man, hash_sources=True)
    man.write_text(f"sha256:{'0' * 64} 1000 model-00001-of-00001.safetensors\n")
    with pytest.raises(ex.ExportPreflightError, match="SHA-256 differs"):
        ex.preflight(ck, tmp_path / "p.basalt", converter_tree=tree, manifest=man, hash_sources=True)


def test_timeout_kills_converter_and_cleans_up(tmp_path):
    tree = fake_tree(tmp_path, """
        import sys, time
        open(sys.argv[sys.argv.index("--out") + 1], "wb").write(b"part")
        time.sleep(60)
    """)
    with pytest.raises(ex.ConversionError, match="exceeded"):
        run(tmp_path, tree, fake_checkpoint(tmp_path), tmp_path / "p.basalt", timeout_s=1)
    assert not list(tmp_path.glob("*.partial-*"))


def test_recover_removes_only_the_journaled_partial(tmp_path):
    out = tmp_path / "p.basalt"
    partial = tmp_path / "p.basalt.partial-abc"
    partial.write_bytes(b"x" * 10)
    bystander = tmp_path / "other.basalt"
    bystander.write_bytes(b"keep")
    (tmp_path / "p.basalt.export-journal.json").write_text(json.dumps(
        {"run_id": "abc", "state": "running", "owner_pid": 2 ** 22 - 3, "partial": str(partial)}))
    j = ex.recover_interrupted(out)
    assert j["state"] == "recovered" and not partial.exists() and bystander.read_bytes() == b"keep"
    assert not (tmp_path / "p.basalt.export-journal.json").exists()


def test_recover_refuses_live_owner(tmp_path):
    (tmp_path / "p.basalt.export-journal.json").write_text(json.dumps(
        {"run_id": "abc", "state": "running", "owner_pid": os.getpid(), "partial": str(tmp_path / "p.basalt.partial-abc")}))
    with pytest.raises(ex.ExportPreflightError, match="running"):
        ex.recover_interrupted(tmp_path / "p.basalt")


def test_sigterm_during_conversion_cleans_up(tmp_path):
    """Run the adapter in a child process, SIGTERM it mid-conversion: partial removed, journal says interrupted."""
    tree = fake_tree(tmp_path, """
        import sys, time
        open(sys.argv[sys.argv.index("--out") + 1], "wb").write(b"part")
        time.sleep(60)
    """)
    ck = fake_checkpoint(tmp_path)
    script = tmp_path / "drv.py"
    script.write_text(textwrap.dedent(f"""
        import sys; sys.path.insert(0, {str(ROOT / 'tools')!r})
        import foxfire_env
        from foxfire_quantize import export as ex
        ex.convert_to_basalt({str(ck)!r}, {str(tmp_path / 'p.basalt')!r}, converter_tree={str(tree)!r}, tools_dir='.', name='t',
                             run_dir={str(tmp_path / 'run')!r}, verify=False)
    """))
    p = subprocess.Popen([sys.executable, str(script)], stderr=subprocess.PIPE)
    import time
    for _ in range(100):
        if list(tmp_path.glob("*.partial-*")):
            break
        time.sleep(0.1)
    p.terminate()
    p.wait(30)
    assert not list(tmp_path.glob("*.partial-*")) and not (tmp_path / "p.basalt").exists()
    assert json.loads((tmp_path / "p.basalt.export-journal.json").read_text())["state"] == "interrupted"


def test_export_bundle_without_pack_still_marks_pending(tmp_path):
    rep = ex.verify_basalt_pack(None)
    assert rep["status"] == ex.PENDING and "convert_to_basalt" in rep["reason"]
