"""Hypothesis property tests for the invariants IGNITION calls out: authorization, pinning, ledger integrity, resume, export integrity.

Each property states a rule that must hold for every input of its kind, not an example.
"""
import json
import pathlib
import tempfile

import numpy as np
import pytest
from hypothesis import HealthCheck, assume, given, settings, strategies as st

from foxfire_quantize import export as ex
from foxfire_quantize import ledger, lockfiles, pins
from foxfire_quantize import recipe_runner as rr

SLOW = settings(max_examples=40, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture, HealthCheck.too_slow])
names = st.text(alphabet="abcdefghijklmnopqrstuvwxyz-", min_size=1, max_size=12)
hex40 = st.text(alphabet="0123456789abcdef", min_size=40, max_size=40)


# ------------------------------------------------------------------ authorization
@SLOW
@given(st.lists(st.tuples(st.sampled_from(["authorize", "attempt"]), st.sampled_from(["A", "B"]), st.sampled_from(["p1", "p2"])), max_size=25))
def test_scoped_authorization_model(ops):
    """Reference model: an attempt for (experiment, plan) passes iff an earlier authorization for exactly that pair is unused;
    a pass uses it up. The ledger-backed implementation must agree with the model on every sequence."""
    with tempfile.TemporaryDirectory() as td:
        path = pathlib.Path(td) / "l.md"
        unused: dict[tuple, int] = {}
        for op, exp, plan in ops:
            key = (exp, plan)
            if op == "authorize":
                ledger.record_authorization(f"gpu:{exp}", "t", ledger_path=path, experiment_id=exp, plan_sha256=plan)
                unused[key] = unused.get(key, 0) + 1
            else:
                try:
                    entry = ledger.require_scoped_authorization(f"gpu:{exp}", exp, plan, path)
                except ledger.AuthorizationRequiredError:
                    assert unused.get(key, 0) == 0
                else:
                    assert unused.get(key, 0) > 0
                    ledger.consume_authorization(entry, path)
                    unused[key] -= 1


@SLOW
@given(names, names)
def test_step_wide_authorization_never_satisfies_the_scoped_check(step, exp):
    with tempfile.TemporaryDirectory() as td:
        path = pathlib.Path(td) / "l.md"
        ledger.record_authorization(step, "t", ledger_path=path)
        with pytest.raises(ledger.AuthorizationRequiredError):
            ledger.require_scoped_authorization(step, exp, "h", path)


# ------------------------------------------------------------------ pinning
@SLOW
@given(st.lists(st.tuples(names, hex40), min_size=1, max_size=15))
def test_append_pin_never_creates_duplicate_active_names(rows):
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "PINS.md"
        p.write_text("# Pins\n| Input | Identifier | Status |\n|---|---|---|\n| seed/input | `" + "a" * 40 + "` | baseline |\n\n## Observed\n| x | y |\n|---|---|\n")
        for n, sha in rows:
            pins.append_pin(n, sha, "test", pins_path=p)
        assert pins.duplicate_active_pins(p) == []
        first = {}
        for n, sha in rows:
            first.setdefault(n, sha)
        for n, sha in first.items():
            if n != "seed/input":
                assert pins.read_pinned_sha(n, p) == sha          # the first identifier recorded wins and is never replaced


@SLOW
@given(hex40, st.integers(min_value=7, max_value=40), hex40)
def test_verify_pin_accepts_exactly_matching_prefixes(sha, k, other):
    pins.verify_pin("n", sha, sha[:k])
    if not (other.startswith(sha[:k]) or sha.startswith(other[:k])):
        with pytest.raises(pins.PinMismatchError):
            pins.verify_pin("n", sha, other[:k])


