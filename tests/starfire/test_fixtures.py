"""Fixture determinism, content hashing and the manifest shape (CPU only).

A fixture hash is the identity of a run's input: the ledger at `results/starfire/precision/` records one sha256 per
fixture, so a reader can tell whether two measured results were computed from the same numbers. These tests pin the
properties that make that identity meaningful:

  * determinism - building twice gives the same hash, so the hash identifies content and not generation order;
  * independence - each builder takes its own `np.random.default_rng(seed)`, so generating in one order or another
    cannot change any fixture's content;
  * content addressing - every array in a fixture's serialisation is replaced by {dtype, shape, sha256}, so the hash is
    over descriptors and not over the raw bytes of a 16x128x128 state matrix;
  * manifest shape - the manifest is what the ledger records, so its schema and counts are asserted here rather than
    discovered later by reading a JSON file.
"""
import json

import numpy as np
import pytest

from tools.starfire import fixtures as fx
from tools.starfire import nvfp4_decode as nv


def test_build_all_is_deterministic():
    """Two `build_all()` calls give identical hashes, and so does building the fixtures in reverse order."""
    a = fx.build_all()
    b = fx.build_all()
    assert set(a) == set(b) == set(fx.FIXTURE_SPECS)
    ha = {n: f.hash for n, f in a.items()}
    hb = {n: f.hash for n, f in b.items()}
    assert ha == hb
    # reverse construction order: a fixture must not depend on what was generated before it
    rev = {n: fx.BUILDERS[n]() for n in reversed(list(fx.BUILDERS))}
    assert {n: f.hash for n, f in rev.items()} == ha
    # and a second build of one fixture in isolation matches the batch build
    assert fx.build("gdn_steps").hash == ha["gdn_steps"]


def test_hashes_are_distinct_and_stable_across_calls():
    """Seven fixtures, seven different hashes; each hash is a 64-char lowercase sha256."""
    f = fx.build_all()
    hashes = [x.hash for x in f.values()]
    assert len(set(hashes)) == len(hashes) == 7
    for h in hashes:
        assert isinstance(h, str) and len(h) == 64
        assert h == h.lower()
        int(h, 16)                                   # valid hex
    # a hash is not recomputed differently on a second read
    assert all(x.hash == x.hash for x in f.values())


def test_every_fixture_carries_the_schema_version_and_its_seed():
    for name, spec in fx.FIXTURE_SPECS.items():
        f = fx.build(name)
        assert f.name == name
        assert f.schema == fx.SCHEMA_VERSION == "starfire-precision-1"
        assert f.seed == spec["seed"]
        assert isinstance(f.meta, dict) and f.meta


def test_array_content_is_hashed_not_inlined():
    """`_plain()` replaces every ndarray with {dtype, shape, sha256}; no raw array bytes enter the serialisation."""
    f = fx.build("gdn_steps")
    plain = f._plain()
    st = plain["state0"]
    assert st["dtype"] == "float64" and st["shape"] == [16, 128, 128]
    assert st["sha256"] == fx.sha256_of_bytes(np.ascontiguousarray(f.arrays["state0"]).tobytes())
    # `steps` is a list of dicts of ndarrays: it is passed through as-is, so its hashes are not inlined either
    assert isinstance(plain["steps"], list) and len(plain["steps"]) == 12
    # the canonical bytes of the whole fixture are small: descriptors, not a 16x128x128 matrix
    assert len(fx.canonical_bytes(f.to_json())) < 100_000


def test_sha256_of_bytes_and_of_objects_agree():
    """`sha256_of` over a structure whose leaves are arrays equals hashing the concatenated array bytes."""
    arr = np.arange(24, dtype=np.float64).reshape(3, 8)
    assert fx.sha256_of({"a": arr}) == fx.sha256_of({"a": {"dtype": "float64", "shape": [3, 8],
                                                          "sha256": fx.sha256_of_bytes(arr.tobytes())}})
    # and it is order-sensitive at the top level but not inside an array's own hash
    assert fx.sha256_of({"a": 1, "b": 2}) == fx.sha256_of({"b": 2, "a": 1})     # sort_keys=True
    assert fx.sha256_of([1, 2]) != fx.sha256_of([2, 1])


