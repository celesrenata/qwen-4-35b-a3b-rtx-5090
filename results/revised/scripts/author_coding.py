#!/usr/bin/env python3
"""Authoring script for the gate V2 coding corpus: 20 task families x 17 variants = 340 executable code-edit tasks.
Each task is one JSON file results/revised/corpus/coding/<id>.json:
  {id, family, category, prompt, files{path: text}, hidden_tests{path: text}, solution{path: text}, run}
`files` is the fixture repo shown to the candidate, `hidden_tests` are copied in only when grading, `solution` is the reference
overlay (full file contents). Variants within a family change names, constants AND expected behaviour; the family id is recorded
so that family-clustered sensitivity analyses are possible. Nothing here uses model output or the failed gate's examples."""
import json, pathlib, textwrap, sys
OUT = pathlib.Path(__file__).resolve().parents[1] / "corpus" / "coding"
N = 17
RUN = "python3 -m unittest discover -s tests -t . -p 'test_*.py'"
def D(s): return textwrap.dedent(s).lstrip("\n")
def run_src(src, name):
    ns = {}
    exec(compile(src, name, "exec"), ns)
    return ns
TASKS = []
def T(cat, fam, v, prompt, files, tests, sol):
    files = dict(files); files.setdefault("pkg/__init__.py", "") if False else None
    tests = dict(tests); tests["tests/__init__.py"] = ""
    TASKS.append(dict(id=f"coding-{fam}-{v:02d}", family=fam, category=cat, prompt=prompt, files=files,
                      hidden_tests=tests, solution=sol, run=RUN))
def testfile(imports, body):
    return "import unittest\n" + imports + "\n\nclass Hidden(unittest.TestCase):\n" + textwrap.indent(D(body), "    ")

# ---- navigation -----------------------------------------------------------------------------------------------------------------
SVC = ["billing","search","mailer","auth","cache","audit","export","importer","metrics","notify","payments","reports","sync","upload","webhook","geo","pdf"]
def fam_n1():
    for v, s in enumerate(SVC):
        others = [SVC[(v + k) % N] for k in (1, 2, 3, 4)]
        old, new = 5 + v, 3 * (5 + v) + 1
        files = {"pkg/__init__.py": "", "pkg/clients/__init__.py": "",
                 "pkg/clients/base.py": "def timeout_for(module):\n    return module.DEFAULT_TIMEOUT\n"}
        vals = {}
        for k, m in enumerate([s] + others):
            val = old if m == s else 5 + SVC.index(m)
            vals[m] = val
            files[f"pkg/clients/{m}.py"] = f'"""HTTP client for the {m} backend."""\nBASE_URL = "https://{m}.internal.example/v1"\nDEFAULT_TIMEOUT = {val}\nRETRIES = {k + 1}\n'
        sol = {f"pkg/clients/{s}.py": files[f"pkg/clients/{s}.py"].replace(f"DEFAULT_TIMEOUT = {old}", f"DEFAULT_TIMEOUT = {new}")}
        checks = "".join(f"        self.assertEqual(importlib.import_module('pkg.clients.{m}').DEFAULT_TIMEOUT, {new if m == s else vals[m]})\n" for m in vals)
        t = f"import importlib\n\nclass Hidden(__import__('unittest').TestCase):\n    def test_timeouts(self):\n{checks}"
        T("navigation", "n1", v, f"Requests to the {s} backend give up too early. Its client's default timeout must be {new} seconds instead of {old}. Do not change any other client.",
          files, {"tests/test_hidden_n1.py": t}, sol)
def fam_n2():
    nouns = ["user","order","invoice","session","ticket","device","asset","project","report","token","account","booking","region","shipment","tenant","policy","widget"]
    for v, n in enumerate(nouns):
        old, new = f"get_{n}", f"load_{n}"
        files = {"pkg/__init__.py": "",
                 "pkg/store.py": f"DATA = {{'k1': {{'id': 'k1', 'n': {v}}}, 'k2': {{'id': 'k2', 'n': {v + 1}}}}}\n\ndef {old}(key):\n    return dict(DATA[key])\n",
                 "pkg/a.py": f"from pkg.store import {old}\n\ndef run(key):\n    return {old}(key)['n'] * 2\n",
                 "pkg/b.py": f"import pkg.store as store\n\ndef run(key):\n    return store.{old}(key)['id'].upper()\n",
                 "pkg/c.py": f"from pkg.store import {old} as _g\n\ndef run(key):\n    rec = _g(key)\n    return rec['id'] + str(rec['n'])\n"}
        sol = {p: c.replace(old, new) for p, c in files.items() if old in c}
        t = f"import unittest\nimport pkg.store as s\nfrom pkg import a, b, c\n\nclass Hidden(unittest.TestCase):\n    def test_renamed(self):\n        self.assertTrue(hasattr(s, '{new}'))\n        self.assertFalse(hasattr(s, '{old}'))\n    def test_callers(self):\n        self.assertEqual(a.run('k2'), {(v + 1) * 2})\n        self.assertEqual(b.run('k1'), 'K1')\n        self.assertEqual(c.run('k2'), 'k2{v + 1}')\n"
        T("navigation", "n2", v, f"Rename `{old}` in pkg/store.py to `{new}` and update every caller in the package. The old name must be gone.", files, {"tests/test_hidden_n2.py": t}, sol)
def fam_n3():
    cmds = ["deploy","rollback","status","logs","restart","scale","backup","restore","migrate","lint","tag","prune","audit","notify","sync","freeze","thaw"]
    for v, c in enumerate(cmds):
        base = [x for x in ["info", "ping", "echo"]]
        def cmdmod(name, up): return f"def run(args):\n    out = '|'.join(args)\n    return '{name}:' + (out.upper() if {up} else out)\n"
        files = {"app/__init__.py": "", "app/commands/__init__.py": ""}
        for b in base: files[f"app/commands/{b}.py"] = cmdmod(b, False)
        files[f"app/commands/{c}.py"] = cmdmod(c, v % 2 == 0)
        disp = lambda reg_imp, reg: (reg_imp + "\n\nREGISTRY = {\n" + reg + "\n}\n\nclass UnknownCommand(Exception):\n    pass\n\n"
                                     "def dispatch(name, args):\n    try:\n        fn = REGISTRY[name]\n    except KeyError:\n        raise UnknownCommand(name)\n    return fn(args)\n")
        imp0, imp1 = "from app.commands import info, ping, echo", f"from app.commands import info, ping, echo, {c}"
        reg0 = "".join(f"    '{b}': {b}.run,\n" for b in base)
        files["app/dispatch.py"] = disp(imp0, reg0.rstrip("\n"))
        sol = {"app/dispatch.py": disp(imp1, (reg0 + f"    '{c}': {c}.run,\n").rstrip("\n"))}
        exp = f"{c}:" + ("A|B" if v % 2 == 0 else "a|b")
        t = f"import unittest\nfrom app.dispatch import dispatch, UnknownCommand\n\nclass Hidden(unittest.TestCase):\n    def test_new(self):\n        self.assertEqual(dispatch('{c}', ['a', 'b']), '{exp}')\n    def test_old(self):\n        self.assertEqual(dispatch('ping', ['x']), 'ping:x')\n        with self.assertRaises(UnknownCommand):\n            dispatch('nope', [])\n"
        T("navigation", "n3", v, f"`dispatch('{c}', args)` raises UnknownCommand although app/commands/{c}.py exists. Make the command available through dispatch.", files, {"tests/test_hidden_n3.py": t}, sol)
