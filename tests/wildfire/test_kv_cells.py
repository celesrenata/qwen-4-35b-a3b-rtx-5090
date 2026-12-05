"""FEAT-007 step 5: kv-cells.json (allocation report, Four Over Six, interaction, blocked FP8 indexer) validates, is generated, and keeps the arms selectable separately."""
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_kv_cells as gk  # noqa: E402
import o2_cells as oc  # noqa: E402

DOC = json.loads(gk.OUT.read_text())
CELLS = {c["id"]: c for c in DOC["cells"]}
IDENT = json.loads((oc.OVERDRIVE2 / "identities.json").read_text())["engines"]


def test_generator_is_current():
    assert gk.main(["--check"]) == 0


def test_cells_validate_and_use_known_engines():
    assert oc.validate_all(DOC["cells"], set(IDENT)) == []
    assert {c["engine_key"] for c in DOC["cells"]} == {"UP", "UPKVREPORT", "UPF6", "UPKV"}
    assert all(k in IDENT for k in DOC["engine_keys"])


def test_f6_k_v_kv_and_off_are_separately_selectable_by_env():
    envs = {cid: c.get("env", {}).get(gk.F6_ENV) for cid, c in CELLS.items() if cid.startswith("kvf6-ids-upf6-")}
    assert envs == {"kvf6-ids-upf6-unset": None, "kvf6-ids-upf6-off": "off", "kvf6-ids-upf6-k": "k", "kvf6-ids-upf6-v": "v", "kvf6-ids-upf6-kv": "kv"}
    rules = {cid: c["f6_rule"] for cid, c in CELLS.items() if cid.startswith("kvf6-ids-upf6-")}
    assert rules["kvf6-ids-upf6-k"] == {"K": "f6", "V": "legacy"} and rules["kvf6-ids-upf6-v"] == {"K": "legacy", "V": "f6"}
    assert rules["kvf6-ids-upf6-kv"] == {"K": "f6", "V": "f6"} and rules["kvf6-ids-upf6-unset"] == {"K": "legacy", "V": "legacy"}


def test_the_only_difference_between_f6_arms_is_the_env_and_the_engine():
    base = CELLS["kvf6-ids-up"]["argv"]
    for mode in ("unset", "off", "k", "v", "kv"):
        assert CELLS[f"kvf6-ids-upf6-{mode}"]["argv"] == base
    assert CELLS["kvf6-ids-up"].get("env") is None and CELLS["kvf6-ids-upf6-unset"].get("env") is None
    assert "unset" in " ".join(CELLS["kvf6-ids-upf6-unset"]["acceptance"]) or "UP cell" in " ".join(CELLS["kvf6-ids-upf6-unset"]["acceptance"])


def test_every_f6_and_report_cell_uses_nvfp4_and_declares_its_workload():
    for c in DOC["cells"]:
        a = c["argv"]
        assert a[a.index("--kv") + 1] in ("nvfp4", "fp16")
        if c["id"].startswith("kvf6") or c["id"].startswith("kvx"):
            assert a[a.index("--kv") + 1] == "nvfp4"
        assert c["workload"]["prompt_ids_sha256"] and c["workload"]["max_tokens"] > 0
        if a[a.index("--spec") + 1] != "0":
            assert a[a.index("--drafter") + 1] == "mtp"


def test_rollback_group_has_the_five_rollback_check_steps():
    from rollback_check import STEPS  # noqa: E402
    steps = {c["rollback_step"] for c in DOC["cells"] if c.get("rollback_step")}
    assert steps == set(STEPS)
    forced = {c["rollback_step"]: c["argv"] for c in DOC["cells"] if c.get("rollback_step", "").startswith("rb_forced")}
    assert forced["rb_forced_3"][forced["rb_forced_3"].index("--spec-corrupt") + 1] == "3" and forced["rb_forced_1"][forced["rb_forced_1"].index("--spec-corrupt") + 1] == "1"
    assert all(c["env"] == {gk.F6_ENV: "kv"} for c in DOC["cells"] if c.get("rollback_step"))


def test_alloc_cells_cover_8k_32k_64k_and_name_the_report_line():
    ids = {cid for cid in CELLS if cid.startswith("kvr-alloc-")}
    assert {"kvr-alloc-8K-upkvreport", "kvr-alloc-32K-upkvreport", "kvr-alloc-64K-upkvreport"} <= ids
    c = CELLS["kvr-alloc-64K-upkvreport"]
    assert "--max-context" in c["argv"] and c["argv"][c["argv"].index("--max-context") + 1] == "65536"
    assert any("basalt kv: components" in a for a in c["assertions"])


def test_interaction_cell_is_report_plus_f6_only():
    c = CELLS["kvx-interaction-upkv-kv"]
    assert c["engine_key"] == "UPKV" and c["env"] == {gk.F6_ENV: "kv"} and "0009" in c["interaction"] and "not part of this build" in c["interaction"]
    series = (ROOT / "patches" / "basalt" / "series.upstream-kv").read_text().splitlines()
    assert [l.split()[0] for l in series] == ["0004-qwen4exp-spectre-counters.patch", "0006-qwen4exp-kv-component-report.patch", "0010-qwen4exp-four-over-six-kv-writer.patch"]


def test_fp8_indexer_cells_are_blocked_and_not_loadable():
    blocked = DOC["blocked_cells"]
    assert blocked and all("blocked_on" in b or b["id"].startswith("kvidx-retrieval") for b in blocked)
    assert not any(b["id"] in CELLS for b in blocked)
    modes = {b["env"][gk.IDX_ENV] for b in blocked if b["id"].startswith("kvidx-ids")}
    assert modes == {"off", "row", "g32"}
    assert "UPFP8IDX" not in IDENT and not (ROOT / "patches" / "basalt" / "series.upstream-fp8idx").exists()
    assert oc.load_all()                                   # the committed directory still loads: blocked cells are not cells