def test_canonical_bytes_rejects_what_it_cannot_encode():
    with pytest.raises(TypeError):
        fx.canonical_bytes({"bad": object()})
    # the three leaf types it does handle
    assert isinstance(fx.canonical_bytes({"x": np.zeros(2), "y": np.int64(3), "z": b"abc"}), bytes)


def test_a_non_contiguous_array_is_hashed_on_its_contiguous_form():
    """`_plain()` calls `ascontiguousarray`, so a transposed view hashes as its logical content, not its stride."""
    base = np.arange(32, dtype=np.float64).reshape(4, 8)
    view = base.T
    assert not view.flags["C_CONTIGUOUS"]
    f = fx.Fixture("t", 1, fx.SCHEMA_VERSION, {"m": view}, {})
    assert f._plain()["m"]["sha256"] == fx.sha256_of_bytes(np.ascontiguousarray(view).tobytes())


def test_every_fixture_to_json_is_json_serialisable():
    """`to_json()` must survive `json.dumps` for *every* fixture, not just the ones with flat arrays.

    Regression guard: `_plain()` descriptorises the top level only, so the NVFP4 fixtures' `bytes` blobs and the GDN
    fixture's list of per-step array dicts reached `json.dumps` unhandled and raised
    "Object of type bytes is not JSON serializable". `canon` walks the structure recursively; the hash is unaffected
    because it is computed from `_plain()`.
    """
    for name in fx.FIXTURE_SPECS:
        f = fx.build(name)
        doc = f.to_json()
        assert set(doc) == {"name", "seed", "schema", "hash", "arrays", "meta"}
        text = json.dumps(doc, indent=2, sort_keys=True)          # must not raise
        back = json.loads(text)
        assert back["hash"] == f.hash
        assert back["seed"] == f.seed and back["schema"] == fx.SCHEMA_VERSION
        assert back["name"] == name

    kv = fx.build("nvfp4_kv_rows").to_json()
    assert kv["arrays"]["values"]["shape"] == [8, 256]
    assert kv["arrays"]["values"]["dtype"] == "float64"
    # a list of blobs becomes a list of {dtype: bytes, len, sha256} descriptors - one per blob, not one for the lot
    assert isinstance(kv["arrays"]["blobs"], list) and len(kv["arrays"]["blobs"]) == 8
    assert kv["arrays"]["blobs"][0] == {"dtype": "bytes", "len": 144,
                                        "sha256": fx.sha256_of_bytes(fx.build("nvfp4_kv_rows").arrays["blobs"][0])}
    assert kv["arrays"]["blob_lens"] == [144] * 8               # 8 rows x 144 B per head row

    g = fx.build("gdn_steps").to_json()
    assert isinstance(g["arrays"]["steps"], list) and len(g["arrays"]["steps"]) == 12
    assert g["arrays"]["steps"][0]["q"]["shape"] == [16, 128]    # nested arrays are descriptorised too
    assert g["arrays"]["state0"]["shape"] == [16, 128, 128]
    assert g["meta"]["config"]["provenance"] == "DERIVED"


def test_canon_is_recursive_and_idempotent():
    """`canon` replaces every leaf type, leaves JSON natives alone, and changes nothing on a second pass."""
    arr = np.arange(6, dtype=np.float32).reshape(2, 3)
    one = fx.canon({"a": arr, "b": [b"xy", np.int64(7)], "c": {"d": 1.5}, "e": None, "f": True})
    assert one["a"] == {"dtype": "float32", "shape": [2, 3], "sha256": fx.sha256_of_bytes(arr.tobytes())}
    assert one["b"][0] == {"dtype": "bytes", "len": 2, "sha256": fx.sha256_of_bytes(b"xy")}
    assert one["b"][1] == 7 and isinstance(one["b"][1], int)     # a numpy scalar becomes a python int
    assert one["c"] == {"d": 1.5} and one["e"] is None and one["f"] is True
    assert fx.canon(one) == one                                  # idempotent
    json.dumps(one)                                              # and serialisable
    with pytest.raises(TypeError):
        fx.canon(object())


