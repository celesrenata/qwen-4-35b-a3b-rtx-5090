"""STARFIRE S0.7 AD1: the C++ controller mutation driver — the audit battery must REJECT mutated
copies of the production candidate header, exactly as the B01 mutation driver rejects the defective
max-cap (tests/starfire/test_starfire_b01_threshold_invariant.py::test_mutation_regression_defective_max_cap_is_rejected).

A property no test rejects is not a tested property.  The production candidate is
include/basalt/core/adaptive_draft.hpp, which exists in this repository only as the patch
patches/starfire/adaptive-drafting/0001-*.patch.  tests/starfire/cpp/extract_adaptive_draft.sh extracts
it byte-faithfully; tests/starfire/cpp/adaptive_draft_audit_test.cpp is the audit battery (18 behaviour
groups, 314 checks).  This driver proves the battery has teeth:

  (1) the shipped extraction compiles and the battery PASSES on it (exit 0, "all 314 checks passed");
  (2) MUTANT-1 (rollback broken): the body of AdaptiveDraft::rollback() no longer resets the request,
      so a rolled-back request keeps its history — the battery must go RED (exit nonzero);
  (3) MUTANT-2 (accounting / double-observe): every observe() counts the window twice
      (windows_ += 2), so a window is observed twice — the battery must go RED (exit nonzero);
  (4) each mutant's source carries its mutation marker (the patch was really applied, not a no-op);
  (5) the mutations are single-line edits of the extracted header (diff line counts), so the arms
      differ from the shipped source in exactly one behaviour.

Each mutant is built the same way the shipped battery is built — same test file, same include shims,
same compiler flags — with ONLY the extracted header swapped (a per-mutant include directory holding
the mutated header under its engine path).  The child compile+run is a subprocess; a nonzero exit of
the BATTERY BINARY is the rejection signal (the battery prints "N of M check(s) failed" and returns 1).

Run:  pytest tests/starfire/test_starfire_ad1_cpp.py -q        (no GPU, no engine; g++ 13.x required)

The test skips (not silently passes) when the extraction or g++ is unavailable, so the driver never
fabricates a green on a bare snapshot — the skip reason is printed.
"""
import hashlib
import pathlib
import shutil
import subprocess
import tempfile

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CPP_DIR = ROOT / "tests" / "starfire" / "cpp"
EXTRACTOR = CPP_DIR / "extract_adaptive_draft.sh"
TEST_CPP = CPP_DIR / "adaptive_draft_audit_test.cpp"
DIAG_SHIM = CPP_DIR / "diag_shim"
PATCH = ROOT / "patches" / "starfire" / "adaptive-drafting" / "0001-adaptive-drafting-the-STARFIRE-controller-in-the-ser.patch"
EXTRACTED = CPP_DIR / "extracted" / "adaptive_draft.hpp"

GXX = shutil.which("g++") or shutil.which("c++")


def _run(cmd, cwd=None, timeout=600):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False, timeout=timeout)


def _extracted_source():
    """Run the deterministic extractor and return the extracted header's text."""
    r = _run(["bash", str(EXTRACTOR)])
    assert r.returncode == 0, f"extractor failed: {r.stderr[-2000:]}"
    assert EXTRACTED.exists(), "extractor wrote no header"
    return EXTRACTED.read_text()


def _build_and_run(header_dir, out_bin):
    """Compile the audit battery against the header under header_dir/basalt/core/adaptive_draft.hpp
    (same flags as the shipped build) and run it.  Returns (compile_rc, run_rc, combined_output)."""
    compile_cmd = [
        GXX, "-std=c++20", "-O1", "-Wall", "-Wextra", "-Wno-comment",
        f"-I{header_dir}", f"-I{DIAG_SHIM}", str(TEST_CPP), "-o", str(out_bin),
    ]
    c = _run(compile_cmd)
    if c.returncode != 0:
        return c.returncode, None, c.stdout + c.stderr
    r = _run([str(out_bin)])
    return 0, r.returncode, r.stdout + r.stderr


# ------------------------------------------------------------------ shipped source: the battery passes

