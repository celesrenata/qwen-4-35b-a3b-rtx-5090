"""The multi-turn task plan: six scenarios of Menagerie / Kiro style agent work over the generated repository.

build_plan(repo, seed) is a pure function of the repository and the seed. messages_for(plan, name, replies) is a pure function of the
plan and the replies earlier turns got (a client resubmits the model's own replies, so a later prompt depends on them).

  S1 repeat_context     4 conversations, one 12-file system message, two questions each
  S2 sequential_tools   3 scripted sessions of 4 tool-call turns, 3 live tool loops (the model must call the tool)
  S3 forks              2 parents, 3 concurrent forks off the parent's first turn, then the parent's third turn
  S4 park_resume        4 sessions parked behind 8 and then 12 unrelated short sessions, resumed twice
  S5 compaction         2 sessions of 6 questions, a compaction request, a fresh session that only has the model's own summary
  S6 mixed_long_short   one ~48k-token request with 6 short requests sent while it prefills

Run `python3 tasks.py --describe` for the task table and the plan hash.
"""
import argparse
import hashlib
import json
import random
import sys
from collections import namedtuple
from dataclasses import dataclass, field, asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import repogen as R  # noqa: E402

PLAN_VERSION = 1
SCENARIOS = {"S1": "repeat_context", "S2": "sequential_tools", "S3": "forks", "S4": "park_resume", "S5": "compaction", "S6": "mixed_long_short"}
SYS_AGENT = "You are a coding agent working in a repository. Answer exactly in the format requested."
SYS_TERSE = "You are a terse assistant. Answer exactly in the format requested."
ANSWER_FMT = " Reply with one line `ANSWER: <value>`."
Q = namedtuple("Q", "question answer src")


@dataclass
class Turn:
    name: str
    scenario: str
    task: str
    conv: str
    base: str = None            # the turn whose messages and reply this one continues (None: a new conversation)
    system: str = None          # set on a conversation's first turn
    msgs: list = field(default_factory=list)   # this turn's own messages; "{reply:NAME}" in a content is replaced by that turn's reply
    question: str = ""          # the bare question (unique over the plan)
    expected: dict = None       # {"kind": "answer", "value": v, "src": ..} | {"kind": "facts", "values": [..], "src": [..]} | None
    live: dict = None           # a live tool loop: {"tool": name, "key": "path"|"pattern", "expect": v}; the model must make the call
    cls: str = "other"          # short | long | fork | resume | other (the TTFT classes)
    max_tokens: int = 160
    tools: bool = False         # send the tool schemas with the request
    delay_s: float = 0.0        # a concurrent step: seconds after the step starts before this request is sent


@dataclass
class Task:
    name: str
    scenario: str
    turns: list


@dataclass
class Plan:
    seed: int
    repo_digest: str
    tasks: list = field(default_factory=list)
    turns: dict = field(default_factory=dict)
    steps: list = field(default_factory=list)    # [{"turns": [names], "concurrent": bool}] in run order

    def to_json(self):
        return {"version": PLAN_VERSION, "seed": self.seed, "repo_digest": self.repo_digest,
                "tasks": [asdict(t) for t in self.tasks], "turns": {k: asdict(v) for k, v in self.turns.items()}, "steps": self.steps}

    def sha256(self):
        return hashlib.sha256(json.dumps(self.to_json(), sort_keys=True, separators=(",", ":")).encode()).hexdigest()


# ---- questions over the repository facts (every answer is unique over the repository) ----
def ask(q):
    return q + ANSWER_FMT


def candidates(repo, paths):
    f = repo.facts
    ps = set(paths)
    out = {"const": [], "ret": [], "def": [], "rev": []}
    for c in f["consts"]:
        if c["path"] in ps:
            out["const"].append(Q(f"In `{c['path']}`, what is the value of `{c['name']}`?", str(c["value"]), {"q": "const", "path": c["path"], "name": c["name"]}))
    for r in f["rets"]:
        if r["path"] in ps:
            out["ret"].append(Q(f"What string does `{r['fn']}` in `{r['path']}` return?", r["tag"], {"q": "ret", "path": r["path"], "fn": r["fn"]}))
            out["def"].append(Q(f"Which file defines the function `{r['fn']}`? Give its path.", r["path"], {"q": "def", "fn": r["fn"]}))
            out["rev"].append(Q(f"Which function returns the string \"{r['tag']}\"? Give the function name only.", r["fn"], {"q": "rev", "tag": r["tag"]}))
    return out