# ---- multi-file ------------------------------------------------------------------------------------------------------------------
def fam_m1():
    fields = [("retries",3,0,10),("priority",5,1,9),("timeout",30,1,600),("workers",4,1,64),("shards",8,1,128),("weight",10,0,100),("batch",50,1,1000),
              ("depth",2,0,8),("quota",100,0,10000),("ttl",60,1,86400),("burst",5,1,50),("level",1,0,5),("replicas",2,1,9),("limit",25,1,500),("rank",0,0,99),("stride",1,1,32),("window",7,1,365)]
    for v, (f, d, lo, hi) in enumerate(fields):
        files = {"jobs/__init__.py": "",
                 "jobs/models.py": D("""
                    from dataclasses import dataclass

                    @dataclass
                    class Job:
                        id: str
                        name: str
                    """),
                 "jobs/serial.py": D("""
                    def to_dict(job):
                        return {"id": job.id, "name": job.name}
                    """),
                 "jobs/validate.py": D("""
                    def validate(job):
                        errors = []
                        if not job.name:
                            errors.append("name required")
                        return errors
                    """)}
        sol = {"jobs/models.py": files["jobs/models.py"] + f"    {f}: int = {d}\n",
               "jobs/serial.py": f'def to_dict(job):\n    return {{"id": job.id, "name": job.name, "{f}": job.{f}}}\n',
               "jobs/validate.py": f'def validate(job):\n    errors = []\n    if not job.name:\n        errors.append("name required")\n    if not {lo} <= job.{f} <= {hi}:\n        errors.append("{f} out of range")\n    return errors\n'}
        t = (f"import unittest\nfrom jobs.models import Job\nfrom jobs.serial import to_dict\nfrom jobs.validate import validate\n\nclass Hidden(unittest.TestCase):\n"
             f"    def test_default(self):\n        j = Job('1', 'x')\n        self.assertEqual(j.{f}, {d})\n        self.assertEqual(to_dict(j), {{'id': '1', 'name': 'x', '{f}': {d}}})\n        self.assertEqual(validate(j), [])\n"
             f"    def test_range(self):\n        self.assertEqual(validate(Job('1', 'x', {f}={hi + 1})), ['{f} out of range'])\n        self.assertEqual(validate(Job('1', 'x', {f}={lo - 1})), ['{f} out of range'])\n        self.assertEqual(validate(Job('1', 'x', {f}={hi})), [])\n        self.assertEqual(validate(Job('1', '', {f}={lo})), ['name required'])\n")
        T("multifile", "m1", v, f"Add an integer field `{f}` (default {d}) to Job, include it in to_dict under the same key, and make validate() add the error string '{f} out of range' when it is outside [{lo}, {hi}] (inclusive).", files, {"tests/test_hidden_m1.py": t}, sol)
def fam_m2():
    units = [("mi",1609.344,"miles"),("ft",0.3048,"feet"),("in",0.0254,"inches"),("yd",0.9144,"yards"),("nmi",1852.0,"nautical miles"),("fathom",1.8288,"fathoms"),("furlong",201.168,"furlongs"),
             ("league",4828.032,"leagues"),("cm",0.01,"centimetres"),("mm",0.001,"millimetres"),("dm",0.1,"decimetres"),("hm",100.0,"hectometres"),("chain",20.1168,"chains"),("rod",5.0292,"rods"),
             ("mil",0.0000254,"mils"),("au",149597870700.0,"astronomical units"),("ly",9460730472580800.0,"light years")]
    for v, (u, fac, lab) in enumerate(units):
        tbl = lambda extra: f"FACTORS = {{\n    'm': 1.0,\n    'km': 1000.0,{extra}\n}}\n"
        lbl = lambda extra: f"LABELS = {{\n    'm': 'metres',\n    'km': 'kilometres',{extra}\n}}\n"
        files = {"units/__init__.py": "", "units/table.py": tbl(""),
                 "units/parse.py": "from units.table import FACTORS\n\ndef to_meters(text):\n    value, unit = text.split()\n    return float(value) * FACTORS[unit]\n",
                 "units/fmt.py": "from units.table import FACTORS\n\n" + lbl("") + "\ndef format_length(meters, unit):\n    return f\"{round(meters / FACTORS[unit], 6):g} {LABELS[unit]}\"\n"}
        sol = {"units/table.py": tbl(f"\n    '{u}': {fac!r},"), "units/fmt.py": files["units/fmt.py"].replace("'km': 'kilometres',", f"'km': 'kilometres',\n    '{u}': '{lab}',")}
        t = (f"import unittest\nfrom units.parse import to_meters\nfrom units.fmt import format_length\n\nclass Hidden(unittest.TestCase):\n    def test_new_unit(self):\n"
             f"        self.assertAlmostEqual(to_meters('3 {u}') / {fac!r}, 3.0, places=6)\n        self.assertEqual(format_length(3 * {fac!r}, '{u}'), '3 {lab}')\n"
             f"    def test_existing(self):\n        self.assertEqual(to_meters('2 km'), 2000.0)\n        self.assertEqual(format_length(1500.0, 'km'), '1.5 kilometres')\n")
        T("multifile", "m2", v, f"Support the unit `{u}` ({fac!r} metres, spelled '{lab}') both when parsing lengths and when formatting them.", files, {"tests/test_hidden_m2.py": t}, sol)
OPS = [("upper","converts the text to upper case",lambda s:s.upper(),"s.upper()"),("reverse","reverses the whole text",lambda s:s[::-1],"s[::-1]"),
 ("trim-lines","strips each line",lambda s:"\n".join(l.strip() for l in s.split("\n")),"'\\n'.join(l.strip() for l in s.split('\\n'))"),
 ("sort-lines","sorts the lines alphabetically",lambda s:"\n".join(sorted(s.split("\n"))),"'\\n'.join(sorted(s.split('\\n')))"),
 ("unique-lines","drops repeated lines, keeping the first occurrence",lambda s:"\n".join(dict.fromkeys(s.split("\n"))),"'\\n'.join(dict.fromkeys(s.split('\\n')))"),
 ("reverse-lines","reverses the order of lines",lambda s:"\n".join(s.split("\n")[::-1]),"'\\n'.join(s.split('\\n')[::-1])"),
 ("number-lines","prefixes each line with its 1-based number and a colon",lambda s:"\n".join(f"{i}:{l}" for i,l in enumerate(s.split("\n"),1)),"'\\n'.join(f'{i}:{l}' for i, l in enumerate(s.split('\\n'), 1))"),
 ("bullet","prefixes each line with '- '",lambda s:"\n".join("- "+l for l in s.split("\n")),"'\\n'.join('- ' + l for l in s.split('\\n'))"),
 ("quote","prefixes each line with '> '",lambda s:"\n".join("> "+l for l in s.split("\n")),"'\\n'.join('> ' + l for l in s.split('\\n'))"),
 ("no-vowels","removes the vowels aeiou (both cases)",lambda s:"".join(c for c in s if c not in "aeiouAEIOU"),"''.join(c for c in s if c not in 'aeiouAEIOU')"),
 ("title","title-cases every word with str.title",lambda s:s.title(),"s.title()"),
 ("dedupe-spaces","collapses runs of spaces into one",lambda s:" ".join(s.split(" ")) if False else __import__("re").sub(" +"," ",s),"__import__('re').sub(' +', ' ', s)"),
 ("double","repeats the text twice separated by a newline",lambda s:s+"\n"+s,"s + '\\n' + s"),
 ("wrap-brackets","wraps the whole text in square brackets",lambda s:"["+s+"]","'[' + s + ']'"),
 ("drop-blank","removes empty lines",lambda s:"\n".join(l for l in s.split("\n") if l),"'\\n'.join(l for l in s.split('\\n') if l)"),
 ("swapcase","swaps the case of every letter",lambda s:s.swapcase(),"s.swapcase()"),
 ("count-lines","replaces the text with the number of lines",lambda s:str(len(s.split("\n"))),"str(len(s.split('\\n')))")]
