#!/usr/bin/env bash
# Disposable fake services for the FOXFIRE restoration-watchdog failure-injection tests.
#
# Nothing real is touched: no real engine, GPU, systemd unit, or OmniRoute route. Every
# fake is driven by files in a per-test state directory (FAKEDIR) on loopback ports
# chosen by the test. Roles:
#
#   engine      : HTTP health server on $ENGINE_PORT. Healthy (200, {"status":"ok",
#                 "loaded":true}) while $FAKEDIR/healthy exists and $FAKEDIR/unhealthy does
#                 not; otherwise 503 {"status":"loading"}.
#                   --timeout : stays up but never healthy (startup-timeout injection)
#                   --oom     : SIGKILLs itself (OOM simulation); records the fault
#                   --crash   : exits 1 immediately
#   candidate   : experimental candidate. Touches $FAKEDIR/candidate-alive; exits when the
#                 marker disappears or on TERM/INT. --crash exits 1; --oom SIGKILLs itself.
#   omniroute   : fake OmniRoute on $OMNI_PORT. POST /v1/chat/completions answers with the last
#                 word of the prompt, as the real model does, while $FAKEDIR/omni-ok exists,
#                 else 502. With $FAKEDIR/omni-chatty it answers "ok" instead. Each request is
#                 kept in $FAKEDIR/omni-last.json.
#                 GET /v1/models always 200 (readiness probe).
#   orchestrator: sleeps until signalled; stands in for the maintenance orchestrator.
#   bench       : benchmark process; touches $FAKEDIR/bench-running, loops, exits on TERM.
#   systemctl   : fake systemctl for foxfire-qwen4.service. `start` brings the engine fake
#                 back up healthy and marks OmniRoute ok; `stop` removes the health marker
#                 and stops the engine; `is-active` reports the marker. Every call is
#                 appended to $FAKEDIR/systemctl-calls. $FAKEDIR/systemctl-rc=<n> forces a
#                 failing `start` with exit <n> (failed first restoration attempt); the
#                 failing start also sets $FAKEDIR/systemctl-rc-remaining so the next call
#                 succeeds. $FAKEDIR/systemctl-keep-unhealthy makes `start` succeed without
#                 healing the fake engine (used by the reserve-before-deadline scenario so
#                 restoration fails inside the reserve window).
#
# Usage: bash fake-services.sh <role> <fakedir> [role args...]
set -u
role="${1:?role required}"
fakedir="${2:?fakedir required}"
shift 2
mkdir -p "$fakedir"
export FAKEDIR="$fakedir"

ENGINE_PORT="${ENGINE_PORT:-18083}"
OMNI_PORT="${OMNI_PORT:-20128}"
export ENGINE_PORT OMNI_PORT

start_engine_py() {
  # $1 = mode ("", --timeout), $2 = port
  # `setsid` detaches the server from the fake-services process group so a later
  # `systemctl stop` (or a test teardown) cannot take the engine down with the shell;
  # its pid is recorded in $FAKEDIR/engine.pid for precise cleanup.
  setsid python3 - "$FAKEDIR" "$2" "$1" <<'PYEOF' &
import http.server, os, sys

fakedir, port, mode = sys.argv[1], int(sys.argv[2]), sys.argv[3]


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        healthy = (os.path.exists(os.path.join(fakedir, "healthy"))
                   and not os.path.exists(os.path.join(fakedir, "unhealthy"))
                   and mode != "--timeout")
        if healthy:
            body = b'{"status": "ok", "loaded": true}'
            code = 200
        else:
            body = b'{"status": "loading"}'
            code = 503
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
PYEOF
  echo "$!" > "$FAKEDIR/engine.pid"
}

# Stop the engine fake (if any) without killing the current shell.
stop_engine_py() {
  if [ -e "$FAKEDIR/engine.pid" ]; then
    kill "$(cat "$FAKEDIR/engine.pid")" 2>/dev/null || true
    rm -f "$FAKEDIR/engine.pid"
  fi
}

