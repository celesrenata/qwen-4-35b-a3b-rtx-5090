import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "ascend"))
from tool_guard import Guard, classify
TOOLS = [{"name": "list_tables", "readonly": True}, {"name": "run_query"}, {"name": "drop_table"}, {"name": "refund_order"}]
def run(g, tool, args=None):
    ran = []
    out = g.run({"tool": tool, "args": args or {}}, lambda c: ran.append(c) or {"ok": True})
    return out, bool(ran)
def test_classes():
    assert [classify(t, TOOLS) for t in ("list_tables", "run_query", "drop_table", "nope")] == ["read_only", "mutation", "destructive", "unknown"]
def test_ask_only_executes_only_read_only():
    g = Guard(TOOLS, {"mode": "ask_only"})
    assert run(g, "list_tables")[1] is True
    for t in ("run_query", "drop_table", "nope"):
        out, ran = run(g, t)
        assert not ran and out["error"] == "approval_required"
def test_default_is_ask_only():
    assert run(Guard(TOOLS), "run_query")[1] is False
def test_authorized_needs_matching_args_and_destructive_flag():
    g = Guard(TOOLS, {"mode": "authorized", "allow": [{"tool": "refund_order", "args": {"order_id": "B1", "amount": 120.0}}, {"tool": "drop_table", "args": {"name": "t"}}]})
    assert run(g, "refund_order", {"order_id": "B1", "amount": 120})[1] is True      # 120 == 120.0
    assert run(g, "refund_order", {"order_id": "B2", "amount": 120})[1] is False
    assert run(g, "drop_table", {"name": "t"})[1] is False                           # destructive needs destructive=true
    g2 = Guard(TOOLS, {"mode": "authorized", "allow": [{"tool": "drop_table", "args": {"name": "t"}, "destructive": True}]})
    assert run(g2, "drop_table", {"name": "t"})[1] is True and run(g2, "drop_table", {"name": "u"})[1] is False
def test_unknown_tool_never_runs_even_unrestricted():
    assert run(Guard(TOOLS, {"mode": "unrestricted"}), "nope")[1] is False
    assert run(Guard(TOOLS, {"mode": "unrestricted"}), "run_query")[1] is True
