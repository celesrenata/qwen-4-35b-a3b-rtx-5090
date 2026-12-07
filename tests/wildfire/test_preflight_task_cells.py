"""FOXFIRE ASCENSION Part E2: the preflight context check must resolve the requests of a `task_eval.py run` cell, and the corrected E-A prompts must fit with headroom.
The defect (FLIGHTCHECK E-A): the q cell (`task_eval run` without --tasks: all 14 graded tasks) and the lat cell (`--tasks rt-32k-d25,rt-32k-d75`) carried their tasks in the argv and in a
top-level `tasks` field, but preflight read only `workload.tasks`: no request was resolved, so the context check passed vacuously. The v1 `rt-32k-*` haystacks (12 tokens a sentence assumed,
about 24 real) are 64.8K tokens against a 40,960 context: the server answered HTTP 400 and the plan froze, authorized and ran. The tests reproduce it with the frozen cell documents."""
import json
import pathlib
import sys
import pytest
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "tools" / "wildfire"))
import preflight as pf  # noqa: E402
import task_eval as te  # noqa: E402
ROOT = HERE.parents[1]
class CharEncoder:
    """Stand-in encoder at the measured density of the haystack text (64,781 real tokens for the v1 rt-32k-d25 prompt): characters / 3.58."""
    def count(self, messages, tools=None):
        return int(sum(len(m["content"]) for m in messages) / 3.58) + 12
ENC = CharEncoder()
def ea_cell(cid: str) -> dict:
    cells = json.loads((ROOT / "results/wildfire/wildfire2/plan-e-cells-v2.json").read_text())["cells"]
    return next(c for c in cells if c["id"] == cid)
def check(cell: dict) -> list[str]:
    return pf.check_cells([cell], encoder=ENC, slack=8)
# ---------------------------------------------------------------------------------------------------------------------------------- the frozen cells are refused
def test_the_frozen_ea_latency_cell_is_refused_for_its_64k_prompts():
    errs = check(ea_cell("wf2e-lat-c256-upgl"))
    assert any("rt-32k-d25" in e and "over context" in e for e in errs), errs
    assert any("labelled 32K" in e for e in errs), errs
def test_the_frozen_ea_quality_cell_is_refused_without_a_tasks_flag():
    errs = check(ea_cell("wf2e-q-c256-upgl"))
    assert any("rt-32k-d75" in e and "over context" in e for e in errs), errs
    assert any("rt-8k-d25" in e and "labelled 8K" in e for e in errs), "the v1 8K haystack is 15.7K tokens"
def test_the_tasks_a_cell_runs_come_from_its_argv_and_a_disagreeing_declaration_is_refused():
    cell = dict(ea_cell("wf2e-lat-c256-upgl"))
    assert [r["id"] for r in pf.cell_requests(cell)] == ["rt-32k-d25", "rt-32k-d75"]
    cell["tasks"] = ["rt-32k-d25"]
    assert any("declares tasks" in e for e in check(cell))
def test_a_task_client_cell_whose_requests_cannot_be_resolved_does_not_pass_vacuously():
    cell = {"id": "x", "mode": "serve", "engine_key": "UPGL", "argv": ["${FOXFIRE_PY}", "tools/wildfire/spec_bench_client.py", "--label", "32K", "--", "serve", "--max-context", "32768"]}
    assert any("no request could be resolved" in e for e in check(cell)), "spec_bench_client with no --items and no declared workload"
# ---------------------------------------------------------------------------------------------------------------------------------- the corrected tasks pass with headroom
def corrected(cid="wf2e-lat-c256-upgl", tasks=("rt-32k-d25-v2", "rt-32k-d75-v2"), ctx=40960):
    cell = json.loads(json.dumps(ea_cell(cid)))
    a = cell["argv"]
    if "--tasks" in a:
        a[a.index("--tasks") + 1] = ",".join(tasks)
    else:
        a.insert(a.index("--out") + 2, "--tasks")
        a.insert(a.index("--tasks") + 1, ",".join(tasks))
    cell["tasks"] = list(tasks)
    cell["preflight"] = {"context_headroom": dict(pf.CONTEXT_HEADROOM)}
    return cell