def pick(rng, repo, paths, n, used, kinds=("const", "ret", "def", "rev")):
    """n unseen questions about `paths`, kinds cycled in a seeded order"""
    cand = candidates(repo, paths)
    for k in cand:
        rng.shuffle(cand[k])
    order = list(kinds)
    rng.shuffle(order)
    got = []
    i = 0
    while len(got) < n:
        k = order[i % len(order)]
        i += 1
        if i > 200:
            raise RuntimeError("not enough unseen questions")
        while cand[k] and cand[k][-1].question in used:
            cand[k].pop()
        if cand[k]:
            q = cand[k].pop()
            used.add(q.question)
            got.append(q)
    return got


def exp(q):
    return {"kind": "answer", "value": q.answer, "src": q.src}


def est_msgs(msgs):
    return sum(R.estimate_tokens_text(m.get("content") or "") + R.estimate_tokens_text(json.dumps(m.get("tool_calls") or "")) + 4 for m in msgs)


def user(text):
    return {"role": "user", "content": text}


def tool_pair(i, name, args, result):
    cid = f"call_{i}"
    return [{"role": "assistant", "content": None, "tool_calls": [{"id": cid, "type": "function", "function": {"name": name, "arguments": json.dumps(args, sort_keys=True)}}]},
            {"role": "tool", "tool_call_id": cid, "content": result}]


def scripted(i, repo, q, via, path=None):
    """user question, then the tool call that answers it and its real result"""
    if via == "read_file":
        name, args = "read_file", {"path": path or q.src["path"]}
    elif via == "grep_def":
        name, args = "grep", {"pattern": f"def {q.src['fn']}("}
    elif via == "grep_tag":
        name, args = "grep", {"pattern": f"return \"{q.src['tag']}\""}
    else:
        raise ValueError(via)
    return [user(ask(q.question))] + tool_pair(i, name, args, R.run_tool(repo, name, args))


def grep_question(rng, repo, used):
    """a question answered by a grep result (path of a definition, or of a return string)"""
    r = rng.choice(repo.facts["rets"])
    for _ in range(100):
        r = rng.choice(repo.facts["rets"])
        if rng.random() < 0.5:
            q = Q(f"Use the grep result: which file defines `{r['fn']}`? Give its path.", r["path"], {"q": "def", "fn": r["fn"]})
            via = "grep_def"
        else:
            q = Q(f"Use the grep result: which file contains the line `return \"{r['tag']}\"`? Give its path.", r["path"], {"q": "def", "fn": r["fn"]})
            via = "grep_tag"
            q.src.update(tag=r["tag"])
        if q.question not in used:
            used.add(q.question)
            if via == "grep_tag":
                q = Q(q.question, q.answer, dict(q.src, tag=r["tag"]))
            return q, via
    raise RuntimeError("no grep question")


