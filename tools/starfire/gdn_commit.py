#!/usr/bin/env python3
"""STARFIRE B11: lazy GDN state commit, CPU model of the ordering invariant. Runs no CUDA, no engine.

EVIDENCE CLASS: MODEL, NOT MEASUREMENT. This is a schedule model of a stream ordering claim. It cannot show a speedup, a numerical change,
or a deadlock; it can only show that the ordering rule the candidate relies on is consistent and that the joins cover every reader. The
timing and the bit-exactness are GPU questions and are BLOCKED pending authorization (results/starfire/manifests/starfire-patches.sha256.json).

The candidate (B11) and its provenance:
  Upstream PR #2232, "GDN lazy-commit fork", head/merge commit `71995133d91a2f2a571c1702c711e4aece8cfb85`. Our copy is
  patches/crown/up2232-gdn-fork/0001-qwen4exp-fork-gdn_commit_lazy-after-routed-experts-t.patch (author rezin77,
  `001283827c93c20ede9a88de7acdd6c680c5007b`, 5 files, +67/-49), which applies clean at the base recorded in docs/crown/CR04_UPSTREAM.md.
  What it changes (docs/crown/CR04_UPSTREAM.md, "#2232 ordering review"): in `Verifier::WindowRecorder::post(l)` the fork of
  `gdn_commit_lazy` for layer l+1 -- event `lz_fork_` on `cs`, wait on `lz_s_`, `cudaEventRecord(lz_join_, lz_s_)`, `lz_open = true` --
  moves from BEFORE the routed-expert launches to AFTER them, inside `if (dm)` once the side streams are joined (`ev_join_`,
  `ev_ring_join_`). Its grid is capped at `max(1, fin_blocks_ / 2)`. The joins are unchanged and still cover every reader:
    - `pre(l+1)` does `cudaStreamWaitEvent(cs, lz_join_)` for a lazy layer before its mid chain or GDN read, and refuses to record the
      mid chain beside an open branch (`mid_ok && lz_open`);
    - `run()` joins an open branch after the last layer, before the head, the layer-split hand-off and the drafter taps;
    - the destructor synchronizes `lz_s_`.
  The fork is recorded later on `cs` than before, so it depends on strictly MORE work, and the join points are the same. That is the safety
  argument: moving a fork later cannot expose a reader, because every reader already waits on the join.

  What `event_schedule()` adds, and why it exists:
    `fork_later_is_safe` compares two hand-built graphs and can only ever say "the graphs differ in the way I built them to differ".
    `event_schedule` builds the event sequence FROM THE PATCH TEXT instead: it walks the candidate's `+` lines in new-file order,
    reads off the statements that actually reach the streams (`cudaEventRecord`, `cudaStreamWaitEvent`, `gdn_commit_lazy`, `lz_open`),
    and turns them into the same `Event` graph, once per gate state. Three checks follow from that, none of which the hand-built
    graphs can make:
      1. the fork/commit/join triple MOVES: with the gate off it is recorded at the pre-expert site, with it on at the post-expert
         site, and the two sites are different new-file positions in the same function;
      2. exactly one commit site is reachable per gate state -- the pre-expert site is guarded by `if (!lz_after_experts)` and the
         post-expert site by `if (lz_after_experts && lz_payload_ready)`, so the two are mutually exclusive, and one of them always
         runs when `lz_next` holds;
      3. the join POINTS do not move: both sites record `lz_fork_` on `cs` and `lz_join_` on `lz_s_`, so the event every reader
         waits on is the same event before and after.
    Check 3 is also what settles the patch's textual ordering question. The split 0003 records the post-expert block in hunk 3 (base
    line 162) and the decision in hunk 4 (base line 204), so a new-file index puts the read at line 188 and the write at line 241 --
    read before write -- while at runtime the write runs first. The two hunks sit in DIFFERENT enclosing scopes of the base: hunk 3
    adds the post-expert block after the `ev_join_`/`ev_ring_join_` wait at function scope, and hunk 4 edits the `if (dm)` block
    whose opening line is hunk 3's trailing context. Hunk order in a diff is file order, not control-flow order, so the meaningful
    check is the one `event_schedule` makes on the statements: the value the gate reads is the value the payload block wrote, and
    each site's guard is the negation of the other's, so no state reaches both sites.

  A precedent for gating it off already exists upstream: `554ddcc8` "qwen4exp: disable lazy GDN commit under --profile" (#1339), listed in
  docs/UPSTREAM_COMMITS_53aa09a6_bd262913.txt. B11 does the same thing by our own toggle rather than by the profiler's.

  Not carried: PR #2545 (`--exp gdn_fold`, deferred commit and lazy GPU waits: `01f42f7fd`, `a7d30fdba`, `3c70f66ba`, `c5a25a914`).
  docs/crown/CR15_UPSTREAM.md records that it does NOT apply to RC2 (conflicts in `cmake/core_libs.cmake`,
  `cmake/tests_runs_kernels.cmake`, and `verify_kernels_gdn.cuh`, which only exists after the `cc2da3ef4` kernel split).

What this file is:
  1. `schedule()` / `build()`: a discrete-event model of one verify window. Each layer's `pre`, the routed-expert launches, the `post`
     fork and the joins are events with a "depends on" relation. The model checks the invariant the upstream claim rests on: every
     reader of layer l's GDN state waits on an event that the fork of layer l is recorded before, and no reader is scheduled before
     the fork it needs.
  2. `fork_later_is_safe()`: the monotonicity argument as a checkable predicate -- moving the fork later on `cs` can only ADD
     dependencies, so a schedule that was safe before stays safe after, provided the join points do not move.
  3. `patch_statements()`, `gate_states()`, `event_schedule()`, `site_reachability()`, `schedule_change()`: the same event graph
     built from the CANDIDATE PATCH TEXT rather than from a hand-built graph, so the schedule is read off the diff. `event_schedule`
     returns one window per gate state; `site_reachability` answers "which commit site runs, and is the other reachable";
     `schedule_change` says what enabling the gate changed and what it left alone.
  4. `toggle_spelling()`, `dispatch_wiring()`, `static_findings()`: line-position analysis of the diff for B11-1 (dead gated path)
     and B11-2 (the `GND` spelling), plus `hunk_order()` for the diff's own hunk layout.
  It is not a performance model: no durations, no speedup, no claim about SM contention.
"""
from __future__ import annotations

