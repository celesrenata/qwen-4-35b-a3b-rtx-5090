"""Deterministic fixture generator for the STARFIRE harness, with sha256 content hashes.

Every fixture is produced from a named integer seed and a named schema version, so a fixture hash identifies the exact
array content and the exact generator that made it. The house style for this is `hashlib.sha256` over the fixture's
canonical bytes (as `tests/wildfire/test_spec_workloads.py` asserts over its fixtures).

Nothing here reads a checkpoint or a GPU. Fixtures are synthetic, generated in float64 and then narrowed to the dtype
under test, which is what makes the differential comparison meaningful: the same numbers, two precisions.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import gdn_state, nvfp4_decode, qsa_topk

SCHEMA_VERSION = "starfire-precision-1"

FIXTURE_SPECS: dict[str, dict] = {
    "nvfp4_window_rows": {
        "seed": 4301, "rows": 8, "head_dim": nvfp4_decode.HEAD_DIM,
        "what": "decode-window rows packed in the 8-block [scale lo, scale hi, 16 code bytes] layout",
    },
    "nvfp4_kv_rows": {
        "seed": 4302, "rows": 8, "head_dim": nvfp4_decode.HEAD_DIM,
        "what": "engine KV head rows packed as 16 groups of (8 B codes + 1 B E4M3 scale), 144 B per row",
    },
    "nvfp4_tail": {
        "seed": 4303, "lengths": [1, 15, 16, 17, 31, 32, 33, 255, 256, 257],
        "what": "group-boundary and tail cases for a row whose length is not a multiple of the 16-value group",
    },
    "nvfp4_attention": {
        "seed": 4304, "n_q": 3, "n_k": 64, "head_dim": nvfp4_decode.HEAD_DIM,
        "what": "q/K/V for the decode-attention arithmetic model, including a near-tie score pair",
    },
    "qsa_scores": {
        "seed": 4305, "n_keys": 256, "idx_dim": qsa_topk.IDX_DIM, "idx_heads": qsa_topk.IDX_HEADS,
        "what": "indexer query heads and pooled keys, plus the dead key and a partially filled tail block",
    },
    "qsa_ties": {
        "seed": 4306, "n_keys": 64,
        "what": "hand-built score vectors with exact ties at and around the cutoff, and non-finite entries",
    },
    "gdn_steps": {
        "seed": 4307, "n_steps": 12, "k_heads": gdn_state.SSM_K_HEADS, "v_heads": gdn_state.SSM_V_HEADS,
        "state_dim": gdn_state.SSM_STATE,
        "what": "per-step q/k/v and the two gate projections for the GDN recurrence, plus the initial state",
    },
}


def _default(o):
    """Canonical encoding of the few non-JSON leaves a fixture can hold (ndarray, numpy scalar, bytes)."""
    if isinstance(o, np.ndarray):
        return {"dtype": str(o.dtype), "shape": list(o.shape), "sha256": sha256_of_bytes(o.tobytes())}
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, (bytes, bytearray)):
        return {"sha256": sha256_of_bytes(bytes(o))}
    raise TypeError(f"not canonically encodable: {type(o).__name__}")


def canonical_bytes(obj) -> bytes:
    """Canonical, hash-stable serialisation: sorted keys, no whitespace, UTF-8.

    Arrays are hashed, never inlined, so a fixture hash is over content descriptors and not over raw bytes of a 128x128
    state matrix. That keeps `fixtures.json` small (a hash, not a matrix) while still identifying the content exactly.
    """
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True, default=_default).encode("utf-8")


def sha256_of(obj) -> str:
    return hashlib.sha256(canonical_bytes(obj)).hexdigest()


def sha256_of_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def canon(o):
    """Recursively replace every non-JSON leaf with its canonical descriptor.

    `_default` alone is not enough. `json.dumps` only calls `default` for an object it cannot serialise *at the point
    it encodes that value*, and a `list` of `bytes` is walked as a list: each `bytes` element is then handed to the
    encoder unhandled, giving "Object of type bytes is not JSON serializable". A `dict` of lists of ndarrays (the GDN
    `steps`) leaks the same way. Applying the leaf encoding here, recursively, is what makes `to_json()` and
    `fixture_manifest()` genuinely serialisable rather than merely hashable.

    This does not change any fixture's hash: `Fixture.hash` is computed from `_plain()`, which is untouched.
    """
    if isinstance(o, np.ndarray):
        return {"dtype": str(o.dtype), "shape": list(o.shape), "sha256": sha256_of_bytes(o.tobytes())}
    if isinstance(o, (bytes, bytearray)):
        return {"dtype": "bytes", "len": len(o), "sha256": sha256_of_bytes(bytes(o))}
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, dict):
        return {str(k): canon(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [canon(v) for v in o]
    if isinstance(o, (str, int, float, bool)) or o is None:
        return o
    raise TypeError(f"not canonically encodable: {type(o).__name__}")


def rng(seed: int) -> np.random.Generator:
    """A fresh Generator per fixture: fixtures never share state, so order of generation cannot change content."""
    return np.random.default_rng(int(seed))


@dataclass(frozen=True)
class Fixture:
    name: str
    seed: int
    schema: str
    arrays: dict
    meta: dict

    @property
    def hash(self) -> str:
        return sha256_of({"name": self.name, "seed": self.seed, "schema": self.schema, "arrays": self._plain(),
                          "meta": self.meta})

    def _plain(self) -> dict:
        out = {}
        for k, v in self.arrays.items():
            if isinstance(v, np.ndarray):
                out[k] = {"dtype": str(v.dtype), "shape": list(v.shape),
                          "sha256": sha256_of_bytes(np.ascontiguousarray(v).tobytes())}
            elif isinstance(v, (bytes, bytearray)):
                out[k] = {"dtype": "bytes", "len": len(v), "sha256": sha256_of_bytes(bytes(v))}
            else:
                out[k] = v
        return out

    def to_json(self) -> dict:
        """The fixture as a JSON-ready document.

        This must actually be JSON-serialisable: `ledger.write_fixture_ledger` and `fixtures.write_fixtures` both write
        it, and `_plain()` descriptorises only the *top* level, so the NVFP4 fixtures' `bytes` blobs and the GDN
        fixture's list of per-step array dicts reached `json.dumps` unhandled. `canon` applies the same leaf encoding
        recursively. The hash comes from `_plain()`, so this changes the document and not the fixture's identity.
        """
        return {"name": self.name, "seed": self.seed, "schema": self.schema, "hash": self.hash,
                "arrays": canon(self.arrays), "meta": canon(self.meta)}


# ------------------------------------------------------------------ NVFP4
def nvfp4_window_rows(seed: int = FIXTURE_SPECS["nvfp4_window_rows"]["seed"], rows: int | None = None) -> Fixture:
    spec = FIXTURE_SPECS["nvfp4_window_rows"]
    rows = int(rows or spec["rows"])
    r = rng(spec["seed"] if seed is None else seed)
    vals = r.normal(0.0, 1.0, size=(rows, nvfp4_decode.HEAD_DIM))
    # a few exact ties on the E2M1 grid midpoints, so the tie-to-even rule is exercised, not just averages
    vals[0, 0] = 0.25
    vals[0, 16] = 0.75
    vals[1, 32] = 1.25
    vals[1, 48] = 3.5
    blobs = [nvfp4_decode.pack_window_row(v) for v in vals]
    return Fixture("nvfp4_window_rows", spec["seed"], SCHEMA_VERSION,
                   {"values": vals, "blobs": blobs, "blob_lens": [len(b) for b in blobs]},
                   {"layout": "8 blocks of [E4M3 scale lo, E4M3 scale hi, 16 code bytes]; byte j = dim j low nibble, "
                              "dim 16+j high nibble", "source": "docs/NVFP4_REFERENCE_FORMAT.md", "rows": rows})


def nvfp4_kv_rows(seed: int = FIXTURE_SPECS["nvfp4_kv_rows"]["seed"], rows: int | None = None) -> Fixture:
    spec = FIXTURE_SPECS["nvfp4_kv_rows"]
    rows = int(rows or spec["rows"])
    r = rng(spec["seed"] if seed is None else seed)
    vals = r.normal(0.0, 0.5, size=(rows, nvfp4_decode.HEAD_DIM))
    vals[2, :16] = 0.0                       # an all-zero group: scale 1.0, codes all zero
    vals[3, :16] = 1e4                       # a group that saturates E4M3
    blobs = [nvfp4_decode.pack_kv_row(v) for v in vals]
    return Fixture("nvfp4_kv_rows", spec["seed"], SCHEMA_VERSION,
                   {"values": vals, "blobs": blobs, "blob_lens": [len(b) for b in blobs]},
                   {"layout": "16 groups of (8 B codes + 1 B E4M3 scale) = 144 B per head row; no second-level scale",
                    "source": "tools/quantize/kv_alloc.py _CELL['nvfp4']; docs/KV_ALLOCATION_MODEL.md", "rows": rows})


def nvfp4_tail(seed: int = FIXTURE_SPECS["nvfp4_tail"]["seed"]) -> Fixture:
    spec = FIXTURE_SPECS["nvfp4_tail"]
    lengths = list(spec["lengths"])
    r = rng(spec["seed"] if seed is None else seed)
    plans = [nvfp4_decode.tail_rule(n) for n in lengths]
    rows = [r.normal(0.0, 1.0, size=n) for n in lengths]
    amaxes = [nvfp4_decode.group_amax(row) for row in rows]
    return Fixture("nvfp4_tail", spec["seed"], SCHEMA_VERSION,
                   {"rows": rows, "plans": plans, "group_amax": amaxes},
                   {"lengths": lengths, "policy": "right_zero_pad_to_group",
                    "source": "docs/NVFP4_REFERENCE_FORMAT.md (zero-padded on the right)"})


def nvfp4_attention(seed: int = FIXTURE_SPECS["nvfp4_attention"]["seed"]) -> Fixture:
    spec = FIXTURE_SPECS["nvfp4_attention"]
    r = rng(spec["seed"] if seed is None else seed)
    q = r.normal(0.0, 1.0, size=(spec["n_q"], spec["head_dim"]))
    k = r.normal(0.0, 1.0, size=(spec["n_k"], spec["head_dim"]))
    v = r.normal(0.0, 1.0, size=(spec["n_k"], spec["head_dim"]))
    # force an exact score tie: copy row 5 of k onto row 6, so q.k is bit-identical for those two
    k[6] = k[5]
    return Fixture("nvfp4_attention", spec["seed"], SCHEMA_VERSION,
                   {"q": q, "k": k, "v": v},
                   {"n_q": spec["n_q"], "n_k": spec["n_k"], "head_dim": spec["head_dim"],
                    "note": "k[6] == k[5] bit for bit, so the two scores are an exact tie"})


# ------------------------------------------------------------------ QSA
def qsa_scores(seed: int = FIXTURE_SPECS["qsa_scores"]["seed"]) -> Fixture:
    spec = FIXTURE_SPECS["qsa_scores"]
    r = rng(spec["seed"] if seed is None else seed)
    q = r.normal(0.0, 1.0, size=(spec["idx_heads"], spec["idx_dim"]))
    keys = gdn_state.l2_normalize(r.normal(0.0, 1.0, size=(spec["n_keys"], spec["idx_dim"])))
    dead = gdn_state.l2_normalize(r.normal(0.0, 1.0, size=(1, qsa_topk.IDX_DIM)))[0]
    tail = gdn_state.l2_normalize(r.normal(0.0, 1.0, size=(qsa_topk.IDX_BLOCK - 1, qsa_topk.IDX_DIM)))
    return Fixture("qsa_scores", spec["seed"], SCHEMA_VERSION,
                   {"q": q, "keys": keys, "dead": dead, "tail": tail},
                   {"n_keys": spec["n_keys"], "idx_dim": spec["idx_dim"], "idx_heads": spec["idx_heads"],
                    "tail_live": qsa_topk.IDX_BLOCK - 2,
                    "source": "docs/IDX_MTP_WORKSTREAMS.md (score = sum over 4 heads of relu(q_h . k))"})


def qsa_ties(seed: int = FIXTURE_SPECS["qsa_ties"]["seed"]) -> Fixture:
    """Hand-built score vectors. These are not random: each case is a named boundary condition."""
    spec = FIXTURE_SPECS["qsa_ties"]
    cases: dict[str, np.ndarray] = {}
    # 1. an exact tie exactly at the cutoff, k = 4 of 8: ranks 3 and 4 are equal, so the cutoff is a tie
    s = np.array([1.0, 2.0, 3.0, 3.0, 0.5, 0.25, 0.125, 0.0])
    cases["tie_at_cutoff_k4"] = s
    # 2. a tie spanning the cutoff at k = 4: three equal values straddle the cut (ranks 2, 3 and 4 all equal 1.0)
    cases["tie_spanning_cutoff_k4"] = np.array([5.0, 1.0, 1.0, 1.0, 0.0, 0.0])
    # 3. all equal (every candidate ties); k = 4 of 6
    cases["all_equal_k4"] = np.full(6, 0.5)
    # 4. non-finite: +inf ranks first, NaN last, -inf last; k = 4
    cases["nonfinite_mixed_k4"] = np.array([np.nan, 1.0, np.inf, -np.inf, 2.0, 0.0, 0.5])
    # 5. negative scores only (relu has already been applied upstream, but the selection must not assume positivity)
    cases["all_negative_k4"] = np.array([-1.0, -2.0, -0.5, -3.0, -0.25, -4.0])
    # 6. k equal to n (the whole set is selected; the tie rule must not matter)
    cases["k_equals_n"] = np.array([3.0, 3.0, 3.0])
    # 7. k = 0 (empty selection)
    cases["k_zero"] = np.array([1.0, 2.0, 3.0])
    # 8. a single candidate
    cases["single"] = np.array([7.0])
    return Fixture("qsa_ties", spec["seed"], SCHEMA_VERSION, {"cases": cases},
                   {"cases": {k: [None if np.isnan(v) else float(v) for v in arr] for k, arr in cases.items()},
                     "note": "hand-built boundary cases, not random; the seed only pins the schema. Every k except "
                             "the k_equals_n / k_zero / single cases is a multiple of idx_block, as idx_top_k must be"})


# ------------------------------------------------------------------ GDN
def gdn_steps(seed: int = FIXTURE_SPECS["gdn_steps"]["seed"]) -> Fixture:
    spec = FIXTURE_SPECS["gdn_steps"]
    r = rng(spec["seed"] if seed is None else seed)
    n, kh, vh, d = spec["n_steps"], spec["k_heads"], spec["v_heads"], spec["state_dim"]
    cfg = gdn_state.GdnConfig(k_heads=kh, v_heads=vh, state_dim=d)
    state0 = np.zeros((kh, d, d), np.float64)
    steps = []
    for t in range(n):
        q = gdn_state.l2_normalize(r.normal(0.0, 1.0, size=(kh, d)))
        k = gdn_state.l2_normalize(r.normal(0.0, 1.0, size=(kh, d)))
        v = r.normal(0.0, 1.0, size=(vh, d))
        a = r.normal(0.0, 1.0, size=(kh,))
        b = r.normal(0.0, 1.0, size=(kh,))
        alpha, beta = gdn_state.decode_gates(a, b, cfg)
        steps.append({"q": q, "k": k, "v": v, "alpha": alpha, "beta": beta})
    return Fixture("gdn_steps", spec["seed"], SCHEMA_VERSION, {"state0": state0, "steps": steps},
                   {"n_steps": n, "k_heads": kh, "v_heads": vh, "state_dim": d, "config": cfg.as_dict(),
                    "provenance": "DERIVED - see tools/starfire/gdn_state.py module docstring for what the repository "
                                  "does and does not specify"})


BUILDERS = {
    "nvfp4_window_rows": nvfp4_window_rows,
    "nvfp4_kv_rows": nvfp4_kv_rows,
    "nvfp4_tail": nvfp4_tail,
    "nvfp4_attention": nvfp4_attention,
    "qsa_scores": qsa_scores,
    "qsa_ties": qsa_ties,
    "gdn_steps": gdn_steps,
}


def build(name: str, **kw) -> Fixture:
    if name not in BUILDERS:
        raise KeyError(f"unknown fixture {name!r}; known: {sorted(BUILDERS)}")
    return BUILDERS[name](**kw)


def build_all() -> dict[str, Fixture]:
    return {name: BUILDERS[name]() for name in BUILDERS}


def fixture_manifest(fixtures: dict[str, Fixture] | None = None) -> dict:
    """The manifest: one row per fixture with its hash. This is what the ledger records.

    Every value is JSON-ready. The previous form pulled `v.get("sha256")` out of the entries `_plain()` had already
    descriptorised and passed everything else through untouched, which leaked the NVFP4 fixtures' raw `bytes` blobs and
    the GDN fixture's list of per-step array dicts into a document `write_fixture_ledger` writes with `json.dumps`.
    `canon` fixes that; the per-fixture hash is unchanged because it comes from `_plain()`.
    """
    fixtures = fixtures or build_all()
    return {
        "schema": SCHEMA_VERSION,
        "cpu_only": True,
        "n_fixtures": len(fixtures),
        "fixtures": {name: {"seed": f.seed, "sha256": f.hash, "arrays": canon(f.arrays)}
                     for name, f in sorted(fixtures.items())},
    }


def write_fixtures(out_dir: Path) -> dict:
    """Write every fixture's arrays as .npy plus the manifest as JSON. Returns the manifest.

    Two rules this follows that the previous version did not:

    * a list of arrays is stacked only when the shapes agree. `gdn_steps["steps"]` is a list of *dicts* of arrays, and
      `nvfp4_tail["rows"]` is a list of arrays of *different* lengths (1, 15, 16, ..., 257), so `np.stack` on either
      raises "all input arrays must have the same shape". Ragged and structured lists go to JSON instead, through
      `canon`, which is the same representation the manifest uses.
    * every document written is JSON-serialisable, which is what `canon` guarantees.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fixtures = build_all()
    written: dict[str, list[str]] = {}
    for name, f in fixtures.items():
        d = out_dir / name
        d.mkdir(parents=True, exist_ok=True)
        files = []
        for key, val in f.arrays.items():
            if isinstance(val, np.ndarray):
                np.save(d / f"{key}.npy", val)
                files.append(f"{key}.npy")
            elif isinstance(val, list) and val and isinstance(val[0], (bytes, bytearray)):
                # a list of equal-length blobs becomes one flat uint8 array
                np.save(d / f"{key}.npy", np.frombuffer(b"".join(bytes(x) for x in val), np.uint8))
                files.append(f"{key}.npy")
            elif isinstance(val, list) and val and isinstance(val[0], np.ndarray) \
                    and len({np.asarray(x).shape for x in val}) == 1:
                np.save(d / f"{key}.npy", np.stack([np.asarray(x) for x in val]))
                files.append(f"{key}.npy")
            # anything else (a list of dicts, or ragged arrays) is recorded in meta.json by `canon`, not as .npy
        meta_path = d / "meta.json"
        meta_path.write_text(json.dumps(f.to_json(), indent=2, sort_keys=True) + "\n", encoding="utf-8")
        written[name] = sorted(files + ["meta.json"])
    manifest = fixture_manifest(fixtures)
    manifest["written"] = written
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest
