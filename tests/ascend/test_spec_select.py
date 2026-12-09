import pathlib, sys
import pytest
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "ascend"))
import spec_select as S


def pick(**kw):
    base = dict(uncached=1000, workload="text", concurrency=1, out_tokens=256)
    base.update(kw)
    return S.select(base["uncached"], base["workload"], base["concurrency"], base["out_tokens"], **{k: v for k, v in kw.items() if k in ("resident", "override")}).strategy


def test_dflash_is_the_default_for_free_text_and_code_at_every_load():
    for c in (1, 2, 4, 6):
        assert pick(workload="text", concurrency=c) == "dflash2"
        assert pick(workload="code", concurrency=c) == "dflash2"


def test_tool_calls_pick_mtp_only_at_low_load():
    assert pick(workload="tool", concurrency=1, out_tokens=512) == "mtp1207"
    assert pick(workload="tool", concurrency=6, out_tokens=512) == "dflash2"


def test_mtp_priming_keeps_it_out_of_short_answers_on_long_prompts():
    assert pick(workload="tool", concurrency=1, uncached=32768, out_tokens=40) != "mtp1207"


def test_only_one_drafter_resident():
    assert pick(workload="tool", concurrency=1, out_tokens=512, resident=("native", "dflash2")) == "dflash2"
    assert pick(workload="text", concurrency=6, resident=("native", "mtp1207")) == "native"      # MTP loses to native at six sessions
    assert pick(workload="text", concurrency=1, resident=("native",)) == "native"


def test_override_wins_and_is_validated():
    assert S.select(1000, "text", 6, 256, override="native").strategy == "native"
    assert S.select(1000, "tool", 1, 256, override="dflash2").strategy == "dflash2"
    with pytest.raises(ValueError):
        S.select(1000, "text", 1, 256, resident=("native", "dflash2"), override="mtp1207")
    with pytest.raises(ValueError):
        S.select(1000, "text", 1, 256, override="bogus")