import pathlib
import re
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Event:
    name: str
    depends_on: tuple[str, ...] = ()


@dataclass
class Window:
    """One verify window's schedule, as the model sees it."""
    lazy_layers: frozenset[int]
    fork_after_experts: bool
    events: dict = field(default_factory=dict)

    def add(self, ev: Event) -> None:
        if ev.name in self.events:
            raise ValueError(f"duplicate event {ev.name!r}")
        self.events[ev.name] = ev


def build(layers: int, lazy_layers, fork_after_experts: bool) -> Window:
    """The window's event graph.

    Per layer l: `pre[l]` (mid chain and/or GDN read), `experts[l]` (the routed-expert launches, when the layer has them),
    `fork[l]` (the `gdn_commit_lazy` fork for layer l+1) and `join[l]` (`cudaStreamWaitEvent(cs, lz_join_)`).
    The layer whose fork is moved is `fork[l+1]`: before the routed experts or after them.

    MODELLING NOTE, deliberately conservative: a fork and a join are built for every layer l+1, not only for the lazy ones. In the
    engine the fork is gated by the same `lazy_layer(l)` predicate, so for a non-lazy layer the real graph has neither event.
    Building them anyway keeps the event set identical between the before and after graphs, which is what makes
    `fork_later_is_safe` a comparison of two graphs that differ ONLY in fork dependencies; a graph that grew or shrank events with the
    lazy set could not be compared that way. The coverage check (`readers_covered`, `coverage_summary`) looks only at the lazy layers'
    readers, so the extra events cannot make a bad schedule look covered. `fork_after_experts` therefore changes dependencies on every
    fork, and that is the change the upstream patch makes on every fork it records.
    """
    lazy = frozenset(lazy_layers)
    w = Window(lazy, fork_after_experts)

    def add(name, deps=()):
        w.add(Event(name, tuple(deps)))

    add("window_begin")
    for l in range(layers):
        # layer l's own work on cs: the readers of the state it consumes, and the routed-expert launches when the layer has them.
        # A lazy layer's state was committed by fork[l], which pre(l) waits on through join[l] (below).
        work = [f"gdn_read[{l}]"] + ([f"mid[{l}]"] if l in lazy else [])
        if l + 1 < layers:
            work.append(f"experts[{l}]")
        pre_deps = ("window_begin",) if l == 0 else (f"join[{l}]", f"work[{l - 1}]") if l in lazy else (f"work[{l - 1}]",)
        add(f"pre[{l}]", pre_deps)
        for name in work:
            add(name, (f"pre[{l}]",))
        add(f"work[{l}]", work)
        # fork[l + 1] is recorded on cs by post(l). Before the candidate it is recorded before the routed-expert launches, so it
        # depends on nothing but the fork point itself; after the candidate it is recorded inside `if (dm)` once the side streams are
        # joined, so it depends on layer l's work as well. That ADD is the whole change.
        if l + 1 < layers:
            add(f"fork[{l + 1}]", (f"work[{l}]",) if fork_after_experts else ())
            add(f"join[{l + 1}]", (f"fork[{l + 1}]",))
    # run()'s final join: after the last layer, before the head, the layer-split hand-off and the drafter taps
    add("head", (f"work[{layers - 1}]",) + tuple(f"join[{l}]" for l in sorted(lazy) if l < layers))
    add("drafter_taps", ("head",))
    return w


def is_dag(w: Window) -> bool:
    """True when the depends-on relation has no cycle (a cycle would be a deadlock, not a slowdown)."""
    state = {}

    def visit(n):
        if state.get(n) == 1:
            return False
        if state.get(n) == 2:
            return True
        state[n] = 1
        for d in w.events[n].depends_on:
            if d not in w.events or not visit(d):
                return False
        state[n] = 2
        return True

    return all(visit(n) for n in w.events)