def build_plan(repo, seed=R.DEFAULT_SEED):
    plan = Plan(seed=seed, repo_digest=repo.digest())
    used = set()
    allp = repo.paths()

    def rng_for(sc):
        return random.Random(f"mtbench:{seed}:{sc}")

    def add(t):
        assert t.name not in plan.turns, t.name
        plan.turns[t.name] = t
        return t

    def step(*names, concurrent=False):
        plan.steps.append({"turns": list(names), "concurrent": concurrent})

    def ctx_system(paths):
        return SYS_AGENT + " The repository files follow.\n\n" + R.render_context(repo, paths)

    # S1 repeated repository context
    rng = rng_for("S1")
    ctx = sorted(rng.sample(allp, 12))
    system = ctx_system(ctx)
    qs = pick(rng, repo, ctx, 8, used)
    for c in range(4):
        names = []
        for t in range(2):
            q = qs[c * 2 + t]
            n = f"S1.c{c + 1}.t{t + 1}"
            add(Turn(n, "S1", f"S1.c{c + 1}", f"S1.c{c + 1}", base=names[-1] if names else None, system=None if names else system,
                     msgs=[user(ask(q.question))], question=q.question, expected=exp(q)))
            names.append(n)
        plan.tasks.append(Task(f"S1.c{c + 1}", "S1", names))
        for n in names:
            step(n)

    # S2 sequential tool calls: scripted sessions, then live loops
    rng = rng_for("S2")
    ci = 0
    for s in range(3):
        names = []
        for t in range(4):
            ci += 1
            n = f"S2.s{s + 1}.t{t + 1}"
            if t % 2 == 0:
                q = pick(rng, repo, [rng.choice(allp)], 1, used, kinds=("const", "ret"))[0]
                msgs, via = scripted(ci, repo, q, "read_file"), "read_file"
            else:
                q, via = grep_question(rng, repo, used)
                msgs = scripted(ci, repo, q, via)
            add(Turn(n, "S2", f"S2.s{s + 1}", f"S2.s{s + 1}", base=names[-1] if names else None, system=None if names else SYS_AGENT,
                     msgs=msgs, question=q.question, expected=exp(q), cls="tool", tools=True))
            names.append(n)
            step(n)
        plan.tasks.append(Task(f"S2.s{s + 1}", "S2", names))
    for k in range(3):
        n = f"S2.live{k + 1}"
        if k == 1:
            r = rng.choice(repo.facts["rets"])
            q = Q(f"Use the grep tool to find which file defines `{r['fn']}`. Give its path.", r["path"], {"q": "def", "fn": r["fn"]})
            live = {"tool": "grep", "key": "pattern", "expect": r["fn"]}
        else:
            p = rng.choice(allp)
            q = pick(rng, repo, [p], 1, used, kinds=("const", "ret"))[0]
            q = Q(f"Read the file `{p}` with the read_file tool. " + q.question, q.answer, q.src)
            live = {"tool": "read_file", "key": "path", "expect": p}
        used.add(q.question)
        add(Turn(n, "S2", n, n, system=SYS_AGENT, msgs=[user(ask(q.question))], question=q.question, expected=exp(q), live=live, cls="tool", tools=True))
        plan.tasks.append(Task(n, "S2", [n]))
        step(n)

    # S3 forks off a parent's first turn, then the parent continues
    rng = rng_for("S3")
    ci = 100
    for pi in range(2):
        pf = rng.choice(allp)
        fq = pick(rng, repo, [pf], 6, used, kinds=("const", "ret", "rev"))
        pre = f"S3.p{pi + 1}"
        ci += 1
        p1 = add(Turn(f"{pre}.t1", "S3", pre, pre, system=SYS_AGENT, msgs=scripted(ci, repo, fq[0], "read_file", path=pf), question=fq[0].question, expected=exp(fq[0]),
                      cls="tool", tools=True))
        q2, via = grep_question(rng, repo, used)
        ci += 1
        p2 = add(Turn(f"{pre}.t2", "S3", pre, pre, base=p1.name, msgs=scripted(ci, repo, q2, via), question=q2.question, expected=exp(q2), cls="tool", tools=True))
        forks = []
        for k in range(3):
            q = fq[1 + k]
            forks.append(add(Turn(f"{pre}.f{k + 1}", "S3", pre, f"{pre}.f{k + 1}", base=p1.name, msgs=[user(ask(q.question))], question=q.question,
                                  expected=exp(q), cls="fork", tools=True)).name)
        q3 = fq[4]
        p3 = add(Turn(f"{pre}.t3", "S3", pre, pre, base=p2.name, msgs=[user(ask("Back to the first file you read. " + q3.question))],
                      question="Back to the first file you read. " + q3.question, expected=exp(q3), cls="tool", tools=True))
        plan.tasks.append(Task(pre, "S3", [p1.name, p2.name] + forks + [p3.name]))
        step(p1.name)
        step(p2.name)
        step(*forks, concurrent=True)
        step(p3.name)

    # S4 parked and resumed sessions behind unrelated short sessions
    rng = rng_for("S4")
    sess = []
    for s in range(4):
        paths = sorted(rng.sample(allp, 6))
        sess.append((paths, ctx_system(paths), pick(rng, repo, paths, 3, used)))
    small = [rng.choice(allp) for _ in range(20)]
    for s, (paths, sysm, qs) in enumerate(sess):
        n = f"S4.s{s + 1}.t1"
        add(Turn(n, "S4", f"S4.s{s + 1}", f"S4.s{s + 1}", system=sysm, msgs=[user(ask(qs[0].question))], question=qs[0].question, expected=exp(qs[0])))
        step(n)

    def interference(tag, count, offset):
        names = []
        for i in range(count):
            p = small[(offset + i) % len(small)]
            q = pick(rng, repo, [p], 1, used, kinds=("const", "ret"))[0]
            n = f"S4.{tag}.{i + 1}"
            add(Turn(n, "S4", f"S4.{tag}", n, system=SYS_TERSE, msgs=[user(f"File `{p}`:\n{R.read_file(repo, p)}\n\n" + ask(q.question))],
                     question=q.question, expected=exp(q), cls="short", max_tokens=64))
            names.append(n)
            step(n)
        plan.tasks.append(Task(f"S4.{tag}", "S4", names))

    interference("gapA", 8, 0)
    for s, (paths, sysm, qs) in enumerate(sess):
        n = f"S4.s{s + 1}.t2"
        add(Turn(n, "S4", f"S4.s{s + 1}", f"S4.s{s + 1}", base=f"S4.s{s + 1}.t1", msgs=[user(ask(qs[1].question))], question=qs[1].question, expected=exp(qs[1]), cls="resume"))
        step(n)
    interference("gapB", 12, 8)
    for s, (paths, sysm, qs) in enumerate(sess):
        n = f"S4.s{s + 1}.t3"
        add(Turn(n, "S4", f"S4.s{s + 1}", f"S4.s{s + 1}", base=f"S4.s{s + 1}.t2", msgs=[user(ask(qs[2].question))], question=qs[2].question, expected=exp(qs[2]), cls="resume"))
        step(n)
    # the session tasks are listed after the interference tasks so the table reads in run order
    for s in range(4):
        plan.tasks.append(Task(f"S4.s{s + 1}", "S4", [f"S4.s{s + 1}.t{t}" for t in (1, 2, 3)]))

    # S5 compaction
    rng = rng_for("S5")
    for k in range(2):
        paths = sorted(rng.sample(allp, 4))
        sysm = ctx_system(paths)
        qs = pick(rng, repo, paths, 6, used)
        names, prev = [], None
        for t, q in enumerate(qs):
            n = f"S5.k{k + 1}.t{t + 1}"
            add(Turn(n, "S5", f"S5.k{k + 1}", f"S5.k{k + 1}.a", base=prev, system=None if prev else sysm, msgs=[user(ask(q.question))], question=q.question, expected=exp(q)))
            names.append(n)
            prev = n
            step(n)
        cn = f"S5.k{k + 1}.compact"
        cq = ("Compact this session for a new agent. Write exactly 6 lines, one per question I asked, in order, in the form "
              "`FACT <n>: <what was asked, under eight words> = <your answer>` and nothing else.")
        add(Turn(cn, "S5", f"S5.k{k + 1}", f"S5.k{k + 1}.a", base=prev, msgs=[user(cq)], question=cq,
                 expected={"kind": "facts", "values": [q.answer for q in qs], "src": [q.src for q in qs]}, max_tokens=300))
        names.append(cn)
        step(cn)
        asked = rng.sample(range(6), 3)
        prev = None
        for j, i in enumerate(asked):
            n = f"S5.k{k + 1}.f{j + 1}"
            qtext = "Using only the notes above: " + qs[i].question if j == 0 else "Using only the notes: " + qs[i].question
            body = (f"Notes carried over from an earlier session:\n{{reply:{cn}}}\n\n" if j == 0 else "") + ask(qtext)
            add(Turn(n, "S5", f"S5.k{k + 1}", f"S5.k{k + 1}.b", base=prev, system=None if prev else SYS_AGENT, msgs=[user(body)], question=qtext, expected=exp(qs[i])))
            names.append(n)
            prev = n
            step(n)
        plan.tasks.append(Task(f"S5.k{k + 1}", "S5", names))

    # S6 mixed long and short
    rng = rng_for("S6")
    chosen, tot = [], 0
    for p in rng.sample(allp, len(allp)):
        if tot >= 48000:
            break
        chosen.append(p)
        tot += R.estimate_tokens_text(repo.files[p])
    chosen.sort()
    q = pick(rng, repo, chosen, 1, used, kinds=("rev",))[0]
    args = {"paths": chosen}
    long_t = add(Turn("S6.long", "S6", "S6.long", "S6.long", system=SYS_AGENT, msgs=[user(ask(q.question))] + tool_pair(900, "read_many", args, R.run_tool(repo, "read_many", args)),
                      question=q.question, expected=exp(q), cls="long", tools=True))
    plan.tasks.append(Task("S6.long", "S6", [long_t.name]))
    shorts = []
    for i in range(6):
        p = rng.choice([x for x in allp if x not in chosen] or allp)
        sq = pick(rng, repo, [p], 1, used, kinds=("const", "ret"))[0]
        n = f"S6.short{i + 1}"
        add(Turn(n, "S6", "S6.short", n, system=SYS_TERSE, msgs=[user(f"File `{p}`:\n{R.read_file(repo, p)}\n\n" + ask(sq.question))], question=sq.question,
                 expected=exp(sq), cls="short", max_tokens=64, delay_s=2.0 + 0.5 * i))
        shorts.append(n)
    plan.tasks.append(Task("S6.short", "S6", shorts))
    step(long_t.name, *shorts, concurrent=True)
    return plan


