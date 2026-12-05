"""ghostwire_d2h on a synthetic nsys sqlite: 3 layers x 2 chunks of T x 2048 x 4 B pinned copies on one stream, plus small pageable copies."""
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import ghostwire_d2h as gw  # noqa: E402

NAMES = ["cudaEventRecord_v3020", "cudaStreamWaitEvent_v3020", "cudaMemcpyAsync_v3020", "cudaStreamSynchronize_v3020", "cudaEventSynchronize_v3020"]
ROW = 2048 * 4


def make_db(path, hidden_rows=(256, 256, 100), layers=3, with_hyp=True):
    con = sqlite3.connect(path)
    con.executescript(
        "create table StringIds(id integer primary key, value text);"
        "create table CUPTI_ACTIVITY_KIND_RUNTIME(start int, end int, eventClass int, globalTid int, correlationId int, nameId int, returnValue int, callchainId int);"
        "create table CUPTI_ACTIVITY_KIND_MEMCPY(start int, end int, streamId int, correlationId int, bytes int, copyKind int, srcKind int, dstKind int);")
    con.executemany("insert into StringIds values (?,?)", list(enumerate(NAMES)))
    rt, mc, t, corr = [], [], 0, 0

    def api(name, d=10, tid=1):
        nonlocal t, corr
        corr += 1
        rt.append((t, t + d, 0, tid, corr, NAMES.index(name), 0, 0))
        t += d + 5
        return corr, t - d - 5
    if with_hyp:
        for rows in hidden_rows:
            for _ in range(layers):
                api("cudaEventRecord_v3020")
                api("cudaStreamWaitEvent_v3020")
                c, s = api("cudaMemcpyAsync_v3020")
                mc.append((s + 20, s + 120, 26, c, rows * ROW, 2, 2, 1))      # device -> pinned
                api("cudaEventRecord_v3020")
                api("cudaStreamSynchronize_v3020", d=40)                        # the routing read, a different stream
    c, s = api("cudaMemcpyAsync_v3020")
    mc.append((s + 20, s + 30, 7, c, 64, 2, 2, 0))                              # small device -> pageable control copy
    con.executemany("insert into CUPTI_ACTIVITY_KIND_RUNTIME values (?,?,?,?,?,?,?,?)", rt)
    con.executemany("insert into CUPTI_ACTIVITY_KIND_MEMCPY values (?,?,?,?,?,?,?,?)", mc)
    con.commit()
    con.close()


def test_histogram_geometry_and_pattern(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    r = gw.analyse(str(db), hidden=2048, chunk=256)
    assert r["d2h_copies"] == 3 * 3 + 1
    assert r["d2h_bytes"] == 3 * 2 * 256 * ROW + 3 * 100 * ROW + 64
    h = r["hypothesis"]
    assert h["matching_copies"] == 9 and h["tokens_per_copy"] == {"100": 3, "256": 6}
    assert h["full_chunk_copies"] == 6 and h["tail_chunk_copies"] == 3
    assert h["share_of_d2h_bytes"] > 0.999
    assert r["per_stream"] == {"26": 9, "7": 1}
    assert r["memory_kinds"] == {"device->pinned": 9, "device->pageable": 1}
    assert r["api_patterns"] == {"cudaEventRecord > cudaStreamWaitEvent > cudaMemcpyAsync* > cudaEventRecord > cudaStreamSynchronize": 9}
    assert r["next_host_sync"]["cudaStreamSynchronize"]["count"] == 9
    assert r["issuing_api"] == {"cudaMemcpyAsync": 10}


def test_other_hidden_size_does_not_match(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db)
    r = gw.analyse(str(db), hidden=2560)                                         # 256 x 2048 x 4 is not a multiple of 2560 x 4 rows of 16+
    assert r["hypothesis"]["matching_bytes"] < r["d2h_bytes"] // 2


def test_trace_without_copies(tmp_path):
    db = tmp_path / "t.sqlite"
    make_db(db, with_hyp=False)
    r = gw.analyse(str(db))
    assert r["hypothesis"]["matching_copies"] == 0 and r["d2h_copies"] == 1
    assert gw.main([str(db)]) == 0
