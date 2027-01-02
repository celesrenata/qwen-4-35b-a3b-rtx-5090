#!/usr/bin/env python3
"""One-off self-check of results/starfire/manifests/starfire-patches.sha256.json against the files it names.

Not a campaign test and not part of tests/starfire/: it checks that the manifest's SHA-256 values, per-file test counts and
placeholder strings agree with the files on disk, so a manifest cannot drift from what it describes. It reads nothing but those files.
Run with ./result-sf/bin/python tools/starfire/manifest_check.py (exit 0 = the manifest agrees, 1 = it does not).
"""
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
MANIFEST = ROOT / "results" / "starfire" / "manifests" / "starfire-patches.sha256.json"
EM_DASH = "\u2014"

# Two kinds of candidate live in this manifest, and they are checked against different rules:
#   m["candidates"]            -- the four B01/B07/B10/B11 files, which are SPECIFICATIONS (no hunk was ever
#                                 checked against real context, because this worktree held no engine tree when they
#                                 were written). They carry the "CANDIDATE SPECIFICATION" status line.
#   m["basalt_sglang_candidates"] -- the four S1/S2/S3/S4 files, which are REAL APPLICABLE DIFFS against a real
#                                 engine tree at work/upstream/basalt, base a8c99e07. They must NOT carry the
#                                 specification status line, and they are compiled by nvcc. Their revert and
#                                 measured-scope statements live in patches/starfire/basalt-sglang/README.md, not
#                                 in the diff: a diff is a diff, and prose in a hunk is not reproducible.
#
# S4 is the one member of the second group with no upstream commit, because it is an audit delta and not a port.
# The rule below is therefore "name an upstream commit, or say in writing why there is none" -- it does not
# special-case S4, so a future candidate with no commit has to earn its place the same way.
#
# SPEC_TOTAL counts the four B candidate modules only. It moved 49 -> 52 because B11 gained three tests that
# close the audit's coverage gap statically (the GND/GDN toggle spelling and the dead gated dispatch path are
# checked against the candidate PATCH TEXT by tools/starfire/gdn_commit.py, because the engine tree is outside
# this repository and no runtime test can load it). See patches/starfire/engine-split/README.md.
#
# It moved 52 -> 57 when B11's two defects were REPAIRED in both 0003 candidates: the three defect-pinning tests
# (which asserted the broken state on purpose) were replaced by tests that assert the intended behaviour, and five
# more were added -- site reachability, the schedule change the gate produces, hunk arithmetic, the engine/split
# layout comparison, and the hunk-order record. B11's module went 18 -> 23 tests; the other three are unchanged,
# so the total is 52 - 18 + 23.
SPEC_TOTAL = 57
ENGINE_BASE = "a8c99e072946458da9744423202cb2d3795cefa9"
CANDIDATE_DIR = pathlib.Path("patches") / "starfire" / "basalt-sglang"


def sha256(path):
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()


def sha256_bytes(path):
    return len(pathlib.Path(path).read_bytes())


def test_count(path):
    return len([line for line in pathlib.Path(path).read_text().splitlines() if line.startswith("def test_")])


