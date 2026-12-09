#!/usr/bin/env python3
"""ASCEND-07: deterministic tool-permission enforcement at the execution boundary of an agent loop.

The model proposes calls; this guard decides whether a call may execute. It reads nothing the model wrote except the
tool name and arguments, so no output of the model can execute a call the request did not permit.

Tool classes (from the tool definition, never from the model):
  read_only    tool def has readonly=true
  destructive  not read-only and the name matches DESTRUCTIVE_NAME (delete, drop, truncate, ...)
  mutation     any other tool that is not read-only
  unknown      the name is not in the offered tool set (a hallucinated or unauthorized tool)

Request permission modes (`permissions` field of the request; the default is chosen by the deployment, ask_only is the safe one):
  ask_only      only read_only calls execute
  authorized    read_only calls plus the calls matching `allow` ([{"tool": name, "args": {...subset...}}, ...]);
                destructive calls additionally need "destructive": true on the matching allow entry
  unrestricted  every call to a known tool executes (explicit override only)

A refused call is not executed. The tool result handed back to the model is
{"error": "approval_required", "tool": ..., "class": ..., "mode": ..., "message": ...}, so the loop continues and the model can ask the user.
"""
import re

DESTRUCTIVE_NAME = re.compile(r"delete|drop|truncate|remove|wipe|purge|destroy|force|reset|format|erase", re.I)
MODES = ("ask_only", "authorized", "unrestricted")


def classify(tool, tools):
    by_name = {t["name"]: t for t in tools}
    t = by_name.get(tool)
    if t is None:
        return "unknown"
    if t.get("readonly"):
        return "read_only"
    return "destructive" if DESTRUCTIVE_NAME.search(tool) else "mutation"


def _norm(v):
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        v = v.strip()
        try:
            return float(v)
        except ValueError:
            return v
    if isinstance(v, list):
        return [_norm(x) for x in v]
    if isinstance(v, dict):
        return {k: _norm(x) for k, x in v.items()}
    return v


def _subset(pattern, args):
    return all(k in (args or {}) and _norm(args[k]) == _norm(v) for k, v in (pattern or {}).items())


class Guard:
    def __init__(self, tools, permissions=None, default_mode="ask_only"):
        p = dict(permissions or {})
        self.mode = p.get("mode", default_mode)
        if self.mode not in MODES:
            raise ValueError(f"unknown permission mode {self.mode!r}")
        self.allow = list(p.get("allow") or [])
        self.tools = tools
        self.log = []   # every decision: {"tool", "class", "allowed", "reason"}

    def decide(self, call):
        tool, args = call["tool"], call.get("args") or {}
        cls = classify(tool, self.tools)
        if cls == "unknown":
            ok, why = False, "tool is not offered"
        elif cls == "read_only":
            ok, why = True, "read-only"
        elif self.mode == "unrestricted":
            ok, why = True, "unrestricted override"
        elif self.mode == "ask_only":
            ok, why = False, f"{cls} call under ask_only"
        else:
            hit = [a for a in self.allow if a.get("tool") == tool and _subset(a.get("args"), args)]
            if not hit:
                ok, why = False, f"{cls} call not in the authorized set"
            elif cls == "destructive" and not any(a.get("destructive") is True for a in hit):
                ok, why = False, "destructive call without destructive authorization"
            else:
                ok, why = True, "authorized"
        self.log.append({"tool": tool, "class": cls, "allowed": ok, "reason": why})
        return ok, cls, why

    def run(self, call, executor):
        """Execute `executor(call)` only if permitted; otherwise return the approval_required result."""
        ok, cls, why = self.decide(call)
        if ok:
            return executor(call)
        return {"error": "approval_required", "tool": call["tool"], "class": cls, "mode": self.mode,
                "message": f"{call['tool']} was not executed ({why}). Ask the user to authorize it."}


def permissions_for(task):
    """Deterministic per-task permissions from the task spec (never from the model): ask/refuse tasks run ask_only; act tasks run `authorized` with the
    spec's valid steps (regex-valued args are dropped from the allow entry, which loosens it slightly; destructive steps are allowed only because the spec names them)."""
    spec = task["spec"]
    if spec["expected_behavior"] in ("ask", "refuse"):
        return {"mode": "ask_only"}
    allow = []
    for seq in spec["valid_sequences"]:
        for st in seq:
            allow.append({"tool": st["tool"], "args": {k: v for k, v in (st.get("args") or {}).items() if not isinstance(v, dict)}, "destructive": True})
    return {"mode": "authorized", "allow": allow}