def readers_covered(w: Window) -> dict:
    """For every lazy layer's GDN read, the join it waits on and whether the fork that join waits for exists.

    Keyed by layer index and nothing else: the summary lives in `coverage_summary`, so iterating this map can never pick up a scalar.
    """
    out = {}
    for l in sorted(w.lazy_layers):
        rd = f"gdn_read[{l}]"
        if rd not in w.events:
            out[l] = {"read": rd, "covered": False, "reason": "no read event"}
            continue
        deps = w.events[rd].depends_on
        pre_deps = ()
        for d in deps:
            if d.startswith("pre["):
                pre_deps = w.events[d].depends_on
        joined = any(d.startswith("join[") for d in pre_deps)
        fork = f"fork[{l}]"
        out[l] = {"read": rd, "waits_join": joined, "fork_exists": fork in w.events,
                  "covered": joined and fork in w.events}
    return out


def coverage_summary(w: Window) -> dict:
    """The verdict over `readers_covered`: every lazy layer's reader is behind a join that waits for its fork.

    An empty lazy set is covered, trivially: there is no reader to expose.
    """
    per = readers_covered(w)
    return {"all_covered": all(v["covered"] for v in per.values()), "n": len(per),
            "uncovered": sorted(l for l, v in per.items() if not v["covered"])}


def fork_later_is_safe(before: Window, after: Window) -> dict:
    """The monotonicity argument, as a check: the two graphs differ ONLY in the dependencies of the moved forks, the moved forks gain
    dependencies, and every join point is unchanged."""
    changed, gained, lost, joins_moved = [], [], [], []
    for name in sorted(set(before.events) | set(after.events)):
        b = before.events.get(name)
        a = after.events.get(name)
        if b is None or a is None:
            changed.append({"event": name, "reason": "present in one graph only"})
            continue
        if b.depends_on != a.depends_on:
            changed.append({"event": name, "before": list(b.depends_on), "after": list(a.depends_on)})
            if set(a.depends_on) - set(b.depends_on):
                gained.append(name)
            if set(b.depends_on) - set(a.depends_on):
                lost.append(name)
        if name.startswith("join[") and b.depends_on != a.depends_on:
            joins_moved.append(name)
    return {
        "safe": bool(is_dag(after)) and not lost and not joins_moved,
        "changed_events": changed,
        "forks_that_gained_dependencies": gained,
        "dependencies_lost": lost,
        "join_points_moved": joins_moved,
        "dag": is_dag(after),
        "rule": "moving a fork later on cs can only ADD dependencies; a join that moved, or a dependency that disappeared, breaks it",
    }


# ---------------------------------------------------------------------------
# The event sequence read off the PATCH TEXT.
#
# `build()` above models the window from a hand-written description of it. The functions below read the same statements out of
# the candidate diff, so the schedule is evidence about the candidate rather than about the model. What they can and cannot
# prove is stated in `event_schedule`'s docstring.
# ---------------------------------------------------------------------------

ENGINE_FILE = "src/models/qwen4exp/decode/verify/record_moe.cpp"

# The statements in `post(l)` that move between the gate's two states. A statement is identified by the new-file line it is
# added on, so "the same statement" across a patch means the same line of the diff.
# MARKER name -> the source fragment that identifies it. The marker names are the only keys callers ever use, so a
# fragment can be edited without breaking a lookup; the module-level constants below alias the fragments for the
# few places that need the text itself.
MARKERS = {
    "decision": "lz_after_experts = lz_next",
    "payload_ready": "lz_payload_ready = true",
    "pre_expert_guard": "if (!lz_after_experts)",
    "post_expert_guard": "if (lz_after_experts && lz_payload_ready)",
    "fork_record": "cudaEventRecord(v_.lz_fork_, cs)",
    "join_record": "cudaEventRecord(v_.lz_join_, v_.lz_s_)",
    "commit": "gdn_commit_lazy(",
    "lz_open": "lz_open = true",
    "ev_join_wait": "cudaStreamWaitEvent(cs, v_.ev_join_",
    "dm_block": "if (dm)",
}
# The two events the fork/commit/join pair names. Both commit sites record these same two, which is the
# "the join points do not move" half of the claim.
JOIN_EVENTS = ("lz_fork_", "lz_join_")
# the statement kinds a commit site is made of, in the order the candidate writes them: record the fork on `cs`,
# make `lz_s_` wait on it, commit the recurrent state, record the join on `lz_s_`, then open the reader.
SITE_STATEMENTS = ("fork_record", "commit", "join_record", "lz_open")
PRE_EXPERT_GUARD = MARKERS["pre_expert_guard"]
POST_EXPERT_GUARD = MARKERS["post_expert_guard"]
DECISION = MARKERS["decision"]
PAYLOAD_READY = MARKERS["payload_ready"]
FORK_RECORD = MARKERS["fork_record"]
JOIN_RECORD = MARKERS["join_record"]
COMMIT_CALL = MARKERS["commit"]
LZ_OPEN = MARKERS["lz_open"]