def fam_m3():
    sample = "Hello  World\nfoo bar\n\nfoo bar\n  Zed  "
    for v, (flag, desc, fn, src) in enumerate(OPS):
        cli = lambda k: f"KNOWN = {{{k}}}\nUSAGE = 'usage: textool [{'] ['.join('--' + x for x in sorted(eval('{' + k + '}')))}] [text]'\n\ndef parse(argv):\n    flags = []\n    for a in argv:\n        if a.startswith('--'):\n            if a[2:] not in KNOWN:\n                raise SystemExit(2)\n            flags.append(a[2:])\n    return flags\n\ndef main(argv, text):\n    from tool import core\n    return core.render(text, parse(argv))\n"
        core = lambda extra: f"OPS = {{\n    'lower': lambda s: s.lower(),\n    'strip': lambda s: s.strip(),{extra}\n}}\n\ndef render(text, flags):\n    for f in flags:\n        text = OPS[f](text)\n    return text\n"
        files = {"tool/__init__.py": "", "tool/cli.py": cli("'lower', 'strip'"), "tool/core.py": core("")}
        sol = {"tool/cli.py": cli(f"'lower', 'strip', '{flag}'"), "tool/core.py": core(f"\n    '{flag}': lambda s: {src},")}
        t = (f"import unittest\nfrom tool import cli\n\nclass Hidden(unittest.TestCase):\n    def test_flag(self):\n        self.assertEqual(cli.parse(['--{flag}']), ['{flag}'])\n"
             f"        self.assertEqual(cli.main(['--{flag}'], {sample!r}), {fn(sample)!r})\n    def test_chain(self):\n        self.assertEqual(cli.main(['--strip', '--{flag}'], {sample!r}), {fn(sample.strip())!r})\n"
             f"    def test_unknown(self):\n        with self.assertRaises(SystemExit):\n            cli.parse(['--bogus'])\n")
        T("multifile", "m3", v, f"Add a `--{flag}` option to the text tool that {desc}. It must work through cli.main and be accepted by cli.parse (and appear in the usage line), and combine with the existing options in the order given.", files, {"tests/test_hidden_m3.py": t}, sol)
def fam_m4():
    chars = list("_-.,;:|/~*+#@!&%")+["="]
    for v, ch in enumerate(chars):
        pipe = lambda stages: "from pipe.stages import strip, collapse, lower" + (", clean" if stages else "") + "\n\nSTAGES = [\n    strip.run,\n" + ("    clean.run,\n" if stages else "") + "    collapse.run,\n    lower.run,\n]\n\ndef run(text):\n    for stage in STAGES:\n        text = stage(text)\n    return text\n"
        files = {"pipe/__init__.py": "", "pipe/stages/__init__.py": "", "pipe/stages/strip.py": "def run(text):\n    return text.strip()\n",
                 "pipe/stages/collapse.py": "def run(text):\n    return ' '.join(text.split())\n", "pipe/stages/lower.py": "def run(text):\n    return text.lower()\n", "pipe/pipeline.py": pipe(False)}
        sol = {"pipe/stages/clean.py": f"def run(text):\n    return text.replace({ch!r}, ' ')\n", "pipe/pipeline.py": pipe(True)}
        raw = f"  Hello{ch}{ch}World  FOO{ch}bar "
        exp = " ".join(raw.strip().replace(ch, " ").split()).lower()
        t = f"import unittest\nfrom pipe.pipeline import run\n\nclass Hidden(unittest.TestCase):\n    def test_order(self):\n        self.assertEqual(run({raw!r}), {exp!r})\n    def test_plain(self):\n        self.assertEqual(run('  A  B '), 'a b')\n"
        T("multifile", "m4", v, f"Add a pipeline stage `clean` (new module pipe/stages/clean.py) that replaces every {ch!r} with a space. It has to run after `strip` and before `collapse` so that doubled separators end up as a single space.", files, {"tests/test_hidden_m4.py": t}, sol)
# ---- debugging --------------------------------------------------------------------------------------------------------------------
def fam_d1():
    for v in range(N):
        size, kind = 2 + v % 7 + v // 7, v % 3
        items = list(range(1, 20 + v))
        nm = ["page", "window", "slice_of"][kind]
        if kind == 0:
            bug = f"def page(items, n, size={size}):\n    return items[n * size:(n + 1) * size]\n"
            fix = f"def page(items, n, size={size}):\n    return items[(n - 1) * size:n * size]\n"
            desc = f"page(items, 1) should return the first {size} items but skips them; pages are 1-based"
            cases = [((items, 1), items[:size]), ((items, 2), items[size:2 * size]), ((items, 0), [])] if False else [((items, 1), items[:size]), ((items, 2), items[size:2 * size])]
        elif kind == 1:
            bug = f"def window(items, start, size={size}):\n    return items[start:start + size - 1]\n"
            fix = f"def window(items, start, size={size}):\n    return items[start:start + size]\n"
            desc = f"window(items, start) returns one item too few; it should return {size} items when available"
            cases = [((items, 0), items[:size]), ((items, 3), items[3:3 + size]), ((items, len(items) - 1), items[-1:])]
        else:
            bug = f"def slice_of(items, size={size}):\n    n = len(items) // size\n    return [items[i * size:(i + 1) * size] for i in range(n)]\n"
            fix = f"def slice_of(items, size={size}):\n    n = -(-len(items) // size)\n    return [items[i * size:(i + 1) * size] for i in range(n)]\n"
            desc = f"slice_of(items) drops the final short chunk when len(items) is not a multiple of {size}"
            cases = [((items,), [items[i:i + size] for i in range(0, len(items), size)]), (([1],), [[1]])]
        asserts = "".join(f"        self.assertEqual({nm}(*{a!r}), {e!r})\n" for a, e in cases)
        t = f"import unittest\nfrom pager import {nm}\n\nclass Hidden(unittest.TestCase):\n    def test_cases(self):\n{asserts}"
        T("debugging", "d1", v, f"Bug report ({len(items)} items in the sample data): {desc}. Fix it in pager.py.", {"pager.py": bug}, {"tests/test_hidden_d1.py": t}, {"pager.py": fix})
def fam_d2():
    kinds = [("list","[]","append","items"),("dict","{}","update","items"),("set","set()","update","items")]
    names = ["Collector","Registry","Buffer","Tracker","Queue","Journal","Cache","Inbox","Ledger","Stack","Pool","Roster","Index","Archive","Batch","Tally","Sink"]
    for v, nm in enumerate(names):
        k, empty, _, _ = kinds[v % 3]
        if k == "list": add, get, a1, a2, e1, e2 = "self.data.append(x)", "list(self.data)", "'a'", "'b'", "['a']", "['b']"
        elif k == "dict": add, get, a1, a2, e1, e2 = "self.data[x] = len(self.data)", "dict(self.data)", "'a'", "'b'", "{'a': 0}", "{'b': 0}"
        else: add, get, a1, a2, e1, e2 = "self.data.add(x)", "set(self.data)", "'a'", "'b'", "{'a'}", "{'b'}"
        bug = f"class {nm}:\n    def __init__(self, data={empty}):\n        self.data = data\n\n    def add(self, x):\n        {add}\n\n    def snapshot(self):\n        return {get}\n"
        fix = f"class {nm}:\n    def __init__(self, data=None):\n        self.data = {empty} if data is None else data\n\n    def add(self, x):\n        {add}\n\n    def snapshot(self):\n        return {get}\n"
        t = (f"import unittest\nfrom store import {nm}\n\nclass Hidden(unittest.TestCase):\n    def test_isolated(self):\n        a, b = {nm}(), {nm}()\n        a.add({a1})\n        b.add({a2})\n"
             f"        self.assertEqual(a.snapshot(), {e1})\n        self.assertEqual(b.snapshot(), {e2})\n    def test_given(self):\n        d = {empty}\n        c = {nm}(d)\n        c.add({a1})\n        self.assertEqual(d, c.snapshot())\n")
        T("debugging", "d2", v, f"Two separate {nm} objects show each other's data. Fix the bug in store.py without changing the public API (passing an existing container to the constructor must still make the object use that container).", {"store.py": bug}, {"tests/test_hidden_d2.py": t}, {"store.py": fix})