def test_fixture_manifest_shape():
    """The manifest is what the ledger records: schema, cpu_only, n_fixtures, and one sha256 per fixture."""
    m = fx.fixture_manifest()
    assert m["schema"] == "starfire-precision-1"
    assert m["cpu_only"] is True
    assert m["n_fixtures"] == 7
    assert set(m) == {"schema", "cpu_only", "n_fixtures", "fixtures"}
    assert set(m["fixtures"]) == set(fx.FIXTURE_SPECS)
    for name, row in m["fixtures"].items():
        assert set(row) == {"seed", "sha256", "arrays"}
        assert row["seed"] == fx.FIXTURE_SPECS[name]["seed"]
        assert len(row["sha256"]) == 64
        assert row["sha256"] == fx.build(name).hash
        assert row["arrays"], name
    # the manifest is JSON-serialisable as written, which is what makes it recordable
    text = json.dumps(m, indent=2, sort_keys=True)
    assert "ndarray" not in text
    # and the per-fixture array descriptors carry the shape / dtype / hash of the array content
    assert m["fixtures"]["gdn_steps"]["arrays"]["state0"]["shape"] == [16, 128, 128]
    assert m["fixtures"]["nvfp4_kv_rows"]["arrays"]["values"]["dtype"] == "float64"
    assert isinstance(m["fixtures"]["nvfp4_kv_rows"]["arrays"]["blobs"], list)
    assert len(m["fixtures"]["nvfp4_kv_rows"]["arrays"]["blobs"]) == 8


def test_the_manifest_survives_a_json_round_trip():
    m = fx.fixture_manifest()
    assert json.loads(json.dumps(m)) == m


def test_each_builder_takes_its_own_generator():
    """Fixtures never share RNG state: the same seed always yields the same first draw."""
    a = fx.rng(4301).normal(size=4)
    b = fx.rng(4301).normal(size=4)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, fx.rng(4302).normal(size=4))
    # and drawing from one generator does not perturb another
    _ = fx.rng(4301).normal(size=1000)
    assert np.array_equal(fx.rng(4301).normal(size=4), a)


def test_unknown_fixture_names_are_refused():
    with pytest.raises(KeyError):
        fx.build("no_such_fixture")
    with pytest.raises(KeyError):
        fx.build("")


# ------------------------------------------------------------------ per-fixture content facts the tests rely on
def test_nvfp4_window_rows_have_the_declared_layout_and_a_tie_on_the_grid():
    f = fx.build("nvfp4_window_rows")
    vals, blobs, lens = f.arrays["values"], f.arrays["blobs"], f.arrays["blob_lens"]
    assert vals.shape == (8, 256)
    assert len(blobs) == 8 and all(len(b) == lens[i] for i, b in enumerate(blobs))
    # 8 blocks of [scale lo, scale hi, 16 code bytes] = 8 * 18 = 144 bytes
    assert all(n == 144 for n in lens)
    # the deliberate E2M1-grid midpoints survive into the fixture, so the tie-to-even rule is exercised
    assert vals[0, 0] == 0.25 and vals[0, 16] == 0.75
    assert vals[1, 32] == 1.25 and vals[1, 48] == 3.5
    assert f.meta["rows"] == 8