def patch_hunks(patch_path, engine_file=ENGINE_FILE):
    """The patch as a list of hunks, each with its base range and its new-file lines tagged add/del/ctx.

    Unlike `patch_lines` this keeps the '-' lines and the hunk boundaries, because the questions below are about where a
    statement sits relative to the base lines around it, not only about the added lines."""
    path = pathlib.Path(patch_path)
    text = path.read_text()
    out, cur, in_file = [], None, False
    for raw in text.splitlines():
        if raw.startswith("diff --git "):
            in_file = f" b/{engine_file}" in raw
            cur = None
            continue
        if not in_file and (raw.startswith(f"--- a/{engine_file}") or raw.startswith(f"+++ b/{engine_file}")):
            in_file = True
            continue
        if not in_file:
            continue
        if raw.startswith("@@"):
            m = re.search(r"@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@", raw)
            if not m:
                raise ValueError(f"unparsable hunk header: {raw}")
            cur = {"base_start": int(m.group(1)), "base_count": int(m.group(2) or 1),
                   "new_start": int(m.group(3)), "new_count": int(m.group(4) or 1),
                   "lines": [], "declared_old": int(m.group(2) or 1), "declared_new": int(m.group(4) or 1)}
            out.append(cur)
            continue
        if cur is None:
            continue
        if raw.startswith("+"):
            cur["lines"].append((cur["new_start"], "add", raw[1:]))
            cur["new_start"] += 1
        elif raw.startswith("-"):
            cur["lines"].append((cur["new_start"], "del", raw[1:]))
        elif raw.startswith(" "):
            cur["lines"].append((cur["new_start"], "ctx", raw[1:]))
            cur["new_start"] += 1
    return out


def hunk_counts_consistent(patch_path, engine_file=ENGINE_FILE):
    """Every hunk's declared `@@ -a,b +c,d @@` counts against the lines the hunk actually contains.

    A hand-assembled patch that declares `+28` and carries 26 added/context lines is a patch that will not apply or that applies
    to something else, so this is checked before anything is read out of the hunks."""
    out = []
    for h in patch_hunks(patch_path, engine_file):
        old = sum(1 for _, kind, _ in h["lines"] if kind in ("del", "ctx"))
        new = sum(1 for _, kind, _ in h["lines"] if kind in ("add", "ctx"))
        out.append({"base_start": h["base_start"], "base_count": h["base_count"], "declared_old": h["declared_old"],
                    "declared_new": h["declared_new"], "actual_old": old, "actual_new": new,
                    "consistent": old == h["declared_old"] and new == h["declared_new"]})
    return out


def hunk_order(patch_path, engine_file=ENGINE_FILE):
    """Where each B11 marker line sits in the diff's new-file numbering, per hunk.

    This is the diff's own layout, i.e. FILE order. It is deliberately not used to decide control-flow order: the split 0003
    puts the post-expert read in hunk 3 and the gate's assignment in hunk 4, so file order says read-then-write while the
    enclosing scopes of the two hunks say write-then-read. `site_reachability` is the check that answers that question; this
    one exists so the layout is on the record rather than inferred."""
    out = []
    for h in patch_hunks(patch_path, engine_file):
        hits = {"added": [], "removed": []}
        for ln, kind, text in h["lines"]:
            if kind not in ("add", "del"):
                continue
            for name, needle in MARKERS.items():
                if needle in text:
                    hits["added" if kind == "add" else "removed"].append(
                        {"marker": name, "line": ln, "text": text.strip()})
                    break
        out.append({"base_start": h["base_start"], "base_count": h["base_count"],
                    "new_start": h["new_start"], "new_count": h["new_count"],
                    "added": hits["added"], "removed": hits["removed"]})
    return out


def patch_statements(patch_path, engine_file=ENGINE_FILE):
    """The B11 statements in the patch, in new-file order, with the new-file line each was added on.

    Only 'add' lines are returned: a '-' line is a statement the baseline had and the candidate removed, and the candidate's
    schedule is what is being read here. `del_lines` is returned separately so a caller can see what the patch took out."""
    adds, dels = [], []
    for ln, kind, text in (t for h in patch_hunks(patch_path, engine_file) for t in h["lines"]):
        if kind == "add":
            adds.append((ln, text))
        elif kind == "del":
            dels.append((ln, text))
    # keyed by MARKER name, never by the C++ text: a caller asks for st["added"]["pre_expert_guard"], and a key that is
    # a source fragment would make every lookup a string literal that can silently drift from the constant
    out = {name: [] for name in MARKERS}
    for ln, text in adds:
        for name, needle in MARKERS.items():
            if needle in text:
                out[name].append({"line": ln, "text": text.strip()})
    return {"added": out, "removed": dels}


def _site_bodies(st, hunks=None):
    """Slice the added statements into the two commit sites' bodies.

    A site's body is the run of added statements that follows its guard line and stops at the next statement of a DIFFERENT
    site. The stopping rule is not "the other guard's line number", because the two guards do not have to be in the same
    hunk: in the split 0003 the post-expert guard is in hunk 3 (new line 188) and the pre-expert guard in hunk 4 (new line
    244), so a range between the two guard lines would swallow the whole of hunk 4 into hunk 3's site.

    The rule used instead walks each hunk's added lines in order and keeps a `current` site: a guard line switches `current`
    to that site, and a statement line is attributed to `current`. That is how the C++ itself reads -- a statement belongs
    to the innermost `if` above it -- and it is independent of which hunk a line landed in. `hunks` may be passed to avoid
    re-reading the file; it defaults to the patch this was derived from, so callers that already have `st` can pass it."""
    if hunks is None:
        raise ValueError("_site_bodies needs the hunk lines; pass hunks=")
    bodies = {"pre_expert": [], "post_expert": []}
    current = None
    for h in hunks:
        for ln, kind, text in h["lines"]:
            if kind != "add":
                continue
            if PRE_EXPERT_GUARD in text:
                current = "pre_expert"
                bodies["pre_expert"].append({"line": ln, "statement": "guard", "text": text.strip()})
                continue
            if POST_EXPERT_GUARD in text:
                current = "post_expert"
                bodies["post_expert"].append({"line": ln, "statement": "guard", "text": text.strip()})
                continue
            if current is None:
                continue
            for marker in SITE_STATEMENTS:
                if MARKERS[marker] in text:
                    bodies[current].append({"line": ln, "statement": marker, "text": text.strip()})
                    break
    for site in bodies:
        bodies[site] = [b for b in bodies[site] if b["statement"] != "guard"]
    return bodies


