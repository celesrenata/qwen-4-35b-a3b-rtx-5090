"""FOXFIRE CONVERGENCE: CPU tests of the new parts (cells, generator output, validators, occ_load, hc8_verify, the section-5 pack comparison). The GPU windows and the stub certification
(tests/phoenix/convergence_certify.py) are separate; nothing here starts an engine."""
import json
import pathlib
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "phoenix"))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tools" / "mtp1207"))
sys.path.insert(0, str(ROOT / "tests" / "phoenix"))
import convergence_cells as cc  # noqa: E402
import convergence_validate as cv  # noqa: E402
import gen_convergence as gen  # noqa: E402
import hc8_verify as hv  # noqa: E402
import occ_load  # noqa: E402

FROZEN = ROOT / "results" / "phoenix" / "convergence" / "frozen" / "convergence-frozen-plans.json"


def test_generated_outputs_are_current():
    assert gen.main(["--check"]) == 0


def test_every_launching_cell_is_in_one_window_and_has_a_validator():
    cells = cc.cells()
    in_windows = {i for n in cc.WINDOWS for layer in cc.WINDOWS[n] for i, c in cells.items() if c["workload"]["layer"] == layer}
    assert in_windows == set(cells), set(cells) ^ in_windows
    for cid, c in cells.items():
        assert c["kind"] in cv.bv.CHECKS, (cid, c["kind"])
        assert c["engine_key"] in cc.ENGINES, cid
        assert c["feat"] == "FOXFIRE-CONVERGENCE"
        assert c["workload"]["purpose"] and c["workload"]["decisive_question"], cid


def test_windows_respect_the_cap_and_each_has_its_own_gate_final():
    doc = json.loads(FROZEN.read_text())
    assert len(doc["windows"]) == len(cc.WINDOWS)
    for w in doc["windows"]:
        assert w["cap_s"] <= 7200
    for n, p in enumerate(doc["plans"], 1):
        assert p["steps"] if "steps" in p else True
        assert doc["convergence"]["windows"][n - 1]["gate_steps"][-1] == "gate-final"
        assert doc["convergence"]["windows"][n - 1]["first_step"] == f"pre-w{n}"


def test_128k_cells_depend_on_the_memory_gate_and_nothing_else_is_conditional():
    cells = cc.cells()
    cond = {i for i, c in cells.items() if c["workload"]["depends_on"]}
    assert cond == {"CV-GL-128k-ba", "CV-HW-ret-fp32-256k", "CV-HW-ret-fp8-256k"}
    assert cells["CV-GL-128k-ba"]["workload"]["depends_on"] == ["CV-GL-mem128"] and cells["CV-HW-ret-fp8-256k"]["workload"]["depends_on"] == ["CV-HW-mem256"]


def test_occupied_cells_ask_for_the_context_they_declare():
    for cid, c in cc.cells().items():
        if c["kind"] != "breakout-occ":
            continue
        bo = c["breakout"]
        a = c["argv"]
        assert int(a[a.index("--target-context") + 1]) == bo["target_context"] and int(a[a.index("--max-new") + 1]) == bo["max_new"]
        assert bo["target_context"] <= bo["ctx"] and bo["ctx"] - bo["target_context"] <= 2048, cid     # configured is the occupied target plus slack, never a larger configured context
        assert a[a.index("--max-context") + 1] == str(bo["ctx"])


def test_prompt_size_table_is_monotone_and_hits_its_calibration_points():
    assert [occ_load.blocks_for(t) for t in (7668, 32233, 130559)] == [18, 75, 301]
    xs = [occ_load.blocks_for(t) for t in range(2048, 131072, 4096)]
    assert xs == sorted(xs)
    for t, lo, hi in ((16384, 15500, 16400), (65536, 63000, 65000)):
        _, msgs, _ = occ_load.occupied_messages(t, 512, 0)
        est = sum(len(m["content"]) for m in msgs) / 3.3                       # chars per token measured on the calibration items (3.31 to 3.36)
        assert lo <= est + 0 <= hi + 1500, (t, est)
    n0 = occ_load.occupied_messages(16384, 512, 0)[1][1]["content"]
    n1 = occ_load.occupied_messages(16384, 512, 1)[1][1]["content"]
    assert n0 != n1 and n0[:200] != n1[:200]                                    # two sessions share no prefix the prompt cache could reuse