def test_nvfp4_kv_rows_include_an_all_zero_group_and_a_saturating_group():
    f = fx.build("nvfp4_kv_rows")
    vals, blobs = f.arrays["values"], f.arrays["blobs"]
    assert vals.shape == (8, 256)
    assert all(len(b) == 144 for b in blobs)            # 16 groups x (8 B codes + 1 B E4M3 scale)
    assert (vals[2, :16] == 0.0).all()                  # all-zero group
    assert (vals[3, :16] == 1e4).all()                  # saturates E4M3


def test_nvfp4_tail_covers_the_group_boundaries():
    """The tail fixture pins the group plan for every length around the 16-value group boundary."""
    f = fx.build("nvfp4_tail")
    lengths = f.meta["lengths"]
    assert lengths == [1, 15, 16, 17, 31, 32, 33, 255, 256, 257]
    assert [r.shape[0] for r in f.arrays["rows"]] == lengths
    assert len(f.arrays["plans"]) == len(lengths)
    assert len(f.arrays["group_amax"]) == len(lengths)
    for n, plan in zip(lengths, f.arrays["plans"]):
        # a plan is a plain dict, so it survives JSON without a descriptor pass
        assert set(plan) == {"n", "n_groups", "tail_len", "tail_group_index", "tail_present", "policy",
                             "padded_lanes"}
        assert plan["n"] == n
        assert plan["policy"] == "right_zero_pad_to_group"
        # `padded_lanes` is the number of lanes *added* by the tail rule, not the padded length: 0 <= it < 16
        assert 0 <= plan["padded_lanes"] < 16
        assert plan["padded_lanes"] == (16 - n % 16) % 16
        assert plan["n_groups"] == (n + 15) // 16
        assert plan["tail_len"] == (n % 16 or 16)
        assert plan["tail_present"] == (n % 16 != 0)
        assert plan["tail_group_index"] == (plan["n_groups"] - 1 if plan["tail_present"] else -1)
        # the padded length is a multiple of the group, and the slices cover the row exactly once
        assert plan["n_groups"] * 16 == n + plan["padded_lanes"]
        assert sum(hi - lo for lo, hi in nv.GroupPlan(n).slices()) == n
    # the amax per group is finite and non-negative, and the tail group is reduced over its real length only - never
    # over padding that was never written
    for row, amax in zip(f.arrays["rows"], f.arrays["group_amax"]):
        assert np.isfinite(amax).all() and (amax >= 0).all()
        assert amax.size == (row.size + 15) // 16
        n = row.size
        full_groups = n // 16
        want = np.abs(row[: full_groups * 16]).reshape(full_groups, 16).max(axis=1)
        if n % 16:
            want = np.append(want, np.abs(row[full_groups * 16 :]).max())
        assert np.allclose(amax, want, rtol=0, atol=1e-15), n
    # a length that is an exact multiple has no padding at all
    assert f.arrays["plans"][2]["padded_lanes"] == 0        # n = 16
    assert f.arrays["plans"][3]["padded_lanes"] == 15       # n = 17 -> 15 lanes added


def test_nvfp4_attention_forces_an_exact_score_tie():
    f = fx.build("nvfp4_attention")
    q, k, v = f.arrays["q"], f.arrays["k"], f.arrays["v"]
    assert q.shape == (3, 256) and k.shape == (64, 256) and v.shape == (64, 256)
    assert np.array_equal(k[5], k[6])                   # bit-identical rows -> identical scores
    assert not np.array_equal(v[5], v[6])               # ...but different values, so the tie is not trivial
    scores = k @ q[0]
    assert scores[5] == scores[6]


def test_qsa_scores_have_the_declared_indexer_geometry():
    f = fx.build("qsa_scores")
    q, keys, dead, tail = f.arrays["q"], f.arrays["keys"], f.arrays["dead"], f.arrays["tail"]
    assert q.shape == (4, 128) and keys.shape == (256, 128)
    # the tail block carries IDX_BLOCK - 1 = 3 rows; `tail_live` says how many are real and the remaining lane is
    # filled with the dead key
    assert dead.shape == (128,) and tail.shape == (3, 128)
    assert f.meta["tail_live"] == 2 and f.meta["tail_live"] < tail.shape[0]
    # keys are L2-normalised, so their norms are just under 1 (the epsilon is inside the root)
    norms = np.linalg.norm(keys, axis=-1)
    assert ((norms > 0.999) & (norms <= 1.0)).all()
    assert np.isfinite(q).all() and np.isfinite(keys).all()