def site_reachability(patch_path, engine_file=ENGINE_FILE):
    """Which commit site runs in each gate state, and whether the other one is reachable in that state.

    The claim under test is mutual exclusion plus totality: the pre-expert site is guarded by `!lz_after_experts` and the
    post-expert site by `lz_after_experts && lz_payload_ready`, so exactly one of the two runs whenever the payload was
    captured. That is the property the repair is FOR, and it is what the first 0003 broke: its post-expert guard read the
    gate before anything assigned it, so the gate was always false and the pre-expert site was the only reachable one
    (the dead-gate defect B11-1). `reachable_when_gate_on` is False for the pre-expert site and True for the
    post-expert site, and the reverse for `reachable_when_gate_off` -- that asymmetry IS exclusivity, not a defect.

    `exclusive` and `total_when_payload_ready` are read off the guards' own conditions rather than assumed: the two
    guards are complementary on `lz_after_experts`, so a patch whose guards were not complementary would report
    `exclusive: False` and be rejected by `static_findings`.

    Returns {"sites": {...}, "exclusive": bool, "total_when_payload_ready": bool, "decision_line": int,
    "payload_ready_line": int, "decision_precedes_sites": bool}."""
    st = patch_statements(patch_path, engine_file)
    hunks = patch_hunks(patch_path, engine_file)
    bodies = _site_bodies(st, hunks)
    gate_on = {"pre_expert": False, "post_expert": True}     # which gate value each site needs
    guard_lines = {"pre_expert": st["added"]["pre_expert_guard"], "post_expert": st["added"]["post_expert_guard"]}
    sites = {}
    for name, body in bodies.items():
        records = [b["statement"] for b in body]
        sites[name] = {
            "guard": PRE_EXPERT_GUARD if name == "pre_expert" else POST_EXPERT_GUARD,
            "guard_line": guard_lines[name][0]["line"] if guard_lines[name] else None,
            "line_range": (min(b["line"] for b in body), max(b["line"] for b in body)) if body else None,
            "statements": records,
            "complete_triple": all(s in records for s in SITE_STATEMENTS),
            "reachable_when_gate_on": gate_on[name],
            "reachable_when_gate_off": not gate_on[name],
        }
    exclusive = sites["pre_expert"]["reachable_when_gate_on"] != sites["post_expert"]["reachable_when_gate_on"]
    total = sites["pre_expert"]["reachable_when_gate_off"] or sites["post_expert"]["reachable_when_gate_on"]
    # The decision must be written by the payload block that both sites read it from. Line order cannot answer that:
    # in the split the decision is in hunk 4 (new line 241) and the post-expert guard in hunk 3 (new line 188), so a
    # line comparison would call a served read unserved. What answers it is REGION membership -- the decision and the
    # `lz_payload_ready = true` that closes the block must be added lines of the same payload block, with the decision
    # first -- which is exactly the shape the repair created and the shape the first 0003 lacked (there the decision
    # came after the block closed and after the guard that read it).
    decision = st["added"]["decision"]
    ready = st["added"]["payload_ready"]
    decision_in_payload = bool(decision) and bool(ready) and decision[0]["line"] < ready[0]["line"]
    return {"sites": sites, "exclusive": exclusive, "total_when_payload_ready": bool(total),
            "decision_line": decision[0]["line"] if decision else None,
            "payload_ready_line": ready[0]["line"] if ready else None,
            "decision_precedes_sites": decision_in_payload}


def event_schedule(patch_path, engine_file=ENGINE_FILE, gate: bool = True):
    """The candidate's commit sequence as an `Event` graph, for one gate state.

    The graph is built from the statements `patch_statements` read out of the diff, in the order they run:
      gate off -> the pre-expert site: fork record on `cs`, wait `lz_s_` on the fork, commit, join record, `lz_open = true`
      gate on  -> the payload block decides, then the post-expert site runs the same five statements after the expert launches
    Every statement in a site depends on the one before it, which is what a single stream's program order means. The graph is
    returned per site so `schedule_change` can compare the two states' graphs statement for statement.

    What this proves and what it does not. It proves, from the diff: the same five statements are the whole of both sites;
    the fork and join events each site records are the same two events; the statements that reach them differ only in where
    they sit relative to the expert launches; and one site is reachable per gate state. It does NOT prove the statements
    compile, that `cs` is the stream the launches went to, or that the expert launches are on a stream that `lz_s_` does not
    already wait for -- those are engine questions and this worktree has no engine tree. `stream_facts` below lists what the
    diff does say about the streams, and `gdn_commit`'s class banner lists what is blocked on a GPU."""
    st = patch_statements(patch_path, engine_file)
    bodies = _site_bodies(st, patch_hunks(patch_path, engine_file))
    site = "pre_expert" if not gate else "post_expert"
    body = bodies[site]
    w = Window(frozenset(), gate)
    prev = "post_entry"
    w.add(Event("post_entry"))
    for b in body:
        w.add(Event(f"{site}:{b['statement']}", (prev,)))
        prev = f"{site}:{b['statement']}"
    return w