# ---- messages and oracle replies ----
def messages_for(plan, name, replies):
    """the request's messages: the base chain (each earlier turn's messages and the reply it got), then this turn's own messages"""
    t = plan.turns[name]
    out = []
    if t.base is not None:
        out = messages_for(plan, t.base, replies) + [{"role": "assistant", "content": replies[t.base]}]
    elif t.system is not None:
        out = [{"role": "system", "content": t.system}]
    for m in t.msgs:
        c = m.get("content")
        if isinstance(c, str) and "{reply:" in c:
            for k, v in replies.items():
                c = c.replace("{reply:" + k + "}", v)
            m = dict(m, content=c)
        out.append(m)
    return out


def oracle_reply(turn):
    e = turn.expected
    if e["kind"] == "answer":
        return f"ANSWER: {e['value']}"
    return "\n".join(f"FACT {i + 1}: item {i + 1} = {v}" for i, v in enumerate(e["values"]))


def oracle_replies(plan):
    return {n: oracle_reply(t) for n, t in plan.turns.items()}


def uses_tools(plan, name):
    return bool(plan.turns[name].tools)


def describe(plan):
    reps = oracle_replies(plan)
    rows, tot_req, tot_tok = [], 0, 0
    for t in plan.tasks:
        toks = sum(est_msgs(messages_for(plan, n, reps)) for n in t.turns)
        reqs = sum(2 if plan.turns[n].live else 1 for n in t.turns)
        tot_req += reqs
        tot_tok += toks
        rows.append((t.scenario, t.name, len(t.turns), reqs, toks))
    out = [f"{'scenario':<20}{'task':<14}{'turns':>6}{'reqs':>6}{'est prompt tok':>16}"]
    for sc, name, nt, nr, tk in rows:
        out.append(f"{sc + ' ' + SCENARIOS[sc]:<20}{name:<14}{nt:>6}{nr:>6}{tk:>16}")
    out.append(f"{'total':<20}{len(plan.tasks):>2} tasks   {len(plan.turns):>6}{tot_req:>6}{tot_tok:>16}")
    out.append(f"plan sha256 {plan.sha256()}  repo digest {plan.repo_digest}  seed {plan.seed}  plan v{PLAN_VERSION} repo v{R.GEN_VERSION}")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=int, default=R.DEFAULT_SEED)
    ap.add_argument("--describe", action="store_true")
    ap.add_argument("--dump", metavar="FILE", help="write the plan as JSON")
    a = ap.parse_args()
    plan = build_plan(R.generate(a.seed), a.seed)
    if a.dump:
        Path(a.dump).write_text(json.dumps(plan.to_json(), indent=1, sort_keys=True))
    print(describe(plan))


if __name__ == "__main__":
    main()
