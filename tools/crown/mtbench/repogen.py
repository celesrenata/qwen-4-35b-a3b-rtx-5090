"""Deterministic synthetic repository for the multi-turn benchmark, and the agent tools that read it.

generate(seed) builds ~90 small Python-style modules from fixed word lists with random.Random(seed) and sorted iteration only, so the
text is byte-stable (digest() pins it). No public or private source is used. Every fact a question can ask about is recorded while the
text is written (`facts`), so an answer never comes from parsing the text afterwards; the tests recompute each fact independently.

Tools (pure functions over a Repo): read_file, read_many, grep (literal match), list_dir. A missing path returns a defined error string.
"""
import hashlib
import random
import sys
from dataclasses import dataclass, field

GEN_VERSION = 1
DEFAULT_SEED = 1212
N_MODULES = 90
GREP_CAP = 40

PKGS = ["core", "net", "store", "sched", "auth", "index", "cache", "parse", "render", "audit"]
NOUNS = ["buffer", "ticket", "ledger", "window", "socket", "bundle", "lease", "token", "queue", "shard", "frame", "route", "digest", "cursor",
         "fabric", "anchor", "packet", "record", "volume", "signal", "ribbon", "vector", "bridge", "marker", "tunnel", "harbor", "locker", "planner",
         "relay", "script"]
VERBS = ["build", "load", "merge", "split", "check", "close", "flush", "probe", "scan", "seal", "sort", "trim", "warm", "bind", "drain", "fetch",
         "emit", "fold", "lift", "mark", "pack", "plan", "poll", "pull", "push", "roll", "sync", "wrap", "yield", "audit"]
ADJ = ["amber", "brisk", "calm", "dusky", "eager", "faint", "gentle", "hollow", "ivory", "jolly", "keen", "lucid", "mellow", "noble", "opal",
       "plain", "quiet", "rapid", "silent", "tidy", "umber", "vivid", "wary", "young", "zesty"]
COLORS = ["ember", "cobalt", "jade", "onyx", "russet", "saffron", "teal", "indigo", "maroon", "ochre", "pearl", "slate", "topaz", "violet", "willow"]
BASES = ["Base", "Mixin", "Handler", "Worker", "Engine", "Policy"]
COMMENTS = ["keep this in step with the scheduler", "values are clamped before use", "callers hold the lock", "retry count is fixed by policy",
            "the order here matters", "kept for compatibility with older callers", "no I/O happens in this branch", "the cache is warmed first"]


@dataclass
class Repo:
    seed: int
    files: dict = field(default_factory=dict)       # path -> text
    facts: dict = field(default_factory=dict)       # see generate()

    def digest(self):
        h = hashlib.sha256()
        h.update(f"v{GEN_VERSION}\0".encode())
        for p in sorted(self.files):
            h.update(p.encode() + b"\0" + self.files[p].encode() + b"\0")
        return h.hexdigest()

    def paths(self):
        return sorted(self.files)


def generate(seed=DEFAULT_SEED):
    rng = random.Random(seed)
    used_fn, used_val, used_tag, used_cls, used_path = set(), set(), set(), set(), set()
    consts, rets, defs, classes, counts, imports = [], [], {}, [], {}, {}
    paths = []
    while len(paths) < N_MODULES:
        p = f"{rng.choice(PKGS)}/{rng.choice(NOUNS)}_{rng.choice(NOUNS)}.py"
        if p not in used_path and p.split("/")[1][:-3].split("_")[0] != p.split("/")[1][:-3].split("_")[1]:
            used_path.add(p); paths.append(p)
    paths.sort()
    files = {}
    fn_by_path = {}
    for idx, path in enumerate(paths):
        mod = path[:-3].replace("/", ".")
        lines = [f'"""Module {mod}: {rng.choice(ADJ)} {rng.choice(NOUNS)} handling for the {rng.choice(PKGS)} layer."""']
        others = [q for q in paths[:idx]]
        imp = sorted(rng.sample(others, min(len(others), rng.randint(1, 3)))) if others else []
        imports[path] = imp
        for q in imp:
            lines.append(f"from {q[:-3].replace('/', '.')} import *  # {rng.choice(COMMENTS)}")
        lines.append("")
        for _ in range(rng.randint(2, 4)):
            name = f"{rng.choice(NOUNS).upper()}_{rng.choice(['LIMIT', 'SIZE', 'DEPTH', 'SLOTS', 'RETRIES', 'TTL', 'WIDTH'])}"
            if any(c["path"] == path and c["name"] == name for c in consts):
                continue
            while True:
                v = rng.randint(10000, 99999)
                if v not in used_val:
                    used_val.add(v); break
            consts.append({"path": path, "name": name, "value": v})
            lines.append(f"{name} = {v}  # {rng.choice(COMMENTS)}")
        lines.append("")
        nfn = rng.randint(3, 6)
        fn_by_path[path] = []
        for _ in range(nfn):
            while True:
                fn = f"{rng.choice(VERBS)}_{rng.choice(NOUNS)}"
                if fn not in used_fn:
                    used_fn.add(fn); break
            while True:
                tag = f"{rng.choice(COLORS)}-{rng.randint(1000, 9999)}"
                if tag not in used_tag:
                    used_tag.add(tag); break
            k, m, pr = rng.randint(2, 9), rng.randint(3, 31), rng.choice([97, 101, 103, 107, 109])
            lines.append(f"def {fn}(value, limit={rng.randint(8, 64)}):")
            lines.append(f'    """{rng.choice(ADJ).capitalize()} {rng.choice(NOUNS)} step: {rng.choice(COMMENTS)}."""')
            lines.append("    total = value")
            lines.append(f"    for step in range({k}):")
            lines.append(f"        total = (total * {m} + step) % {pr}  # {rng.choice(COMMENTS)}")
            lines.append("    if total > limit:")
            lines.append("        total = limit")
            lines.append(f'    return "{tag}"')
            lines.append("")
            rets.append({"path": path, "fn": fn, "tag": tag})
            defs[fn] = path
            fn_by_path[path].append(fn)
        counts[path] = nfn
        for _ in range(rng.randint(1, 2)):
            while True:
                cls = f"{rng.choice(ADJ).capitalize()}{rng.choice(NOUNS).capitalize()}"
                if cls not in used_cls:
                    used_cls.add(cls); break
            base = rng.choice(BASES)
            classes.append({"path": path, "cls": cls, "base": base})
            lines.append(f"class {cls}({base}):")
            lines.append(f'    """{rng.choice(ADJ).capitalize()} {rng.choice(NOUNS)} holder: {rng.choice(COMMENTS)}."""')
            lines.append("")
            lines.append(f"    def run(self, item):  # {rng.choice(COMMENTS)}")
            lines.append(f"        return item + {rng.randint(1, 9)}")
            lines.append("")
        files[path] = "\n".join(lines).rstrip("\n") + "\n"
    facts = {"consts": consts, "rets": rets, "defs": defs, "classes": classes, "counts": counts, "imports": imports, "fn_by_path": fn_by_path}
    return Repo(seed=seed, files=files, facts=facts)