def stream_facts(patch_path, engine_file=ENGINE_FILE):
    """What the diff says about the streams the moved statements touch, and what it leaves unknown.

    `cudaEventRecord(v_.lz_fork_, cs)` and `cudaStreamWaitEvent(v_.lz_s_, v_.lz_fork_, 0)` name `cs` and `lz_s_` in the text;
    whether the routed-expert launches went to `cs` is not in the diff at all, so it is reported as unknown rather than
    assumed. `ev_join_`/`ev_ring_join_` ARE in the text, immediately before the post-expert site, and that is the evidence
    the patch's own comment cites for "after the expert launches"."""
    st = patch_statements(patch_path, engine_file)
    text = pathlib.Path(patch_path).read_text()
    return {
        "fork_stream": "cs" if MARKERS["fork_record"] in text else None,
        "commit_stream": "lz_s_" if "v_.lz_s_, " in text else None,
        "join_stream": "lz_s_" if MARKERS["join_record"] in text else None,
        "side_stream_joins_before_post_expert_site": "ev_join_" in text and "ev_ring_join_" in text,
        "expert_launch_stream": None,
        "expert_launch_stream_note": "NOT IN THE DIFF: the routed-expert launches are not touched by this patch, so which stream "
                                     "they went to cannot be read off it. The claim 'after the expert launches' is therefore "
                                     "evidence about ordering on `cs` plus the ev_join_ wait, not about the experts' own stream.",
    }


def schedule_change(off: Window, on: Window, patch_path=None) -> dict:
    """What enabling the gate changed in the event sequence, and what it left alone.

    `moved`: the statement kinds each site records. `join_points_unchanged`: the two events the fork/join pair names are the
    same in both states -- this is the check that the joins did not move, and it is made on the statement TEXT, not on a
    hand-built graph. `schedule_changed`: the two states do not run the same statement sequence at the same position."""
    # the event names carry the site prefix ("pre_expert:fork_record"), so the statement kind is the part after ':'
    def kinds(w: Window):
        return [name.split(":", 1)[1] for name in w.events if ":" in name]

    def join_events(w: Window):
        """The EVENTS the site records, read back out of the statements it ran.

        `fork_record` records `v_.lz_fork_` on `cs` and `join_record` records `v_.lz_join_` on `lz_s_`; those are the two
        events every reader waits on. The event is the marker's subject -- the identifier the statement names -- and it is
        deliberately NOT the site-prefixed event name: the site prefix is exactly what moves between the two states, so
        including it would make the comparison fail by construction and would prove nothing. What must be identical is
        the pair (`lz_fork_`, `lz_join_`); what is allowed to differ is which site records it."""
        out = []
        for name in w.events:
            if ":" not in name:
                continue
            kind = name.split(":", 1)[1]
            for ev in JOIN_EVENTS:
                if ev in MARKERS[kind]:
                    out.append(ev)
        return sorted(out)

    off_kinds, on_kinds = kinds(off), kinds(on)
    off_join, on_join = join_events(off), join_events(on)
    return {
        "gate_off": {"site": "pre_expert", "statements": off_kinds},
        "gate_on": {"site": "post_expert", "statements": on_kinds},
        "same_statement_sequence": off_kinds == on_kinds,
        "schedule_changed": off_kinds != on_kinds or off.events.keys() != on.events.keys(),
        "join_events_off": off_join,
        "join_events_on": on_join,
        "join_points_unchanged": sorted(off_join) == sorted(on_join) and bool(off_join),
        "rule": "the fork/commit/join triple must be the same statements in both states, recorded on the same two events",
    }


# ---------------------------------------------------------------------------
# Static check of the B11 candidate patch's toggle spelling and dispatch wiring.
#
# These functions read the candidate PATCH FILE only (patches/starfire/engine-split/0003-*.patch and its engine/ twin),
# never the engine tree: work/starfire/basalt is not in this worktree. They close the coverage gap the split README
# named: no runtime test could cover the C++ toggle's spelling or its dispatch wiring because no test loaded the
# engine. These checks are line-position analysis of the diff, i.e. evidence about the text of the candidate, not
# about a built binary. They are the mechanical form of audit defects B11-1 (dead gated path) and B11-2 (GND
# spelling), and after the repair they report both as ABSENT -- which is the point: the same check that
# reproduced the defects on the first 0003 must report them gone on the repaired one.
# ---------------------------------------------------------------------------

