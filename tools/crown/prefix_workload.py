#!/usr/bin/env python3
"""CROWN CR-08: a deterministic multi-turn workload for prefix reuse.

The plan is pure data: a seeded list of steps over a "repository" made only of files from a public source tree (the
Basalt checkout the engine is built from; no private prompts). The plan has what an agent client (Kiro, Menagerie) does to a
server: long shared repository context, tool calls with tool results, a client fork (history up to a turn end plus a new
user message, twice, at once), a compaction request (summary of the history, shares only the system prompt), the same
repository context in a second conversation, replies the client resubmits (respelled when the model wrote them in other
pieces than the tokenizer cuts them into), and a history past 131,072 tokens.

Messages of a step are a pure function of the plan and the replies of earlier steps (`messages_for`), so a driver runs
the plan against any server and every run that produced the same replies builds the same requests.
A step's reply is whatever the server answered (greedy): nothing here predicts the model.

Library use: `build_plan(tree, seed, scale)` -> Plan; `messages_for(plan, step, replies)` -> chat messages.
CLI: `prefix_workload.py --tree DIR [--seed N] [--scale F]` prints the plan (sizes by the character estimate)."""
import argparse, hashlib, json, os, pathlib, random, sys
from dataclasses import dataclass, field, asdict

TEXT_SUFFIXES = (".cpp", ".hpp", ".h", ".cu", ".cuh", ".py", ".md", ".txt", ".cmake", ".nix", ".sh", ".json", ".inc")
MAX_FILE_BYTES = 200_000
CHARS_PER_TOKEN = 3.3   # estimate only; the driver calibrates with the server's own token count

SYSTEM = ("You are a coding assistant working in a repository. Answer from the files shown to you. "
          "Keep answers short and exact; quote identifiers as they are written.")


@dataclass
class Step:
    name: str
    kind: str                   # turn | fork | compaction | repeat_context | respell | long
    conv: str                   # the conversation this step belongs to
    parent: str = ""            # the step whose turn end this one continues ('' for a first turn)
    user: str = ""              # the new user message
    tool_file: str = ""         # a scripted tool call (read_file) before the user message, its result the file's text
    tool_tokens: int = 0        # how much of the repository the tool result carries (estimate)
    context_tokens: int = 0     # how much repository context the system message carries (estimate)
    max_tokens: int = 96
    force_pieces: bool = False  # the reply is forced to many one-piece tokens (a reply the tokenizer cuts differently)
    concurrent_with: str = ""   # run together with this step (two forks at once)
    summary_of: list = field(default_factory=list)   # compaction: the steps whose replies are summarised


@dataclass
class Plan:
    seed: int
    scale: float
    files: list                 # [(relpath, bytes_len)] the repository, in the order contexts take it
    steps: list
    tree_hash: str = ""

    def step(self, name):
        for s in self.steps:
            if s.name == name:
                return s
        raise KeyError(name)

    def to_json(self):
        return {"seed": self.seed, "scale": self.scale, "tree_hash": self.tree_hash, "files": self.files,
                "steps": [asdict(s) for s in self.steps]}


# ---------------------------------------------------------------- the repository
def read_tree(root):
    """(relpath, text) of the text files under `root`, sorted, deterministic; build outputs and hidden directories skipped"""
    root = pathlib.Path(root)
    out = []
    for dp, dns, fns in os.walk(root):
        dns[:] = sorted(d for d in dns if not d.startswith(".") and d not in ("build", "node_modules", "__pycache__", "third_party"))
        for fn in sorted(fns):
            p = pathlib.Path(dp) / fn
            if p.suffix not in TEXT_SUFFIXES:
                continue
            try:
                if p.stat().st_size > MAX_FILE_BYTES or p.stat().st_size == 0:
                    continue
                t = p.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            out.append((str(p.relative_to(root)), t))
    return out


def tree_digest(files):
    h = hashlib.sha256()
    for rel, t in files:
        h.update(rel.encode()); h.update(b"\0"); h.update(hashlib.sha256(t.encode()).digest())
    return h.hexdigest()


def take_text(files, order, tokens, cpt=CHARS_PER_TOKEN):
    """concatenated '=== path ===' blocks from `files` in `order` until about `tokens` tokens (wraps around when the tree is short:
    the second pass is labelled so the text stays distinct); returns (text, [paths])"""
    want = int(tokens * cpt)
    parts, used, n, i = [], [], 0, 0
    while n < want and files:
        rel, t = files[order[i % len(order)]]
        lap = i // len(order)
        head = f"=== {rel}" + (f" (copy {lap})" if lap else "") + " ===\n"
        block = head + t[: max(0, want - n)] + "\n"
        parts.append(block); used.append(rel); n += len(block); i += 1
    return "".join(parts), used


