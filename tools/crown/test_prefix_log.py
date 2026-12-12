"""The CR-08 log parsers against lines built exactly as the engine's format strings build them (qfn_slots.cpp, request_restore.cpp,
request_finish.cpp, kv_line.hpp), and against the copies the matrix script keeps."""
import pathlib, re, sys

sys.path.insert(0, str(pathlib.Path(__file__).parent))
import prefix_log as pl  # noqa: E402

SHARE_LINE = ("[00:01:02] basalt serve: host K/V share: slot %d reuses %lld positions of slot %d's checkpoint: %lld of %lld layers shared, "
              "%lld chunk mappings without a copy, %.2f MiB of boundary copied, pool %+.1f MiB (%.1f of %.0f MiB committed, %lld chunks shared)")
RESPELL_LINE = ("basalt serve: prompt kept the ids of %s from token %lld on: the same bytes in other pieces "
                "(%+lld tokens; %lld held ids, %lld of them past the first difference)")
DONE_LINE = ("basalt serve: prompt %lld tokens = %lld reused + %s read in %.0f ms (%.1f tok/s), %lld generated in %.0f ms (%.1f tok/s), "
             "drafts accepted %lld of %lld, %zu checkpoints%s")


def c(fmt, *a):
    """printf for the %lld %zu %+lld %.nf %s forms these strings use"""
    return re.sub(r"%([+.\d]*)(?:lld|zu)", r"%\1d", fmt) % a


def test_share_line():
    line = c(SHARE_LINE, 1, 20480, 0, 10, 10, 30, 0.84, 2.0, 120.0, 32768, 30)
    got = pl.share_lines("noise\n" + line + "\nmore")
    assert got == [dict(slot=1, positions=20480, source=0, layers_shared=10, layers=10, chunks=30, boundary_mib=0.84)]


def test_respell_line_and_checkpoint_source():
    for src in ("slot 1", "a checkpoint of slot 0", "the live conversation", "a checkpoint of the live conversation"):
        line = c(RESPELL_LINE, src, 3, -35, 140005, 140002)
        got = pl.respell_lines(line)
        assert got == [dict(source=src, at=3, delta=-35, held=140005, past_first_difference=140002)], src


def test_done_line_reads_reuse_and_keeps_prefill_apart_from_decode():
    line = c(DONE_LINE, 150000, 148000, "2000", 900, 2222.2, 96, 410, 234.1, 0, 0, 3, "")
    got = pl.done_lines(line)
    assert got == [dict(prompt=150000, reused=148000, read=2000, of=2000, prefill_ms=900.0, prefill_tok_s=2222.2, generated=96, decode_ms=410.0, decode_tok_s=234.1)]
    cancelled = c(DONE_LINE, 150000, 100, "30 of 149900", 5, 1.0, 0, 0, 0.0, 0, 0, 3, " (cancelled)")
    assert pl.done_lines(cancelled)[0]["read"] == 30 and pl.done_lines(cancelled)[0]["of"] == 149900


def test_pool_and_ledger_lines():
    log = ("basalt serve: KV ledger: admitted 0 of 2 slots, active 0, logical 131072 tokens, committed 32 tokens, host 80.0 MiB committed (budget 16384.0 MiB, "
           "fragmentation 0.1 MiB), hot 40960 cells per layer = 1.0 MiB, workspace 3.0 MiB\n"
           "basalt serve: host K/V: slot 0 backs 31000 cells (was 7280) in 20 ranges; pool 400.0 of 16384 MiB committed, 0 commits short\n"
           "basalt serve: host K/V: slot 0 gives back 320.0 MiB (31000 -> 7280 cells); pool 80.0 of 16384 MiB committed\n")
    assert pl.ledger_boot_mib(log) == 80.0 and pl.pool_last_mib(log) == 80.0
    assert pl.pool_last_mib("nothing") is None and pl.ledger_boot_mib("nothing") is None


def test_the_engine_source_still_prints_these_lines():
    src = pathlib.Path("/tmp/wt-crown-mem")
    if not (src / "src").exists():
        return
    slots = (src / "src/models/qwen4exp/serve/qfn_slots.cpp").read_text()
    rest = (src / "src/program/serve/request_restore.cpp").read_text()
    fin = (src / "src/program/serve/request_finish.cpp").read_text()
    assert "host K/V share: slot %d reuses %lld positions of slot %d's checkpoint: %lld of %lld layers shared" in slots
    assert "%lld chunk mappings without a copy, %.2f MiB of boundary copied" in slots
    assert "the same bytes in other pieces" in rest and "(%+lld tokens; %lld held ids, %lld of them past the first difference)" in rest
    assert "prompt %lld tokens = %lld reused + %s read in %.0f ms (%.1f tok/s)" in fin


def test_matrix_script_keeps_the_same_patterns():
    here = pathlib.Path(__file__).resolve().parents[1] / "leviathan" / "basin_matrix.py"
    text = here.read_text()
    for name in ("SHARE", "RESPELL"):
        m = re.search(r'^%s = re\.compile\(r"(.*)"\)$' % name, text, re.M)
        assert m, name
        assert m.group(1) == getattr(pl, name).pattern, name