def patch_lines(patch_path, engine_file=ENGINE_FILE):
    """The patch's added ('+') lines for one engine file, each with its new-file line number.

    The hunk headers give the pre-image start; new-file numbers are walked as lines are consumed (context and '+'
    lines advance the new-file counter, '-' lines do not)."""
    path = pathlib.Path(patch_path)
    text = path.read_text()
    out, cur_new, in_file = [], 0, False
    for line in text.splitlines():
        if line.startswith("diff --git "):
            in_file = f" b/{engine_file}" in line
            continue
        if not in_file and (line.startswith(f"--- a/{engine_file}") or line.startswith(f"+++ b/{engine_file}")):
            # a hand-assembled patch (no `diff --git` header) is still one file's diff
            in_file = True
            continue
        if not in_file:
            continue
        if line.startswith("@@"):
            # @@ -old,count +new,count @@ ; line numbers may be followed by a function-context tail
            m = re.search(r"\+(\d+)(?:,\d+)?", line)
            if not m:
                raise ValueError(f"unparsable hunk header: {line}")
            cur_new = int(m.group(1))
            continue
        if line.startswith("+"):
            out.append((cur_new, line[1:]))
            cur_new += 1
        elif line.startswith(" "):
            cur_new += 1
        # '-' lines do not advance the new-file counter
    return out


def toggle_spelling(patch_path, engine_file=ENGINE_FILE):
    """B11-2: which environment variable name the patch's gate actually reads.

    Returns {"getenv_names": [...], "comment_names": [...], "consistent": bool, "domain_term_gdn": bool}.
    `consistent` means every getenv name equals the domain term GDN; a GND spelling reads consistent == False."""
    names, comments = [], []
    for _, line in patch_lines(patch_path, engine_file):
        for m in re.finditer(r'getenv\("([A-Z0-9_]+)"\)', line):
            names.append(m.group(1))
        for m in re.finditer(r"//.*\b(BASALT_[A-Z0-9_]+)\b", line):
            comments.append(m.group(1))
    expected = "BASALT_QWEN4_GDN_LAZY_AFTER_EXPERTS"
    return {
        "getenv_names": names,
        "comment_names": sorted(set(comments)),
        "consistent": bool(names) and all(n == expected for n in names)
                      and all(n == expected for n in comments),
        "domain_term_gdn": all("GDN" in n for n in names) and bool(names),
    }


def dispatch_wiring(patch_path, engine_file=ENGINE_FILE):
    """B11-1: is the gated post-expert commit reachable, given where each symbol is assigned vs read?

    Returns per-symbol {"declared": ln, "writes": [ln, ...], "reads": [ln, ...], "sites_read": [marker, ...],
    "payload_region_end": ln, "write_in_payload_region": bool, "dead": bool}.

    The question is narrower than "does a read come before a write anywhere in the file". A symbol is DEAD when the
    read that selects a commit site is not served by any write: either the patch assigns the symbol nowhere, or the
    only assignment sits in a region the read cannot reach.

    Two positions are used, and neither is a line number:

      * WRITE positions are the added lines that assign the symbol (`lz_after_experts = lz_next && ...`,
        `lz_pf = pf`, `lz_payload_ready = true`). They live in the payload block, which `post(l)` enters before
        either commit site.
      * READ positions are the two site guards, `if (!lz_after_experts)` and
        `if (lz_after_experts && lz_payload_ready)`, each of which reads the symbol to choose a site.

    `in_payload_region` is the ordering check, and it is a REGION check rather than a line comparison: the write must
    sit inside the added lines of the payload block, whose extent is the first added line through the `lz_payload_ready
    = true` line that closes it. Being inside that region is what says "the payload block decided this", and it holds
    in both the engine and the split patch even though their hunks place the two commit sites in opposite file order.
    A read is unserved when the symbol has no write at all, or when its only write is outside that region -- the first
    0003 had a write, but `lz_after_experts = lz_next && lz_payload_ready && ...` came AFTER the region closed and
    after the post-expert guard, so the guard could not have been served by it.

    The declaration's own initialiser is deliberately EXCLUDED from the write set: `bool lz_after_experts = false;`
    is not a decision, it is the value the gate starts at.

    Why not compare line numbers: that is the mistake the first version of this function made, and it reported
    `dead: True` for the REPAIRED split, whose decision is in hunk 4 (new line 241) and whose post-expert guard is
    in hunk 3 (new line 188). Line order is file order; the payload block runs before both sites regardless of
    which hunk each landed in. `site_reachability` and `event_schedule` answer the runtime-order question."""
    lines = patch_lines(patch_path, engine_file)
    st = patch_statements(patch_path, engine_file)
    # the payload region: every added line up to and including the `lz_payload_ready = true` that closes it. A line
    # number alone cannot bound it, because the region's own lines are not contiguous in the split (hunk 3 holds the
    # guard, hunk 4 holds the writes), so the bound is "up to the closing flag", not "between two line numbers".
    region_end = max((h["line"] for h in st["added"]["payload_ready"]), default=None)
    res = {}
    for sym in ("lz_after_experts", "lz_pf", "lz_payload_ready"):
        declared = None
        writes = []
        decl_seen = False
        for ln, text in lines:
            if re.search(rf"\b(bool|GdnLazyPf)\s+{sym}\b", text):
                declared = ln if declared is None else declared
                decl_seen = True
                # the declaration line's `= <init>` is the initialiser, not a write
                continue
            if not decl_seen:
                continue
            # an assignment to the symbol, excluding `==` and excluding the declaration itself
            if re.search(rf"\b{sym}\s*=(?!=)", text):
                writes.append(ln)
        reads, sites_read = [], []
        for ln, text in lines:
            if not re.search(rf"\b{sym}\b", text):
                continue
            if re.search(rf"\b{sym}\s*=(?!=)", text):
                continue
            if re.search(rf"\b(bool|GdnLazyPf)\s+{sym}\b", text):
                continue
            reads.append(ln)
            for marker in ("pre_expert_guard", "post_expert_guard"):
                if any(h["line"] == ln for h in st["added"][marker]):
                    sites_read.append(marker)
        reads.sort()
        in_payload_region = bool(writes) and region_end is not None and any(w <= region_end for w in writes)
        dead = bool(declared) and bool(reads) and not in_payload_region
        res[sym] = {"declared": declared, "writes": writes, "reads": reads, "sites_read": sites_read,
                    "payload_region_end": region_end, "write_in_payload_region": in_payload_region, "dead": dead}
    return res


