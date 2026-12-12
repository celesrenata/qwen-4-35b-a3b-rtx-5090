"""Strict graders for the multi-turn benchmark. Every graded turn gets per-item scores in [0,1]; the turn score is the minimum; a task is
validated only when every graded turn scores 1.0 (the corpus convention in inkcmp/analyze.py). Nothing here gives partial credit for prose,
an echoed question or a right value outside an `ANSWER:` line.
"""
import re
ANSWER_RE = re.compile(r"^[ \t]*ANSWER:[ \t]*(.+?)[ \t]*$", re.M)
def extract_answer(reply):
    """the value on the last line that starts with `ANSWER:`, else None; the `<value>` placeholder never counts"""
    m = ANSWER_RE.findall(reply or "")
    if not m:
        return None
    v = m[-1].strip().strip("`").strip()
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    v = v.strip()
    return None if v in ("", "<value>") else v
def _fact_line(reply, n):
    for line in (reply or "").splitlines():
        if re.match(rf"^[ \t]*(?:[-*][ \t]*)?FACT[ \t]+{n}[ \t]*:", line):
            return line
    return None
def grade_turn(turn, reply, tool_calls=None):
    """-> {"score": min of items, "items": {name: 0|1}, "error": str|None}; `tool_calls` is the list of {"name", "args"} the model made"""
    items, err = {}, None
    e = turn.expected
    if e is None:
        return {"score": 1.0, "items": {}, "error": None}
    if e["kind"] == "answer":
        got = extract_answer(reply)
        items["answer"] = 1.0 if got is not None and got == str(e["value"]) else 0.0
        if got is None:
            err = "no ANSWER line"
        elif items["answer"] == 0.0:
            err = f"wrong answer {got[:60]!r}"
    else:
        for i, v in enumerate(e["values"]):
            line = _fact_line(reply, i + 1)
            ok = line is not None and re.search(rf"(?<![\w./-]){re.escape(str(v))}(?![\w./-])", line.split(":", 1)[1]) is not None
            items[f"fact{i + 1}"] = 1.0 if ok else 0.0
        if min(items.values()) == 0.0:
            err = "summary misses " + ",".join(k for k, s in items.items() if s == 0.0)
    if turn.live:
        calls = [c for c in (tool_calls or []) if c.get("name") == turn.live["tool"]]
        items["call_tool"] = 1.0 if calls else 0.0
        items["call_arg"] = 1.0 if any(str((c.get("args") or {}).get(turn.live["key"], "")).strip() == turn.live["expect"] for c in calls) else 0.0
        if items["call_tool"] == 0.0 or items["call_arg"] == 0.0:
            err = err or "tool call missing or wrong"
    return {"score": min(items.values()), "items": items, "error": err}
def validate_task(task, turn_grades):
    """every turn of the task graded, every item 1.0; a turn with no grade (no reply, an HTTP error) fails the task"""
    for n in task.turns:
        g = turn_grades.get(n)
        if g is None or g["score"] < 1.0:
            return False
    return True