def test_qsa_ties_are_the_hand_built_boundary_cases():
    f = fx.build("qsa_ties")
    cases = f.arrays["cases"]
    assert set(cases) == {"tie_at_cutoff_k4", "tie_spanning_cutoff_k4", "all_equal_k4", "nonfinite_mixed_k4",
                          "all_negative_k4", "k_equals_n", "k_zero", "single"}
    assert np.array_equal(cases["tie_at_cutoff_k4"], np.array([1.0, 2.0, 3.0, 3.0, 0.5, 0.25, 0.125, 0.0]))
    assert np.array_equal(cases["all_equal_k4"], np.full(6, 0.5))
    nf = cases["nonfinite_mixed_k4"]
    assert np.isnan(nf[0]) and np.isposinf(nf[2]) and np.isneginf(nf[3])
    assert cases["k_equals_n"].size == 3 and cases["k_zero"].size == 3 and cases["single"].size == 1
    # the manifest records them as plain floats with NaN spelled out
    listed = f.meta["cases"]["nonfinite_mixed_k4"]
    assert listed[0] is None and listed[2] == float("inf")
    assert f.meta["cases"]["tie_at_cutoff_k4"] == [1.0, 2.0, 3.0, 3.0, 0.5, 0.25, 0.125, 0.0]


def test_gdn_steps_have_the_declared_geometry_and_derived_provenance():
    f = fx.build("gdn_steps")
    state0, steps = f.arrays["state0"], f.arrays["steps"]
    assert state0.shape == (16, 128, 128) and state0.dtype == np.float64
    assert (state0 == 0.0).all()                        # the recurrence starts from a zero state
    assert len(steps) == f.meta["n_steps"] == 12
    for s in steps:
        assert s["q"].shape == (16, 128) and s["k"].shape == (16, 128)
        assert s["v"].shape == (32, 128)
        assert s["alpha"].shape == (16,) and s["beta"].shape == (16,)
        assert np.isfinite(s["q"]).all() and np.isfinite(s["v"]).all()
    assert f.meta["config"]["provenance"] == "DERIVED"
    assert "DERIVED" in f.meta["provenance"]


def test_the_ledger_records_the_numpy_build_it_ran_on(tmp_path):
    """`environment()` must name the numpy that produced the numbers, not leave the field blank.

    Regression guard: the first version of this module emitted `"numpy": None` because nothing in it ever read the
    version. A ledger entry that cannot say which arithmetic produced a figure cannot be compared against a rerun.
    """
    import numpy as _np

    from tools.starfire import ledger as lg

    env = lg.environment()
    assert env["numpy"] == str(_np.__version__)
    assert env["cpu_only"] is True and env["gpu_used"] is False
    assert lg.numpy_version() == str(_np.__version__)