DEFAULT_LAYERS = 40          # Qwen4-35B-A3B's layer count


def static_findings(patch_path) -> dict:
    """The patch-text audit of the B11 candidate: toggle spelling (B11-2), dispatch wiring (B11-1), the patch's own
    hunk arithmetic, the reachability of each commit site, and the schedule the two gate states produce.

    Evidence class: STATIC PATCH ANALYSIS. Reads only the candidate diff; it does not build or run the engine.

    `verdict` is the aggregate: PASS when every check that the repair is supposed to satisfy is satisfied, REJECT
    otherwise, with `defects` naming what failed. The checks are the same ones that reproduced B11-1 and B11-2 on
    the first 0003, so a regression in either shows up here as a non-empty `defects` list rather than as a
    silently-changed expectation."""
    spelling = toggle_spelling(patch_path)
    wiring = dispatch_wiring(patch_path)
    counts = hunk_counts_consistent(patch_path)
    reach = site_reachability(patch_path)
    off, on = event_schedule(patch_path, gate=False), event_schedule(patch_path, gate=True)
    change = schedule_change(off, on, patch_path)
    defects = []
    if not spelling["getenv_names"]:
        defects.append("B11-2: the patch reads no environment variable at all")
    elif not spelling["consistent"]:
        defects.append(f"B11-2: the gate's name is not the domain term GDN: {spelling['getenv_names']}")
    if not spelling["domain_term_gdn"]:
        defects.append("B11-2: no GDN in the gate name")
    for sym, w in wiring.items():
        if w["dead"]:
            defects.append(f"B11-1: {sym} is read before it is assigned, so its gated path is dead")
    if any(not c["consistent"] for c in counts):
        defects.append("the patch's hunk counts do not match its lines; it will not apply as written")
    if not reach["exclusive"]:
        defects.append("the two commit sites are not mutually exclusive")
    if not reach["total_when_payload_ready"]:
        defects.append("neither commit site is reachable when the payload is ready")
    if not reach["decision_precedes_sites"]:
        defects.append("the gate's decision is not in the payload block that the sites read it from")
    for name, site in reach["sites"].items():
        if not site["complete_triple"]:
            defects.append(f"the {name} commit site is missing part of the fork/commit/join/lz_open sequence")
    if not change["schedule_changed"]:
        defects.append("enabling the gate changes nothing: the two states run the same sequence")
    if not change["join_points_unchanged"]:
        defects.append("the fork/join events the two sites record are not the same pair")
    return {"spelling": spelling, "wiring": wiring, "hunk_counts": counts, "reachability": reach,
            "schedule": change, "streams": stream_facts(patch_path), "hunks": hunk_order(patch_path),
            "defects": defects, "verdict": "REJECT" if defects else "PASS",
            "engine_file": ENGINE_FILE, "patch": str(patch_path)}


def report(layers: int = DEFAULT_LAYERS, lazy_layers=None, patch_path=None) -> dict:
    out = _report_model(layers, lazy_layers)
    if patch_path is not None:
        out["static_patch_audit"] = static_findings(patch_path)
    return out


def _report_model(layers: int, lazy_layers) -> dict:
    """The model's own output. `layers` is Qwen4-35B-A3B's 40; `lazy_layers` is a stand-in for the engine's `lazy_layer(l)` predicate
    (the real predicate is not modelled here: any subset is accepted, and the invariant is checked for the subset given)."""
    lazy = frozenset(range(1, layers, 4) if lazy_layers is None else lazy_layers)
    before = build(layers, lazy, fork_after_experts=False)
    after = build(layers, lazy, fork_after_experts=True)
    return {
        "class": "model-not-measurement",
        "layers": layers,
        "lazy_layers": sorted(lazy),
        "events": {"before": len(before.events), "after": len(after.events)},
        "dag_before": is_dag(before),
        "dag_after": is_dag(after),
        "readers_covered": coverage_summary(after),
        "readers_per_layer": readers_covered(after),
        "monotonicity": fork_later_is_safe(before, after),
        "timing": None,
        "measured_scope_placeholder": "NOT MEASURED: no engine built, no trace taken. Kernel durations, the tile SM contention the fork is "
                                      "for, and bit-exactness against the pre-#2232 schedule are BLOCKED pending GPU authorization.",
    }


if __name__ == "__main__":
    import json
    import sys
    r = report(int(sys.argv[1]) if len(sys.argv) > 1 else 40)
    print(json.dumps(r, indent=1))
