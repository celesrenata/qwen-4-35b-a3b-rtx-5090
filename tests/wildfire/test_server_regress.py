"""server_regress: the harness passes the corrected stub and fails each injected-bug variant on its intended scenario; workload identity;
the O-02 33-token/54-token evidence is rejected when declared as 8K/256; the real serve package in --mock-engine mode (plumbing only)."""
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
sys.path.insert(0, str(ROOT / "tests" / "wildfire"))
import spectre_reconcile as sr  # noqa: E402
import stub_server as ss  # noqa: E402
from server_regress import compare, workload as wl  # noqa: E402
from server_regress.client import Client  # noqa: E402
from server_regress.runner import main as regress  # noqa: E402

MAIN = pathlib.Path(subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--git-common-dir"], capture_output=True, text=True).stdout.strip() or ".").resolve().parent
PROMPTS = {"eos": ["Reply with OK EOS@5", "Say hi EOS@9"]}          # stub-only: the toy model ends the turn at the marked token
COMMON = ["--prompts", "PROMPTS", "--max-tokens", "16", "--long-tokens", "400", "--needle-tokens", "400,800", "--settle-s", "0.25", "--ready-timeout", "20"]
from server_regress.scenarios import SCENARIOS  # noqa: E402
ALL = ",".join(SCENARIOS)
INTENDED = {  # bug -> (scenario that must fail, stub speculation on)
    "stale-kv-after-longer": ("seq-long-then-short", False),
    "slot-contamination-after-cancel": ("cancel-slot-reuse", False),
    "row-overrun-gt8": ("verify-rows-gt8", True),
    "cache-restored-on-trimmed-kv": ("cache-reuse", False),
    "lost-eos-under-speculation": ("eos", True),
    "ple-leak": ("ple-reused-slot", False),
}


@pytest.fixture(scope="module")
def prompts_file(tmp_path_factory):
    p = tmp_path_factory.mktemp("p") / "prompts.json"
    p.write_text(json.dumps(PROMPTS))
    return str(p)


def args(prompts_file):
    return [prompts_file if a == "PROMPTS" else a for a in COMMON]


class Live:
    def __init__(self, bugs=(), spec=False, log=None, **kw):
        self.stub = ss.Stub(bugs, spec, draft_log=log, **kw)

    def __enter__(self):
        return self.stub.start()

    def __exit__(self, *e):
        self.stub.stop()


@pytest.fixture(scope="module")
def reference(tmp_path_factory, prompts_file):
    out = tmp_path_factory.mktemp("ref")
    with Live(spec=True) as url:
        assert regress(["reference", "--base-url", url, "--scenarios", ALL, "--out", str(out)] + args(prompts_file)) == 0
    return out


def run(url, scenarios, out, ref, prompts_file, extra=()):
    rc = regress(["run", "--base-url", url, "--scenarios", scenarios, "--out", str(out), "--reference", str(ref)] + args(prompts_file) + list(extra))
    return rc, {s: json.loads((out / f"{s}.json").read_text()) for s in scenarios.split(",")}


def test_reference_has_manifest_and_no_cache_hits_needed(reference):
    assert compare.verify_manifest(reference) == []
    ref = json.loads((reference / "reference.json").read_text())
    assert len(ref["records"]) > 20 and all(r["status"] == 200 for r in ref["records"].values())


def test_corrected_stub_passes_every_scenario(tmp_path, reference, prompts_file):
    log, engine_log = tmp_path / "draft.log", tmp_path / "engine.stderr"
    engine_log.write_text("prefill 400 tokens in 2 chunks; experts streamed 10, on the CPU 7 (share 0.60)\n")
    with Live(spec=True, log=str(log)) as url:
        rc, res = run(url, ALL, tmp_path / "out", reference, prompts_file, ["--draft-log", str(log), "--engine-log", str(engine_log)])
    bad = {k: (v["mismatches"], v["failed_assertions"], v["workload"]["mismatches"]) for k, v in res.items() if v["status"] != "pass"}
    assert rc == 0 and not bad, bad
    assert compare.verify_manifest(tmp_path / "out") == []
    cache = {r["name"]: r["cached_tokens"] for r in res["cache-reuse"]["records"]}
    assert cache["chat-b-new-chat-same-system"] > 0 and cache["chat-a-continuation"] > 0       # read from the server, not inferred
    assert res["verify-rows-gt8"]["notes"]["draft_windows"]["width_hist"].get("4", 0) > 0          # the draft log shows width 4 windows


@pytest.mark.parametrize("bug", sorted(INTENDED))
def test_each_injected_bug_fails_its_intended_scenario(bug, tmp_path, reference, prompts_file):
    scenario, spec = INTENDED[bug]
    with Live([bug], spec=spec) as url:
        rc, res = run(url, scenario, tmp_path / "out", reference, prompts_file)
    assert rc == 1 and res[scenario]["status"] == "fail", (bug, res[scenario]["mismatches"], res[scenario]["failed_assertions"])
    assert res[scenario]["mismatches"] or res[scenario]["failed_assertions"]


def test_a_bug_does_not_fail_an_unrelated_scenario(tmp_path, reference, prompts_file):
    with Live(["ple-leak"], spec=False) as url:
        rc, res = run(url, "seq-short-then-long", tmp_path / "out", reference, prompts_file)
    assert rc == 0 and res["seq-short-then-long"]["status"] == "pass"


def test_forced_rejection_is_seen_in_the_draft_log(tmp_path, reference, prompts_file):
    log = tmp_path / "draft.log"
    with Live(spec=True, log=str(log), corrupt_drafts=True) as url:
        rc, res = run(url, "spec-rejection", tmp_path / "out", reference, prompts_file, ["--draft-log", str(log), "--expect-rejections"])
    assert rc == 0 and res["spec-rejection"]["notes"]["drafts"]["offered"] > res["spec-rejection"]["notes"]["drafts"]["accepted"]
    with Live(spec=True, log=str(tmp_path / "d2.log")) as url:           # natural run with all drafts accepted: the forced-rejection claim fails
        rc, res = run(url, "spec-rejection", tmp_path / "out2", reference, prompts_file, ["--draft-log", str(tmp_path / "d2.log"), "--expect-rejections"])
    assert rc == 1


def test_missing_reference_key_is_a_failure(tmp_path, reference, prompts_file):
    with Live(spec=False) as url:
        rc, res = run(url, "six-sessions", tmp_path / "out", reference, prompts_file, ["--max-tokens", "17"])
    assert rc == 1 and any("no reference" in m for m in res["six-sessions"]["mismatches"])


def test_server_child_mode_starts_runs_and_stops(tmp_path, reference, prompts_file):
    cmd = [sys.executable, str(ROOT / "tests" / "wildfire" / "stub_server.py"), "--port", "18417"]
    rc = regress(["run", "--base-url", "http://127.0.0.1:18417", "--scenarios", "six-sessions", "--out", str(tmp_path / "o"), "--reference", str(reference)]
                 + args(prompts_file) + ["--"] + cmd)
    assert rc == 0
    assert json.loads((tmp_path / "o" / "run.json").read_text())["server_stop"]["returncode"] == 0
    assert not Client("http://127.0.0.1:18417").healthy()


def test_reference_restart_cmd_runs_before_each_request(tmp_path, prompts_file):
    marker = tmp_path / "restarts"
    with Live() as url:
        rc = regress(["reference", "--base-url", url, "--scenarios", "seq-short-then-long", "--out", str(tmp_path / "r"), "--restart-cmd", f"sh -c 'echo x >> {marker}'"]
                     + args(prompts_file))
    assert rc == 0 and len(marker.read_text().split()) == 3     # 4 requests, the repeated long prompt is issued once


def test_usage_errors():
    assert regress(["run", "--scenarios", "all"]) == 2
    with pytest.raises(SystemExit):
        regress(["reference", "--scenarios", "nope", "--out", "/tmp/x"])


# ---------------------------------------------------------------- workload identity
O02 = {"prompt_tokens": 33, "generated_tokens": 54, "end": "stop", "max_tokens": 64}                      # serve_probe_v2 evidence shape
DECLARED_8K_256 = {"prompt_tokens": 7663, "max_tokens": 256, "generated_tokens": 256, "end": "length"}


def test_o02_server_evidence_declared_as_8k_256_is_rejected():
    r = wl.check_workload(DECLARED_8K_256, O02)
    assert not r["valid"] and r["status"] == "invalid_workload"
    keys = " ".join(r["mismatches"])
    for k in ("prompt_tokens", "max_tokens", "generated_tokens", "end"):
        assert k in keys, r


def test_o02_evidence_is_accepted_when_declared_as_what_it_was():
    assert wl.check_workload({"prompt_tokens": 33, "max_tokens": 64, "generated_tokens": 54, "end": "stop"}, O02)["valid"]


RAW = MAIN / "results/overdrive/raw/co-w1-r1"


@pytest.mark.skipif(not (RAW / "o-02-spectre-controls/sp-s-on.draft.log").exists(), reason="Campaign O raw evidence (gitignored) is not in this checkout")
def test_o02_real_evidence_is_rejected_when_declared_as_8k_256():
    """The committed-to-disk O-02 server evidence itself (sp-s-on): 33-token prompt (serve_probe_v2 completion step), draft-log widths 1/2/4."""
    import spec_counters
    line = next(l for l in (RAW / "executor-o-02-spectre-controls/run-sp-s-on.log").read_text().splitlines() if '"step": "completion"' in l)
    comp = json.loads(line.split("FOXFIRE_MEASURE ", 1)[1])
    hist = spec_counters.parse_draft_log((RAW / "o-02-spectre-controls/sp-s-on.draft.log").read_text())["width_hist"]
    observed = {"prompt_tokens": comp["prompt_tokens"][0], "width_hist": hist}
    assert observed["prompt_tokens"] == 33 and set(hist) == {1, 2, 4}
    r = wl.check_workload({"prompt_tokens": 7663, "prompt_tokens_min": 7400, "max_verify_width": 4}, observed)
    assert not r["valid"] and any(m.startswith("prompt_tokens:") for m in r["mismatches"])
    assert wl.check_workload({"prompt_tokens": 33, "max_verify_width": 4}, observed)["valid"]


def test_declared_but_unobserved_is_a_mismatch():
    r = wl.check_workload({"prompt_tokens": 100, "end": "stop"}, {})
    assert not r["valid"] and len(r["mismatches"]) == 2


def test_ranges_and_width():
    assert wl.check_workload({"prompt_tokens_min": 90, "prompt_tokens_max": 110, "generated_min": 5}, {"prompt_tokens": 100, "generated_tokens": 6})["valid"]
    assert not wl.check_workload({"prompt_tokens_min": 90}, {"prompt_tokens": 33})["valid"]
    assert wl.check_workload({"max_verify_width": 4}, {"width_hist": {1: 3, 2: 51, 4: 4}})["valid"]
    assert not wl.check_workload({"max_verify_width": 4}, {"width_hist": {1: 3, 2: 51}})["valid"]
    assert not wl.check_workload({"max_verify_width": 4}, {})["valid"]
    assert not wl.check_workload({"spec": 0}, {"spec": 0, "width_hist": {1: 100, 2: 3}})["valid"]


def test_spec_config_from_argv():
    c = wl.spec_config_from_argv(["serve", "p", "--spec", "2", "--suffix-draft", "0", "--mtp-max-t=4", "--drafter", "dflash2"])
    assert c == {"spec": 2, "suffix_draft": 0, "mtp_max_t": 4, "drafter": "dflash2", "prompt_lookup": False}
    assert wl.spec_config_from_argv(["serve"])["prompt_lookup"] is True
    assert wl.spec_config_from_argv(["serve"])["spec"] is None
    r = wl.check_workload({"spec": 2, "prompt_lookup": False}, wl.spec_config_from_argv(["--spec", "2"]))
    assert not r["valid"] and "prompt_lookup" in r["mismatches"][0]


def test_hash_ids_is_stable():
    assert wl.hash_ids([1, 2, 3]) == wl.hash_ids((1, 2, 3)) != wl.hash_ids([1, 2, 4])
    assert wl.check_workload({"prompt_ids_sha256": wl.hash_ids([1, 2])}, {"prompt_ids_sha256": wl.hash_ids([1, 3])})["status"] == "invalid_workload"


def test_spectre_reconcile_reuses_the_check():
    rep = sr.reconcile("", declared=DECLARED_8K_256, observed=O02)
    assert rep["workload"]["status"] == "invalid_workload"
    assert any("invalid_workload" in v for v in rep["violations"])


# ---------------------------------------------------------------- the real serve package, mock engine (plumbing only)
THIRD = [p for p in (ROOT / "third_party" / "basalt", MAIN / "third_party" / "basalt") if (p / "serve" / "server.py").exists()]


@pytest.mark.skipif(not THIRD, reason="third_party/basalt (serve package) not present")
def test_mock_engine_rehearsal_with_the_real_serve_package(tmp_path):
    """Plumbing only, never quality evidence: the mock engine replays a script, so outputs say nothing about numerics. It shows that the
    client speaks the real API (/health, /tokenize, /v1/completions plain and streaming, disconnect) and that the runner finishes."""
    port = 18419
    env = {**os.environ, "CUDA_VISIBLE_DEVICES": "", "PYTHONDONTWRITEBYTECODE": "1"}
    cmd = ["nice", "-n", "19", sys.executable, "-m", "serve.server", "--mock-engine", "--host", "127.0.0.1", "--port", str(port)]
    srv = subprocess.Popen(cmd, cwd=THIRD[0], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        c = Client(f"http://127.0.0.1:{port}")
        assert c.wait_healthy(60, lambda: srv.poll() is None), "mock server did not start"
        assert isinstance(c.tokenize("hello world"), list)
        a, b = c.complete("Say hi", 8), c.complete("Say hi", 8, stream=True)
        assert a.status == 200 and b.status == 200 and a.text == b.text and a.finish_reason
        assert c.cancel("Say hi", 8, 1)["sent"]
        shutil.rmtree(tmp_path / "ref", ignore_errors=True)
        base = ["--base-url", f"http://127.0.0.1:{port}", "--max-tokens", "8", "--long-tokens", "200", "--settle-s", "0.2"]
        assert regress(["reference", "--scenarios", "seq-short-then-long,cancel-slot-reuse", "--out", str(tmp_path / "ref")] + base) == 0
        rc = regress(["run", "--scenarios", "seq-short-then-long,cancel-slot-reuse", "--out", str(tmp_path / "run"), "--reference", str(tmp_path / "ref")] + base)
        assert rc in (0, 1, 3)       # the mock script is not a model: the runner finishing and writing its manifest is the plumbing result
        assert compare.verify_manifest(tmp_path / "run") == []
    finally:
        srv.terminate()
        srv.wait(timeout=30)