def test_a_result_entry_is_tied_to_the_file_it_wrote(tmp_path):
    """`write_result_ledger` records the sha256 of the document the reader is pointed at.

    Regression guard: the receipt used to carry `stdout_sha256: None`, so an entry said *what* ran and *when* but
    could not be tied to the bytes it produced. The hash now names the file the result was written to.

    The writer is path-guarded to `results/`, so this runs against a scratch directory under the real ledger tree and
    removes it afterwards: the guard is the property under test elsewhere (N8-ledger-guards), not here.
    """
    import hashlib
    import shutil

    from tools.starfire import ledger as lg

    scratch = lg.REPO_ROOT / "results" / "starfire" / "precision" / "_pytest_scratch"
    if scratch.exists():
        shutil.rmtree(scratch)
    try:
        results = {"n_checks": 1, "cpu_only": True, "gpu_used": False, "results": []}
        fx_built = fx.build_all()
        res = lg.write_result_ledger(scratch, name="probe", results=results,
                                     command="python3 -m tools.starfire.run --write",
                                     cwd=str(lg.REPO_ROOT), exit_code=0, duration_s=0.5, fixtures=fx_built)
        body = (scratch / "probe.json").read_bytes()
        assert res["entry"]["receipt"]["stdout_sha256"] == hashlib.sha256(body).hexdigest()
        assert res["entry"]["receipt"]["exit_code"] == 0
        assert res["entry"]["receipt"]["cwd"] == str(lg.REPO_ROOT)
        # the per-result document carries the same fixture hashes as the manifest
        doc = json.loads((scratch / "probe.json").read_text())
        assert doc["cpu_only"] is True and doc["gpu_used"] is False
        assert doc["fixtures"]["n"] == 7
        assert doc["fixtures"]["sha256"]["gdn_steps"] == fx.build("gdn_steps").hash
        # and the scratch ledger it appended to is readable and schema-correct
        assert lg.read(scratch / "ledger.json")["schema"] == lg.SCHEMA
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
        assert not scratch.exists(), "the scratch directory must not survive the test"


def test_write_fixtures_lays_down_npy_files_and_a_manifest(tmp_path):
    """`write_fixtures` writes one directory per fixture plus `manifest.json`, and never crashes on a ragged list.

    Regression guard: the previous version called `np.stack` on every list-of-arrays, which raised
    "all input arrays must have the same shape" for `nvfp4_tail["rows"]` (lengths 1, 15, 16, ... 257) and for
    `gdn_steps["steps"]` (a list of *dicts*). Those two now go to `meta.json` through `canon` instead.
    """
    out = tmp_path / "fx"
    m = fx.write_fixtures(out)                      # must not raise
    base = fx.fixture_manifest()
    for key in ("schema", "cpu_only", "n_fixtures", "fixtures"):
        assert m[key] == base[key]
    assert (out / "manifest.json").exists()
    assert json.loads((out / "manifest.json").read_text())["n_fixtures"] == 7
    written = m["written"]
    assert set(written) == set(fx.FIXTURE_SPECS)
    for name in fx.FIXTURE_SPECS:
        d = out / name
        assert d.is_dir()
        assert (d / "meta.json").exists()
        assert json.loads((d / "meta.json").read_text())["hash"] == m["fixtures"][name]["sha256"]
        # every file the manifest claims exists, and every file on disk is claimed
        assert sorted(p.name for p in d.iterdir()) == written[name]
    # the array files are real .npy files that reload to the same content
    reloaded = np.load(out / "gdn_steps" / "state0.npy")
    assert np.array_equal(reloaded, fx.build("gdn_steps").arrays["state0"])
    kv = np.load(out / "nvfp4_kv_rows" / "blobs.npy")
    assert kv.dtype == np.uint8 and kv.size == 8 * 144
    # the ragged rows are NOT stacked; they live in meta.json as descriptors
    assert not (out / "nvfp4_tail" / "rows.npy").exists()
    assert "rows" not in written["nvfp4_tail"], "a ragged list must not be written as a stacked .npy"
    tail_meta = json.loads((out / "nvfp4_tail" / "meta.json").read_text())
    assert [r["shape"] for r in tail_meta["arrays"]["rows"]] == [[n] for n in fx.FIXTURE_SPECS["nvfp4_tail"]["lengths"]]
    # the GDN steps are a list of dicts, also recorded rather than stacked
    assert not (out / "gdn_steps" / "steps.npy").exists()
    gmeta = json.loads((out / "gdn_steps" / "meta.json").read_text())
    assert len(gmeta["arrays"]["steps"]) == 12
    assert gmeta["arrays"]["steps"][0]["v"]["shape"] == [32, 128]
