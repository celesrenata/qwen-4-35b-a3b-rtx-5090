"""Shared fixtures for the STARFIRE precision tests (CPU only).

`tests/conftest.py` already puts `tools/` on `sys.path` and imports `foxfire_env`, so `tools.starfire` is importable
here. The fixture builders are memoised per session because the battery runs them repeatedly and they are deterministic:
`tools/starfire/fixtures.py` gives every builder its own `np.random.default_rng(seed)`, so a cached result is
bit-identical to a fresh one. `test_fixtures_are_deterministic` asserts exactly that.
"""
import functools
import pathlib
import sys

import numpy as np
import pytest

# `tools/` sits at the repository root and `tools.starfire` is a plain package, so the repository root (not
# tools/) must be on sys.path for `from tools.starfire import fixtures` to resolve. tests/conftest.py puts
# tools/ itself on the path; this conftest adds the root so the package import works under any invocation
# (bare `pytest`, `python -m pytest` from a different cwd, or pytest's rootdir-relative import modes).
_ROOT = pathlib.Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from tools.starfire import fixtures as fx  # noqa: E402


@pytest.fixture(scope="session")
def fixtures() -> dict:
    """Every fixture, built once per session."""
    return fx.build_all()


@pytest.fixture(scope="session")
def F(fixtures) -> dict:
    """The same mapping under the short name the checks use."""
    return fixtures


@pytest.fixture
def nvfp4(F) -> dict:
    return F["nvfp4_window_rows"].arrays


@pytest.fixture
def kv(F) -> dict:
    return F["nvfp4_kv_rows"].arrays


@pytest.fixture
def attn(F) -> dict:
    return F["nvfp4_attention"].arrays


@pytest.fixture
def qsa(F) -> dict:
    return F["qsa_scores"].arrays


@pytest.fixture
def gdn(F) -> dict:
    return F["gdn_steps"].arrays


@pytest.fixture
def cases(F) -> dict:
    """The hand-built QSA tie / non-finite boundary vectors, keyed by case name."""
    return F["qsa_ties"].arrays["cases"]


@pytest.fixture
def hashes() -> dict:
    """name -> sha256 for every fixture, so a test can pin the content it depends on."""
    return {name: f.hash for name, f in fx.build_all().items()}
