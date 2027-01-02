#!/usr/bin/env python3
"""FOXFIRE restoration watchdog. Stdlib only. Python 3.10+.

Restores the deployed incumbent inference service, `foxfire-qwen4.service`. The launch
record must name the profile this host is deployed with: --expected-profile, else the
first line of /etc/foxfire/profile (written by the NixOS module), else `f8h-hc16x256k`
with `--kv-resident 35260` (results/foxfire-production-provenance-20261228.md). It never
restores the obsolete `deploy/foxfire/primary.env` oc-c072w stack.

Design goal: remain effective when the orchestrator that started the maintenance crashes,
disconnects, or is terminated. Therefore:

* it detaches into its own session (double fork) so no SIGHUP/SIGTERM aimed at the
  orchestrator's session can kill it, and ignores HUP/QUIT during the loop;
* every failure path writes an audit event and keeps running (or retries with backoff);
  it never dies on an exception from a fake/failed service;
* `systemctl` restarts the unit when it exists; otherwise --restore-cmd (else the argv in
  the launch record) is launched detached, and its output goes to fallback.log;
* restoration success requires BOTH the engine health endpoint AND an OmniRoute
  inference verification (the model repeats a one-time string it was asked for);
* inside the last --reserve-s before the absolute maintenance deadline it makes one
  bounded final attempt, also when --max-attempts is used up. No attempt starts at or
  after the deadline, and the window always ends with a RESTORED or RESTORE_FAILED verdict;
* a maintenance lease file with an expiry bounds the window; an expired lease while a
  candidate is live is itself a restoration trigger.

CLI:
  arm     --state-dir D --restore-cmd JSON --deadline-epoch E --lease-file F
          [--expected-profile P] [--expected-kv-resident N] [--candidate-cmd JSON]
          [--candidate-marker F] [--lease-ttl S] [--reserve-s N] [--poll-s N]
          [--stop-timeout-s N] [--start-timeout-s N] [--health-timeout-s N]
          [--inference-timeout-s N] [--max-attempts N] [--orchestrator-pid N] [--daemon]
  status  --state-dir D
  disarm  --state-dir D [--wait-s N]
  all:    [--engine-url U] [--omniroute-url U] [--model M] [--inference-prompt P]
          [--api-key-file F]

Injected via environment (failure-injection tests only):
  WD_SLEEP_CMD          program replacing `sleep` (test time control)
  WD_FAKE_SYSTEMCTL     program replacing `systemctl` for start/stop of the unit
  WD_NOW                fixed epoch for the first time reading (test time control)
  WD_NO_STATUS_EVENTS   suppress the periodic status observation event
"""
from __future__ import annotations

import argparse
import errno
import json
import os
import secrets
import signal
import socket
import subprocess
import sys
import time

STATE_VERSION = "foxfire-restore-watchdog/1"
UNIT = "foxfire-qwen4.service"
EVENT_SCHEMA = "foxfire-restore-watchdog-event/1"
VERDICT_SCHEMA = "foxfire-restore-watchdog-verdict/1"
INCUMBENT_PROFILE = "f8h-hc16x256k"
INCUMBENT_KV_RESIDENT = 35260
PROFILE_FILE = "/etc/foxfire/profile"
DEFAULT_ENGINE_URL = "http://127.0.0.1:18083/health"
DEFAULT_OMNIROUTE_URL = "http://127.0.0.1:20128/v1/chat/completions"
DEFAULT_MODEL = "vllm/qwen4-35b-a3b"
DEFAULT_PROMPT = "Reply with exactly this string and nothing else:"

DEFAULT_RESERVE_S = 900
DEFAULT_POLL_S = 10
DEFAULT_STOP_TIMEOUT_S = 120   # the unit allows itself 90 s to stop and 300 s to start
DEFAULT_START_TIMEOUT_S = 330
DEFAULT_HEALTH_TIMEOUT_S = 120
DEFAULT_INFERENCE_TIMEOUT_S = 60
DEFAULT_MAX_ATTEMPTS = 3
DEFAULT_LEASE_TTL_S = 3600


# ---------------------------------------------------------------- utilities
def now_epoch(fixed: float | None = None) -> int:
    return int(time.time() if fixed is None else fixed)