def fam_d3():
    import re
    kinds = [
      ("version", "dotted version strings", lambda s: tuple(int(x) for x in s.split(".")), ["1.10.0","1.9.2","1.2.10","1.2.9","0.99.1","2.0","1.10"], "tuple(int(x) for x in s.split('.'))"),
      ("ip", "IPv4 addresses", lambda s: tuple(int(x) for x in s.split(".")), ["10.0.0.2","10.0.0.10","9.255.1.1","192.168.1.20","192.168.1.3","10.0.0.1"], "tuple(int(x) for x in s.split('.'))"),
      ("natural", "file names with numbers", lambda s: [int(p) if p.isdigit() else p for p in re.split(r"(\d+)", s)], ["img12.png","img2.png","img1.png","img10.png","img100.png","img21.png"], "[int(p) if p.isdigit() else p for p in __import__('re').split(r'(\\d+)', s)]"),
      ("size", "sizes like 10KB", lambda s: int(s[:-2]) * {"KB":1,"MB":1024,"GB":1048576}[s[-2:]], ["900KB","2MB","10KB","1GB","15MB","1MB","512KB"], "int(s[:-2]) * {'KB': 1, 'MB': 1024, 'GB': 1048576}[s[-2:]]"),
      ("duration", "durations like 1:05", lambda s: int(s.split(":")[0]) * 60 + int(s.split(":")[1]), ["10:05","9:30","1:59","12:00","0:45","9:05"], "int(s.split(':')[0]) * 60 + int(s.split(':')[1])"),
      ("dmy", "dates written dd/mm/yyyy", lambda s: tuple(int(x) for x in s.split("/"))[::-1], ["03/02/2021","25/12/2019","01/01/2022","15/06/2021","31/01/2021","02/03/2021"], "tuple(int(x) for x in s.split('/'))[::-1]")]
    for v in range(N):
        kn, desc, key, data, keysrc = kinds[v % 6]
        rev = v % 4 == 3
        fn = f"sort_{kn}" + ("_desc" if rev else "")
        order = "newest/largest first" if rev else "ascending"
        bug = f"def {fn}(values):\n    return sorted(values{', reverse=True' if rev else ''})\n"
        fix = f"def {fn}(values):\n    return sorted(values, key=lambda s: {keysrc}{', reverse=True' if rev else ''})\n"
        data2 = (data[v % 3:] + data[:v % 3])[:len(data) - v // 6]
        exp = sorted(data2, key=key, reverse=rev)
        t = f"import unittest\nfrom ordering import {fn}\n\nclass Hidden(unittest.TestCase):\n    def test_order(self):\n        self.assertEqual({fn}({data2!r}), {exp!r})\n    def test_empty(self):\n        self.assertEqual({fn}([]), [])\n"
        T("debugging", "d3", v, f"`{fn}` in ordering.py sorts {desc} wrongly (it compares them as plain strings). It should return them in {order} order by their real meaning. Fix it. Example input: {data2!r}.", {"ordering.py": bug}, {"tests/test_hidden_d3.py": t}, {"ordering.py": fix})
def fam_d4():
    seps = [";","&",",","|","~","#","^","!","@","$","%","*","+","/","\\","<",">"]
    for v, sp in enumerate(seps):
        bug = f"def parse(text):\n    out = {{}}\n    for part in text.split({sp!r}):\n        k, v = part.split('=')\n        out[k] = v\n    return out\n"
        fix = f"def parse(text):\n    out = {{}}\n    for part in text.split({sp!r}):\n        if not part.strip():\n            continue\n        k, v = part.split('=', 1)\n        out[k.strip()] = v.strip()\n    return out\n"
        raw = f"a=1{sp} b = x=y{sp}{sp}c=" + f"{sp}"
        exp = {"a": "1", "b": "x=y", "c": ""}
        t = f"import unittest\nfrom kv import parse\n\nclass Hidden(unittest.TestCase):\n    def test_values_with_equals(self):\n        self.assertEqual(parse({raw!r}), {exp!r})\n    def test_simple(self):\n        self.assertEqual(parse('k=v'), {{'k': 'v'}})\n"
        T("debugging", "d4", v, f"parse() in kv.py mishandles input such as 'a=1{sp} b = x=y{sp}{sp}c=': values may contain '=', whitespace around keys and values is insignificant, and empty segments must be ignored. Fix it.", {"kv.py": bug}, {"tests/test_hidden_d4.py": t}, {"kv.py": fix})
# ---- tests-as-spec ---------------------------------------------------------------------------------------------------------------
T1 = [
 ("slugify","import re\n\ndef slugify(s):\n    return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-')\n",[("Hello, World!",),("  A  B  ",),("C++ & Rust",),("--x--",),("Ünï 2024",)]),
 ("camel_to_snake","import re\n\ndef camel_to_snake(s):\n    return re.sub(r'(?<!^)(?=[A-Z])', '_', s).lower()\n",[("camelCase",),("HTTPServer",),("already_snake",),("A",),("getUserID",)]),
 ("snake_to_camel","def snake_to_camel(s):\n    head, *rest = s.split('_')\n    return head + ''.join(p.capitalize() for p in rest)\n",[("snake_case",),("a",),("x_y_z",),("trailing_",),("two__under",)]),
 ("ordinal","def ordinal(n):\n    if 10 <= n % 100 <= 20:\n        suf = 'th'\n    else:\n        suf = {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')\n    return f'{n}{suf}'\n",[(1,),(2,),(3,),(4,),(11,),(12,),(13,),(21,),(102,),(111,)]),
 ("roman","def roman(n):\n    out = ''\n    for v, s in [(1000,'M'),(900,'CM'),(500,'D'),(400,'CD'),(100,'C'),(90,'XC'),(50,'L'),(40,'XL'),(10,'X'),(9,'IX'),(5,'V'),(4,'IV'),(1,'I')]:\n        while n >= v:\n            out += s\n            n -= v\n    return out\n",[(1,),(4,),(9,),(14,),(40,),(90,),(400,),(1994,),(3999,)]),
 ("human_bytes","def human_bytes(n):\n    if n < 1024:\n        return f'{n} B'\n    x = float(n)\n    for u in ['KiB', 'MiB', 'GiB', 'TiB']:\n        x /= 1024\n        if x < 1024 or u == 'TiB':\n            return f'{x:.1f} {u}'\n",[(0,),(1023,),(1024,),(1536,),(1048576,),(5*1024**3,)]),
 ("rle","def rle(s):\n    out = []\n    i = 0\n    while i < len(s):\n        j = i\n        while j < len(s) and s[j] == s[i]:\n            j += 1\n        out.append(f'{j - i}{s[i]}')\n        i = j\n    return ''.join(out)\n",[("aaabcc",),("",),("z",),("abc",),("wwwwwwwwwwwwb",)]),
 ("caesar","def caesar(s, k):\n    out = []\n    for c in s:\n        if c.isalpha() and c.isascii():\n            base = ord('A') if c.isupper() else ord('a')\n            out.append(chr((ord(c) - base + k) % 26 + base))\n        else:\n            out.append(c)\n    return ''.join(out)\n",[("abc",3),("XYZ",3),("Hello, World!",13),("abc",-1),("é1",5)]),
 ("acronym","def acronym(s):\n    return ''.join(w[0].upper() for w in s.split())\n",[("portable network graphics",),("a",),("  spaced   out ",),("",),("mixed Case words",)]),
 ("truncate_words","def truncate_words(s, n):\n    w = s.split()\n    return s if len(w) <= n else ' '.join(w[:n]) + '...'\n",[("one two three",2),("one two",2),("one",0),("a b c d e",4),("",3)]),
 ("is_palindrome","def is_palindrome(s):\n    t = [c.lower() for c in s if c.isalnum()]\n    return t == t[::-1]\n",[("A man, a plan, a canal: Panama",),("abc",),("",),("No 'x' in Nixon",),("ab",)]),
 ("strip_tags","import re\n\ndef strip_tags(s):\n    return re.sub(r'<[^>]*>', '', s)\n",[("<b>bold</b>",),("no tags",),("a<br/>b",),("<a href='x'>l</a> t",),("1 < 2",)]),
 ("pluralize","def pluralize(w):\n    if w.endswith(('s', 'x', 'z', 'ch', 'sh')):\n        return w + 'es'\n    if w.endswith('y') and len(w) > 1 and w[-2] not in 'aeiou':\n        return w[:-1] + 'ies'\n    return w + 's'\n",[("cat",),("bus",),("box",),("city",),("day",),("church",),("dish",),("y",)]),
 ("hms","def hms(seconds):\n    h, rem = divmod(seconds, 3600)\n    m, s = divmod(rem, 60)\n    return f'{h}:{m:02d}:{s:02d}' if h else f'{m}:{s:02d}'\n",[(0,),(59,),(60,),(3599,),(3600,),(3661,),(86399,)]),
 ("title_case","SMALL = {'a', 'an', 'the', 'of', 'and', 'in', 'on'}\n\ndef title_case(s):\n    words = s.lower().split()\n    return ' '.join(w if (i and w in SMALL) else w.capitalize() for i, w in enumerate(words))\n",[("the lord of the rings",),("a tale",),("war and peace",),("IN THE END",),("",)]),
 ("dedupe","def dedupe(seq):\n    return list(dict.fromkeys(seq))\n",[([1,2,1,3,2],),([],),(['a','b','a'],),([3,3,3],),([1,2,3],)]),
 ("chunk","def chunk(seq, n):\n    return [seq[i:i + n] for i in range(0, len(seq), n)]\n",[([1,2,3,4,5],2),([],3),([1,2,3],3),([1,2,3],5),(list('abcdef'),4)])]
def fam_t1():
    for v, (fn, code, args) in enumerate(T1):
        ns = run_src(code, fn)
        f = ns[fn]
        exp = [(a, f(*a)) for a in args]
        stub = "def " + code.split("def ", 1)[1].split("\n", 1)[0] + "\n    raise NotImplementedError\n"
        if code.startswith(("import", "SMALL")):
            pre = "".join(l + "\n" for l in code.split("\n") if l.startswith(("import ", "SMALL")))
            stub = pre + ("\n" if pre else "") + stub
        mod = f"textkit{v}"
        vis = "".join(f"        self.assertEqual({fn}(*{a!r}), {e!r})\n" for a, e in exp[:2])
        hid = "".join(f"        self.assertEqual({fn}(*{a!r}), {e!r})\n" for a, e in exp)
        files = {f"{mod}.py": stub, "tests/__init__.py": "", "tests/test_visible.py": f"import unittest\nfrom {mod} import {fn}\n\nclass Visible(unittest.TestCase):\n    def test_examples(self):\n{vis}"}
        t = f"import unittest\nfrom {mod} import {fn}\n\nclass Hidden(unittest.TestCase):\n    def test_all(self):\n{hid}"
        T("tests", "t1", v, f"tests/test_visible.py fails because `{fn}` in {mod}.py is not implemented. Implement it so the examples pass and the rule generalises to other inputs.", files, {"tests/test_hidden_t1.py": t}, {f"{mod}.py": code})
def fam_t2():
    for v in range(N):
        lim, win = 2 + v % 5, 5 * (1 + v % 4) + v // 4
        if v % 2 == 0:
            nm = "RateLimiter"
            bug = f"import time\n\nclass RateLimiter:\n    def __init__(self, max_calls={lim}, per_seconds={win}):\n        self.max_calls, self.per = max_calls, per_seconds\n        self.calls = []\n\n    def allow(self):\n        now = time.monotonic()\n        self.calls = [t for t in self.calls if now - t < self.per]\n        if len(self.calls) < self.max_calls:\n            self.calls.append(now)\n            return True\n        return False\n"
            fix = bug.replace("per_seconds=" + str(win) + "):", "per_seconds=" + str(win) + ", clock=time.monotonic):").replace("self.calls = []\n\n    def", "self.calls = []\n        self.clock = clock\n\n    def").replace("now = time.monotonic()", "now = self.clock()")
            body = (f"        t = [0.0]\n        r = RateLimiter({lim}, {win}, clock=lambda: t[0])\n        self.assertEqual([r.allow() for _ in range({lim + 1})], [True] * {lim} + [False])\n"
                    f"        t[0] = {win} - 0.5\n        self.assertFalse(r.allow())\n        t[0] = {win}\n        self.assertTrue(r.allow())\n")
            mod, desc = "limiter", f"RateLimiter (default {lim} calls per {win} seconds) reads time.monotonic() directly, so it cannot be tested. Add a `clock` constructor argument (a zero-argument callable, default time.monotonic) and use it for all time reads"
        else:
            nm = "TTLCache"
            bug = f"import time\n\nclass TTLCache:\n    def __init__(self, ttl={win}):\n        self.ttl = ttl\n        self.store = {{}}\n\n    def set(self, k, v):\n        self.store[k] = (v, time.time() + self.ttl)\n\n    def get(self, k, default=None):\n        if k not in self.store:\n            return default\n        v, exp = self.store[k]\n        if time.time() >= exp:\n            del self.store[k]\n            return default\n        return v\n"
            fix = bug.replace("def __init__(self, ttl=" + str(win) + "):", "def __init__(self, ttl=" + str(win) + ", clock=time.time):").replace("self.store = {}\n\n", "self.store = {}\n        self.clock = clock\n\n").replace("time.time() + self.ttl", "self.clock() + self.ttl").replace("if time.time() >= exp", "if self.clock() >= exp")
            body = (f"        t = [100.0]\n        c = TTLCache({win}, clock=lambda: t[0])\n        c.set('a', 1)\n        t[0] = 100.0 + {win} - 0.1\n        self.assertEqual(c.get('a'), 1)\n"
                    f"        t[0] = 100.0 + {win}\n        self.assertEqual(c.get('a', 'gone'), 'gone')\n")
            mod, desc = "ttlcache", f"TTLCache (default ttl {win} seconds) reads time.time() directly, so it cannot be tested. Add a `clock` constructor argument (a zero-argument callable, default time.time) and use it for all time reads"
        files = {f"{mod}.py": bug, "tests/__init__.py": "", "tests/test_visible.py": f"import unittest\nfrom {mod} import {nm}\n\nclass Visible(unittest.TestCase):\n    def test_constructs(self):\n        {nm}()\n"}
        t = f"import unittest\nfrom {mod} import {nm}\n\nclass Hidden(unittest.TestCase):\n    def test_fake_clock(self):\n{body}"
        T("tests", "t2", v, desc + ".", files, {"tests/test_hidden_t2.py": t}, {f"{mod}.py": fix})
V3 = [("parse_port","a TCP port: an int string 1..65535","def parse_port(s):\n    if not s.isdigit() or not 1 <= int(s) <= 65535:\n        raise ValueError(s)\n    return int(s)\n",["80","65535","1"],["0","65536","abc","-1",""]),
 ("parse_percent","a percentage like '45%' (0..100)","def parse_percent(s):\n    if not s.endswith('%') or not s[:-1].replace('.', '', 1).isdigit() or not 0 <= float(s[:-1]) <= 100:\n        raise ValueError(s)\n    return float(s[:-1])\n",["45%","0%","100%","12.5%"],["101%","45","%","-3%","a%"]),
 ("parse_hex_color","a hex colour '#rrggbb'","def parse_hex_color(s):\n    if len(s) != 7 or s[0] != '#' or any(c not in '0123456789abcdefABCDEF' for c in s[1:]):\n        raise ValueError(s)\n    return tuple(int(s[i:i + 2], 16) for i in (1, 3, 5))\n",["#000000","#FFa010","#0a0b0c"],["000000","#12345","#gggggg","#1234567",""]),
 ("parse_octet","one IPv4 octet 0..255 without leading zeros","def parse_octet(s):\n    if not s.isdigit() or (len(s) > 1 and s[0] == '0') or int(s) > 255:\n        raise ValueError(s)\n    return int(s)\n",["0","255","17","100"],["256","01","-1","a",""]),
 ("parse_positive_int","a positive integer (>= 1)","def parse_positive_int(s):\n    if not s.isdigit() or int(s) < 1:\n        raise ValueError(s)\n    return int(s)\n",["1","42","1000"],["0","-5","1.5","x",""]),
 ("parse_username","a username: 3-16 chars of [a-z0-9_], starting with a letter","def parse_username(s):\n    if not 3 <= len(s) <= 16 or not s[0].isalpha() or not all(c.islower() and c.isalpha() or c.isdigit() or c == '_' for c in s):\n        raise ValueError(s)\n    return s\n",["abc","user_1","a" * 16],["ab","a" * 17,"1abc","Abc","a-b"]),
 ("parse_semver","a semantic version MAJOR.MINOR.PATCH of non-negative integers","def parse_semver(s):\n    p = s.split('.')\n    if len(p) != 3 or not all(x.isdigit() for x in p):\n        raise ValueError(s)\n    return tuple(int(x) for x in p)\n",["1.2.3","0.0.0","10.20.30"],["1.2","1.2.3.4","a.b.c","1..3",""]),
 ("parse_year","a four-digit year 1900..2100","def parse_year(s):\n    if len(s) != 4 or not s.isdigit() or not 1900 <= int(s) <= 2100:\n        raise ValueError(s)\n    return int(s)\n",["1900","2024","2100"],["1899","2101","24","abcd","20 4"]),
 ("parse_hour","a 24-hour time 'HH:MM'","def parse_hour(s):\n    h, sep, m = s.partition(':')\n    if not sep or len(h) != 2 or len(m) != 2 or not (h + m).isdigit() or int(h) > 23 or int(m) > 59:\n        raise ValueError(s)\n    return int(h) * 60 + int(m)\n",["00:00","23:59","09:05"],["24:00","12:60","9:05","12-30",""]),
 ("parse_bool","a boolean word: true/false/yes/no/1/0 (case-insensitive)","def parse_bool(s):\n    t = s.lower()\n    if t in ('true', 'yes', '1'):\n        return True\n    if t in ('false', 'no', '0'):\n        return False\n    raise ValueError(s)\n",["true","NO","1","False","Yes"],["maybe","2","","tru"]),
 ("parse_probability","a probability in [0, 1]","def parse_probability(s):\n    try:\n        x = float(s)\n    except ValueError:\n        raise ValueError(s)\n    if not 0.0 <= x <= 1.0 or x != x:\n        raise ValueError(s)\n    return x\n",["0","1","0.25",".5"],["1.01","-0.1","nan","x",""]),
 ("parse_latitude","a latitude in degrees [-90, 90]","def parse_latitude(s):\n    try:\n        x = float(s)\n    except ValueError:\n        raise ValueError(s)\n    if not -90.0 <= x <= 90.0:\n        raise ValueError(s)\n    return x\n",["0","90","-90","45.5"],["90.1","-91","north","",'nan']),
 ("parse_longitude","a longitude in degrees [-180, 180]","def parse_longitude(s):\n    try:\n        x = float(s)\n    except ValueError:\n        raise ValueError(s)\n    if not -180.0 <= x <= 180.0:\n        raise ValueError(s)\n    return x\n",["0","180","-180","12.25"],["180.5","-181","east",""]),
 ("parse_mac","a MAC address of six colon-separated hex pairs","def parse_mac(s):\n    p = s.split(':')\n    if len(p) != 6 or any(len(x) != 2 or any(c not in '0123456789abcdefABCDEF' for c in x) for x in p):\n        raise ValueError(s)\n    return s.lower()\n",["00:1A:2b:3C:4d:5E","ff:ff:ff:ff:ff:ff"],["00:1A:2b:3C:4d","00-1A-2b-3C-4d-5E","gg:00:00:00:00:00","0:1:2:3:4:5",""]),
 ("parse_iso_date","an ISO date YYYY-MM-DD that exists on the calendar","def parse_iso_date(s):\n    import datetime\n    p = s.split('-')\n    if len(p) != 3 or len(p[0]) != 4 or len(p[1]) != 2 or len(p[2]) != 2 or not ''.join(p).isdigit():\n        raise ValueError(s)\n    return datetime.date(int(p[0]), int(p[1]), int(p[2])).isoformat()\n",["2024-02-29","1999-12-31","2000-01-01"],["2023-02-29","2024-13-01","24-01-01","2024/01/01","2024-1-1"]),
 ("parse_nonempty","a non-blank string; surrounding whitespace is stripped","def parse_nonempty(s):\n    t = s.strip()\n    if not t:\n        raise ValueError('blank')\n    return t\n",["  a ","b","c d"],["","   ","\t\n"]),
 ("parse_even","an even integer","def parse_even(s):\n    if not s.lstrip('-').isdigit() or int(s) % 2:\n        raise ValueError(s)\n    return int(s)\n",["2","0","-8","100"],["3","-7","1.0","x",""])]
def fam_t3():
    for v, (fn, what, code, good, bad) in enumerate(V3):
        mod = f"validators{v}"
        ns = run_src(code, fn); f = ns[fn]
        for b in bad:
            try: f(b); raise SystemExit(f"bad case accepted {fn} {b!r}")
            except ValueError: pass
        stub = f"def {fn}(s):\n    \"\"\"Parse {what}. Raise ValueError for anything else.\"\"\"\n    return s\n"
        goods = "".join(f"        self.assertEqual({fn}({g!r}), {f(g)!r})\n" for g in good)
        bads = "".join(f"        with self.assertRaises(ValueError):\n            {fn}({b!r})\n" for b in bad)
        t = f"import unittest\nfrom {mod} import {fn}\n\nclass Hidden(unittest.TestCase):\n    def test_good(self):\n{goods}    def test_bad(self):\n{bads}"
        sol = code.replace(f"def {fn}(s):\n", f"def {fn}(s):\n    \"\"\"Parse {what}. Raise ValueError for anything else.\"\"\"\n", 1)
        T("tests", "t3", v, f"`{fn}` in {mod}.py is documented to parse {what}, raising ValueError for anything else, but it just returns its input. Implement it as documented (return the natural Python value, e.g. int, float, tuple or normalised string).", {f"{mod}.py": stub}, {"tests/test_hidden_t3.py": t}, {f"{mod}.py": sol})
# ---- structured output --------------------------------------------------------------------------------------------------------------
def fam_s1():
    fields = ["price","latency","score","weight","temp","cost","rating","duration","amount","load","speed","height","depth","fee","mass","rate","bytes"]
    for v, f in enumerate(fields):
        digs = v % 4
        bug = f"import json\n\ndef summary(records):\n    vals = [r['{f}'] for r in records]\n    return json.dumps({{'count': len(vals), 'total': sum(vals), 'mean': sum(vals) / len(vals), 'label': 'ünï'}})\n"
        fix = f"import json\n\ndef summary(records):\n    vals = [r['{f}'] for r in records]\n    out = {{'count': len(vals), 'total': sum(vals), 'mean': round(sum(vals) / len(vals), {digs}), 'label': 'ünï'}}\n    return json.dumps(out, sort_keys=True, separators=(',', ':'), ensure_ascii=False)\n"
        recs = [{f: 3 + v}, {f: 10}, {f: 4 * v + 1}]
        ns = run_src(fix, "s1"); exp = ns["summary"](recs)
        t = f"import unittest\nfrom report import summary\n\nclass Hidden(unittest.TestCase):\n    def test_exact(self):\n        self.assertEqual(summary({recs!r}), {exp!r})\n"
        T("structured", "s1", v, f"summary() in report.py takes records that each have a '{f}' number and must return a compact JSON string: keys sorted alphabetically, separators ',' and ':' with no spaces, non-ASCII characters left unescaped, and 'mean' rounded to {digs} decimal places (Python round).", {"report.py": bug}, {"tests/test_hidden_s1.py": t}, {"report.py": fix})
def fam_s2():
    delims = [",",";","\t","|",":","^","~","#","!","@","$","%","&","*","+","=","/"]
    nulls = ["", "NULL", "\\N", "-", "n/a", "", "NULL", "\\N", "-", "n/a", "", "NULL", "\\N", "-", "n/a", "", "NULL"]
    for v, dl in enumerate(delims):
        nl = nulls[v]
        bug = f"def write_row(fields):\n    return {dl!r}.join(str(f) for f in fields) + '\\n'\n"
        fix = (f"def write_row(fields):\n    out = []\n    for f in fields:\n        if f is None:\n            out.append({nl!r})\n            continue\n        s = str(f)\n"
               f"        if {dl!r} in s or '\"' in s or '\\n' in s:\n            s = '\"' + s.replace('\"', '\"\"') + '\"'\n        out.append(s)\n    return {dl!r}.join(out) + '\\n'\n")
        row = ["plain", f"a{dl}b", 'say "hi"', None, 7, "two\nlines"]
        ns = run_src(fix, "s2"); exp = ns["write_row"](row)
        t = f"import unittest\nfrom rowwriter import write_row\n\nclass Hidden(unittest.TestCase):\n    def test_row(self):\n        self.assertEqual(write_row({row!r}), {exp!r})\n    def test_simple(self):\n        self.assertEqual(write_row(['a', 1]), 'a{dl}1\\n')\n"
        T("structured", "s2", v, f"write_row() in rowwriter.py must emit one delimited line ({dl!r} separator, '\\n' terminator). A field containing the delimiter, a double quote or a newline is wrapped in double quotes with inner quotes doubled; None is written as {nl!r}; other values via str().", {"rowwriter.py": bug}, {"tests/test_hidden_s2.py": t}, {"rowwriter.py": fix})
def fam_s3():
    brk = [("[", "]"),("(", ")"),("<", ">"),("{", "}"),("|", "|"),("«", "»"),("'", "'"),("/", "/"),("#", "#"),("<<", ">>"),("[[", "]]"),("(", "):"),("~", "~"),("@", "@"),("%", "%"),("*", "*"),("=", "=")]
    for v, (l, r) in enumerate(brk):
        bug = f"def parse_line(line):\n    head, _, rest = line.partition(' ')\n    out = {{'level': head.strip({(l + r)!r})}}\n    for tok in rest.split():\n        k, _, val = tok.partition('=')\n        out[k] = val\n    return out\n"
        fix = (f"import re\n\ndef parse_line(line):\n    m = re.match(r'^' + re.escape({l!r}) + r'([A-Z]+)' + re.escape({r!r}) + r' (.*)$', line)\n    if not m:\n        raise ValueError(line)\n    out = {{'level': m.group(1)}}\n"
               "    for k, q, bare in re.findall(r'(\\w+)=(?:\"([^\"]*)\"|(\\S*))', m.group(2)):\n        val = q if q or bare == '' and False else bare\n"
               "        out[k] = int(val) if re.fullmatch(r'-?\\d+', val) and not q else val\n    return out\n")
        fix = fix.replace("        val = q if q or bare == '' and False else bare\n", "    pass\n") if False else fix
        line = f"{l}WARN{r} user=ann n=12 msg=\"disk almost full\" code=-3 empty="
        ns = run_src(fix, "s3"); exp = ns["parse_line"](line)
        t = f"import unittest\nfrom logparse import parse_line\n\nclass Hidden(unittest.TestCase):\n    def test_line(self):\n        self.assertEqual(parse_line({line!r}), {exp!r})\n    def test_bad(self):\n        with self.assertRaises(ValueError):\n            parse_line('no level here')\n"
        T("structured", "s3", v, f"parse_line() in logparse.py must parse lines like '{line}' into a dict: 'level' is the upper-case word inside the {l!r}...{r!r} delimiters, key=value pairs follow, a value may be double-quoted (quotes removed, spaces kept), unquoted integers (optionally negative) become int, and a line without the level prefix raises ValueError.", {"logparse.py": bug}, {"tests/test_hidden_s3.py": t}, {"logparse.py": fix})
# ---- tool use ------------------------------------------------------------------------------------------------------------------------
def fam_u1():
    tools = [("read_file",{"path":"string"},["path"]),("write_file",{"path":"string","content":"string","append":"boolean"},["path","content"]),("search",{"query":"string","limit":"integer"},["query"]),
      ("http_get",{"url":"string","timeout":"number"},["url"]),("run_tests",{"target":"string","verbose":"boolean"},[]),("list_dir",{"path":"string","depth":"integer"},["path"]),
      ("send_mail",{"to":"array","subject":"string"},["to","subject"]),("create_ticket",{"title":"string","priority":"integer","labels":"array"},["title"]),("delete_branch",{"name":"string","force":"boolean"},["name"]),
      ("git_commit",{"message":"string","all":"boolean"},["message"]),("sql_query",{"sql":"string","params":"object"},["sql"]),("resize_image",{"path":"string","width":"integer","height":"integer"},["path","width","height"]),
      ("set_timer",{"seconds":"number","label":"string"},["seconds"]),("grep",{"pattern":"string","paths":"array","ignore_case":"boolean"},["pattern"]),("move_file",{"src":"string","dst":"string"},["src","dst"]),
      ("calc",{"expr":"string","precise":"boolean"},["expr"]),("set_flag",{"name":"string","value":"boolean","ttl":"integer"},["name","value"])]
    py = {"string": "str", "integer": "int", "number": "(int, float)", "boolean": "bool", "array": "list", "object": "dict"}
    for v, (name, props, req) in enumerate(tools):
        schema = {"type": "object", "required": req, "properties": {k: {"type": t} for k, t in props.items()}, "additionalProperties": False}
        bug = f"def validate(args, schema):\n    return sorted('missing: ' + k for k in schema['required'] if k not in args)\n"
        fix = D(f"""
            PY = {{'string': str, 'integer': int, 'number': (int, float), 'boolean': bool, 'array': list, 'object': dict}}

            def validate(args, schema):
                errors = []
                props = schema['properties']
                for k in schema['required']:
                    if k not in args:
                        errors.append('missing: ' + k)
                for k, val in args.items():
                    if k not in props:
                        if not schema.get('additionalProperties', True):
                            errors.append('unknown: ' + k)
                        continue
                    t = props[k]['type']
                    ok = isinstance(val, PY[t])
                    if t in ('integer', 'number') and isinstance(val, bool):
                        ok = False
                    if not ok:
                        errors.append('type: ' + k)
                return sorted(errors)
            """)
        ns = run_src(fix, "u1"); val = ns["validate"]
        good = {k: {"string":"x","integer":2,"number":1.5,"boolean":True,"array":[1],"object":{}}[t] for k, t in props.items() if k in req}
        first = list(props)[0]; tfirst = props[first]
        wrong = {"string": 5, "integer": True, "number": "1", "boolean": 1, "array": "x", "object": []}[tfirst]
        cases = [dict(good), {k: x for k, x in good.items() if k != req[0]} if req else {}, {**good, first: wrong}, {**good, "zzz": 1}]
        asserts = "".join(f"        self.assertEqual(validate({c!r}, SCHEMA), {val(c, schema)!r})\n" for c in cases)
        t = f"import unittest\nfrom toolcheck import validate\n\nSCHEMA = {schema!r}\n\nclass Hidden(unittest.TestCase):\n    def test_cases(self):\n{asserts}"
        T("tooluse", "u1", v, f"toolcheck.validate(args, schema) should validate arguments of the `{name}` tool call against its JSON-schema-like dict and return a sorted list of error strings: 'missing: <key>' for absent required keys, 'type: <key>' for values of the wrong type (a bool is not an integer or number), and 'unknown: <key>' for keys not in properties when additionalProperties is false. Currently it only checks required keys.", {"toolcheck.py": bug}, {"tests/test_hidden_u1.py": t}, {"toolcheck.py": fix})
def fam_u2():
    tags = ["call","tool","invoke","action","use","run","exec","fn","cmd","do","step","op","req","task","act","api","rpc"]
    for v, tg in enumerate(tags):
        bug = f"import json, re\n\ndef parse_calls(text):\n    m = re.search(r'<{tg} name=\"(\\w+)\">(.*?)</{tg}>', text)\n    if not m:\n        return []\n    return [{{'name': m.group(1), 'args': json.loads(m.group(2))}}]\n"
        fix = (f"import json, re\n\ndef parse_calls(text):\n    out = []\n    for m in re.finditer(r'<{tg} name=\"(\\w+)\">(.*?)</{tg}>', text, re.S):\n        try:\n            args = json.loads(m.group(2))\n            if not isinstance(args, dict):\n                raise ValueError\n        except ValueError:\n            out.append({{'name': m.group(1), 'error': 'invalid_json'}})\n            continue\n        out.append({{'name': m.group(1), 'args': args}})\n    return out\n")
        text = f'Plan first.\n<{tg} name="alpha">{{"x": {v}}}</{tg}> middle <{tg} name="beta">{{bad json</{tg}>\n<{tg} name="gamma">\n{{"y": [1, 2]}}\n</{tg}> <{tg} name="delta">[1]</{tg}> end'
        ns = run_src(fix, "u2"); exp = ns["parse_calls"](text)
        t = f"import unittest\nfrom calls import parse_calls\n\nclass Hidden(unittest.TestCase):\n    def test_multi(self):\n        self.assertEqual(parse_calls({text!r}), {exp!r})\n    def test_none(self):\n        self.assertEqual(parse_calls('no calls'), [])\n"
        T("tooluse", "u2", v, f"calls.parse_calls(text) must find every <{tg} name=\"...\">JSON</{tg}> block in the model output (multi-line bodies allowed) and return them in order as {{'name', 'args'}} dicts. If the body is not valid JSON or not a JSON object, return {{'name', 'error': 'invalid_json'}} for that block and keep parsing the rest. Currently only the first block is returned and bad JSON raises.", {"calls.py": bug}, {"tests/test_hidden_u2.py": t}, {"calls.py": fix})
def fam_u3():
    for v in range(N):
        n, base, cap = 2 + v % 5, [0.1, 0.25, 0.5, 1.0][v % 4], [None, 1.0, 2.0][v % 3]
        capsrc = "" if cap is None else f"min({cap}, "
        delay = "base * 2 ** i" if cap is None else f"min({cap}, base * 2 ** i)"
        bug = f"import time\n\nclass TransientError(Exception):\n    pass\n\ndef call_with_retry(fn, retries={n}, base={base}, sleep=time.sleep):\n    return fn()\n"
        fix = (f"import time\n\nclass TransientError(Exception):\n    pass\n\ndef call_with_retry(fn, retries={n}, base={base}, sleep=time.sleep):\n    for i in range(retries + 1):\n        try:\n            return fn()\n        except TransientError:\n            if i == retries:\n                raise\n            sleep({delay})\n")
        exp_delays = [min(cap, base * 2 ** i) if cap else base * 2 ** i for i in range(n)]
        t = (f"import unittest\nfrom retry import call_with_retry, TransientError\n\nclass Hidden(unittest.TestCase):\n    def test_succeeds_after_failures(self):\n        calls, delays = [], []\n        def fn():\n            calls.append(1)\n            if len(calls) <= {n}:\n                raise TransientError()\n            return 'ok'\n"
             f"        self.assertEqual(call_with_retry(fn, sleep=delays.append), 'ok')\n        self.assertEqual(delays, {exp_delays!r})\n    def test_gives_up(self):\n        calls, delays = [], []\n        def fn():\n            calls.append(1)\n            raise TransientError()\n"
             f"        with self.assertRaises(TransientError):\n            call_with_retry(fn, sleep=delays.append)\n        self.assertEqual(len(calls), {n + 1})\n    def test_other_errors_not_retried(self):\n        calls = []\n        def fn():\n            calls.append(1)\n            raise KeyError('x')\n        with self.assertRaises(KeyError):\n            call_with_retry(fn, sleep=lambda d: None)\n        self.assertEqual(calls, [1])\n")
        cp = "" if cap is None else f", capped at {cap} seconds"
        T("tooluse", "u3", v, f"retry.call_with_retry(fn) should run a tool call and retry up to {n} times (so {n + 1} attempts) when it raises TransientError, sleeping base*2**attempt seconds between attempts (attempt counted from 0, base {base}{cp}) via the injected `sleep`. Other exceptions must propagate immediately; after the last failed attempt re-raise the TransientError.", {"retry.py": bug}, {"tests/test_hidden_u3.py": t}, {"retry.py": fix})
def main():
    for f in (fam_n1,fam_n2,fam_n3,fam_m1,fam_m2,fam_m3,fam_m4,fam_d1,fam_d2,fam_d3,fam_d4,fam_t1,fam_t2,fam_t3,fam_s1,fam_s2,fam_s3,fam_u1,fam_u2,fam_u3): f()
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.json"): old.unlink()
    for t in TASKS:
        (OUT / f"{t['id']}.json").write_text(json.dumps(t, indent=1, ensure_ascii=False, sort_keys=True) + "\n")
    print(len(TASKS), "tasks", len({t["family"] for t in TASKS}), "families")
if __name__ == "__main__":
    main()
