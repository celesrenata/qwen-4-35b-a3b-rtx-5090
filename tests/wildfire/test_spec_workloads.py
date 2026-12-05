"""FIREBREAK held-out workloads (CPU): the committed index is consistent, the classification gates hold, the prompts are disjoint from prompts_v2, and the
committed ids are what the generator makes (regenerated when the pack and checkpoint are present)."""
import glob
import hashlib
import json
import pathlib
import subprocess
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import gen_spec_workloads as gw  # noqa: E402
WL = ROOT / "results" / "wildfire" / "firebreak" / "workloads"
INDEX = json.loads((WL / "workloads.json").read_text())
ITEMS = INDEX["items"]
def ids_of(iid):
    return [int(x) for x in (WL / f"{iid}.ids").read_text().replace("\n", "").split(",") if x]
def test_the_item_matrix_is_the_directive_matrix():
    assert set(INDEX["classes"]) == set(gw.CLASSES) and len(gw.CLASSES) == 7
    assert set(ITEMS) == {i["id"] for i in gw.item_list()}
    labels = {(e["cls"], e["label"]) for e in ITEMS.values()}
    for cls in gw.CLASSES:
        for label in ("8K", "32K", "128K"):
            assert (cls, label) in labels
    assert {c for c, l in labels if l == "256K"} == {"novel_code", "repo_copy"}
    assert sum(1 for e in ITEMS.values() if e["label"] == "8K") == 14          # two variants of every class at 8K
    assert all(e["scheduled"] is False for e in ITEMS.values() if e["label"] == "256K")
    assert all(e["scheduled"] is True for e in ITEMS.values() if e["label"] != "256K")
def test_only_repo_copy_is_copy_heavy_and_the_gates_hold():
    assert {e["cls"] for e in ITEMS.values() if e["copy_heavy"]} == {"repo_copy"}
    assert gw.gate_errors(INDEX) == []
    for e in ITEMS.values():
        if e["copy_heavy"]:
            assert e["recoverability_4gram"] >= 0.80
        else:
            assert e["recoverability_4gram"] <= 0.30, e["id"]
def test_actual_prompt_token_counts_are_within_three_percent_of_the_target():
    for e in ITEMS.values():
        assert e["n_prompt_tokens"] <= e["target_tokens"] and abs(e["deviation_from_target"]) <= 0.03, e["id"]
        assert e["max_new"] <= gw.RESERVE and e["reference_tokens"] <= e["max_new"], e["id"]
def test_committed_ids_match_the_index_and_large_ones_are_not_committed():
    for iid, e in ITEMS.items():
        f = WL / f"{iid}.ids"
        assert f.exists() == e["ids_committed"] == (e["max_context"] <= gw.IDS_COMMIT_MAX)
        if f.exists():
            ids = ids_of(iid)
            assert len(ids) == e["n_prompt_tokens"]
            assert hashlib.sha256(json.dumps(ids).encode()).hexdigest() == e["ids_sha256"]
def test_messages_are_rebuilt_from_the_recipe_and_hash_equal():
    for iid, e in ITEMS.items():
        if e["label"] == "256K":
            continue
        msgs = gw.messages_for(e["recipe"])
        assert gw.messages_sha256(msgs) == e["messages_sha256"], iid
        assert gw.reference_for(e["recipe"]) == json.loads((WL / f"{iid}.json").read_text())["reference_completion"]
def test_the_forced_teacher_input_is_the_prompt_plus_reference_ids():
    forced = {iid: e["forced"] for iid, e in ITEMS.items() if "forced" in e}
    assert set(forced) == set(gw.FORCED_ITEMS)
    for iid, f in forced.items():
        ids = [int(x) for x in (WL / f["file"]).read_text().replace("\n", "").split(",") if x]
        assert ids[:ITEMS[iid]["n_prompt_tokens"]] == ids_of(iid) and len(ids) == f["n_ids"] == ITEMS[iid]["n_prompt_tokens"] + f["rows"]
        assert f["score_from"] == ITEMS[iid]["n_prompt_tokens"] - 1 and f["rows"] == gw.FORCED_ROWS
        assert hashlib.sha256(json.dumps(ids).encode()).hexdigest() == f["sha256"]
def test_generation_is_deterministic():
    r = ITEMS["debugging-8K-0"]["recipe"]
    assert gw.messages_for(r) == gw.messages_for(r)
def test_prompts_are_held_out_from_prompts_v2():
    v2 = json.loads((ROOT / "results" / "wildfire" / "prompts_v2.json").read_text())["prompts"]
    v2_hashes = {p["sha256"] for p in v2.values()}
    assert not {e["ids_sha256"] for e in ITEMS.values()} & v2_hashes
    grams = set()
    for f in glob.glob(str(ROOT / "results" / "wildfire" / "ids" / "*.txt")):
        ids = [int(x) for x in pathlib.Path(f).read_text().replace("\n", "").split(",") if x]
        grams |= {tuple(ids[i:i + 16]) for i in range(len(ids) - 15)}
    shared = 0
    for iid, e in ITEMS.items():
        if e["ids_committed"]:
            ids = ids_of(iid)
            # a run holding a special token (id >= 248000) is the chat template's own framing, which every prompt shares
            shared += sum(1 for i in range(len(ids) - 15) if tuple(ids[i:i + 16]) in grams and max(ids[i:i + 16]) < 248000)
    assert shared == 0
def test_total_size_is_small():
    assert sum(f.stat().st_size for f in WL.iterdir()) < 6 * 1024 * 1024
