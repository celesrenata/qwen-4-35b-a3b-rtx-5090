"""Tests for policy manifests R0..R7 and the R0 reproduction check (Task 6.5; Requirements 9.1-9.3)."""
import copy

import pytest
from foxfire_quantize import manifest as m
from foxfire_quantize import policies as p

SOURCE = p.load_header()
POL = p.load_all()

# Groups each policy changes relative to its recorded parent.
DELTA = {
    "R1": {"vision"}, "R2": {"mtp.routed_experts"}, "R3": {"output_head", "token_embedding"},
    "R4": {"gdn", "qsa_attention"}, "R5": {"qsa_attention", "shared_experts"},
    "R6": {"routed_experts"}, "R7": set(),
}


def test_eight_policies_exist():
    assert sorted(POL) == list(p.POLICIES)
    assert all(POL[n].policy == n for n in POL)


@pytest.mark.parametrize("name", p.POLICIES)
def test_valid_against_real_source_tensors(name):
    pm = POL[name]
    pm.validate(SOURCE)
    assert m.PrecisionManifest.from_json(pm.to_json()) == pm


@pytest.mark.parametrize("name", sorted(DELTA))
def test_differs_from_parent_only_in_named_groups(name):
    pm = POL[name]
    assert pm.parent == f"R{int(name[1]) - 1}"
    assert set(pm.diff(POL[pm.parent])) == DELTA[name]


def test_r0_has_no_parent_and_cumulative_diff_vs_r0():
    assert POL["R0"].parent is None
    assert set(POL["R7"].diff(POL["R0"])) == {
        "vision", "mtp.routed_experts", "output_head", "token_embedding", "gdn", "qsa_attention",
        "shared_experts", "routed_experts"}


def test_pinned_invariants_hold_in_every_policy():
    for pm in POL.values():
        by = {g.group: g for g in pm.groups}
        for g in m.BF16_PINNED_GROUPS:
            assert by[g].format == "bf16"
        assert by[m.PLE_GROUP].residency == "host" and by[m.PLE_GROUP].format in m.FP8_FORMATS
        assert pm.gdn_state_format == "fp32"


def test_r0_reproduces_radixark_byte_identically():
    digest = p.verify_r0(POL["R0"])
    assert digest == p.header_checksum(SOURCE)
    assert p.verify_r0(POL["R0"], output=copy.deepcopy(SOURCE)) == digest


def test_r0_check_detects_mutated_output():
    out = copy.deepcopy(SOURCE)
    name = next(iter(out))
    out[name]["shape"] = out[name]["shape"][:-1] + [out[name]["shape"][-1] + 1]
    with pytest.raises(p.R0ReproductionError, match="checksum"):
        p.verify_r0(POL["R0"], output=out)
    out = copy.deepcopy(SOURCE)
    del out[name]
    with pytest.raises(p.R0ReproductionError, match="missing"):
        p.verify_r0(POL["R0"], output=out)


@pytest.mark.parametrize("name", ["R1", "R2", "R4", "R6"])
def test_non_r0_policies_fail_the_r0_check(name):
    with pytest.raises(p.R0ReproductionError):
        p.verify_r0(POL[name])


def test_r0_with_reencoded_group_is_rejected():
    groups = tuple(
        m.TensorGroupSpec("gdn", "mxfp8", 32, "e8m0") if g.group == "gdn" else g for g in POL["R0"].groups)
    bad = m.PrecisionManifest("R0", None, groups)
    with pytest.raises(p.R0ReproductionError, match="gdn"):
        p.verify_r0(bad)
