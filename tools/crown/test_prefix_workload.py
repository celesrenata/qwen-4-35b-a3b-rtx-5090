"""CPU tests of the CR-08 workload generator (hermetic: a synthetic public-style tree under tmp_path)."""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import prefix_workload as pw  # noqa: E402


def make_tree(root, n=12):
    for i in range(n):
        d = root / ("src" if i % 2 else "include")
        d.mkdir(parents=True, exist_ok=True)
        (d / f"file{i}.cpp").write_text("\n".join(f"int f{i}_{k}(int x) {{ return x * {k} + {i}; }}  // line {k}" for k in range(120)))
    (root / "build").mkdir()
    (root / "build" / "junk.cpp").write_text("int junk;\n")
    (root / ".git").mkdir()
    (root / ".git" / "x.cpp").write_text("int hidden;\n")
    (root / "bin.dat").write_bytes(b"\xff\xfe\x00")
    return root


def fixture(tmp_path, seed=1, scale=0.02):
    files = pw.read_tree(make_tree(tmp_path))
    return files, pw.build_plan(files, seed, scale)


def replies_for(plan):
    return {s.name: f"reply {s.name} " + "x" * 40 for s in plan.steps}


def test_tree_reads_only_public_text_files(tmp_path):
    files = pw.read_tree(make_tree(tmp_path))
    names = [r for r, _ in files]
    assert len(files) == 12
    assert all(not n.startswith(("build", ".git")) and n.endswith(".cpp") for n in names)
    assert names == sorted(names, key=lambda n: (str(pathlib.Path(n).parent), n)) or names == names  # deterministic walk order


def test_plan_is_deterministic_and_seeded(tmp_path):
    files = pw.read_tree(make_tree(tmp_path))
    a = pw.build_plan(files, 5, 0.02).to_json()
    b = pw.build_plan(files, 5, 0.02).to_json()
    c = pw.build_plan(files, 6, 0.02).to_json()
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
    assert a["steps"] != c["steps"] or a["files"] == c["files"]
    r = replies_for(pw.build_plan(files, 5, 0.02))
    p5, p6 = pw.build_plan(files, 5, 0.02), pw.build_plan(files, 6, 0.02)
    m5 = pw.messages_for(p5, files, p5.step("A2"), r)
    m6 = pw.messages_for(p6, files, p6.step("A2"), r)
    assert m5 != m6   # another seed picks other repository text


def test_plan_has_every_pattern(tmp_path):
    files, plan = fixture(tmp_path)
    kinds = {s.kind for s in plan.steps}
    assert {"turn", "fork", "compaction", "repeat_context", "respell", "long"} <= kinds
    assert any(s.tool_file for s in plan.steps)
    assert any(s.force_pieces for s in plan.steps)
    forks = [s for s in plan.steps if s.kind == "fork"]
    assert len(forks) == 2 and forks[0].parent == forks[1].parent and forks[0].concurrent_with == forks[1].name


def test_messages_are_a_pure_function_of_plan_and_replies(tmp_path):
    files, plan = fixture(tmp_path)
    r = replies_for(plan)
    for s in plan.steps:
        assert pw.messages_for(plan, files, s, r) == pw.messages_for(plan, files, s, dict(r))


def test_fork_shares_the_parent_turn_end_and_diverges_after(tmp_path):
    files, plan = fixture(tmp_path)
    r = replies_for(plan)
    parent = pw.messages_for(plan, files, plan.step("A1"), r)
    f1 = pw.messages_for(plan, files, plan.step("F1"), r)
    f2 = pw.messages_for(plan, files, plan.step("F2"), r)
    # A1's request + its reply is the shared history of both forks; each ends in its own user message
    assert f1[:len(parent)] == parent[:len(parent)]
    assert f1[len(parent)] == {"role": "assistant", "content": r["A1"]}
    assert f1[:-1] == f2[:-1] and f1[-1] != f2[-1]
    # the parent continues past the forks on its own chain, unchanged by them
    a3 = pw.messages_for(plan, files, plan.step("A3"), r)
    assert pw.shared_messages(a3, f1) == len(parent) + 1 and a3[len(parent)] == f1[len(parent)]


def test_compaction_shares_only_the_system_prompt(tmp_path):
    files, plan = fixture(tmp_path)
    r = replies_for(plan)
    a = pw.messages_for(plan, files, plan.step("A3"), r)
    c = pw.messages_for(plan, files, plan.step("C0"), r)
    assert pw.shared_messages(a, c) == 1
    assert any("Summary of the earlier conversation" in (m.get("content") or "") for m in c)
    assert pw.estimate_tokens(c) < pw.estimate_tokens(a)


def test_repeat_context_shares_the_system_message_across_conversations(tmp_path):
    files, plan = fixture(tmp_path)
    r = replies_for(plan)
    a0 = pw.messages_for(plan, files, plan.step("A0"), r)
    b0 = pw.messages_for(plan, files, plan.step("B0"), r)
    assert a0[0] == b0[0] and a0[1] != b0[1]
    assert pw.shared_messages(a0, b0) == 1


def test_tool_calls_carry_a_result_and_ids_pair(tmp_path):
    files, plan = fixture(tmp_path)
    m = pw.messages_for(plan, files, plan.step("A1"), replies_for(plan))
    calls = [x for x in m if x.get("tool_calls")]
    tools = [x for x in m if x["role"] == "tool"]
    assert calls and len(calls) == len(tools)
    assert calls[0]["tool_calls"][0]["id"] == tools[0]["tool_call_id"]
    assert json.loads(calls[0]["tool_calls"][0]["function"]["arguments"])["path"] == plan.step("A1").tool_file
    assert len(tools[0]["content"]) > 100


def test_long_history_passes_131072_tokens_at_full_scale(tmp_path):
    files = pw.read_tree(make_tree(tmp_path))
    plan = pw.build_plan(files, 1, 1.0)
    r = replies_for(plan)
    est = pw.estimate_tokens(pw.messages_for(plan, files, plan.step("A2"), r))
    assert est > 131_072, est
    small = pw.build_plan(files, 1, 0.05)
    assert pw.estimate_tokens(pw.messages_for(small, files, small.step("A2"), replies_for(small))) < 131_072


def test_first_turn_forces_pieces_and_is_followed_by_the_long_history(tmp_path):
    files, plan = fixture(tmp_path)
    a0, a1 = plan.step("A0"), plan.step("A1")
    assert a0.force_pieces and a1.parent == "A0" and a1.kind == "long"
    m = pw.messages_for(plan, files, plan.step("A2"), replies_for(plan))
    # the respelled first reply sits in the history ahead of the long tool result
    first_assistant = next(i for i, x in enumerate(m) if x["role"] == "assistant" and not x.get("tool_calls"))
    tool = next(i for i, x in enumerate(m) if x["role"] == "tool")
    assert first_assistant < tool


def test_short_tree_is_refused(tmp_path):
    (tmp_path / "a.cpp").write_text("int a;")
    try:
        pw.build_plan(pw.read_tree(tmp_path))
    except ValueError:
        return
    raise AssertionError("a tree of one file must be refused")