def test_recoverability_arithmetic():
    prompt = list(range(100, 140))
    assert gw.recoverability(prompt, prompt[5:25], 4) == 1.0
    assert gw.recoverability(prompt, [900 + i for i in range(20)], 4) == 0.0
    mixed = prompt[0:6] + [901, 902, 903, 904, 905, 906]
    assert gw.recoverability(prompt, mixed, 4) == 0.5                          # six of twelve tokens sit in matching 4-grams
    assert gw.recoverability(prompt, [1, 2], 4) is None
    assert gw.recoverability(prompt, prompt[0:6], 4, is_alpha=lambda t: False) == 0.0     # a letter-free 4-gram is ignored
def test_fine_filler_and_blocks_scale_the_prompt():
    a = gw.build_item("repo_copy", "8K", 0, 10)[0][0]["content"]
    b = gw.build_item("repo_copy", "8K", 0, 20)[0][0]["content"]
    c = gw.build_item("repo_copy", "8K", 0, 20, 5)[0][0]["content"]
    assert len(b) > len(a) and len(c) == len(b) + len(gw.fine_filler(5, gw.seed_of("repo_copy", "8K", 0)))
@pytest.mark.skipif(not (ROOT / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt").exists(), reason="pack not present")
def test_regeneration_reproduces_the_committed_8k_item(tmp_path):
    out = tmp_path / "wl"
    r = subprocess.run([sys.executable, str(ROOT / "tools" / "wildfire" / "gen_spec_workloads.py"), "--pack", str(ROOT / "work/packs/qwen4-radixark-nvfp4-text.basalt"),
                        "--checkpoint", str(ROOT / "work/models/radixark-nvfp4"), "--tools", str(ROOT / "third_party/basalt/tools"), "--out", str(out),
                        "--only", "novel_code-8K-0", "repo_copy-8K-1"], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    new = json.loads((out / "workloads.json").read_text())["items"]
    for iid, e in new.items():
        assert e == ITEMS[iid]
        assert (out / f"{iid}.ids").read_text() == (WL / f"{iid}.ids").read_text()
        if "forced" in e:
            assert (out / e["forced"]["file"]).read_text() == (WL / e["forced"]["file"]).read_text()
def test_the_workload_table_in_the_qualification_document_is_the_generated_one():
    text = (ROOT / "docs" / "FIREBREAK_MTP_QUALIFICATION.md").read_text()
    b, e = "<!-- BEGIN GENERATED: workload-table -->", "<!-- END GENERATED: workload-table -->"
    assert text[text.index(b) + len(b):text.index(e)].strip() == gw.render_table(INDEX).strip()
# ---- FOXFIRE corrected v2 set: every item fits prompt + max_new + CTX_SLACK, only the over-context items changed, v1 untouched -----------------------
WL2 = ROOT / "results" / "wildfire" / "gridlock" / "workloads-v2"
V2 = json.loads((WL2 / "workloads.json").read_text())
def test_v2_fits_the_server_reserve_and_names_its_corrections():
    assert V2["version"] == 2 and V2["ctx_slack"] == 8 and gw.over_context(V2, 8) == []
    assert gw.over_context(INDEX, 8) == V2["corrected"] == ["novel_code-128K-0", "novel_code-8K-1", "repo_copy-256K-0", "structured_json-8K-0", "structured_json-8K-1"]
    assert gw.gate_errors(V2) == []
def test_v2_keeps_every_task_objective_and_every_other_item_byte_identical():
    assert set(V2["items"]) == set(ITEMS)
    for iid, e in V2["items"].items():
        old = ITEMS[iid]
        if iid in V2["corrected"]:
            r = {k: v for k, v in e["recipe"].items() if k not in ("n_blocks", "n_fine")}
            assert r == {k: v for k, v in old["recipe"].items() if k not in ("n_blocks", "n_fine")}       # same class, context, variant, seed, namespace
            assert e["max_new"] == old["max_new"] and e["max_context"] == old["max_context"] and e["copy_heavy"] == old["copy_heavy"]
            assert e["corrected_from"]["ids_sha256"] == old["ids_sha256"] and e["target_tokens"] == old["target_tokens"] - 8
            assert e["n_prompt_tokens"] + e["max_new"] + 8 <= e["max_context"] < old["n_prompt_tokens"] + old["max_new"] + 8
        else:
            assert e == old
            for suffix in (".json", ".ids", ".forced.ids"):
                f = WL / f"{iid}{suffix}"
                if f.exists():
                    assert (WL2 / f.name).read_bytes() == f.read_bytes()
def test_the_corrected_messages_are_rebuilt_from_their_recipe():
    for iid in V2["corrected"]:
        e = V2["items"][iid]
        assert gw.messages_sha256(gw.messages_for(e["recipe"])) == e["messages_sha256"]
def test_item_list_slack_moves_only_the_target():
    a, b = gw.item_list(), gw.item_list(8)
    assert [x["target_tokens"] - 8 for x in a] == [x["target_tokens"] for x in b] and [x["id"] for x in a] == [x["id"] for x in b]
@pytest.mark.skipif(not (ROOT / "work" / "packs" / "qwen4-radixark-nvfp4-text.basalt").exists() or not (ROOT / "work" / "models" / "radixark-nvfp4" / "encoding_qwen4.py").exists(),
                    reason="pack or checkpoint absent")
def test_correct_reproduces_the_committed_v2_set(tmp_path):
    v2 = gw.correct(WL, tmp_path, 8, ROOT / "work/packs/qwen4-radixark-nvfp4-text.basalt", ROOT / "work/models/radixark-nvfp4", ROOT / "third_party/basalt/tools")
    assert {i: e["ids_sha256"] for i, e in v2["items"].items()} == {i: e["ids_sha256"] for i, e in V2["items"].items()}
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(p.name for p in WL2.iterdir())
