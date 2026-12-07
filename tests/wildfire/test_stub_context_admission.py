"""FOXFIRE ASCENSION Part E2: the stub engine applies the server's admission check (request_image.cpp: prompt + max_tokens within the context minus CTX_SLACK), so the end-to-end
certification reproduces the FLIGHTCHECK E-A failure. Before: the stub answered the 64.8K-token rt-32k prompts at --max-context 40960 with 200 (len/4 estimate, no check) and the q and
lat cells certified; the real engine answered HTTP 400."""
import pathlib
import signal
import sys
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "tools" / "wildfire"))
from flightcheck.conftest import sandbox  # noqa: E402,F401
import flightcheck.plan_runner as pr  # noqa: E402
import task_eval as te  # noqa: E402
FLAGS = ["--max-context", "40960", "--spec", "2", "--prefill", "256", "--max-running", "4"]
def post(sb, task):
    st, doc = pr.http_json(sb.port, "POST", "/v1/chat/completions", {"messages": te.messages(task), "max_tokens": te.MAX_NEW[task["kind"]], "stream": False}, timeout=60)
    return st, doc
def test_the_old_32k_retrieval_prompt_is_refused_with_400_and_the_corrected_one_is_answered(sandbox):
    p = pr.start_server(sandbox, flags=FLAGS)
    try:
        st, doc = post(sandbox, te.task_by_id("rt-32k-d25"))
        assert st == 400, (st, doc)
        st2, doc2 = post(sandbox, te.task_by_id("rt-32k-d25-v2"))
        assert st2 == 200 and doc2["usage"]["prompt_tokens"] == 32679
    finally:
        p.send_signal(signal.SIGINT)
        p.wait(30)
    out = (sandbox.tmp / "server.stdout").read_text()
    assert "pp=64781/0c  tg=0  end=error" in out
def test_a_128k_prompt_needs_the_128k_context(sandbox):
    p = pr.start_server(sandbox, flags=["--max-context", "131072", "--spec", "2", "--prefill", "256", "--max-running", "4"])
    try:
        st, doc = post(sandbox, te.task_by_id("rt-128k-d75-v3"))
        assert st == 200 and doc["usage"]["prompt_tokens"] == 130720
    finally:
        p.send_signal(signal.SIGINT)
        p.wait(30)