@SLOW
@given(st.text(alphabet="0123456789abcdefg", min_size=1, max_size=45).filter(lambda s: not (len(s) == 40 and set(s) <= set("0123456789abcdef"))))
def test_lock_files_reject_any_rev_that_is_not_a_40_hex_commit(rev):
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "t.lock"
        p.write_text(f"[profile]\nname=t\n\n[component.x]\nkind=git\nrepo=r\nrev={rev}\nstatus=pinned\n")
        assert any("immutable" in d for d in lockfiles.check_lock(p, local=False))


def test_every_profile_lock_resolves_and_has_only_immutable_ids():
    for name in lockfiles.PROFILES:
        assert lockfiles.check_lock(lockfiles.PINS / f"{name}.lock", local=True) == []
        _, comps = lockfiles.parse_lock(lockfiles.PINS / f"{name}.lock")
        for c in comps.values():
            if "rev" in c:
                assert lockfiles.HEX40.match(c["rev"])


def test_profiles_are_independent():
    locks = {n: lockfiles.parse_lock(lockfiles.PINS / f"{n}.lock") for n in lockfiles.PROFILES}
    assert lockfiles.check_independence(locks) == []


def test_duplicate_keys_in_a_lock_file_are_an_error(tmp_path):
    p = tmp_path / "t.lock"
    p.write_text("[profile]\nname=t\nname=u\n")
    assert lockfiles.check_lock(p, local=False)


def test_pins_md_has_no_duplicate_active_names():
    assert pins.duplicate_active_pins() == []


# ------------------------------------------------------------------ ledger integrity
entry_text = st.text(alphabet="abc xyz-_/", max_size=20)


@SLOW
@given(st.lists(st.tuples(st.sampled_from(["run", "auth"]), entry_text, st.floats(min_value=0, max_value=1e6, allow_nan=False)), min_size=1, max_size=12))
def test_ledger_is_append_only_and_round_trips(ops):
    with tempfile.TemporaryDirectory() as td:
        path = pathlib.Path(td) / "l.md"
        prev, written = b"", []
        for kind, text, num in ops:
            if kind == "run":
                written.append(ledger.append_run(text or "x", {"a": text}, {"rev": "r"}, {"o": num}, num, "ok", ledger_path=path))
            else:
                written.append(ledger.record_authorization(text or "s", "me", note=text, ledger_path=path))
            now = path.read_bytes()
            assert now.startswith(prev) and len(now) > len(prev)       # earlier bytes are never rewritten
            prev = now
        back = ledger.read_entries(path)
        assert back == json.loads(json.dumps(written))


@SLOW
@given(st.text(alphabet="abc/._-", min_size=1, max_size=15))
def test_ledger_refuses_any_path_inside_the_inkling_repository(rel):
    rel = rel.lstrip("/") or "x"
    # a relative path that climbs out of the repository ("..") no longer names a path inside it: the guard is right to allow it
    assume(not any(part == ".." for part in rel.split("/")) and (pathlib.PurePosixPath(rel).parts or ("x",))[0] != "..")
    root = ledger.INKLING_REPO_PATH
    with pytest.raises(ledger.ForbiddenPathError):
        ledger.guard_write_path(root / rel)
    with pytest.raises(ledger.ForbiddenPathError):
        ledger.guard_write_path(pathlib.Path("/tmp") / ledger.INKLING_REPO_NAME / rel)


# ------------------------------------------------------------------ resume
@SLOW
@given(st.integers(min_value=0, max_value=2))
def test_resume_after_interruption_equals_an_uninterrupted_run(stop_after):
    src = rr.make_synthetic_qwen4(num_layers=3)
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        source = rr.write_source(td / "src.npz", src)

        class Stop(Exception):
            pass

        def interrupt(layer):
            if layer == stop_after:
                raise Stop

        cfg = rr.RunConfig(recipe="rtn_control", source=source, work_dir=td / "w1", ledger_path=td / "l.md")
        with pytest.raises(Stop):
            rr.run(cfg, on_layer_done=interrupt)
        resumed = rr.run(rr.RunConfig(recipe="rtn_control", source=source, work_dir=td / "w1", staging="cpu", ledger_path=td / "l.md"))
        clean = rr.run(rr.RunConfig(recipe="rtn_control", source=source, work_dir=td / "w2", staging="cpu", ledger_path=td / "l.md"))
        assert resumed.skipped_layers == list(range(stop_after + 1))
        for layer in clean.layers:
            assert rr.tensor_map_digest(resumed.layers[layer]) == rr.tensor_map_digest(clean.layers[layer])


