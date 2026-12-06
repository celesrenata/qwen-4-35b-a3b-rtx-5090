#!/usr/bin/env python3
"""Experimental-process detection for foxfire-restoration-verify.sh (read-only; reads /proc, or PROC_ROOT for fixtures).

A process is experimental because of WHAT IT IS, never because a string appears in its command line:
  cgroup   its cgroup path has a unit component of an experiment service (foxfire-fl.service, qwen4-rtx-exp.service)
  exe      its executable (/proc/PID/exe; argv[0] only when exe is unreadable) is a basalt-qwen4* engine binary
  script   an interpreter whose script (argv[1] basename) is the campaign controller campaign.py, with the `run` subcommand
  child    its parent chain reaches a process matched by one of the rules above
Production (inkling2-rtx.service cgroup) is never experimental. The verifier's own process and its ancestors are skipped.
An operator ssh shell (session-N.scope, sshd) whose command line merely names foxfire-fl matches none of these rules.
Exit 0: none found. Exit 1: found (one line each: PID<TAB>reason<TAB>command).
"""
import os, re, sys

EXP_UNITS = ("foxfire-fl.service", "qwen4-rtx-exp.service")
PROD_UNIT = "inkling2-rtx.service"
ENGINE_RE = re.compile(r"(^|/|-)basalt-qwen4[^/]*(/bin/[^/]+)?$")
INTERP_RE = re.compile(r"^python[0-9.]*$")


def _read(path, mode="r"):
    try:
        with open(path, mode) as f:
            return f.read()
    except OSError:
        return None


def scan(proc_root="/proc", self_pid=None):
    procs = {}
    for name in os.listdir(proc_root):
        if not name.isdigit():
            continue
        d = os.path.join(proc_root, name)
        raw = _read(os.path.join(d, "cmdline"), "rb")
        if raw is None:
            continue
        argv = [a.decode("utf-8", "replace") for a in raw.split(b"\0") if a]
        ppid = 0
        for line in (_read(os.path.join(d, "status")) or "").splitlines():
            if line.startswith("PPid:"):
                ppid = int(line.split()[1])
        try:
            exe = os.readlink(os.path.join(d, "exe")).replace(" (deleted)", "")
        except OSError:
            exe = ""
        cg = _read(os.path.join(d, "cgroup")) or ""
        procs[int(name)] = {"argv": argv, "ppid": ppid, "exe": exe, "cgroup": cg}

    skip = set()
    p = self_pid
    while p and p in procs and p not in skip:
        skip.add(p)
        p = procs[p]["ppid"]

    def direct(pr):
        units = {c for line in pr["cgroup"].splitlines() for c in line.split(":", 2)[-1].split("/")}
        if PROD_UNIT in units:
            return None
        for u in EXP_UNITS:
            if u in units:
                return "cgroup " + u
        argv = pr["argv"]
        prog = pr["exe"] or (argv[0] if argv else "")
        if ENGINE_RE.search(prog):
            return "exe " + prog
        if argv and (INTERP_RE.match(os.path.basename(pr["exe"] or argv[0])) or INTERP_RE.match(os.path.basename(argv[0]))):
            rest = [a for a in argv[1:] if not a.startswith("-")]
            if rest and os.path.basename(rest[0]) == "campaign.py" and len(rest) > 1 and rest[1] == "run":
                return "script campaign.py run"
        return None

    hits = {}
    for pid, pr in procs.items():
        if pid in skip:
            continue
        r = direct(pr)
        if r:
            hits[pid] = r
    changed = True
    while changed:   # parent/child: descendants of an experimental process
        changed = False
        for pid, pr in procs.items():
            if pid in hits or pid in skip or PROD_UNIT in pr["cgroup"]:
                continue
            if pr["ppid"] in hits:
                hits[pid] = "child of %d" % pr["ppid"]
                changed = True
    return [(pid, hits[pid], " ".join(procs[pid]["argv"])) for pid in sorted(hits)]


def main():
    found = scan(os.environ.get("PROC_ROOT", "/proc"), int(os.environ.get("VERIFY_SELF_PID", os.getppid())))
    for pid, why, cmd in found:
        print("%d\t%s\t%s" % (pid, why, cmd))
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
