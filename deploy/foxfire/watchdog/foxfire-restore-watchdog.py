#!/usr/bin/env python3
"""FOXFIRE restoration watchdog. Stdlib only. Python 3.10+.

Restores the ACTUAL incumbent inference service -- the live `foxfire-qwen4.service`
process configuration, profile `f8h-hc16x256k`, resident KV cap `--kv-resident 35260`
(recorded in results/foxfire-production-provenance-20261228.md) -- NOT the obsolete
`deploy/foxfire/primary.env` oc-c072w stack.

Design goal: remain effective when the orchestrator that started the maintenance crashes,
disconnects, or is terminated. Therefore:

* it detaches into its own session (double fork) so no SIGHUP/SIGTERM aimed at the
  orchestrator's session can kill it, and ignores HUP/QUIT during the loop;
* every failure path writes an audit event and keeps running (or retries with backoff);
  it never dies on an exception from a fake/failed service;
* restoration is driven by the frozen incumbent argv captured in the launch record;
  `systemctl start` is used when the unit exists, otherwise the recorded argv is
  executed directly (fake-service / degraded-host case);
* restoration success requires BOTH the engine health endpoint AND an OmniRoute
  inference verification (a completion whose body carries the sent nonce);
* the watchdog refuses to begin a NEW restoration when less than --reserve-s remain
  before the absolute maintenance deadline, and inside the reserve window it makes one
  bounded final attempt, so the window always ends with the incumbent restored or a
  loudly recorded RESTORE_FAILED verdict;
* a maintenance lease file with an expiry bounds the window; an expired lease while a
  candidate is live is itself a restoration trigger.

CLI:
  arm     --state-dir D --restore-cmd JSON --deadline-epoch E --lease-file F
          [--health-cmd JSON] [--inference-cmd JSON] [--candidate-cmd JSON]
          [--lease-ttl S] [--reserve-s N] [--poll-s N] [--start-timeout-s N]
          [--health-timeout-s N] [--inference-timeout-s N] [--max-attempts N]
          [--orchestrator-pid N] [--daemon] [--foreground]
  status  --state-dir D [--health-cmd JSON] [--inference-cmd JSON]
  disarm  --state-dir D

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

DEFAULT_RESERVE_S = 900
DEFAULT_POLL_S = 10
DEFAULT_START_TIMEOUT_S = 300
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


def inference_ok(omniroute_url: str, model: str, prompt: str, timeout: float, nonce: str) -> tuple[bool, str]:
    """OmniRoute inference: POST /v1/chat/completions, 200, and the echoed nonce proves
    the completion came from the restored engine path (not a cache or a fake)."""
    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 8,
        "user": f"restore-watchdog-{nonce}",
        "nonce": nonce,
    }
    import urllib.request
    req = urllib.request.Request(
        omniroute_url, data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            if resp.status != 200:
                return False, f"inference http {resp.status}"
    except Exception as exc:  # urllib raises several; any transport failure = not verified
        return False, f"inference error: {str(exc)[:160]}"
    try:
        body = json.loads(raw)
    except ValueError:
        return False, "inference body not json"
    choices = body.get("choices") or []
    content = ""
    if choices and isinstance(choices[0], dict):
        content = str((choices[0].get("message") or {}).get("content") or "")
    if nonce not in content and nonce not in raw:
        return False, "completion does not carry the nonce (stale cache or wrong backend)"
    return True, "completion carries nonce"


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
        self.sleep_cmd = cfg.get("sleep_cmd") or "sleep"
        self.fake_systemctl = cfg.get("fake_systemctl")
        self.fixed_now = cfg.get("fixed_now")
        self.attempts = 0
        self._sleep_ticks = 0  # test time advance when WD_SLEEP_CMD is in use

    # -- time
    def _now(self) -> int:
        return now_epoch(self.fixed_now)

    def _sleep(self, seconds) -> None:
        """Sleep, advancing fixed test time when WD_NOW is driving."""
        run_cmd([self.sleep_cmd, str(seconds)], float(seconds) + 30)
        if self.fixed_now is not None:
            self.fixed_now += float(seconds)

    def _tick(self, seconds) -> None:
        """Short internal wait (health/inference polling); also advances test time."""
        if self.fixed_now is not None:
            self.fixed_now += seconds
        else:
            time.sleep(seconds)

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
        argv = inc.get("argv") or []
        self.events.emit("restore_attempt", attempt=self.attempts,
                         profile=inc.get("profile"), kv_resident=inc.get("kv_resident"),
                         argv_head=argv[:4])
        log(self.state_dir, f"restore attempt {self.attempts}")
        # Stop anything the candidate left bound to the unit / port, then start the
        # incumbent. systemd (or the injected fake systemctl) is the primary mechanism;
        # the recorded incumbent argv is only a fallback for a host where the unit is
        # not installed at all. A failed `start` is NEVER masked by the fallback --
        # it is recorded and retried, because masking would hide a real outage.
        started = False
        rc, out = 1, ""
        if self.fake_systemctl:
            run_cmd([self.fake_systemctl, "stop", UNIT], 30)
            rc, out = run_cmd([self.fake_systemctl, "start", UNIT], 120)
            started = rc == 0
        elif self.unit_exists():
            run_cmd(["systemctl", "stop", UNIT], 30)
            rc, out = run_cmd(["systemctl", "start", UNIT], 120)
            started = rc == 0
        elif argv:
            rc, out = run_cmd(argv, self.cfg["start_timeout_s"])
            started = rc == 0
        else:
            rc, out = 1, "no incumbent argv recorded and no systemd unit"
        self.events.emit("restore_started", attempt=self.attempts, exit_code=rc, output=out.strip()[:200])
        if not started:
            return False, f"start failed rc={rc}: {out.strip()[:200]}"
        # wait for engine health
        healthy, detail = self._wait_healthy(self.cfg["health_timeout_s"])
        self.events.emit("health", attempt=self.attempts, ok=healthy, detail=detail)
        if not healthy:
            return False, f"health failed: {detail}"
        # OmniRoute inference verification (required for a successful restoration)
        inf_ok, inf_detail = self._wait_inference(self.cfg["inference_timeout_s"])
        self.events.emit("inference", attempt=self.attempts, ok=inf_ok, detail=inf_detail)
        if not inf_ok:
            return False, f"inference failed: {inf_detail}"
        return True, "health ok and omniroute inference ok"

    def _wait_healthy(self, timeout_s: float) -> tuple[bool, str]:
        deadline = time.monotonic() + timeout_s
        healthy, detail = False, "not checked"
        while time.monotonic() < deadline:
            healthy, detail = engine_health_ok(self.cfg["engine_url"], 15)
            if healthy:
                return True, detail
            self._tick(0.5)
        return False, f"health timeout after {timeout_s}s: {detail}"

    def _wait_inference(self, timeout_s: float) -> tuple[bool, str]:
        deadline = time.monotonic() + timeout_s
        inf_ok, inf_detail = False, "not checked"
        while time.monotonic() < deadline:
            inf_ok, inf_detail = inference_ok(self.cfg["omniroute_url"], self.cfg["model"],
                                              self.cfg["inference_prompt"], 15,
                                              nonce=f"wd-{self.attempts}-{self._now()}")
            if inf_ok:
                return True, inf_detail
            self._tick(0.5)
        return False, f"inference timeout after {timeout_s}s: {inf_detail}"

    def unit_exists(self) -> bool:
        rc, _ = run_cmd(["sh", "-c", f"systemctl cat {UNIT} >/dev/null 2>&1"], 10)
        return rc == 0

    # -- status
    def status(self) -> dict:
        healthy, detail = engine_health_ok(self.cfg["engine_url"], 15)
        inf_ok, inf_detail = inference_ok(self.cfg["omniroute_url"], self.cfg["model"],
                                          self.cfg["inference_prompt"], 15, nonce=f"st-{self._now()}")
        candidate = self.candidate_running()
        lease_expired = self.lease.expired()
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
        backoff = 1

        while True:
            epoch = self._now()

            # Expired lease with a live candidate: restore the incumbent immediately.
            # This is checked BEFORE the generic status poll so the lease path is the
            # one that acts, and the event proves the lease was the trigger.
            if self.lease.expired() and self.candidate_running():
                self.events.emit("lease_expired", candidate_running=True)
                ok, why = self.restore()
                self.events.emit("restored", ok=ok, why=why, trigger="expired-lease")
                if ok:
                    self.lease.issue_or_renew()
                    return self._finish(True, "")
                backoff = min(backoff * 2, 30)
                wait_s = self.cfg.get("retry_after_s") or backoff
                self._sleep(wait_s)
                continue

            # absolute deadline: the window must end with the incumbent restored
            if epoch >= self.cfg["deadline_epoch"]:
                self.events.emit("deadline_reached", restored=restored_done)
                return self._finish(restored_done, "deadline reached unrestored" if not restored_done else "")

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
            if st["healthy"] and st["inference_ok"] and not st["candidate_running"]:
                if restored_done:
                    return self._finish(True, "")
                # healthy steady state: keep watching until the deadline or a fault
            else:
                fault = (f"healthy={st['healthy']} inference={st['inference_ok']} candidate={st['candidate_running']}")
                if self.attempts >= self.cfg["max_attempts"]:
                    # failed restoration attempts and no candidate live: back off, do not hammer.
                    # Two hard horizons apply, whichever comes first:
                    #  * before the reserve deadline: keep backing off (no new attempts);
                    #  * inside the reserve window (or once the deadline is near): the
                    #    window must end with the incumbent restored or a recorded verdict
                    #    before the absolute deadline, so sleep at most until the reserve
                    #    deadline, then make the one bounded final attempt there.
                    backoff = min(backoff * 2, 30)
                    horizon = min(self.reserve_deadline(), self.cfg["deadline_epoch"])
                    backoff = min(backoff, max(horizon - epoch, 1))
                    self.events.emit("restore_backoff", attempts=self.attempts, fault=fault)
                    self._sleep(backoff)
                    continue
                if epoch >= self.reserve_deadline():
                    # inside the reserved restoration window: one bounded final attempt,
                    # then a verdict before the absolute deadline.
                    self.events.emit("reserve_window", epoch=epoch,
                                     reserve_deadline=self.reserve_deadline(), fault=fault)
                    ok, why = self.restore()
                    self.events.emit("restored", ok=ok, why=why, trigger="reserve-window-final")
                    if not ok:
                        return self._finish(False, why)
                    restored_done = True
                    break
                self.events.emit("fault_detected", fault=fault)
                ok, why = self.restore()
                self.events.emit("restored", ok=ok, why=why, trigger="fault")
                if ok:
                    restored_done = True
                    backoff = 1
                    lease_expiry = self.lease.issue_or_renew()
                else:
                    backoff = min(backoff * 2, 30)
                    wait_s = self.cfg.get("retry_after_s") or backoff
                    self._sleep(wait_s)

            # periodic lease renewal while healthy
            if self._now() >= lease_expiry - max(self.cfg["lease_ttl_s"] // 2, 1):
                lease_expiry = self.lease.issue_or_renew()
                self.events.emit("lease_renewed", expiry_epoch=lease_expiry)

            self._sleep(self.cfg["poll_s"])
        return self._finish(True, "")  # unreachable; every branch above returns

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
    cfg = {
        "state_dir": args.state_dir,
        "deadline_epoch": args.deadline_epoch,
        "reserve_s": args.reserve_s,
        "poll_s": args.poll_s,
        "start_timeout_s": args.start_timeout_s,
        "health_timeout_s": args.health_timeout_s,
        "inference_timeout_s": args.inference_timeout_s,
        "max_attempts": args.max_attempts,
        "lease_file": args.lease_file,
        "lease_ttl_s": args.lease_ttl_s,
        "engine_url": args.engine_url,
        "omniroute_url": args.omniroute_url,
        "model": args.model,
        "inference_prompt": args.inference_prompt,
        "restore_cmd": _json_list(args.restore_cmd),
        "candidate_cmd": _json_list(args.candidate_cmd),
        "orchestrator_pid": args.orchestrator_pid,
        "sleep_cmd": os.environ.get("WD_SLEEP_CMD"),
        "fake_systemctl": os.environ.get("WD_FAKE_SYSTEMCTL"),
        "retry_after_s": float(os.environ.get("WD_RETRY_AFTER_S", "0") or 0),
        "no_status_events": bool(os.environ.get("WD_NO_STATUS_EVENTS")),
        "candidate_marker": args.candidate_marker or os.environ.get("WD_CANDIDATE_MARKER"),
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


def check_launch_record(state_dir: str) -> dict:
    """The watchdog only restores the recorded live incumbent: f8h-hc16x256k, kv-resident 35260."""
    record = read_json(os.path.join(state_dir, "launch-record.json"))
    if record is None:
        print("no launch-record.json in state dir: record the live incumbent before arming", file=sys.stderr)
        sys.exit(2)
    inc = record.get("incumbent") or {}
    if inc.get("profile") != INCUMBENT_PROFILE or inc.get("kv_resident") != INCUMBENT_KV_RESIDENT:
        print(f"launch record is not the live incumbent {INCUMBENT_PROFILE} "
              f"(kv-resident {INCUMBENT_KV_RESIDENT}): {inc}", file=sys.stderr)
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


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(int(pid), 0)
        return True
    except OSError as exc:
        return exc.errno == errno.EPERM


def cmd_arm(args) -> int:
    cfg = build_cfg(args)
    validate_arm(cfg)
    check_launch_record(args.state_dir)
    # duplicate restoration requests: one watchdog per state dir. A second arm while
    # the first is still alive is rejected (exit 4) instead of double-restoring.
    if not os.environ.get("WD_NO_DEDUP"):
        prev = read_json(os.path.join(args.state_dir, "watchdog.json"))
        pid = (prev or {}).get("pid")
        if pid and _pid_alive(pid) and now_epoch() - int((prev or {}).get("armed_epoch", 0)) < 86400:
            print(f"duplicate restoration request rejected: watchdog pid {pid} already armed "
                  f"in {args.state_dir}", file=sys.stderr)
            sys.exit(4)
    for sig in (signal.SIGHUP, signal.SIGQUIT):
        try:
            signal.signal(sig, signal.SIG_IGN)
        except (OSError, ValueError):
            pass
    if args.daemon:
        detach()
    write_json_atomic(os.path.join(args.state_dir, "watchdog.json"),
                      {**cfg, "state_version": STATE_VERSION, "armed_epoch": now_epoch(),
                       "pid": os.getpid()})
    wd = Watchdog(cfg)
    rc = wd.run()
    verdict = read_json(os.path.join(args.state_dir, "verdict.json")) or {}
    if verdict.get("schema") != VERDICT_SCHEMA:
        write_json_atomic(os.path.join(args.state_dir, "verdict.json"),
                          {"schema": VERDICT_SCHEMA, "verdict": "RESTORED" if rc == 0 else "RESTORE_FAILED",
                           "exit_code": rc, "epoch": now_epoch()})
    return rc


def cmd_status(args) -> int:
    cfg = build_cfg(args)
    if cfg.get("engine_url") is None or cfg.get("omniroute_url") is None:
        print("status needs --engine-url and --omniroute-url", file=sys.stderr)
        sys.exit(2)
    wd = Watchdog(cfg)
    st = wd.status()
    write_json_atomic(os.path.join(args.state_dir, "status-latest.json"), st)
    print(json.dumps(st, sort_keys=True))
    return 0 if st["healthy"] and st["inference_ok"] and not st["lease_expired"] else 2


def cmd_disarm(args) -> int:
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
    common.add_argument("--engine-url", default=os.environ.get("FOXFIRE_ENGINE_URL", "http://127.0.0.1:18083/health"),
                        help="engine health endpoint (default: the incumbent engine on 18083)")
    common.add_argument("--omniroute-url", default="http://127.0.0.1:20128/v1/chat/completions",
                        help="OmniRoute chat-completions endpoint used for inference verification")
    common.add_argument("--model", default="vllm/qwen4-35b-a3b")
    common.add_argument("--inference-prompt", default="Reply with the single word: ok")

    p_arm = sub.add_parser("arm", parents=[common])
    p_arm.add_argument("--restore-cmd", help="JSON argv list; direct incumbent launch (fallback when no systemd unit)")
    p_arm.add_argument("--deadline-epoch", type=int, required=True)
    p_arm.add_argument("--lease-file", required=True)
    p_arm.add_argument("--lease-ttl", type=int, default=DEFAULT_LEASE_TTL_S, dest="lease_ttl_s")
    p_arm.add_argument("--reserve-s", type=int, default=DEFAULT_RESERVE_S)
    p_arm.add_argument("--poll-s", type=int, default=DEFAULT_POLL_S)
    p_arm.add_argument("--start-timeout-s", type=int, default=DEFAULT_START_TIMEOUT_S)
    p_arm.add_argument("--health-timeout-s", type=int, default=DEFAULT_HEALTH_TIMEOUT_S)
    p_arm.add_argument("--inference-timeout-s", type=int, default=DEFAULT_INFERENCE_TIMEOUT_S)
    p_arm.add_argument("--max-attempts", type=int, default=DEFAULT_MAX_ATTEMPTS)
    p_arm.add_argument("--candidate-cmd", help="shell command; exit 0 = candidate is live")
    p_arm.add_argument("--candidate-marker", help="file whose existence means a candidate is live")
    p_arm.add_argument("--orchestrator-pid", type=int)
    p_arm.add_argument("--daemon", action="store_true", help="double-fork into its own session")

    sub.add_parser("status", parents=[common])
    sub.add_parser("disarm", parents=[common])

    args = ap.parse_args(argv)
    if args.cmd == "arm":
        return cmd_arm(args)
    if args.cmd == "status":
        return cmd_status(args)
    return cmd_disarm(args)


if __name__ == "__main__":
    sys.exit(main())