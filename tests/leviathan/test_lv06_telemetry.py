import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "tools" / "leviathan"))
import lv06_telemetry as t


def row(path="/v1/chat/completions", method="POST", **kw):
    r = {"path": path, "method": method, "status": 200, "stream": True, "n_tools": 0, "max_tokens": 1000, "bytes_in": 100, "bytes_out": 500, "ttfb_s": 1.0, "duration_s": 2.0}
    r.update(kw)
    return r


def test_summary_counts_and_shares():
    rows = [row(n_tools=3, ttfb_s=0.5), row(stream=False, ttfb_s=1.5, duration_s=4.0), row(status=500),
            row(path="/health", method="GET", status=503, stream=None, ttfb_s=None, max_tokens=None)]
    s = t.summarize(rows)
    assert s["rows"] == 4 and s["request_rows"] == 3
    assert s["paths"] == {"POST /v1/chat/completions": 3, "GET /health": 1}
    assert s["status"] == {"200": 2, "500": 1}
    assert s["stream_share"] == 0.667 and s["tool_request_share"] == 0.333
    assert s["ttfb_s"]["max"] == 1.5 and s["duration_s"]["max"] == 4.0


def test_empty():
    s = t.summarize([])
    assert s["request_rows"] == 0 and s["stream_share"] is None and s["ttfb_s"]["p50"] is None
