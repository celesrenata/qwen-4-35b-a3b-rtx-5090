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
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import sys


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


def _read_kv_file(p: pathlib.Path) -> dict | None:
    if not p.is_file():
        return None
    return dict(l.split("=", 1) for l in p.read_text().splitlines() if "=" in l)


def newest_outage(log_dir: pathlib.Path, since: float) -> str | None:
    """Text of the newest outage record modified at or after `since`, else None."""
    cands = [f for f in log_dir.glob("outage-*.txt") if f.stat().st_mtime >= since]
    return max(cands, key=lambda f: f.stat().st_mtime).read_text() if cands else None


def main(argv=None) -> int:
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
