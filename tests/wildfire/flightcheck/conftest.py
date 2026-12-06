import sys
import pathlib

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import plan_runner as pr  # noqa: E402


@pytest.fixture
def sandbox(tmp_path):
    """An isolated sandbox (temporary directory, loopback port, synthetic GPU). Scoped teardown kills only processes that name this sandbox, and fails the test if the
    stub touched a production shim."""
    sb = pr.Sandbox(tmp_path)
    yield sb
    left = sb.cleanup()
    calls = sb.prod_calls()
    assert not calls, f"the stub run called a production mechanism: {calls}"
    sb.leaked_at_teardown = left