case "$role" in
  engine)
    mode=""
    for a in "$@"; do
      case "$a" in --oom|--timeout|--crash) mode="$a";; esac
    done
    case "$mode" in
      --oom)
        echo "$(date +%s) engine OOM-simulated SIGKILL" >> "$FAKEDIR/faults"
        rm -f "$FAKEDIR/healthy" "$FAKEDIR/omni-ok" "$FAKEDIR/engine.pid"
        kill -9 $$
        exit 1
        ;;
      --crash)
        exit 1
        ;;
    esac
    trap 'stop_engine_py; rm -f "$FAKEDIR/engine.pid"; exit 0' TERM INT
    start_engine_py "$mode" "$ENGINE_PORT"
    # reap so the pidfile stays accurate; wait returns on the trap
    wait
    ;;
  gpu-probe)
    [ ! -e "$FAKEDIR/gpu-probe-unavailable" ] || exit 1
    cat "$FAKEDIR/gpu-inventory.json"
    ;;
  candidate-strict|candidate-tree|orchestrator-pg)
    trap '' TERM
    file=candidate-cgroup-procs
    if [ "$role" = orchestrator-pg ]; then file=orchestrator-pg-procs; fi
    echo $$ > "$FAKEDIR/$file"
    if [ "$role" != candidate-strict ]; then
      sleep 120 &
      child=$!
      echo "$child" >> "$FAKEDIR/$file"
      echo "$child" > "$FAKEDIR/candidate-child.pid"
    fi
    touch "$FAKEDIR/$role-alive"
    exec sleep 120
    ;;
  candidate|candidate-vram)
    if [ "$role" = candidate-vram ]; then
      printf '{"total_mib":32768,"free_mib":12768,"allocations":[{"pid":%s,"mib":20000,"unit":"foxfire-candidate.service"}]}' "$$" > "$FAKEDIR/gpu-inventory.json"
    fi
    echo $$ > "$FAKEDIR/candidate-cgroup-procs"
    for a in "$@"; do
      case "$a" in
        --crash) exit 1;;
        --oom) kill -9 $$; exit 1;;
      esac
    done
    trap 'rm -f "$FAKEDIR/candidate-alive"; exit 0' TERM INT
    touch "$FAKEDIR/candidate-alive"
    while [ -e "$FAKEDIR/candidate-alive" ]; do sleep 1; done
    rm -f "$FAKEDIR/candidate-alive"
    ;;
  bench)
    trap 'rm -f "$FAKEDIR/bench-running"; exit 0' TERM INT
    touch "$FAKEDIR/bench-running"
    while [ -e "$FAKEDIR/bench-running" ]; do sleep 1; done
    rm -f "$FAKEDIR/bench-running"
    ;;
  omniroute)
    trap 'kill "$(cat "$FAKEDIR/omniroute.pid" 2>/dev/null)" 2>/dev/null; rm -f "$FAKEDIR/omniroute.pid"; exit 0' TERM INT
    # Marker files are deliberately NOT created here: a scenario owns the initial
    # fault state (omni-ok / healthy). Creating markers on startup would mask the
    # injected fault before the watchdog can observe it.
    python3 - "$FAKEDIR" "$OMNI_PORT" <<'PYEOF' &
import http.server, json, os, sys

fakedir, port = sys.argv[1], int(sys.argv[2])


class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        ok = os.path.exists(os.path.join(fakedir, "omni-ok"))
        n = int(self.headers.get("Content-Length", 0) or 0)
        raw = self.rfile.read(n).decode("utf-8", "replace") if n else "{}"
        try:
            msg = json.loads(raw)
        except ValueError:
            msg = {}
        prompt = ""
        msgs = msg.get("messages") or []
        if msgs:
            prompt = str(msgs[-1].get("content", ""))
        answer = (prompt.split() or [""])[-1]
        if os.path.exists(os.path.join(fakedir, "omni-chatty")):
            answer = "ok"
        with open(os.path.join(fakedir, "omni-last.json"), "w") as fh:
            json.dump({"body": msg, "authorization": self.headers.get("Authorization")}, fh)
        out = json.dumps({"choices": [{"message": {"role": "assistant",
                                                   "content": answer}}],
                          "model": "vllm/qwen4-35b-a3b"}).encode()
        self.send_response(200 if ok else 502)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_GET(self):
        out = b'{"data": []}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


http.server.ThreadingHTTPServer(("127.0.0.1", port), H).serve_forever()
PYEOF
    echo "$!" > "$FAKEDIR/omniroute.pid"
    wait
    ;;
  orchestrator)
    trap 'exit 0' TERM INT HUP
    while :; do sleep 1; done
    ;;
  systemctl)
    if [ -e "$FAKEDIR/systemctl-polkit-deny" ]; then echo 'Access denied' >&2; exit 1; fi
    echo "systemctl $*" >> "$FAKEDIR/systemctl-calls"
    cmd="${1:-}"
    unit="${2:-}"
    case "$cmd" in
      start)
        if [ "$unit" = "foxfire-qwen4.service" ]; then
          # A failing start ($FAKEDIR/systemctl-rc) must leave the fault in place so the
          # watchdog really retries; a successful start brings the incumbent back.
          if [ -e "$FAKEDIR/systemctl-rc" ]; then
            rc="$(cat "$FAKEDIR/systemctl-rc")"
            if [ -n "$rc" ] && [ "$rc" != 0 ]; then
              rm -f "$FAKEDIR/systemctl-rc"
              exit "$rc"
            fi
          fi
          # With systemctl-keep-unhealthy the start "succeeds" (rc=0) but deliberately
          # does not heal the fake engine and does not start a replacement process
          # (reserve-window scenario: restoration fails, engine port stays closed).
          if [ ! -e "$FAKEDIR/systemctl-keep-unhealthy" ]; then
            rm -f "$FAKEDIR/unhealthy"
            touch "$FAKEDIR/healthy"
            if [ ! -e "$FAKEDIR/systemctl-keep-omni-broken" ]; then touch "$FAKEDIR/omni-ok"; fi
            if [ ! -e "$FAKEDIR/engine.pid" ] || ! kill -0 "$(cat "$FAKEDIR/engine.pid" 2>/dev/null)" 2>/dev/null; then
              ( ENGINE_PORT="$ENGINE_PORT" OMNI_PORT="$OMNI_PORT" setsid bash "$0" engine "$fakedir" >/dev/null 2>&1 & )
            fi
          fi
          exit 0
        fi
        exit 0
        ;;
      stop)
        if [ "$unit" = "foxfire-qwen4.service" ]; then
          rm -f "$FAKEDIR/healthy" "$FAKEDIR/omni-ok"
          stop_engine_py
          exit 0
        fi
        exit 0
        ;;
      is-active)
        if [ -e "$FAKEDIR/healthy" ]; then echo active; exit 0; fi
        echo inactive
        exit 3
        ;;
      *)
        exit 0
        ;;
    esac
    ;;
  *)
    echo "unknown role: $role" >&2
    exit 2
    ;;
esac