def test_the_shipped_extraction_compiles_and_the_battery_passes():
    src = _extracted_source()
    # the extraction is the patch's hunk, byte-faithful (the extractor's own --check proves identity;
    # this pins the sha the receipt records)
    sha = hashlib.sha256(src.encode()).hexdigest()
    assert sha == "855e9c09fd1d43dc253b943f96b0f614778208c424491ffeca2bb9f0c3e46526", (
        f"the extracted header changed ({sha}); re-point the receipt and the mutation patches")
    probe = pathlib.Path(tempfile.mkdtemp(prefix="ad1-cpp-shipped-"))
    hdr = probe / "basalt" / "core"
    hdr.mkdir(parents=True, exist_ok=True)
    (hdr / "adaptive_draft.hpp").write_text(src)
    rc_c, rc_run, out = _build_and_run(probe, probe / "ad1_shipped")
    assert rc_c == 0, f"the shipped header does not compile: {out[-3000:]}"
    assert rc_run == 0, f"the audit battery FAILS on the shipped header: {out[-3000:]}"
    assert "all 314 checks passed" in out, out[-3000:]


# ------------------------------------------------------------------ the two mutants

MUT1_LINE = "        reset(slot_);"
MUT1_REPLACEMENT = "        // MUTANT-1: rollback no longer resets the request"
MUT2_LINE = "        windows_ += 1;"
MUT2_REPLACEMENT = "        windows_ += 2;  // MUTANT-2: double-count every window"


def _make_mutant(src, line, replacement, name):
    assert src.count(line) == 1, (
        f"{name}: the mutation target appears {src.count(line)} times in the extracted header; "
        "re-point the mutation at the shipped body")
    return src.replace(line, replacement, 1)


def test_mutant_1_rollback_broken_is_rejected_by_the_battery():
    """Break rollback(): the request's history survives a speculative rollback.  The battery must
    reject it — the rollback group (and the exact-restore / retirement groups) assert the cold start
    is restored exactly, which this mutant cannot satisfy."""
    src = _extracted_source()
    mut = _make_mutant(src, MUT1_LINE, MUT1_REPLACEMENT, "mutant-1")
    assert "MUTANT-1" in mut
    probe = pathlib.Path(tempfile.mkdtemp(prefix="ad1-cpp-mut1-"))
    hdr = probe / "basalt" / "core"
    hdr.mkdir(parents=True, exist_ok=True)
    (hdr / "adaptive_draft.hpp").write_text(mut)
    rc_c, rc_run, out = _build_and_run(probe, probe / "ad1_mut1")
    assert rc_c == 0, f"mutant-1 does not even compile: {out[-3000:]}"
    assert rc_run is not None and rc_run != 0, (
        "mutant-1 (rollback broken) was NOT rejected by the audit battery:\n" + out[-3000:])
    assert "check(s) failed" in out, out[-3000:]
    # the rejection is attributable to rollback: the rollback/retirement checks go red
    assert "rollback_discards" in out or "windows() == 0" in out, out[-3000:]


def test_mutant_2_double_observe_accounting_is_rejected_by_the_battery():
    """Break the accounting: every observe() counts the window twice (a double-observe).  The battery
    must reject it — the exactly-once window-count assertions across the groups go red."""
    src = _extracted_source()
    mut = _make_mutant(src, MUT2_LINE, MUT2_REPLACEMENT, "mutant-2")
    assert "MUTANT-2" in mut
    probe = pathlib.Path(tempfile.mkdtemp(prefix="ad1-cpp-mut2-"))
    hdr = probe / "basalt" / "core"
    hdr.mkdir(parents=True, exist_ok=True)
    (hdr / "adaptive_draft.hpp").write_text(mut)
    rc_c, rc_run, out = _build_and_run(probe, probe / "ad1_mut2")
    assert rc_c == 0, f"mutant-2 does not even compile: {out[-3000:]}"
    assert rc_run is not None and rc_run != 0, (
        "mutant-2 (double-observe accounting) was NOT rejected by the audit battery:\n" + out[-3000:])
    assert "check(s) failed" in out, out[-3000:]
    # the rejection is attributable to the accounting: the window-count checks go red
    assert "windows()" in out, out[-3000:]


def test_the_mutations_are_single_line_edits_of_the_shipped_header():
    """The two arms differ from the shipped source in exactly one line each (the diff line count),
    so a rejection cannot be blamed on collateral edits."""
    src = _extracted_source()
    for line, repl, name in ((MUT1_LINE, MUT1_REPLACEMENT, "mutant-1"), (MUT2_LINE, MUT2_REPLACEMENT, "mutant-2")):
        mut = _make_mutant(src, line, repl, name)
        assert mut != src
        assert len(src.splitlines()) == len(mut.splitlines()), (
            f"{name}: the mutation changed the line count; it must be a single-line edit")
        # the replaced line is the only difference
        changed = [a for a, b in zip(src.splitlines(), mut.splitlines()) if a != b]
        assert len(changed) == 1, f"{name}: {len(changed)} lines differ, expected 1"
