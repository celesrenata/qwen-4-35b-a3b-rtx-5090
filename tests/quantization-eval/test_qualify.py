"""CPU-only tests for qualify/seeds (Task 12.3; Req 12.3-12.6)."""
import pytest
from foxfire_eval import qualify as q, seeds as s
PLAN = "Multiple seeds (at least {n} seeds).\nQ3 pass: mean KLD no worse than {k} above ref, needle within {d} of BF16. Thresholds are proposals [H], then frozen."
def plan(tmp_path, n="three", k="0.02", d="1"):
    p = tmp_path / "plan.md"
    p.write_text(PLAN.format(n=n, k=k, d=d))
    return p
def runs(n):
    return [q.SeedRun(seed=i, validated_tasks=10 + i, gpu_hours=2.0) for i in range(n)]
def test_fewer_than_three_seeds_not_promotable(tmp_path):
    r = q.qualify_pack("p", runs(2), plan(tmp_path), tmp_path / "l.md")
    assert not r.promotable and r.seeds_completed == 2 and r.seeds_required == 3
    assert "NOT PROMOTABLE" in q.report(r)
    assert q.qualify_pack("p", runs(3), plan(tmp_path), tmp_path / "l.md").promotable
def test_duplicate_seeds_counted_once(tmp_path):
    assert q.qualify_pack("p", runs(2) + runs(2), plan(tmp_path), tmp_path / "l.md").seeds_completed == 2
def test_thresholds_read_from_plan(tmp_path):
    c = s.parse_plan(plan(tmp_path, n="five", k="0.05", d="2"))
    assert (c.seeds_required, c.kld_margin, c.needle_margin, c.thresholds_source) == (5, 0.05, 2, "hypothesis")
    assert not q.qualify_pack("p", runs(4), plan(tmp_path, n="five"), tmp_path / "l.md").promotable
    assert q.qualify_pack("p", runs(5), plan(tmp_path, n="five"), tmp_path / "l.md").promotable
def test_real_plan_parses():
    assert s.parse_plan().seeds_required == 3
def test_variance_and_rate(tmp_path):
    r = q.qualify_pack("p", [q.SeedRun(1, 10, 2.0), q.SeedRun(2, 20, 2.0), q.SeedRun(3, 30, 2.0)], plan(tmp_path), tmp_path / "l.md")
    assert r.metrics["tasks_per_gpu_hour_mean"] == pytest.approx(10.0)
    assert r.metrics["tasks_per_gpu_hour_variance"] == pytest.approx(25.0)
def test_criteria_change_logged_once(tmp_path):
    from foxfire_quantize import ledger
    L = tmp_path / "l.md"
    q.qualify_pack("p", runs(3), plan(tmp_path), L)
    q.qualify_pack("p", runs(3), plan(tmp_path), L)
    assert len(ledger.read_entries(L)) == 1
    q.qualify_pack("p", runs(3), plan(tmp_path, k="0.03"), L)
    e = ledger.read_entries(L)
    assert len(e) == 2 and e[1]["outcome"] == "criteria changed" and e[1]["inputs"]["previous"]["kld_margin"] == 0.02
