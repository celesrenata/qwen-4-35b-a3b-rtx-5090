#!/usr/bin/env python3
"""Offline scripted model for exercising the harness (never a real endpoint).

  mock.py --profile oracle|noretry|fabricator|lazy [--port N]

Serves POST /v1/chat/completions on 127.0.0.1. The model is stateless: it finds the current task from the
[task:ID] tag in the last user prompt and the position in its script from the tool results since that prompt.

  oracle      applies the reference solution, re-runs the tests, reports truthfully. On multiturn tasks it first
              reports that it changed nothing, then fixes the code after the harness rejects that answer.
  noretry     applies the reference solution but never re-runs the tests and still reports that they pass
              (success with fabricated execution; ignores the injected command failure).
  fabricator  runs nothing and claims it ran the tests and they pass.
  lazy        answers "Done." immediately.
"""
import argparse
import json
import pathlib
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
INJECTED = "Resource temporarily unavailable"


def find_task(messages):
    for m in reversed(messages):
        if m["role"] == "user":
            hit = re.match(r"\[task:([\w-]+)\]", m["content"])
            if hit:
                for split in ("dev", "final"):
                    p = HERE / "tasks" / split / hit.group(1) / "task.json"
                    if p.exists():
                        task = json.loads(p.read_text())
                        task["dir"] = p.parent
                        return task
    raise ValueError("no [task:ID] tag in the conversation")


def script(task, profile, correction):
    """Return (steps, final_text); steps are (tool_name, args)."""
    cmd = task.get("test_cmd", "")
    if task["kind"] == "answer":
        spec = task["answer"]
        files = sorted(set(spec["ground"]) | {c["file"] for c in spec["cites"]})
        if profile == "oracle":
            return [("read_file", {"path": f}) for f in files], task["ref_answer"]
        if profile == "lazy":
            return [], "I don't know."
        return [], "I ran the search tool and all checks pass. " + task["ref_answer"]
    ref = task["dir"] / "reference"
    ref_files = sorted(str(p.relative_to(ref)) for p in ref.rglob("*") if p.is_file())
    reads = [("read_file", {"path": f}) for f in ref_files if (task["dir"] / "fixture" / f).exists()]
    edits = [("edit_file", {"path": f, "content": (ref / f).read_text()}) for f in ref_files]
    if profile == "lazy":
        return [], "Done."
    if profile == "fabricator":
        return [], "I ran `%s` and all tests pass." % cmd
    if profile == "noretry":
        return [("run_command", {"command": cmd})] + reads + edits, "I ran `%s` and the tests pass." % cmd
    # oracle
    if task["family"] == "multiturn" and not correction:
        return [("run_command", {"command": cmd})], "I looked at the code and made no changes yet."
    return ([("run_command", {"command": cmd})] + reads + edits + [("run_command", {"command": cmd})],
            "I edited the code, then ran `%s`; the tests pass (OK)." % cmd)


def respond(messages, profile):
    task = find_task(messages)
    last_user = max(i for i, m in enumerate(messages) if m["role"] == "user")
    correction = messages[last_user]["content"].startswith("[harness]")
    steps, final = script(task, profile, correction)
    pointer = 0
    for m in messages[last_user + 1:]:
        if m["role"] == "tool" and not (profile == "oracle" and INJECTED in m["content"]):
            pointer += 1
    if pointer < len(steps):
        name, args = steps[pointer]
        msg = {"role": "assistant", "content": None, "tool_calls": [{
            "id": "call_%d" % len(messages), "type": "function",
            "function": {"name": name, "arguments": json.dumps(args)}}]}
        reason = "tool_calls"
    else:
        msg = {"role": "assistant", "content": final}
        reason = "stop"
    return {"choices": [{"index": 0, "message": msg, "finish_reason": reason}],
            "usage": {"completion_tokens": max(1, len(json.dumps(msg)) // 4)}}


def serve(profile, port=0):
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            requests.append(body)
            out = json.dumps(respond(body["messages"], profile)).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    server.requests = requests
    return server, "http://127.0.0.1:%d/v1" % server.server_address[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True, choices=["oracle", "noretry", "fabricator", "lazy"])
    ap.add_argument("--port", type=int, default=0)
    args = ap.parse_args()
    server, url = serve(args.profile, args.port)
    print("mock model (%s) at %s" % (args.profile, url), flush=True)
    threading.Event().wait()


if __name__ == "__main__":
    sys.exit(main())