# ---- tools: pure functions over a Repo ----
def read_file(repo, path):
    t = repo.files.get(path)
    return t if t is not None else f"error: no such file: {path}"


def read_many(repo, paths):
    return "".join(f"=== {p} ===\n{read_file(repo, p)}\n" for p in paths)


def grep(repo, pattern, path_prefix=""):
    """literal match; `path:line:text`, sorted by path then line, at most GREP_CAP lines"""
    if not pattern:
        return "error: empty pattern"
    out = []
    for p in sorted(repo.files):
        if not p.startswith(path_prefix or ""):
            continue
        for n, line in enumerate(repo.files[p].split("\n"), 1):
            if pattern in line:
                out.append(f"{p}:{n}:{line}")
    if not out:
        return "no matches"
    more = len(out) - GREP_CAP
    out = out[:GREP_CAP]
    return "\n".join(out) + (f"\n... {more} more" if more > 0 else "")


def list_dir(repo, prefix=""):
    names = sorted(p for p in repo.files if p.startswith(prefix or ""))
    return "\n".join(names) if names else f"error: no such directory: {prefix}"


def render_context(repo, paths):
    return read_many(repo, paths)


def estimate_tokens_text(text):
    """a fixed chars/3 estimate for planning only (the engine's own counts are what the benchmark reports)"""
    return (len(text) + 2) // 3


TOOL_SCHEMAS = [
    {"type": "function", "function": {"name": "read_file", "description": "Read one repository file.",
                                      "parameters": {"type": "object", "properties": {"path": {"type": "string"}}, "required": ["path"]}}},
    {"type": "function", "function": {"name": "read_many", "description": "Read several repository files at once.",
                                      "parameters": {"type": "object", "properties": {"paths": {"type": "array", "items": {"type": "string"}}},
                                                     "required": ["paths"]}}},
    {"type": "function", "function": {"name": "grep", "description": "Literal search over repository files; returns path:line:text.",
                                      "parameters": {"type": "object", "properties": {"pattern": {"type": "string"}, "path_prefix": {"type": "string"}},
                                                     "required": ["pattern"]}}},
    {"type": "function", "function": {"name": "list_dir", "description": "List repository files under a path prefix.",
                                      "parameters": {"type": "object", "properties": {"prefix": {"type": "string"}}, "required": []}}},
]


def run_tool(repo, name, args):
    """execute a tool call from the model; unknown tools and bad arguments return an error string"""
    try:
        if name == "read_file":
            return read_file(repo, str(args["path"]))
        if name == "read_many":
            return read_many(repo, [str(p) for p in args["paths"]])
        if name == "grep":
            return grep(repo, str(args["pattern"]), str(args.get("path_prefix", "")))
        if name == "list_dir":
            return list_dir(repo, str(args.get("prefix", "")))
    except (KeyError, TypeError, AttributeError) as e:
        return f"error: bad arguments for {name}: {e!r}"
    return f"error: unknown tool: {name}"


if __name__ == "__main__":
    r = generate(int(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_SEED)
    print(f"seed {r.seed} version {GEN_VERSION} files {len(r.files)} chars {sum(len(t) for t in r.files.values())} digest {r.digest()}")