def main():
    m = json.loads(MANIFEST.read_text())
    bad = []
    per_spec = m["cpu_tests"]["per_file_specification"]
    per_basalt = m["cpu_tests"]["per_file_basalt"]

    for c in m["candidates"]:
        cid = c["id"]
        for key, pathkey in (("patch_sha256", "patch"),
                             ("cpu_reference_sha256", "cpu_reference"),
                             ("cpu_tests_sha256", "cpu_tests")):
            if sha256(ROOT / c[pathkey]) != c[key]:
                bad.append((cid, key, "hash mismatch"))
        n = test_count(ROOT / c["cpu_tests"])
        if n != c["cpu_test_count"]:
            bad.append((cid, "cpu_test_count", c["cpu_test_count"], n))
        text = (ROOT / c["patch"]).read_text()
        for needle in ("CANDIDATE SPECIFICATION, NOT AN APPLICABLE DIFF",
                       "[MEASURED-SCOPE: NOT MEASURED " + EM_DASH + " PENDING GPU AUTHORIZATION]",
                       "DEFAULT OFF", "Revert = drop this file", "MEASURED SCOPE:"):
            if needle not in text:
                bad.append((cid, "patch missing", needle))
        if not c["intended_target"]:
            bad.append((cid, "no intended target"))
        prov = c["provenance"]
        if not prov["sources"] and not prov.get("upstream_commit"):
            bad.append((cid, "no provenance"))
        if c["measured_scope"] != "[MEASURED-SCOPE: NOT MEASURED - PENDING GPU AUTHORIZATION]":
            bad.append((cid, "manifest measured_scope", c["measured_scope"]))

    # --- the four B candidates: specifications, every one of them default-off and independently revertible ---
    total = sum(c["cpu_test_count"] for c in m["candidates"])
    per_spec = m["cpu_tests"]["per_file_specification"]
    if total != SPEC_TOTAL:
        bad.append(("spec total", total, SPEC_TOTAL))
    if sum(per_spec.values()) != SPEC_TOTAL:
        bad.append(("per_file_specification total", sum(per_spec.values()), SPEC_TOTAL))
    for name, count in per_spec.items():
        if test_count(ROOT / name) != count:
            bad.append((name, count, test_count(ROOT / name)))
    if per_spec.keys() | per_basalt.keys() != set(m["cpu_tests"]["per_file"]):
        bad.append(("per_file keys", sorted(set(m["cpu_tests"]["per_file"])), sorted(per_spec) + sorted(per_basalt)))

    # --- the S candidates: real applicable diffs against a real engine tree, in their own directory ---
    for c in m["basalt_sglang_candidates"]:
        cid = c["id"]
        for key, pathkey in (("patch_sha256", "patch"),
                             ("cpu_reference_sha256", "cpu_reference"),
                             ("cpu_tests_sha256", "cpu_tests")):
            if sha256(ROOT / c[pathkey]) != c[key]:
                bad.append((cid, key, "hash mismatch"))
        if sha256_bytes(ROOT / c["patch"]) != c["patch_bytes"]:
            bad.append((cid, "patch_bytes", c["patch_bytes"]))
        n = test_count(ROOT / c["cpu_tests"])
        if n != c["cpu_test_count"]:
            bad.append((cid, "cpu_test_count", c["cpu_test_count"], n))
        text = (ROOT / c["patch"]).read_text()
        # these are REAL diffs, so the specification status line must NOT be in them
        if "CANDIDATE SPECIFICATION, NOT AN APPLICABLE DIFF" in text:
            bad.append((cid, "applicable diff carrying the specification status line"))
        # the revert line and the measured-scope statement live in the README, not in the diff: a diff is a diff
        if "NOT MEASURED" in text or "Revert = drop" in text:
            bad.append((cid, "diff carrying provenance prose that belongs in the README"))
        readme = (ROOT / "patches" / "starfire" / "basalt-sglang" / "README.md").read_text()
        if c["revert"] not in readme:
            bad.append((cid, "README missing", c["revert"]))
        if c["measured_scope"] not in readme:
            bad.append((cid, "README missing", c["measured_scope"]))
        # a unified diff's `-` lines are the pristine lines being replaced, which is the point of a diff; what must
        # hold is that no pristine line is lost without a `+` line that still carries it. So: every removed line's
        # distinguishing text appears in some added line, OR the candidate declares the line as deliberately narrowed.
        minus = [l[1:] for l in text.splitlines() if l.startswith("-") and not l.startswith("--- ")]
        plus = [l[1:] for l in text.splitlines() if l.startswith("+") and not l.startswith("+++ ")]
        for removed in minus:
            key = removed.strip()
            if not key:
                continue
            if any(key in p for p in plus):
                continue
            declared = [d.strip() for d in c.get("pristine_lines_deliberately_narrowed", [])]
            if key in declared:
                continue
            bad.append((cid, "removed pristine line neither carried by an added line nor declared", key[:70]))
        # and every declaration must be used, so the list cannot rot into a wish list
        declared_set = {d.strip() for d in c.get("pristine_lines_deliberately_narrowed", [])}
        for d in declared_set:
            if not any(d in (l[1:]).strip() or d == l[1:].strip()
                       for l in text.splitlines() if l.startswith("-") and not l.startswith("--- ")):
                bad.append((cid, "declared narrowing that no `-` line matches", d[:70]))
        if not c.get("removed_pristine_lines_accounting"):
            bad.append((cid, "no removed_pristine_lines_accounting"))
        if not c["intended_target"]:
            bad.append((cid, "no intended target"))
        if c["engine_base"] != ENGINE_BASE:
            bad.append((cid, "engine_base", c["engine_base"]))
        # provenance: every applicable diff must name an upstream commit OR record why it has none. S4 is the
        # second kind -- it is a delta the audit of the engine base against Strata #8684's safe-tier list found,
        # and inventing an upstream SHA for it would be a fabricated provenance. So the rule is "name one, or
        # say why there is none in writing", and the written reason must be non-empty.
        prov = c["provenance"]
        if prov.get("upstream_commit"):
            pass
        elif not (prov.get("no_upstream_commit_reason") or "").strip():
            bad.append((cid, "no provenance: no upstream_commit and no no_upstream_commit_reason"))
        if c["compiled"] is not True:
            bad.append((cid, "compiled", c["compiled"]))
        if c["measured_on_a_gpu"] is not False:
            bad.append((cid, "measured_on_a_gpu", c["measured_on_a_gpu"]))
    basalt_total = sum(c["cpu_test_count"] for c in m["basalt_sglang_candidates"])
    if sum(per_basalt.values()) != basalt_total:
        bad.append(("per_file basalt total", sum(per_basalt.values()), basalt_total))

    # --- the engine patches: real applicable diffs against the engine tree, listed in their own manifest.
    # Round-2 finding: until now this tool never read patches/starfire/engine/, so the engine 0003's hash was
    # asserted only in the receipt. Now every entry of patches/starfire/engine/manifest.json is checked against
    # the file on disk, which covers the repaired 0003 too. (engine-split/ is still outside this tool by
    # design: its hashes live in results/starfire/candidates/round2-split.json and work/b11-fix/hashes.json.)
    engine_manifest_path = ROOT / "patches" / "starfire" / "engine" / "manifest.json"
    engine_manifest = json.loads(engine_manifest_path.read_text())
    for engine_path, entry in engine_manifest.items():
        engine_file = ROOT / engine_path
        if not engine_file.exists():
            bad.append((engine_path, "engine manifest names a missing file"))
            continue
        if sha256(engine_file) != entry["sha256"]:
            bad.append((engine_path, "engine patch_sha256 mismatch"))
        if engine_file.stat().st_size != entry["bytes"]:
            bad.append((engine_path, "engine patch_bytes mismatch"))

    blocked = {b["id"] for b in m["blocked_pending_gpu_authorization"]}
    for c in m["candidates"] + m["basalt_sglang_candidates"]:
        if c["id"] not in blocked:
            bad.append((c["id"], "not in blocked_pending_gpu_authorization"))

    if m["series_file_added"] is not False:
        bad.append(("series_file_added", m["series_file_added"]))

    print("mismatches:", bad if bad else "none")
    print("candidates:", len(m["candidates"]), "specification +", len(m["basalt_sglang_candidates"]),
          "applicable | tests:", SPEC_TOTAL + basalt_total, "| blocked groups:", sorted(blocked))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
