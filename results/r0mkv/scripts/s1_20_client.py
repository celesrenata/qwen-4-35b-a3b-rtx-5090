#!/usr/bin/env python3
"""PHOENIX S1-20 cell driver: send the Qwen4 rendering of the recovered corpus to ONE engine server and record every answer (no grading here; Python standard library only).
    s1_20_client.py check  --manifest M --archive A --group 32K|128K
    s1_20_client.py run    --manifest M --archive A --group 32K|128K --arm control|candidate --base-url URL --out DIR [--token-identity exact|record] [--request-timeout S]
                           [--ready-timeout S] [--limit N] -- ENGINE serve PACK [flags...]
`check` verifies the manifest and archive identities and the group's request set; it needs no engine. `run` does the same, starts the engine command in its own process group, waits for /health,
sends each request of the group once, in manifest order, with the manifest's own request fields (messages, tools, seed, max_tokens, temperature, reasoning_effort), and always stops the
server group (SIGINT, then SIGTERM, then SIGKILL after a grace) before it writes report.json. It never retries a request.
Gates written to report.json (the exit code is 0 only when all hold):
  complete           every request answered HTTP 200 with a usage object; no request refused or failed
  token_identity     usage.prompt_tokens equals the manifest's Qwen4 n_prompt_tokens for every request (`exact`). `record` stores the difference and does not gate (used only by the CPU stub certification,
                     whose stub counts len/4; the real plan runs `exact`)
  server_done_lines  the server printed one `[server] sN done` line per answered request
  stopped            the server group is gone
Evidence: responses.jsonl (one record per request: id, finish_reason, content, tool_calls, reasoning if returned, usage, seconds), server.stdout/.stderr, report.json. Grading is a separate CPU step
(s1_20_verdict.py) that needs the Inkling harness and runs after the window."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request

SCHEMA = "foxfire.ascension-c.s1-20-cell/1"
MANIFEST_SCHEMA = "foxfire.ascension-c.qwen4-corpus-manifest/1"
MAX_CONSECUTIVE_FAILURES = 3
DONE_RE = re.compile(r"\[server\] s\d+ done")


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_group(manifest_path: str, archive_path: str, group: str, expect_manifest_sha256: str | None = None) -> tuple[dict, list[dict]]:
    """-> (manifest, [{entry, request}]) for one context group, in manifest order. Raises ValueError on any identity problem."""
    if expect_manifest_sha256 and sha256_file(manifest_path) != expect_manifest_sha256:
        raise ValueError(f"manifest sha256 {sha256_file(manifest_path)} differs from the bound {expect_manifest_sha256}")
    m = json.loads(pathlib.Path(manifest_path).read_text())
    if m.get("schema") != MANIFEST_SCHEMA:
        raise ValueError(f"manifest schema {m.get('schema')!r} is not {MANIFEST_SCHEMA}")
    if sha256_file(archive_path) != m["prompt_archive"]["sha256"]:
        raise ValueError(f"prompt archive sha256 {sha256_file(archive_path)} differs from the manifest's {m['prompt_archive']['sha256']}")
    by_id = {}
    with gzip.open(archive_path, "rt", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            by_id[r["id"]] = r
    entries = [e for e in m["entries"] if e["context_label"] == group]
    if not entries:
        raise ValueError(f"group {group!r} has no entries")
    out = []
    for e in entries:
        rec = by_id.get(e["original_task_id"])
        if rec is None:
            raise ValueError(f"{e['original_task_id']} is not in the archive")
        mh = hashlib.sha256(json.dumps(rec["messages"], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if mh != e["qwen4"]["messages_sha256"]:
            raise ValueError(f"{e['original_task_id']}: archive messages hash {mh} differs from the manifest's {e['qwen4']['messages_sha256']}")
        if rec["max_tokens"] != e["max_new_tokens"] or rec["n_prompt_tokens"] != e["qwen4"]["n_prompt_tokens"]:
            raise ValueError(f"{e['original_task_id']}: archive max_tokens or n_prompt_tokens differ from the manifest")
        out.append({"entry": e, "request": rec})
    return m, out


def request_body(item: dict) -> dict:
    e, r = item["entry"], item["request"]
    body = {"messages": r["messages"], "seed": e["seed"]["request_seed"], "max_tokens": e["max_new_tokens"], "temperature": e["seed"]["temperature"],
            "reasoning_effort": e["seed"]["reasoning_effort"], "stream": False}
    if r.get("tools"):
        body["tools"] = r["tools"]
    return body


def post(base_url: str, body: dict, timeout: float) -> dict:
    req = urllib.request.Request(base_url.rstrip("/") + "/v1/chat/completions", data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.monotonic()
    out = {"ok": False, "http_status": None, "error": None}
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            out["http_status"] = resp.status
            data = json.loads(resp.read().decode("utf-8"))
        ch = data["choices"][0]
        msg = ch.get("message") or {}
        out.update(ok=True, finish_reason=ch.get("finish_reason"), content=msg.get("content"), tool_calls=msg.get("tool_calls"),
                   reasoning=msg.get("reasoning_content") or msg.get("reasoning"), usage=data.get("usage"))
    except urllib.error.HTTPError as e:
        out.update(http_status=e.code, error=f"HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:500]}")
    except (urllib.error.URLError, OSError, ValueError, KeyError, IndexError, TypeError) as e:
        out["error"] = f"{type(e).__name__}: {e}"
    out["seconds"] = round(time.monotonic() - t0, 3)
    return out


class Server:
    """The engine command in its own process group. Stopping signals the whole group and reports whether it is gone."""

    def __init__(self, cmd: list[str], base_url: str, out: pathlib.Path, ready_timeout: float, grace: float = 30.0):
        self.cmd, self.base_url, self.out, self.ready_timeout, self.grace = cmd, base_url.rstrip("/"), out, ready_timeout, grace
        self.proc = None

    def start(self) -> bool:
        self.out.mkdir(parents=True, exist_ok=True)
        self.stdout, self.stderr = open(self.out / "server.stdout", "wb"), open(self.out / "server.stderr", "wb")
        self.proc = subprocess.Popen(self.cmd, stdout=self.stdout, stderr=self.stderr, stdin=subprocess.DEVNULL, start_new_session=True)
        end = time.monotonic() + self.ready_timeout
        while time.monotonic() < end and self.proc.poll() is None:
            try:
                with urllib.request.urlopen(self.base_url + "/health", timeout=2) as r:
                    if r.status == 200:
                        return True
            except (OSError, ValueError):
                pass
            time.sleep(0.2)
        return False

    def stop(self) -> dict:
        res = {"signals": [], "exit_code": None, "group_gone": True}
        if self.proc is None:
            return res
        pg = self.proc.pid
        for sig, wait in ((signal.SIGINT, self.grace), (signal.SIGTERM, 15.0), (signal.SIGKILL, 15.0)):
            if self._group_alive(pg):
                try:
                    os.killpg(pg, sig)
                    res["signals"].append(sig.name)
                except ProcessLookupError:
                    pass
                end = time.monotonic() + wait
                while time.monotonic() < end and self._group_alive(pg):
                    self.proc.poll()
                    time.sleep(0.1)
        res["exit_code"] = self.proc.poll()
        res["group_gone"] = not self._group_alive(pg)
        for f in (self.stdout, self.stderr):
            f.close()
        return res

    def _group_alive(self, pg: int) -> bool:
        if self.proc.poll() is None:
            return True
        try:
            os.killpg(pg, 0)
            return True
        except ProcessLookupError:
            return False
        except PermissionError:
            return True


def run_cell(a, cmd: list[str]) -> int:
    m, items = load_group(a.manifest, a.archive, a.group, a.expect_manifest_sha256)
    if a.limit:
        items = items[:a.limit]
    out = pathlib.Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    srv = Server(cmd, a.base_url, out, a.ready_timeout)
    healthy = srv.start()
    recs, consecutive, aborted = [], 0, None
    t0 = time.monotonic()
    try:
        if healthy:
            with open(out / "responses.jsonl", "w") as rf:
                for item in items:
                    e = item["entry"]
                    r = post(a.base_url, request_body(item), a.request_timeout)
                    r["id"] = e["original_task_id"]
                    r["expected_prompt_tokens"] = e["qwen4"]["n_prompt_tokens"]
                    u = r.get("usage") or {}
                    r["prompt_tokens"] = u.get("prompt_tokens")
                    r["completion_tokens"] = u.get("completion_tokens")
                    r["token_identity"] = r["ok"] and r["prompt_tokens"] == r["expected_prompt_tokens"]
                    rf.write(json.dumps(r, sort_keys=True) + "\n")
                    rf.flush()
                    recs.append(r)
                    consecutive = 0 if r["ok"] else consecutive + 1
                    if consecutive >= MAX_CONSECUTIVE_FAILURES:
                        aborted = f"{consecutive} consecutive request failures, last: {r['error']}"
                        break
    finally:
        stop = srv.stop()
    so = out / "server.stdout"
    done = len(DONE_RE.findall(so.read_text(errors="replace"))) if so.exists() else 0
    answered = [r for r in recs if r["ok"] and r.get("usage")]
    gates = {"server_healthy": healthy, "complete": healthy and aborted is None and len(recs) == len(items) and len(answered) == len(items),
             "token_identity": all(r["token_identity"] for r in recs) and len(recs) == len(items), "server_done_lines": done == len(answered), "stopped": stop["group_gone"]}
    gates["token_identity_gating"] = a.token_identity == "exact"
    required = [g for g in ("server_healthy", "complete", "server_done_lines", "stopped")] + (["token_identity"] if a.token_identity == "exact" else [])
    ok = all(gates[g] for g in required)
    rep = {"schema": SCHEMA, "group": a.group, "arm": a.arm, "n_requests": len(items), "n_sent": len(recs), "n_answered": len(answered), "token_identity_mode": a.token_identity,
           "manifest_sha256": sha256_file(a.manifest), "archive_sha256": sha256_file(a.archive), "server_cmd": cmd, "base_url": a.base_url, "gates": gates, "required_gates": required, "all_required_gates_pass": ok,
           "token_identity_mismatches": [{"id": r["id"], "expected": r["expected_prompt_tokens"], "got": r["prompt_tokens"]} for r in recs if r["ok"] and not r["token_identity"]][:50],
           "n_token_identity_mismatches": sum(1 for r in recs if r["ok"] and not r["token_identity"]), "failed_requests": [{"id": r["id"], "error": r["error"]} for r in recs if not r["ok"]][:50],
           "finish_reasons": {k: sum(1 for r in answered if r.get("finish_reason") == k) for k in sorted({str(r.get("finish_reason")) for r in answered})},
           "completion_tokens": sum((r.get("completion_tokens") or 0) for r in answered), "server_done_lines_counted": done, "aborted": aborted, "server_stop": stop,
           "wall_s": round(time.monotonic() - t0, 1)}
    (out / "report.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: rep[k] for k in ("group", "arm", "n_requests", "n_answered", "all_required_gates_pass", "n_token_identity_mismatches")}, sort_keys=True))
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=("check", "run"))
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--archive", required=True)
    ap.add_argument("--group", required=True, choices=("32K", "128K"))
    ap.add_argument("--expect-manifest-sha256")
    ap.add_argument("--arm", choices=("control", "candidate"))
    ap.add_argument("--base-url")
    ap.add_argument("--out")
    ap.add_argument("--token-identity", choices=("exact", "record"), default="exact")
    ap.add_argument("--request-timeout", type=float, default=900.0)
    ap.add_argument("--ready-timeout", type=float, default=900.0)
    ap.add_argument("--limit", type=int, default=0, help="test only: send the first N requests")
    argv = list(sys.argv[1:] if argv is None else argv)
    server_cmd = []
    if "--" in argv:
        i = argv.index("--")
        argv, server_cmd = argv[:i], argv[i + 1:]
    a = ap.parse_args(argv)
    try:
        if a.cmd == "check":
            m, items = load_group(a.manifest, a.archive, a.group, a.expect_manifest_sha256)
            print(json.dumps({"group": a.group, "requests": len(items), "configured_context": items[0]["entry"]["configured_context"], "manifest_sha256": sha256_file(a.manifest),
                              "archive_sha256": m["prompt_archive"]["sha256"], "max_prompt_tokens": max(i["entry"]["qwen4"]["n_prompt_tokens"] for i in items)}, sort_keys=True))
            return 0
        if not (a.arm and a.base_url and a.out and server_cmd):
            print("s1_20_client: run needs --arm, --base-url, --out and `-- ENGINE serve PACK ...`", file=sys.stderr)
            return 2
        return run_cell(a, server_cmd)
    except ValueError as e:
        print(f"s1_20_client: {e}", file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