# ------------------------------------------------------------------ export integrity
arrays = st.integers(min_value=1, max_value=6).flatmap(lambda r: st.integers(min_value=1, max_value=6).map(lambda c: (r, c)))


@SLOW
@given(arrays, st.sampled_from(["float32", "float16", "int32", "uint8", "int8"]), st.integers(min_value=0, max_value=2 ** 31))
def test_safetensors_round_trip_is_bit_exact(shape, dtype, seed):
    rng = np.random.default_rng(seed)
    a = (rng.standard_normal(shape) * 50).astype(dtype) if dtype.startswith(("float",)) else rng.integers(-100, 100, shape).astype(dtype)
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td) / "t.safetensors"
        ex.write_safetensors(p, {"x": a})
        b = ex.read_safetensors(p)["x"]
        assert b.dtype == a.dtype and b.shape == a.shape and b.tobytes() == a.tobytes()


@SLOW
@given(st.integers(min_value=0, max_value=10 ** 6), st.integers(min_value=0, max_value=255))
def test_any_single_byte_corruption_of_a_bundle_file_invalidates_it(pos_seed, xor):
    src = rr.make_synthetic_qwen4(num_layers=1)
    from foxfire_quantize.manifest import PrecisionManifest, TensorGroupSpec, group_of
    import re
    tensors = {k: v for k, v in src.items() if v.dtype.name in ex._DTYPE_TO_ST}
    groups = sorted({group_of(re.sub(r"_scale(_2)?$", "", n)) for n in tensors})
    man = PrecisionManifest(policy="P", parent=None, groups=tuple(TensorGroupSpec(g, "passthrough") for g in groups))
    with tempfile.TemporaryDirectory() as td:
        d = pathlib.Path(td) / "b"
        ex.export_bundle(tensors, man, d, revisions={"s": "r"})
        target = d / ex.SAFETENSORS_NAME
        raw = bytearray(target.read_bytes())
        i = pos_seed % len(raw)
        flip = (xor % 255) + 1                                     # a nonzero xor: the byte really changes
        raw[i] ^= flip
        target.write_bytes(bytes(raw))
        b = ex.verify_bundle(d)
        assert b["status"] == "invalid" and b["promotable"] is False


@SLOW
@given(st.integers(min_value=0, max_value=5), st.booleans())
def test_native_conversion_is_atomic_for_every_outcome(rc, produce_output):
    """Whatever the converter does, the final path holds a complete artifact or does not exist, and no partial survives."""
    import textwrap
    with tempfile.TemporaryDirectory() as td:
        td = pathlib.Path(td)
        tree = td / "t"
        (tree / "tools" / "convert").mkdir(parents=True)
        (tree / "tools" / "convert" / "convert.py").write_text(textwrap.dedent(f"""
            import sys
            if {produce_output!r}:
                open(sys.argv[sys.argv.index("--out") + 1], "wb").write(b"PACK" * 10)
            sys.exit({rc})
        """))
        ck = td / "ck"
        ck.mkdir()
        (ck / "config.json").write_text("{}")
        (ck / "model-00001-of-00001.safetensors").write_bytes(b"x" * 100)
        out = td / "p.basalt"
        try:
            ex.convert_to_basalt(ck, out, converter_tree=tree, tools_dir=".", name="t", run_dir=td / "run", verify=False)
            ok = True
        except ex.ConversionError:
            ok = False
        assert ok == (rc == 0 and produce_output)
        assert out.exists() == ok
        assert not list(td.glob("*.partial-*"))
        if ok:
            assert out.read_bytes() == b"PACK" * 10