# ---------------------------------------------------------------- the plan
def build_plan(files, seed=1, scale=1.0, long_tokens=140_000, context_tokens=12_000, turn_tokens=3_000):
    """`files`: read_tree(...) output. `scale` shrinks every size (a smoke run); `long_tokens` is the history past
    131,072 tokens at scale 1."""
    if len(files) < 4:
        raise ValueError("the repository context needs at least four files")
    r = random.Random(seed)
    order = list(range(len(files)))
    r.shuffle(order)
    ctx_t, tool_t, long_t = int(context_tokens * scale), int(turn_tokens * scale), int(long_tokens * scale)
    qs = [
        "Which file above defines the most functions? Answer with the path and one reason.",
        "Quote the first comment line of the second file shown, exactly.",
        "Name one identifier that appears in two different files above.",
        "What is the include guard or first #include of the third file shown?",
        "List the paths of the files shown, one per line.",
        "Which file looks like a test? Say why in one sentence.",
    ]
    r.shuffle(qs)
    pick = lambda k: files[order[k % len(order)]][0]
    steps = [
        # conversation A: a forced-pieces reply first (the client resubmits it, the tokenizer cuts it differently), then a
        # history past 131,072 tokens through a tool result, then more turns that continue the respelled ids
        Step("A0", "respell", "A", user="Reply with the letter a repeated forty times and nothing else.", context_tokens=ctx_t,
             max_tokens=40, force_pieces=True),
        Step("A1", "long", "A", parent="A0", user=qs[0], tool_file=pick(1), tool_tokens=long_t, max_tokens=96),
        Step("A2", "turn", "A", parent="A1", user=qs[1], tool_file=pick(2), tool_tokens=tool_t, max_tokens=96),
        Step("A3", "turn", "A", parent="A2", user=qs[2], max_tokens=96),
        # a client fork: the history to the turn end of A1, then two different new user messages, at once
        Step("F1", "fork", "A", parent="A1", user=qs[3], max_tokens=96, concurrent_with="F2"),
        Step("F2", "fork", "A", parent="A1", user=qs[4], max_tokens=96, concurrent_with="F1"),
        # the parent goes on after the forks: it must not have changed
        Step("A4", "turn", "A", parent="A3", user=qs[5], max_tokens=96),
        # a compaction request: the history summarised, only the system prompt (and its repository context) shared
        Step("C0", "compaction", "C", user="Continue from the summary and answer: what was the last question?", context_tokens=ctx_t,
             summary_of=["A1", "A2", "A3"], max_tokens=96),
        # another conversation over the same repository context
        Step("B0", "repeat_context", "B", user=qs[2], context_tokens=ctx_t, max_tokens=96),
        Step("B1", "turn", "B", parent="B0", user=qs[0], max_tokens=96),
    ]
    return Plan(seed, scale, [(rel, len(t)) for rel, t in files], steps, tree_digest(files))


# ---------------------------------------------------------------- messages
def _context(files, plan, step_conv_ctx_tokens):
    order = list(range(len(files)))
    random.Random(plan.seed).shuffle(order)
    text, used = take_text(files, order, step_conv_ctx_tokens)
    return text, used


def system_message(plan, files, ctx_tokens):
    """the same text for every conversation of a plan with the same context size: conversations share it (repeated repository context)"""
    text, used = _context(files, plan, ctx_tokens)
    return {"role": "system", "content": SYSTEM + "\n\nRepository files:\n" + text}


def tool_turn(plan, files, step, idx):
    """a scripted tool call and its result: assistant tool_calls + a tool message carrying a file's text"""
    order = [i for i, (rel, _) in enumerate(files) if rel == step.tool_file] or [0]
    base = order[0]
    ordr = [base] + [i for i in range(len(files)) if i != base]
    text, used = take_text(files, ordr, step.tool_tokens)
    call_id = f"call_{plan.seed}_{step.name}"
    return [{"role": "assistant", "content": "", "tool_calls": [{"id": call_id, "type": "function",
                                                                 "function": {"name": "read_file", "arguments": json.dumps({"path": step.tool_file})}}]},
            {"role": "tool", "tool_call_id": call_id, "content": text}]


def conv_root(plan, files, conv_first):
    """the system message of the conversation that opens with step `conv_first`"""
    return system_message(plan, files, conv_first.context_tokens)


def messages_for(plan, files, step, replies):
    """chat messages of `step`: the history of its chain (parents, each with its reply as the model wrote it), then its own tool call
    and user message. `replies` maps step name -> reply text; a compaction summarises the replies it names."""
    chain = []
    s = step
    while s.parent:
        s = plan.step(s.parent)
        chain.append(s)
    chain.reverse()
    root = chain[0] if chain else step
    msgs = [conv_root(plan, files, root)]
    for h in chain + [step]:
        if h.kind == "compaction":
            summ = " | ".join(f"{n}: {replies.get(n, '')[:160]}" for n in h.summary_of)
            msgs.append({"role": "user", "content": "Summary of the earlier conversation: " + summ})
        if h.tool_file:
            msgs.extend(tool_turn(plan, files, h, 0))
        msgs.append({"role": "user", "content": h.user})
        if h is not step:
            msgs.append({"role": "assistant", "content": replies[h.name]})
    return msgs


def estimate_tokens(msgs, cpt=CHARS_PER_TOKEN):
    n = 0
    for m in msgs:
        n += len(m.get("content") or "")
        for c in m.get("tool_calls") or []:
            n += len(json.dumps(c))
    return int(n / cpt)


def shared_messages(a, b):
    """how many leading messages two requests share exactly"""
    n = 0
    for x, y in zip(a, b):
        if x != y:
            break
        n += 1
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--scale", type=float, default=1.0)
    a = ap.parse_args()
    files = read_tree(a.tree)
    plan = build_plan(files, a.seed, a.scale)
    replies = {s.name: f"reply of {s.name}" for s in plan.steps}
    for s in plan.steps:
        m = messages_for(plan, files, s, replies)
        print(f"{s.name:4} {s.kind:15} conv {s.conv} parent {s.parent or '-':3} messages {len(m):3} ~{estimate_tokens(m):7} tokens")
    print("tree", plan.tree_hash[:16], len(files), "files")


if __name__ == "__main__":
    main()
