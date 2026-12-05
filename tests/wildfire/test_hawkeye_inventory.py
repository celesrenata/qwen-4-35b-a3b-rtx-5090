"""HAWKEYE indexer-cache inventory (CPU): the committed JSON is what the tool makes from the sources when they are present, every site has a role, the layout
facts still match the source, and the checklist in the document is the generated one."""
import json
import pathlib
import re
import sys
import pytest
ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import hawkeye_inventory as hi  # noqa: E402
OUT = ROOT / "results" / "wildfire" / "firebreak" / "hawkeye-inventory.json"
DOC = ROOT / "docs" / "HAWKEYE_INDEXER_INVENTORY.md"
UP, PIN = ROOT / "work" / "upstream" / "basalt", ROOT / "third_party" / "basalt"
have_src = UP.is_dir() and PIN.is_dir()
DOCJ = json.loads(OUT.read_text())
UPKEY = next(k for k in DOCJ["trees"] if k.startswith("bd262913"))
def test_every_site_has_a_role_in_both_trees():
    for label, t in DOCJ["trees"].items():
        assert t["summary"]["unclassified"] == 0, label
        assert all(s["role"] in DOCJ["roles"] for s in t["sites"]), label
        assert t["summary"]["sites"] == len(t["sites"]) > 100
def test_every_role_the_directive_names_is_present():
    roles = DOCJ["trees"][UPKEY]["summary"]["by_role"]
    for r in ("writer", "reader", "snapshot", "restoration", "serialization", "allocation"):
        assert roles.get(r, 0) > 0, r
def test_the_known_main_sites_are_in_the_inventory():
    sites = {(s["file"], s["function"]): s["role"] for s in DOCJ["trees"][UPKEY]["sites"]}
    assert sites[("src/models/qwen4exp/kernels/native_qsa_indexer_body.inc", "append_one")] == "writer"
    assert sites[("src/models/qwen4exp/decode/layer.cpp", "qsa_state_copy_cells")] == "snapshot"
    assert sites[("src/models/qwen4exp/decode/layer.cpp", "qsa_state_zero")] == "restoration"
    assert sites[("src/models/qwen4exp/decode/layer.cpp", "qsa_state_init")] == "allocation"
    assert sites[("src/models/qwen4exp/decode/verify/pipeline.cpp", "Verifier::pl_qsa_copy")] == "restoration"
    assert sites[("src/core/conversation_store.cpp", "ConversationStore::write_job")] == "snapshot"
    assert sites[("src/models/qwen4exp/kernels/qsa_select.cu", "qsa_block_scores")] == "reader"
def test_the_checklist_in_the_document_is_the_generated_one():
    text = DOC.read_text()
    i, j = text.index(hi.BEGIN), text.index(hi.END)
    assert text[i + len(hi.BEGIN):j].strip() == hi.render_checklist(DOCJ, UPKEY).strip()
    n = len(hi.touch_points(DOCJ["trees"][UPKEY]))
    assert f"must touch these {n} places" in text
def test_a_main_writer_only_change_is_not_enough():
    tp = hi.touch_points(DOCJ["trees"][UPKEY])
    roles = {e["role"] for e in tp}
    assert {"reader", "snapshot", "restoration", "serialization"} <= roles
    writers = [e for e in tp if e["role"] == "writer"]
    others = [e for e in tp if e["role"] in ("reader", "snapshot", "restoration", "serialization")]
    assert len(others) > len(writers)
def test_the_rules_classify_synthetic_lines():
    assert hi.classify("src/models/qwen4exp/kernels/qsa_select.cu", "block_scores_kernel", "const float* key = pooled + b;")[0] == "reader"
    assert hi.classify("src/models/qwen4exp/kernels/native_qsa_indexer_body.inc", "append_one", "pooled[b * D + d] = y;")[0] == "writer"
    assert hi.classify("src/models/qwen4exp/somewhere_new.cpp", "f", "x = st.idx_pooled;")[0] == "unclassified"     # a new file is flagged, never silently ignored
    assert hi.is_comment("   // idx_pooled is a ring") and not hi.is_comment("x = idx_pooled; // c")
def test_enclosing_function_heuristic():
    lines = ["static void helper(int x) {", "    use(x);", "}", "", "bool Foo::bar(const A& a,", "              int b) {", "    st.idx_pooled = 0;", "}"]
    assert hi.enclosing(lines, 6, False) == "Foo::bar"
    assert hi.enclosing(lines, 1, False) == "helper"
    assert hi.enclosing(["x = 1;"], 0, False) == "<file scope>"
@pytest.mark.skipif(not have_src, reason="work/upstream and third_party sources are not present")
def test_regeneration_equals_the_committed_inventory():
    doc = hi.build([UP, PIN])
    doc["layout_facts"] = [{"name": n, "fact": f, "file": p, "checked_pattern": pat} for n, f, p, pat in hi.LAYOUT_FACTS]
    assert json.dumps(doc, indent=1, sort_keys=True) + "\n" == OUT.read_text()
@pytest.mark.skipif(not have_src, reason="work/upstream is not present")
def test_layout_facts_match_the_source():
    assert hi.layout_fact_check(UP) == []