def log(state_dir: str, msg: str) -> None:
    try:
        os.makedirs(state_dir, exist_ok=True)
        with open(os.path.join(state_dir, "watchdog.log"), "a", encoding="utf-8") as fh:
            fh.write(f"[{now_epoch()}] {msg}\n")
    except OSError:
        pass


def write_json_atomic(path: str, obj: dict) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=1, sort_keys=True)
        fh.write("\n")
    os.replace(tmp, path)


def read_json(path: str) -> dict | None:
    try:
        with open(path, encoding="utf-8") as fh:
            obj = json.load(fh)
        return obj if isinstance(obj, dict) else None
    except (OSError, ValueError):
        return None


class EventLog:
    def __init__(self, state_dir: str) -> None:
        os.makedirs(state_dir, exist_ok=True)
        self.path = os.path.join(state_dir, "events.jsonl")

    def emit(self, event: str, **fields) -> None:
        rec = {"schema": EVENT_SCHEMA, "epoch": now_epoch(), "event": event}
        rec.update(fields)
        try:
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")
        except OSError:
            pass


def run_cmd(argv: list[str], timeout: float) -> tuple[int, str]:
    """Run a command; return (exit_code, stdout+stderr). Never raises on nonzero exit."""
    try:
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return proc.returncode, (proc.stdout or "") + (proc.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "timeout"
    except OSError as exc:
        return 127, str(exc)


# ---------------------------------------------------------------- lease
class Lease:
    """Maintenance lease with an absolute expiry; issue_or_renew() extends it."""

    def __init__(self, path: str, ttl: float):
        self.path = path
        self.ttl = ttl

    def issue_or_renew(self) -> int:
        expiry = now_epoch() + int(self.ttl)
        write_json_atomic(self.path, {"schema": "foxfire-maintenance-lease/1",
                                      "expiry_epoch": expiry, "renewed_epoch": now_epoch(), "ttl_s": self.ttl})
        return expiry

    def expired(self) -> bool:
        rec = read_json(self.path)
        if rec is None:
            return True  # no lease at all is treated as expired: fail-safe toward restoring
        try:
            return now_epoch() >= int(rec["expiry_epoch"])
        except (TypeError, ValueError, KeyError):
            return True


# ---------------------------------------------------------------- checks
def _http_get_json(url: str, timeout: float) -> tuple[int, dict]:
    """GET a URL and parse JSON. Returns (status, body) or (-1, {}) on transport failure."""
    import urllib.error
    import urllib.request
    try:
        req = urllib.request.Request(url, headers={"Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            try:
                return resp.status, json.loads(raw)
            except ValueError:
                return resp.status, {}
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read().decode("utf-8", "replace")
            body = json.loads(raw) if raw else {}
        except (OSError, ValueError):
            body = {}
        return exc.code, body if isinstance(body, dict) else {}
    except (OSError, ValueError):
        return -1, {}


def engine_health_ok(engine_url: str, timeout: float) -> tuple[bool, str]:
    """Engine health: HTTP 200 AND body reports status ok / loaded true."""
    status, body = _http_get_json(engine_url, timeout)
    if status != 200:
        return False, f"health http {status}"
    ok = body.get("status") == "ok" or body.get("loaded") is True
    return ok, ("body not ok" if not ok else "ok")


def inference_ok(omniroute_url: str, model: str, prompt: str, timeout: float, nonce: str,
                 api_key_file: str | None = None) -> tuple[bool, str]:
    """OmniRoute inference: the model is asked to repeat a one-time string. A reply that is
    exactly that string proves a live completion, not a cache. Only the prompt carries it."""
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": f"{prompt} {nonce}"}],
        "max_tokens": 64,
        "temperature": 0,
        # the model thinks by default, which would use up max_tokens before it answers
        "chat_template_kwargs": {"enable_thinking": False},
    }
    import urllib.request
    req = urllib.request.Request(
        omniroute_url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        if api_key_file:
            with open(api_key_file, encoding="utf-8") as fh:
                key = fh.read().strip()
            if not key or not key.isprintable():
                return False, "the API key file is empty or malformed"
            req.add_unredirected_header("Authorization", "Bearer " + key)
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", "replace"))
            if resp.status != 200:
                return False, f"inference http {resp.status}"
        content = body["choices"][0]["message"]["content"]
    except (LookupError, TypeError):
        return False, "inference body has no completion"
    except ValueError:
        return False, "inference body not json"
    except Exception as exc:  # urllib raises several; any transport failure = not verified
        return False, f"inference error: {str(exc)[:160]}"
    if not isinstance(content, str) or content.strip() != nonce:
        return False, "the completion is not the requested string"
    return True, "completion matches the nonce"


def port_free(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1.0)
        return s.connect_ex(("127.0.0.1", port)) != 0


# ---------------------------------------------------------------- watchdog core
class Watchdog:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.state_dir = cfg["state_dir"]
        os.makedirs(self.state_dir, exist_ok=True)
        self.events = EventLog(self.state_dir)
        self.lease = Lease(cfg["lease_file"], cfg["lease_ttl_s"])
        self.fake_systemctl = cfg.get("fake_systemctl")
        self.fixed_now = cfg.get("fixed_now")
        self.attempts = 0
        self.stop_requested = False  # set by SIGTERM (disarm): no new action is started
        self.fallback: subprocess.Popen | None = None

    # -- time
    def _now(self) -> int:
        return now_epoch(self.fixed_now)

    def _sleep(self, seconds) -> None:
        """Sleep, advancing fixed test time when WD_NOW is driving. Never past the deadline;
        a disarm request ends it early."""
        seconds = max(min(float(seconds), self._left()), 0)
        if self.cfg.get("sleep_cmd"):
            run_cmd([self.cfg["sleep_cmd"], str(seconds)], seconds + 30)
        elif self.fixed_now is None:
            end = time.monotonic() + seconds
            while not self.stop_requested and time.monotonic() < end:
                time.sleep(min(0.5, max(end - time.monotonic(), 0)))
        if self.fixed_now is not None:
            self.fixed_now += seconds

    def _tick(self, seconds) -> None:
        """Short internal wait (health/inference polling); also advances test time."""
        if self.fixed_now is not None:
            self.fixed_now += seconds
        else:
            time.sleep(seconds)

    def _left(self) -> float:
        """Seconds until the absolute deadline."""
        now = time.time() if self.fixed_now is None else self.fixed_now
        return self.cfg["deadline_epoch"] - now

    def _bound(self, timeout_s: float) -> float:
        """A step's timeout, cut to what is left of the window."""
        return max(min(timeout_s, self._left() - 1), 1)

    def reserve_deadline(self) -> int:
        return self.cfg["deadline_epoch"] - self.cfg["reserve_s"]

    # -- candidate detection (fake services are disposable processes)
    def candidate_running(self) -> bool:
        """True when an experimental candidate is live.

        Preference order: an explicit --candidate-cmd (exit 0 = live), then the
        candidate marker file written by the fake candidate/bench role.
        """
        cmd = self.cfg.get("candidate_cmd")
        if cmd:
            if isinstance(cmd, list):
                argv = cmd
            else:
                argv = ["sh", "-c", str(cmd)]
            rc, _ = run_cmd(argv, 10)
            return rc == 0
        # marker file convention (used by the fake services and any candidate harness)
        marker = self.cfg.get("candidate_marker")
        if marker:
            return os.path.exists(marker)
        return False

    def orchestrator_alive(self) -> bool:
        pid = self.cfg.get("orchestrator_pid")
        if not pid:
            return True
        try:
            os.kill(int(pid), 0)
            return True
        except OSError as exc:
            return exc.errno == errno.EPERM

    # -- restoration
    def restore(self) -> tuple[bool, str]:
        """One restoration attempt. True only when health AND OmniRoute inference verify."""
        self.attempts += 1
        record = read_json(os.path.join(self.state_dir, "launch-record.json")) or {}
        inc = record.get("incumbent") or {}
        argv = self.cfg.get("restore_cmd") or inc.get("argv") or []
        self.events.emit("restore_attempt", attempt=self.attempts,
                         profile=inc.get("profile"), kv_resident=inc.get("kv_resident"),
                         argv_head=argv[:4])
        log(self.state_dir, f"restore attempt {self.attempts}")
        # Restart the unit. The direct launch is only for a host where the unit is not
        # installed at all. A failed `start` is NEVER masked by the fallback -- it is
        # recorded and retried, because masking would hide a real outage.
        health_timeout_s = self.cfg["health_timeout_s"]
        if self.fake_systemctl or self.unit_exists():
            ctl = self.fake_systemctl or "systemctl"
            run_cmd([ctl, "stop", UNIT], self._bound(self.cfg["stop_timeout_s"]))
            rc, out = run_cmd([ctl, "start", UNIT], self._bound(self.cfg["start_timeout_s"]))
        elif argv:
            rc, out = self._launch_fallback(argv)
            health_timeout_s += self.cfg["start_timeout_s"]  # it loads the model while we poll
        else:
            rc, out = 1, "no launch command and no systemd unit"
        started = rc == 0
        self.events.emit("restore_started", attempt=self.attempts, exit_code=rc, output=out.strip()[:200])
        if not started:
            return False, f"start failed rc={rc}: {out.strip()[:200]}"
        # wait for engine health
        healthy, detail = self._wait_healthy(self._bound(health_timeout_s))
        self.events.emit("health", attempt=self.attempts, ok=healthy, detail=detail)
        if not healthy:
            return False, f"health failed: {detail}"
        # OmniRoute inference verification (required for a successful restoration)
        inf_ok, inf_detail = self._wait_inference(self._bound(self.cfg["inference_timeout_s"]))
        self.events.emit("inference", attempt=self.attempts, ok=inf_ok, detail=inf_detail)
        if not inf_ok:
            return False, f"inference failed: {inf_detail}"
        return True, "health ok and omniroute inference ok"

    def _launch_fallback(self, argv: list[str]) -> tuple[int, str]:
        """Launch the incumbent detached. A server does not exit, so health decides."""
        self._stop_fallback()
        try:
            with open(os.path.join(self.state_dir, "fallback.log"), "ab") as out:
                self.fallback = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out,
                                                 stderr=out, start_new_session=True)
        except OSError as exc:
            return 127, str(exc)
        return 0, f"launched pid {self.fallback.pid}, output in fallback.log"

    def _stop_fallback(self) -> None:
        """Stop what the previous attempt launched, so two engines never share the GPU."""
        proc, self.fallback = self.fallback, None
        if proc is None:
            return
        for sig, wait_s in ((signal.SIGTERM, 30), (signal.SIGKILL, 10)):
            end = time.monotonic() + self._bound(wait_s)
            try:
                os.killpg(proc.pid, sig)
                while time.monotonic() < end:
                    proc.poll()  # reap it, so the group can disappear
                    os.killpg(proc.pid, 0)
                    time.sleep(0.1)
            except (ProcessLookupError, PermissionError):
                return

    def _wait_healthy(self, timeout_s: float) -> tuple[bool, str]:
        deadline = time.monotonic() + timeout_s
        healthy, detail = False, "not checked"
        while time.monotonic() < deadline:
            healthy, detail = engine_health_ok(self.cfg["engine_url"], min(15, self._bound(timeout_s)))
            if healthy:
                return True, detail
            if self.fallback is not None and self.fallback.poll():
                return False, f"the launched engine exited with {self.fallback.returncode}"
            self._tick(0.5)
        return False, f"health timeout after {timeout_s}s: {detail}"

    def _wait_inference(self, timeout_s: float) -> tuple[bool, str]:
        deadline = time.monotonic() + timeout_s
        inf_ok, inf_detail = False, "not checked"
        while time.monotonic() < deadline:
            inf_ok, inf_detail = self._inference(min(15, self._bound(timeout_s)))
            if inf_ok:
                return True, inf_detail
            self._tick(0.5)
        return False, f"inference timeout after {timeout_s}s: {inf_detail}"

    def _inference(self, timeout_s: float) -> tuple[bool, str]:
        return inference_ok(self.cfg["omniroute_url"], self.cfg["model"], self.cfg["inference_prompt"],
                            timeout_s, nonce="wd-" + secrets.token_hex(6),
                            api_key_file=self.cfg.get("api_key_file"))

    def unit_exists(self) -> bool:
        rc, _ = run_cmd(["sh", "-c", f"systemctl cat {UNIT} >/dev/null 2>&1"], 10)
        return rc == 0

    # -- status
    def status(self) -> dict:
        healthy, detail = engine_health_ok(self.cfg["engine_url"], 15)
        inf_ok, inf_detail = self._inference(15)
        candidate = self.candidate_running()
        lease_expired = self.lease.expired() if self.cfg["lease_file"] else None
        return {"schema": "foxfire-watchdog-status/1", "healthy": healthy, "health_detail": detail,
                "inference_ok": inf_ok, "inference_detail": inf_detail,
                "candidate_running": candidate, "lease_expired": lease_expired,
                "epoch": self._now()}

    # -- main loop
    def run(self) -> int:
        return self._run_loop()

    def _run_loop(self) -> int:
        record = read_json(os.path.join(self.state_dir, "launch-record.json")) or {}
        inc = record.get("incumbent") or {}
        self.events.emit("armed", pid=os.getpid(), deadline_epoch=self.cfg["deadline_epoch"],
                         reserve_s=self.cfg["reserve_s"],
                         profile=inc.get("profile"), kv_resident=inc.get("kv_resident"))
        # Lease adoption: an existing lease file belongs to whoever holds the
        # maintenance window -- adopt it as-is (even when expired, so the loop can
        # act on the expiry). Only issue a fresh lease when none exists.
        lease_rec = read_json(self.cfg["lease_file"])
        if lease_rec is None:
            lease_expiry = self.lease.issue_or_renew()
            self.events.emit("lease_issued", expiry_epoch=lease_expiry)
        else:
            try:
                lease_expiry = int(lease_rec["expiry_epoch"])
            except (TypeError, ValueError, KeyError):
                lease_expiry = self._now()
            self.events.emit("lease_adopted", expiry_epoch=lease_expiry,
                             expired=self.lease.expired())
        restored_done = False
        serving = False  # the last observation: the incumbent is healthy and alone
        backoff = 1

        while True:
            if self.stop_requested:
                self.events.emit("disarmed", serving=serving)
                return 0
            # absolute deadline, checked first: nothing is started at or after it
            epoch = self._now()
            if epoch >= self.cfg["deadline_epoch"]:
                self.events.emit("deadline_reached", restored=restored_done, serving=serving)
                return self._finish(serving, "" if serving else "deadline reached unrestored")

            # Expired lease with a live candidate: restore the incumbent immediately.
            # This is checked BEFORE the generic status poll so the lease path is the
            # one that acts, and the event proves the lease was the trigger.
            trigger = None
            if self.lease.expired() and self.candidate_running():
                trigger, fault, serving = "expired-lease", "maintenance lease expired with a live candidate", False
                self.events.emit("lease_expired", candidate_running=True)
            else:
                # orchestrator liveness is informational only: the watchdog never depends on it
                if self.cfg.get("orchestrator_pid") and not self.orchestrator_alive():
                    self.events.emit("orchestrator_gone", pid=self.cfg["orchestrator_pid"])
                st = self.status()
                if not self.cfg.get("no_status_events"):
                    # audit every poll observation: this is the evidence that the fault
                    # (e.g. a failing health endpoint) was observed before restoration.
                    self.events.emit("status", healthy=st["healthy"], inference_ok=st["inference_ok"],
                                     candidate_running=st["candidate_running"],
                                     health_detail=st["health_detail"],
                                     inference_detail=st["inference_detail"])
                serving = st["healthy"] and st["inference_ok"] and not st["candidate_running"]
                if serving and restored_done:
                    return self._finish(True, "")
                if not serving:
                    trigger = "fault"
                    fault = (f"healthy={st['healthy']} inference={st['inference_ok']} candidate={st['candidate_running']}")

            if trigger and not self.stop_requested:
                epoch = self._now()
                if epoch >= self.cfg["deadline_epoch"]:
                    continue
                if epoch >= self.reserve_deadline():
                    # inside the reserved restoration window: one bounded final attempt, kept
                    # back from max_attempts, then a verdict before the absolute deadline.
                    self.events.emit("reserve_window", epoch=epoch,
                                     reserve_deadline=self.reserve_deadline(), fault=fault)
                    ok, why = self.restore()
                    self.events.emit("restored", ok=ok, why=why, trigger="reserve-window-final")
                    return self._finish(ok, "" if ok else why)
                if self.attempts >= self.cfg["max_attempts"]:
                    # out of attempts: keep observing, do not hammer, and wake up when the
                    # reserve window opens.
                    backoff = min(backoff * 2, 30)
                    self.events.emit("restore_backoff", attempts=self.attempts, fault=fault)
                    self._sleep(min(backoff, max(self.reserve_deadline() - epoch, 1)))
                    continue
                if trigger == "fault":
                    self.events.emit("fault_detected", fault=fault)
                ok, why = self.restore()
                self.events.emit("restored", ok=ok, why=why, trigger=trigger)
                if not ok:
                    backoff = min(backoff * 2, 30)
                    self._sleep(self.cfg.get("retry_after_s") or backoff)
                    continue
                lease_expiry = self.lease.issue_or_renew()
                if trigger == "expired-lease":
                    return self._finish(True, "")
                restored_done = serving = True
                backoff = 1

            # periodic lease renewal while healthy
            if self._now() >= lease_expiry - max(self.cfg["lease_ttl_s"] // 2, 1):
                lease_expiry = self.lease.issue_or_renew()
                self.events.emit("lease_renewed", expiry_epoch=lease_expiry)

            self._sleep(self.cfg["poll_s"])

    def _finish(self, restored: bool, why: str) -> int:
        verdict = "RESTORED" if restored else "RESTORE_FAILED"
        write_json_atomic(os.path.join(self.state_dir, "verdict.json"),
                          {"schema": VERDICT_SCHEMA, "verdict": verdict, "why": why,
                           "exit_code": 0 if restored else 1, "epoch": self._now()})
        self.events.emit("verdict", verdict=verdict, why=why)
        return 0 if restored else 1


# ---------------------------------------------------------------- commands
def _json_list(value: str | None) -> list[str] | None:
    if value is None:
        return None
    parsed = json.loads(value)
    if isinstance(parsed, str):
        return [parsed]
    if not isinstance(parsed, list) or not all(isinstance(a, str) for a in parsed):
        raise argparse.ArgumentTypeError("must be a JSON string or list of strings")
    return parsed


def build_cfg(args) -> dict:
    """The options given, then (for status) what the armed watchdog uses, then the defaults."""
    saved = (read_json(os.path.join(args.state_dir, "watchdog.json")) or {}) if args.cmd == "status" else {}

    def opt(name, default=None):
        value = getattr(args, name, None)
        return value if value is not None else saved.get(name, default)

    cfg = {
        "state_dir": args.state_dir,
        "deadline_epoch": opt("deadline_epoch"),
        "reserve_s": opt("reserve_s"),
        "poll_s": opt("poll_s"),
        "stop_timeout_s": opt("stop_timeout_s"),
        "start_timeout_s": opt("start_timeout_s"),
        "health_timeout_s": opt("health_timeout_s"),
        "inference_timeout_s": opt("inference_timeout_s"),
        "max_attempts": opt("max_attempts"),
        "lease_file": opt("lease_file"),
        "lease_ttl_s": opt("lease_ttl_s"),
        "engine_url": opt("engine_url", DEFAULT_ENGINE_URL),
        "omniroute_url": opt("omniroute_url", DEFAULT_OMNIROUTE_URL),
        "model": opt("model", DEFAULT_MODEL),
        "inference_prompt": opt("inference_prompt", DEFAULT_PROMPT),
        "api_key_file": opt("api_key_file"),  # the path only; the key is never written anywhere
        "restore_cmd": _json_list(args.restore_cmd) if args.cmd == "arm" else None,
        "candidate_cmd": _json_list(args.candidate_cmd) if args.cmd == "arm" else saved.get("candidate_cmd"),
        "orchestrator_pid": opt("orchestrator_pid"),
        "sleep_cmd": os.environ.get("WD_SLEEP_CMD"),
        "fake_systemctl": os.environ.get("WD_FAKE_SYSTEMCTL"),
        "retry_after_s": float(os.environ.get("WD_RETRY_AFTER_S", "0") or 0),
        "no_status_events": bool(os.environ.get("WD_NO_STATUS_EVENTS")),
        "candidate_marker": opt("candidate_marker") or os.environ.get("WD_CANDIDATE_MARKER"),
    }
    fixed = os.environ.get("WD_NOW")
    if fixed:
        cfg["fixed_now"] = float(fixed)
    return cfg


def validate_arm(cfg: dict) -> None:
    missing = [k for k in ("deadline_epoch", "lease_file", "engine_url", "omniroute_url", "restore_cmd")
               if cfg.get(k) is None]
    if missing:
        print("missing required arm options: " + ", ".join(missing), file=sys.stderr)
        sys.exit(2)
    if cfg["deadline_epoch"] <= now_epoch(cfg.get("fixed_now")):
        print("deadline is in the past", file=sys.stderr)
        sys.exit(2)
    if cfg["reserve_s"] < 0:
        print("--reserve-s must be >= 0", file=sys.stderr)
        sys.exit(2)
    if cfg["reserve_s"] < DEFAULT_RESERVE_S:
        log(cfg.get("state_dir", "."),
            f"reserve {cfg['reserve_s']}s is below the {DEFAULT_RESERVE_S}s default")
    if cfg["max_attempts"] < 1:
        print("--max-attempts must be >= 1", file=sys.stderr)
        sys.exit(2)


def deployed_profile() -> str | None:
    """The profile the NixOS module deployed on this host, if it says."""
    try:
        with open(PROFILE_FILE, encoding="utf-8") as fh:
            return fh.readline().strip() or None
    except OSError:
        return None


def check_launch_record(state_dir: str, profile: str | None = None, kv_resident: int | None = None) -> dict:
    """The watchdog only restores the deployed incumbent. The historical KV cap is required
    only when nothing says which profile is deployed: a profile name already fixes its cap."""
    record = read_json(os.path.join(state_dir, "launch-record.json"))
    if record is None:
        print("no launch-record.json in state dir: record the live incumbent before arming", file=sys.stderr)
        sys.exit(2)
    profile = profile or deployed_profile()
    if profile is None:
        profile = INCUMBENT_PROFILE
        kv_resident = INCUMBENT_KV_RESIDENT if kv_resident is None else kv_resident
    inc = record.get("incumbent") or {}
    if inc.get("profile") != profile or (kv_resident is not None and inc.get("kv_resident") != kv_resident):
        cap = "" if kv_resident is None else f" (kv-resident {kv_resident})"
        print(f"launch record is not the deployed incumbent {profile}{cap}: {inc}", file=sys.stderr)
        sys.exit(3)
    return record


def detach() -> None:
    """Double fork into a new session: survives orchestrator crash/disconnect/termination."""
    if os.fork() > 0:
        os._exit(0)
    os.setsid()
    if os.fork() > 0:
        os._exit(0)
    devnull = os.open(os.devnull, os.O_RDWR)
    os.dup2(devnull, 0)
    os.dup2(devnull, 1)
    os.dup2(devnull, 2)


def start_ticks(pid: int) -> int | None:
    """When the process started, in clock ticks since boot: with the pid, its identity."""
    try:
        with open(f"/proc/{int(pid)}/stat", encoding="utf-8", errors="replace") as fh:
            fields = fh.read().rpartition(")")[2].split()
        return None if fields[0] in "ZX" else int(fields[19])
    except (OSError, ValueError, IndexError):
        return None


def armed_pid(state_dir: str) -> int | None:
    """The live watchdog armed in this state dir. A reused pid is not one."""
    rec = read_json(os.path.join(state_dir, "watchdog.json")) or {}
    pid = rec.get("pid")
    if not isinstance(pid, int) or pid <= 1:
        return None
    ticks = start_ticks(pid)
    if ticks is None or rec.get("start_ticks") not in (None, ticks):
        return None
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as fh:
            args = fh.read().decode("utf-8", "replace").split("\0")
    except OSError:
        return None
    return pid if "arm" in args and any(os.path.basename(a) == os.path.basename(__file__) for a in args) else None


def cmd_arm(args) -> int:
    cfg = build_cfg(args)
    validate_arm(cfg)
    check_launch_record(args.state_dir, args.expected_profile, args.expected_kv_resident)
    # duplicate restoration requests: one watchdog per state dir. A second arm while
    # the first is still alive is rejected (exit 4) instead of double-restoring.
    if not os.environ.get("WD_NO_DEDUP"):
        pid = armed_pid(args.state_dir)
        if pid:
            print(f"duplicate restoration request rejected: watchdog pid {pid} already armed "
                  f"in {args.state_dir}", file=sys.stderr)
            sys.exit(4)
    for sig in (signal.SIGHUP, signal.SIGQUIT):
        try:
            signal.signal(sig, signal.SIG_IGN)
        except (OSError, ValueError):
            pass
    wd = Watchdog(cfg)

    def disarm(_sig, _frame):
        wd.stop_requested = True
    signal.signal(signal.SIGTERM, disarm)  # a restart in progress is finished first
    if args.daemon:
        detach()
    write_json_atomic(os.path.join(args.state_dir, "watchdog.json"),
                      {**cfg, "state_version": STATE_VERSION, "armed_epoch": now_epoch(),
                       "pid": os.getpid(), "start_ticks": start_ticks(os.getpid())})
    rc = wd.run()
    if wd.stop_requested:
        return rc
    verdict = read_json(os.path.join(args.state_dir, "verdict.json")) or {}
    if verdict.get("schema") != VERDICT_SCHEMA:
        write_json_atomic(os.path.join(args.state_dir, "verdict.json"),
                          {"schema": VERDICT_SCHEMA, "verdict": "RESTORED" if rc == 0 else "RESTORE_FAILED",
                           "exit_code": rc, "epoch": now_epoch()})
    return rc


def cmd_status(args) -> int:
    cfg = build_cfg(args)
    wd = Watchdog(cfg)
    st = wd.status()
    write_json_atomic(os.path.join(args.state_dir, "status-latest.json"), st)
    print(json.dumps(st, sort_keys=True))
    return 0 if st["healthy"] and st["inference_ok"] and not st["lease_expired"] else 1


def cmd_disarm(args) -> int:
    pid = armed_pid(args.state_dir)
    if pid:
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except OSError as exc:
            print(f"cannot stop watchdog pid {pid}: {exc}", file=sys.stderr)
            return 5
        end = time.monotonic() + args.wait_s
        while armed_pid(args.state_dir) == pid:
            if time.monotonic() >= end:
                print(f"watchdog pid {pid} is finishing a restart and will then exit; "
                      "nothing was deleted, run disarm again", file=sys.stderr)
                return 5
            time.sleep(0.1)
    for name in ("watchdog.json", "verdict.json", "status-latest.json"):
        try:
            os.unlink(os.path.join(args.state_dir, name))
        except OSError:
            pass
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="FOXFIRE restoration watchdog",
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--state-dir", required=True)
    common.add_argument("--engine-url", default=os.environ.get("FOXFIRE_ENGINE_URL"),
                        help=f"engine health endpoint (default: {DEFAULT_ENGINE_URL})")
    common.add_argument("--omniroute-url",
                        help=f"chat-completions endpoint for inference verification (default: {DEFAULT_OMNIROUTE_URL})")
    common.add_argument("--model", help=f"default: {DEFAULT_MODEL}")
    common.add_argument("--inference-prompt", help="the one-time string is appended to it; the model must answer with only that string")
    common.add_argument("--api-key-file", help="file holding the OmniRoute API key")

    p_arm = sub.add_parser("arm", parents=[common])
    p_arm.add_argument("--restore-cmd", help="JSON argv list; direct incumbent launch (fallback when no systemd unit)")
    p_arm.add_argument("--deadline-epoch", type=int, required=True)
    p_arm.add_argument("--lease-file", required=True)
    p_arm.add_argument("--lease-ttl", type=int, default=DEFAULT_LEASE_TTL_S, dest="lease_ttl_s")
    p_arm.add_argument("--reserve-s", type=int, default=DEFAULT_RESERVE_S)
    p_arm.add_argument("--poll-s", type=int, default=DEFAULT_POLL_S)
    p_arm.add_argument("--stop-timeout-s", type=int, default=DEFAULT_STOP_TIMEOUT_S)
    p_arm.add_argument("--start-timeout-s", type=int, default=DEFAULT_START_TIMEOUT_S)
    p_arm.add_argument("--health-timeout-s", type=int, default=DEFAULT_HEALTH_TIMEOUT_S)
    p_arm.add_argument("--inference-timeout-s", type=int, default=DEFAULT_INFERENCE_TIMEOUT_S)
    p_arm.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS)
    p_arm.add_argument("--candidate-cmd", help="shell command; exit 0 = candidate is live")
    p_arm.add_argument("--candidate-marker", help="file whose existence means a candidate is live")
    p_arm.add_argument("--orchestrator-pid", type=int)
    p_arm.add_argument("--expected-profile", help=f"the deployed profile (default: first line of {PROFILE_FILE})")
    p_arm.add_argument("--expected-kv-resident", type=int)
    p_arm.add_argument("--daemon", action="store_true", help="double-fork into its own session")

    sub.add_parser("status", parents=[common])
    p_dis = sub.add_parser("disarm", parents=[common])
    p_dis.add_argument("--wait-s", type=float, default=30, help="how long to wait for it to exit")

    args = ap.parse_args(argv)
    if args.cmd == "arm":
        return cmd_arm(args)
    if args.cmd == "status":
        return cmd_status(args)
    return cmd_disarm(args)


if __name__ == "__main__":
    sys.exit(main())