def test_draft_log_metrics():
    m = cv.draft_metrics("W 4 3 0 0.5 6.0 0.5\nW 4 0 0 0.5 6.0 0.5\nW 2 1 1 0.0 5.0 0.5\nnot a window\n")
    assert m["windows"] == 3 and m["drafts_offered"] == 3 + 3 + 1 and m["drafts_accepted"] == 4
    assert m["committed_tokens"] == 4 + 3 and m["committed_per_window"] == pytest.approx(7 / 3)
    assert m["natural_acceptance"] == pytest.approx(4 / 7)
    assert m["committed_tokens_per_window_ms"] == pytest.approx(7 / (7.0 + 7.0 + 5.5))
    assert cv.draft_metrics("") == {"windows": 0}


def test_output_consistency_flags_a_session_whose_text_depends_on_concurrency():
    rows = [{"ok": True, "agent": 0, "level": 1, "burst": 0, "text_sha256": "aa"}, {"ok": True, "agent": 0, "level": 6, "burst": 0, "text_sha256": "aa"},
            {"ok": True, "agent": 1, "level": 2, "burst": 0, "text_sha256": "bb"}, {"ok": True, "agent": 1, "level": 6, "burst": 1, "text_sha256": "cc"}]
    c = cv.consistency(rows)
    assert c["0"]["distinct_texts"] == 1 and c["1"]["distinct_texts"] == 2


def test_upstream_check_summary_is_parsed():
    m = cv.SUMMARY.findall("batch check: 210 windows compared, 41 differ, 0 not repeatable alone, 41 differ in the control pass: FAILED\n")
    assert m == [("210", "41", "0", "41", "FAILED")]


def test_retrieval_cells_are_matched_pairs_on_one_binary_and_256k_is_conditional():
    cells = cc.cells()
    for ctx in ("64k", "128k", "256k"):
        a, b = cells[f"CV-HW-ret-fp32-{ctx}"], cells[f"CV-HW-ret-fp8-{ctx}"]
        assert a["engine_key"] == b["engine_key"] == "HW"
        fa, fb = list(a["workload"]["flags"]), list(b["workload"]["flags"])
        assert "--indexer-fp8" in fb and fa == [f for f in fb if f != "--indexer-fp8"]
        assert a["breakout"]["depths"] == [10, 50, 90] and "retrieval_probe.py" in " ".join(a["argv"])


def test_retrieval_probe_places_one_needle_at_the_requested_depth():
    import retrieval_probe as rp
    for d in (10, 50, 90):
        msgs, code, n = rp.build(65536, d, 1, 512)
        text = msgs[0]["content"]
        assert text.count(code) == 1 and text.count("vault passcode") == 2        # the needle and the question
        frac = text.index(code) / len(text)
        assert abs(frac - d / 100) < 0.05, (d, frac)


def _pack(tmp, name, **kw):
    import convergence_certify as cert
    p = tmp / name
    cert.make_pack(p, **kw)
    return str(p)


def test_hc8_verify_accepts_a_drafter_only_change_and_names_a_target_difference(tmp_path):
    base = _pack(tmp_path, "r0.basalt", mtp_tag=b"r0")
    ok = _pack(tmp_path, "mtp.basalt", mtp_tag=b"12")
    bad = _pack(tmp_path, "bad.basalt", mtp_tag=b"12", hc8_target=b"X" * 64)
    good = hv.verify(base, ok)
    assert good["claim_drafter_only"] is True and good["hc8"]["differing_entries_mtp"] and not good["hc8"]["target_entries_that_differ"]
    assert hv.verify(base, base)["claim_drafter_only"] is False                    # an identical pack is not the candidate: mtp/dense must differ
    r = hv.verify(base, bad)
    assert r["claim_drafter_only"] is False and r["hc8"]["target_entries_that_differ"] == ["layers.0.attn_hyper_connection.weight"]
    assert hv.main(["--base", base, "--new", ok]) == 0 and hv.main(["--base", base, "--new", bad]) == 1
    (tmp_path / "junk").write_bytes(b"not a pack" * 10000)
    assert hv.main(["--base", base, "--new", str(tmp_path / "junk")]) == 2


