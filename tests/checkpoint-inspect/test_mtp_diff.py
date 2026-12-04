"""Sanity tests for foxfire_inspect.mtp_diff (Task 4.6)."""
from foxfire_inspect import mtp_diff as m

BASE = {
    "mtp.layers.0.w": {"shape": [4, 4], "dtype": "BF16"},
    "mtp.layers.0.b": {"shape": [4], "dtype": "BF16"},
    "model.layers.0.w": {"shape": [2], "dtype": "BF16"},
}


def _cand(**over):
    c = {k: dict(v) for k, v in BASE.items()}
    for k, v in over.items():
        k = k.replace("__", ".")
        if v is None:
            c.pop(k)
        else:
            c[k].update(v) if k in c else c.__setitem__(k, v)
    return c


def test_complete_ignores_non_mtp():
    r = m.diff_mtp("c", BASE, _cand(model__layers__0__w={"dtype": "U8"}))
    assert (r.status, r.base_tensor_count, r.candidate_tensor_count) == ("complete", 2, 2)


def test_removed_tensor_is_incomplete():
    r = m.diff_mtp("c", BASE, _cand(mtp__layers__0__b=None))
    assert r.status == "incomplete" and r.missing == ["mtp.layers.0.b"]


def test_dtype_change_is_modified():
    r = m.diff_mtp("c", BASE, _cand(mtp__layers__0__w={"dtype": "F8_E4M3"}))
    assert r.status == "modified" and r.dtype_changed == [("mtp.layers.0.w", "BF16", "F8_E4M3")]