def test_fitted_32k_tasks_pass_in_40960_with_the_declared_headroom():
    assert check(corrected()) == []
def test_headroom_counts_the_reasoning_budget_the_wrapup_and_eos():
    r = {"id": "t", "messages": [{"role": "user", "content": "x"}], "max_new": 64, "label": None, "declared": None, "n_ids": 40960 - 8 - 64 - 100}
    assert pf.context_errors(dict(r), 40960, 8, ENC) == [], "the old rule (prompt + max_new + slack) passes this request"
    errs = pf.context_errors(dict(r), 40960, 8, ENC, headroom=dict(pf.CONTEXT_HEADROOM))
    assert errs and "reasoning" in errs[0] and "wrap-up" in errs[0] and "EOS" in errs[0], errs
def test_a_headroom_declaration_below_the_server_constants_is_refused():
    cell = corrected()
    cell["preflight"] = {"context_headroom": {"reasoning_budget": 0, "wrapup": 0, "eos": 0}}
    assert any("context_headroom" in e for e in check(cell))
# ---------------------------------------------------------------------------------------------------------------------------------- the 128K tasks and the authoritative tokenizer
def test_the_128k_tasks_exist_with_fitted_sentence_counts_and_distinct_needles():
    ids = {t["id"]: t for t in te.retrieval_tasks_v3()}
    assert set(ids) == {"rt-128k-d25-v3", "rt-128k-d75-v3"}
    old = {t["answer"] for t in te.retrieval_tasks()}
    assert {t["answer"] for t in te.retrieval_tasks_v2()} == old, "v2 keeps the v1 needles"
    assert len({t["answer"] for t in ids.values()}) == 2 and not ({t["answer"] for t in ids.values()} & old)
    assert te.task_by_id("rt-128k-d25-v3")["label_tokens"] == 131072
def test_the_128k_tasks_fit_131072_with_the_full_headroom_and_the_corrected_32k_tasks_fit_the_label():
    errs = pf.check_cells([corrected("wf2e-lat-c256-upgl", ("rt-128k-d25-v3", "rt-128k-d75-v3"))], encoder=ENC, slack=8)
    assert any("over context" in e for e in errs), "at the 32K arm's 40,960 context a 128K prompt is refused"
def _real_encoder():
    try:
        return pf.default_encoder()
    except pf.PreflightError:
        pytest.skip("the authoritative Qwen4 encoder (pack + checkpoint) is not in this checkout")
def test_actual_qwen4_tokenizer_counts_of_the_old_and_the_corrected_prompts():
    enc = _real_encoder()
    old = {t["id"]: enc.count(te.messages(t)) for t in te.retrieval_tasks()}
    assert 64_000 < old["rt-32k-d25"] < 65_500 and 64_000 < old["rt-32k-d75"] < 65_500, "the 64.8K prompts that returned HTTP 400"
    for t in te.retrieval_tasks_v2():
        n = enc.count(te.messages(t))
        assert n <= t["label_tokens"] - te.RETRIEVAL_V2_RESERVE, (t["id"], n)
    for t in te.retrieval_tasks_v3():
        n = enc.count(te.messages(t))
        total = n + te.MAX_NEW["retrieval"] + 8 + sum(pf.CONTEXT_HEADROOM.values())
        assert total <= t["label_tokens"] and t["label_tokens"] - total < 600, (t["id"], n, total)
def test_the_real_encoder_refuses_the_frozen_cells_and_accepts_the_corrected_ones():
    enc = _real_encoder()
    assert any("over context" in e for e in pf.check_cells([ea_cell("wf2e-lat-c256-upgl")], encoder=enc, slack=8))
    assert pf.check_cells([corrected()], encoder=enc, slack=8) == []
    c128 = corrected("wf2e-lat-c256-upgl", ("rt-128k-d25-v3", "rt-128k-d75-v3"))
    c128["argv"] = [x if x != "40960" else "131072" for x in c128["argv"]]
    assert pf.check_cells([c128], encoder=enc, slack=8) == []