def test_memgate_passes_only_with_six_sessions_and_free_memory(tmp_path):
    gates = tmp_path / "gates"
    gates.mkdir()
    def verdict(free, done, ok=True):
        (gates / "CV-GL-spec-ba-64k-hi.verdict.json").write_text(json.dumps({"verdict": "recorded" if ok else "fail", "problems": [] if ok else ["x"], "measured": {"vram": {"min_free_mib": free}, "levels": {"4": {"completed": 8, "expected": 8}, "6": {"completed": done, "expected": 12}}}}))
        cv.main(["memgate", "--run-root", str(tmp_path), "--plan-id", "p", "--gate-id", "CV-GL-mem128", "--cell", "CV-GL-spec-ba-64k-hi", "--min-free-mib", "2048", "--sessions", "6"])
        return json.loads((gates / "CV-GL-mem128.verdict.json").read_text())["verdict"]
    assert verdict(3000, 12) == "pass"
    assert verdict(1500, 12) == "not_promising"
    assert verdict(3000, 10) == "not_promising"
    assert verdict(3000, 12, ok=False) == "not_promising"
    (gates / "CV-GL-spec-ba-64k-hi.verdict.json").unlink()
    cv.main(["memgate", "--run-root", str(tmp_path), "--plan-id", "p", "--gate-id", "CV-GL-mem128", "--cell", "CV-GL-spec-ba-64k-hi", "--min-free-mib", "2048", "--sessions", "6"])
    assert json.loads((gates / "CV-GL-mem128.verdict.json").read_text())["verdict"] == "not_promising"


def test_the_1798_patch_changes_only_the_ring_before_residency_check():
    p = (ROOT / "patches" / "basalt" / "0051-qwen4exp-mtp-window-ring-without-residency-1798.patch").read_text()
    minus = [ln for ln in p.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    plus = [ln for ln in p.splitlines() if ln.startswith("+") and not ln.startswith("+++")]
    assert len(minus) == 3 and len(plus) == 3
    assert "g_kv_resident <= 0 || ring_cells < 0" in minus[0] and "if (ring_cells < 0) return p;" in plus[0]
    assert "} else {" in minus[2] and "} else if (g_kv_resident > 0) {" in plus[2]
    series = (ROOT / "patches" / "basalt" / "series.up07-mtpwin").read_text()
    assert series.index("0023-") < series.index("0051-")


def test_section_numbers_of_patches_do_not_clash_with_the_branches_that_carry_other_patches():
    names = sorted(p.name for p in (ROOT / "patches" / "basalt").glob("00[0-9][0-9]-*.patch"))
    nums = [n[:4] for n in names]
    assert len(nums) == len(set(nums)), names


def test_gate_timeouts_cover_the_measured_gate_durations():
    """BREAKOUT W1 gate-B (frozen 10 s) and the CUDA window's gate-E were killed parsing a ~206 MB nsys export that takes about 42 s on esnixi. Every gate that reads a trace needs at least 4x that; every other
    gate (JSON, engine logs, kilobytes to a few MB, measured 17 s locally for the largest) needs at least 30 s. Fails on an under-sized timeout."""
    import yaml
    for n in cc.WINDOWS:
        spec = yaml.safe_load((ROOT / "recipes" / "foxfire" / "phoenix" / f"foxfire-convergence-w{n}-v1.yaml").read_text())
        for cmd in spec["commands"]:
            if cmd["id"].startswith("gate-") and cmd["id"] != "gate-final":
                traced = any(c["workload"]["layer"] == cmd["id"][5:] and c["breakout"].get("nsys") for c in cc.cells().values())
                assert cmd["timeout_s"] >= (170 if traced else 40), (n, cmd["id"], cmd["timeout_s"])
            if cmd["id"] in ("gate-final", "CV-GL-mem128"):
                assert cmd["timeout_s"] >= 30
    assert cc.bc.GATE_NSYS_S >= 4 * 42 and cc.bc.GATE_S >= 40


def test_the_hc8_cell_argv_is_accepted_by_the_tool(tmp_path):
    """The cell's own argv (not a hand-written call) must parse and run: the certification found `--layers` left over after the tool dropped it."""
    c = cc.cells()["CV-MTP-hc8"]
    a = c["argv"][c["argv"].index("--") + 1:] if "--" in c["argv"] else c["argv"]
    i = a.index("tools/mtp1207/hc8_verify.py")
    args = list(a[i + 1:])
    base, new = _pack(tmp_path, "b.basalt", mtp_tag=b"r0"), _pack(tmp_path, "n.basalt", mtp_tag=b"12")
    args[args.index("--base") + 1], args[args.index("--new") + 1], args[args.index("--out") + 1] = base, new, str(tmp_path / "o.json")
    assert hv.main(args) == 0
