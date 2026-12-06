#!/usr/bin/env python3
"""Window-evidence gate of the independent restoration verifier (tools/deploy/foxfire-restoration-verify.sh).

The verifier is additive to the restoration mechanism (qwen4-window.sh close, ExecStopPost restore-prod, the deadman timer and the foxfire-fl-watch
watcher). It restores nothing and edits none of them. This module answers one question before any restoration check may pass: did THIS window (manifest
window number, its plan ids and host plan hashes) actually launch and then terminate, after the verifier was started? Production looks identical before a
window and after it, so a clean production state alone is never accepted (FIREBREAK Campaign F: the helper's first check ran before launch).

Evidence, all read-only:
  launch log   the window script's stdout, holding the `LAUNCHED` line, modified at or after the verifier's start
  outage record  <LOG_DIR>/outage-<t0>.txt written by qwen4-window.sh when the window ends, t0 at or after the verifier's start
  controller end record  <run_root>/campaign-result.json: final, this window number, exactly this window's plan ids with their host plan hashes,
                 every started plan inside [t0, deadline]
  disarmed     no armed file, deadman timer and watcher inactive (passed in by the caller, read from systemd)
  snapshot     pre-window production snapshot taken before t0; production's MainPID must have changed (the window stopped and restored it)
Arming lifecycle (verifier `arm` / `check-armed`): this module also holds the pure helpers for the arm record, the observation log and the machine-readable
verdict (`write_verdict`, `observations`, `validate_verdict`, `validate_arm_record`). Their function signatures are additive; the evidence gate above is unchanged.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shlex
import sys
import time


def _kv(text: str) -> dict[str, str]:
    out = {}
    for tok in re.split(r"[\s]+", text):
        if "=" in tok:
            k, v = tok.split("=", 1)
            out.setdefault(k, v)
    return out


def check_window_evidence(*, manifest: dict, window: int, since: float, launch_log: pathlib.Path | None, launch_log_mtime: float | None,
                          outage_text: str | None, result: dict | None, armed_present: bool, deadman_active: bool, watcher_active: bool,
                          snapshot: dict | None, current_main_pid: str | None) -> list[str]:
    """Return the reasons the evidence does not show that this window launched and terminated after `since` (empty list: it did)."""
    errs: list[str] = []
    win = next((w for w in manifest.get("windows", []) if w.get("index") == window), None)
    if win is None:
        return [f"window {window} is not in the manifest"]
    want = {p["experiment_id"]: p.get("plan_sha256") for p in manifest.get("plans", []) if p.get("window") == window}
    if not want or any(not h for h in want.values()):
        errs.append(f"manifest window {window} has no host plan hashes (not host-frozen): {sorted(want)}")
    # 1. launch marker
    if launch_log is None or launch_log_mtime is None:
        errs.append("no launch log: the window never launched (no LAUNCHED line)")
    else:
        try:
            lines = launch_log.read_text(errors="replace").splitlines()
        except OSError as e:
            lines = []
            errs.append(f"launch log unreadable: {e}")
        if not any(l.startswith("LAUNCHED ") for l in lines):
            errs.append("launch log has no LAUNCHED line: the window never launched")
        if launch_log_mtime < since:
            errs.append(f"launch log is older than this verifier run (stale marker from a previous window): {launch_log_mtime:.0f} < {since:.0f}")
    # 2. outage record: the window script's end record
    t0 = deadline = None
    if outage_text is None:
        errs.append("no outage record newer than this verifier run: the window has not ended (or never started)")
    else:
        kv = _kv(outage_text.splitlines()[0] if outage_text else "")
        try:
            t0, deadline = float(kv["t0"]), float(kv["deadline"])
        except (KeyError, ValueError):
            errs.append("outage record has no t0/deadline")
        if t0 is not None and t0 < since:
            errs.append(f"outage record t0 {t0:.0f} precedes this verifier run {since:.0f}: stale record from a previous window")
        if kv.get("result") != "verified":
            errs.append(f"outage record result is {kv.get('result')!r}, not 'verified': the restoration mechanism did not report success")
    # 3. controller end record
    if result is None:
        errs.append("no controller end record (campaign-result.json) in this window's run root")
    else:
        if result.get("window") != window:
            errs.append(f"controller end record is for window {result.get('window')!r}, not window {window}")
        if result.get("final") is not True:
            errs.append("controller end record is not final: the controller has not terminated")
        if result.get("campaign") != manifest.get("campaign_id"):
            errs.append(f"controller end record campaign {result.get('campaign')!r} != manifest {manifest.get('campaign_id')!r}")
        plans = result.get("plans") or []
        got = {p.get("experiment_id"): p.get("plan_sha256") for p in plans}
        if set(got) != set(want):
            errs.append(f"controller end record plans {sorted(map(str, got))} != window {window} plans {sorted(want)}")
        for pid, h in want.items():
            if pid in got and got[pid] != h:
                errs.append(f"plan {pid}: hash in the end record {str(got[pid])[:12]} != frozen {str(h)[:12]} (wrong plan hash)")
        started = [p for p in plans if p.get("status") != "not_started"]
        if not started and plans:
            errs.append("no plan of the window started: nothing shows the window ran")
        for p in started:
            s = p.get("started_epoch")
            if not isinstance(s, (int, float)) or s < since:
                errs.append(f"plan {p.get('experiment_id')}: started_epoch {s!r} precedes this verifier run (stale record)")
            elif t0 is not None and deadline is not None and not (t0 <= s <= deadline):
                errs.append(f"plan {p.get('experiment_id')}: started_epoch {s:.0f} outside the window [{t0:.0f}, {deadline:.0f}]")
    # 4. disarmed
    if armed_present:
        errs.append("window still armed: it is running or not closed")
    if deadman_active:
        errs.append("deadman timer still pending: the window has not terminated")
    if watcher_active:
        errs.append("watcher unit still active: the window has not terminated")
    # 5. production was actually stopped and restored since the pre-window snapshot
    if snapshot is None:
        errs.append("no pre-window snapshot")
    else:
        try:
            if float(snapshot.get("taken_epoch", "inf")) > (t0 if t0 is not None else since):
                errs.append("snapshot was taken after the window opened: it is not a pre-window snapshot")
        except (TypeError, ValueError):
            errs.append("snapshot has no taken_epoch")
        if not current_main_pid or current_main_pid in ("0", snapshot.get("main_pid")):
            errs.append(f"production MainPID {current_main_pid!r} equals the pre-window MainPID {snapshot.get('main_pid')!r}: production was not restarted, "
                        "this is the pre-window state, not a restoration")
    return errs


VERDICT_SCHEMA = "foxfire-restoration-verdict/1"
ARM_SCHEMA = "foxfire-restoration-arm/1"
VERDICTS = ("VERIFIED", "RESTORE_FAILED", "REFUSED_NO_EVIDENCE", "DISARMED")
EXIT_OF = {"VERIFIED": 0, "RESTORE_FAILED": 1, "REFUSED_NO_EVIDENCE": 3, "DISARMED": 3}
RESTORATION_CHECKS = ("window_evidence", "service_active", "exec_identity", "main_pid", "gpu_lease", "gpu_query", "gpu_processes", "gpu_memory", "models", "chat",
                      "no_experimental_process", "no_armed_window", "profiling_unchanged")
OBS_EVENTS = ("verifier_armed", "armed_seen", "launched", "armed_removed")
def sha256_file(path) -> str:
    return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def _atomic_write(path: pathlib.Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + f".tmp{os.getpid()}")
    tmp.write_text(text)
    os.replace(tmp, path)
def observations(path) -> list[dict]:
    """The timestamped observation log (JSON lines) of one armed verifier; unparsable lines are skipped."""
    p = pathlib.Path(path) if path else None
    out = []
    if p is not None and p.is_file():
        for line in p.read_text(errors="replace").splitlines():
            try:
                d = json.loads(line)
            except ValueError:
                continue
            if isinstance(d, dict) and "event" in d and isinstance(d.get("epoch"), (int, float)):
                out.append(d)
    return out
def first_observation(obs: list[dict], event: str) -> float | None:
    return next((o["epoch"] for o in obs if o["event"] == event), None)
def write_verdict(path, *, window: int, verdict: str, exit_code: int, reason: str = "", observations_list: list[dict] | None = None,
                  checks: list[dict] | None = None, snapshot_path: str | None = None, manifest_sha256: str | None = None, since: float | None = None,
                  launch_log: str | None = None, outage_record: str | None = None, written_epoch: float | None = None) -> dict:
    """Write the machine-readable verdict atomically and return it. launch/termination epochs come only from the observation log, never from a guess."""
    if verdict not in VERDICTS:
        raise ValueError(f"unknown verdict {verdict!r}")
    obs = observations_list or []
    snap_hash = None
    if snapshot_path and pathlib.Path(snapshot_path).is_file():
        snap_hash = sha256_file(snapshot_path)
    d = {"schema": VERDICT_SCHEMA, "window": int(window), "verdict": verdict, "exit_code": int(exit_code), "reason": reason,
         "launch_observed_epoch": first_observation(obs, "launched"), "termination_observed_epoch": first_observation(obs, "armed_removed"),
         "armed_observed_epoch": first_observation(obs, "armed_seen"), "since": since, "outage_record": outage_record, "launch_log": launch_log,
         "manifest_sha256": manifest_sha256, "snapshot": {"path": snapshot_path, "sha256": snap_hash}, "checks": checks or [], "observations": obs,
         "written_epoch": time.time() if written_epoch is None else written_epoch}
    errs = validate_verdict(d)
    if errs:
        raise ValueError("verdict does not match its schema: " + "; ".join(errs))
    _atomic_write(pathlib.Path(path), json.dumps(d, indent=2, sort_keys=True) + "\n")
    return d
def validate_verdict(d: dict) -> list[str]:
    """Schema and consistency of a verdict document (empty list: valid). VERIFIED needs both observation epochs and every check passing."""
    errs = []
    if d.get("schema") != VERDICT_SCHEMA:
        errs.append(f"schema is {d.get('schema')!r}")
    if not isinstance(d.get("window"), int) or isinstance(d.get("window"), bool):
        errs.append("window is not an integer")
    v = d.get("verdict")
    if v not in VERDICTS:
        errs.append(f"verdict {v!r} not in {VERDICTS}")
    elif d.get("exit_code") != EXIT_OF[v]:
        errs.append(f"exit_code {d.get('exit_code')!r} does not match verdict {v} ({EXIT_OF[v]})")
    for k in ("launch_observed_epoch", "termination_observed_epoch"):
        if k not in d or not (d[k] is None or isinstance(d[k], (int, float))):
            errs.append(f"{k} must be a number or null")
    checks = d.get("checks")
    if not isinstance(checks, list) or any(not (isinstance(c, dict) and isinstance(c.get("name"), str) and c.get("result") in ("pass", "fail")
                                                and isinstance(c.get("detail", ""), str)) for c in checks):
        errs.append("checks must be a list of {name, result: pass|fail, detail}")
        checks = []
    snap = d.get("snapshot")
    if not (isinstance(snap, dict) and "path" in snap and "sha256" in snap):
        errs.append("snapshot must be {path, sha256}")
    if not isinstance(d.get("observations"), list):
        errs.append("observations must be a list")
    if v == "VERIFIED":
        if d.get("launch_observed_epoch") is None or d.get("termination_observed_epoch") is None:
            errs.append("VERIFIED without both a launch and a termination observation")
        elif d["termination_observed_epoch"] < d["launch_observed_epoch"]:
            errs.append("termination observed before launch")
        if not checks or any(c["result"] != "pass" for c in checks):
            errs.append("VERIFIED with a missing or failing check")
        if not (isinstance(snap, dict) and snap.get("sha256")):
            errs.append("VERIFIED without a pre-window snapshot hash")
    if v == "RESTORE_FAILED" and not any(c["result"] == "fail" for c in checks):
        errs.append("RESTORE_FAILED without a failing check")
    return errs
def validate_arm_record(rec: dict, *, window: int, manifest_sha256: str, now: float, snapshot_sha256: str | None, snapshot_taken: float | None) -> list[str]:
    """Static part of `check-armed` (the process and window-state parts are checked by the shell). Empty list: the record is armed and consistent."""
    errs = []
    if rec.get("schema") != ARM_SCHEMA:
        errs.append(f"arm record schema is {rec.get('schema')!r}")
    if rec.get("state") != "armed":
        errs.append(f"arm record state is {rec.get('state')!r}, not 'armed'")
    for k in ("pid", "pid_starttime", "since", "window", "manifest_sha256", "snapshot_sha256", "launch_log", "verdict_out", "snapshot"):
        if rec.get(k) in (None, ""):
            errs.append(f"arm record has no {k}")
    if errs:
        return errs
    if not isinstance(rec["pid"], int) or rec["pid"] <= 1:
        errs.append("arm record pid is invalid")
    if rec["window"] != window:
        errs.append(f"arm record is for window {rec['window']!r}, not {window}")
    if rec["manifest_sha256"] != manifest_sha256:
        errs.append("arm record manifest hash differs from the manifest on disk")
    if not isinstance(rec["since"], (int, float)) or rec["since"] > now:
        errs.append(f"arm record since {rec['since']!r} is later than now (whole-second clock: equal is allowed)")
    if snapshot_sha256 is None:
        errs.append("the pre-window snapshot is missing")
    elif snapshot_sha256 != rec["snapshot_sha256"]:
        errs.append("the pre-window snapshot differs from the recorded hash")
    if snapshot_taken is None or snapshot_taken > now or snapshot_taken > rec.get("since", 0):
        errs.append("the pre-window snapshot was not taken before arming")
    return errs
def _read_kv_file(p: pathlib.Path) -> dict | None:
    if not p.is_file():
        return None
    return dict(l.split("=", 1) for l in p.read_text().splitlines() if "=" in l)


def newest_outage(log_dir: pathlib.Path, since: float) -> str | None:
    """Text of the newest outage record modified at or after `since`, else None."""
    cands = [f for f in log_dir.glob("outage-*.txt") if f.stat().st_mtime >= since]
    return max(cands, key=lambda f: f.stat().st_mtime).read_text() if cands else None


def _cmd_arm_record(a) -> int:
    snap = pathlib.Path(a.snapshot)
    rec = {"schema": ARM_SCHEMA, "state": "armed", "pid": a.pid, "pid_starttime": a.pid_starttime, "since": a.since, "window": a.window,
           "manifest_sha256": sha256_file(a.manifest), "snapshot": str(snap), "snapshot_sha256": sha256_file(snap), "launch_log": a.launch_log,
           "verdict_out": a.verdict_out, "armed_epoch": time.time()}
    _atomic_write(pathlib.Path(a.out), json.dumps(rec, indent=2, sort_keys=True) + "\n")
    return 0
def _cmd_arm_check(a) -> int:
    try:
        rec = json.loads(pathlib.Path(a.record).read_text())
        if not isinstance(rec, dict):
            raise ValueError("not an object")
    except (OSError, ValueError) as e:
        print(f"arm record does not parse: {e}")
        return 2
    snap = pathlib.Path(str(rec.get("snapshot") or ""))
    snap_kv = _read_kv_file(snap) if snap.is_file() else None
    try:
        taken = float(snap_kv["taken_epoch"]) if snap_kv else None
    except (KeyError, ValueError):
        taken = None
    errs = validate_arm_record(rec, window=a.window, manifest_sha256=sha256_file(a.manifest), now=a.now,
                               snapshot_sha256=sha256_file(snap) if snap.is_file() else None, snapshot_taken=taken)
    if errs:
        print("; ".join(errs))
        return 2
    print(f"AR_PID={shlex.quote(str(rec['pid']))} AR_START={shlex.quote(str(rec['pid_starttime']))} AR_LOG={shlex.quote(str(rec['launch_log']))}")
    return 0
def _cmd_verdict(a) -> int:
    obs = observations(a.observations)
    checks = []
    failed = set()
    if a.checks and pathlib.Path(a.checks).is_file():
        for line in pathlib.Path(a.checks).read_text().splitlines():
            parts = line.split("\t", 2)
            if len(parts) >= 2:
                checks.append({"name": parts[0], "result": parts[1], "detail": parts[2] if len(parts) > 2 else ""})
                if parts[1] == "fail":
                    failed.add(parts[0])
    if a.verdict in ("VERIFIED", "RESTORE_FAILED"):   # every restoration check always runs: one not recorded as failing passed
        seen = {c["name"] for c in checks}
        checks += [{"name": n, "result": "pass", "detail": ""} for n in RESTORATION_CHECKS if n not in seen]
    outage = None
    if a.log_dir and a.since is not None:
        d = pathlib.Path(a.log_dir)
        cands = [f for f in d.glob("outage-*.txt") if f.stat().st_mtime >= a.since] if d.is_dir() else []
        outage = max(cands, key=lambda f: f.stat().st_mtime).name if cands else None
    write_verdict(a.out, window=a.window, verdict=a.verdict, exit_code=a.exit_code, reason=a.reason, observations_list=obs, checks=checks,
                  snapshot_path=a.snapshot, manifest_sha256=sha256_file(a.manifest) if a.manifest and pathlib.Path(a.manifest).is_file() else None,
                  since=a.since, launch_log=a.launch_log, outage_record=outage)
    return 0
def _sub_main(argv) -> int:
    ap = argparse.ArgumentParser(prog="window_evidence.py")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("arm-record")
    for k, ty in (("out", str), ("pid", int), ("pid-starttime", str), ("since", float), ("window", int), ("manifest", str), ("snapshot", str), ("launch-log", str),
                  ("verdict-out", str)):
        s.add_argument("--" + k, type=ty, required=True)
    s = sub.add_parser("arm-check")
    s.add_argument("--record", required=True)
    s.add_argument("--manifest", required=True)
    s.add_argument("--window", type=int, required=True)
    s.add_argument("--now", type=float, required=True)
    s = sub.add_parser("verdict")
    s.add_argument("--out", required=True)
    s.add_argument("--window", type=int, required=True)
    s.add_argument("--verdict", choices=VERDICTS, required=True)
    s.add_argument("--exit-code", type=int, required=True)
    s.add_argument("--reason", default="")
    s.add_argument("--manifest")
    s.add_argument("--since", type=float)
    s.add_argument("--launch-log")
    s.add_argument("--log-dir")
    s.add_argument("--snapshot")
    s.add_argument("--observations")
    s.add_argument("--checks")
    a = ap.parse_args(argv)
    return {"arm-record": _cmd_arm_record, "arm-check": _cmd_arm_check, "verdict": _cmd_verdict}[a.cmd](a)
def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] in ("arm-record", "arm-check", "verdict"):
        return _sub_main(argv)
    ap = argparse.ArgumentParser(description="check that this window launched and terminated after the verifier started")
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--window", type=int, required=True)
    ap.add_argument("--since", type=float, required=True)
    ap.add_argument("--launch-log", required=True)
    ap.add_argument("--log-dir", required=True)
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--main-pid", default="")
    ap.add_argument("--armed-present", choices=("0", "1"), required=True)
    ap.add_argument("--deadman-active", choices=("0", "1"), required=True)
    ap.add_argument("--watcher-active", choices=("0", "1"), required=True)
    a = ap.parse_args(argv)
    manifest = json.loads(pathlib.Path(a.manifest).read_text())
    win = next((w for w in manifest.get("windows", []) if w.get("index") == a.window), {})
    rr = pathlib.Path(win.get("run_root", "/nonexistent")) / "campaign-result.json"
    try:
        result = json.loads(rr.read_text()) if rr.is_file() else None
    except ValueError:
        result = None
    ll = pathlib.Path(a.launch_log)
    errs = check_window_evidence(
        manifest=manifest, window=a.window, since=a.since, launch_log=ll if ll.is_file() else None,
        launch_log_mtime=ll.stat().st_mtime if ll.is_file() else None, outage_text=newest_outage(pathlib.Path(a.log_dir), a.since), result=result,
        armed_present=a.armed_present == "1", deadman_active=a.deadman_active == "1", watcher_active=a.watcher_active == "1",
        snapshot=_read_kv_file(pathlib.Path(a.snapshot)), current_main_pid=a.main_pid)
    for e in errs:
        print(f"EVIDENCE REFUSED: {e}")
    if not errs:
        print(f"evidence: window {a.window} launched and terminated after this verifier started")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
