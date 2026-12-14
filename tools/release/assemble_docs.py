#!/usr/bin/env python3
"""Fill {{table:NAME}} markers in tools/release/templates/*.md from docs/release/GENERATED_TABLES.md (written by build_release.py) and write
README.md (from README.md.tmpl) and docs/release/*.md. Run from the repository root after build_release.py:
    .venv/bin/python tools/release/assemble_docs.py"""
import pathlib, re

ROOT = pathlib.Path(__file__).resolve().parents[2]
T = ROOT / "tools/release/templates"
gen = (ROOT / "docs/release/GENERATED_TABLES.md").read_text()
tables = {}
for m in re.finditer(r"<!-- table:(.+?) -->\n((?:\|.*\n?)+)", gen):
    tables[m.group(1)] = m.group(2).rstrip("\n")


def fill(text, src):
    def rep(m):
        name = m.group(1)
        if name not in tables:
            raise SystemExit(f"{src}: unknown table {name!r}")
        return tables[name]
    return re.sub(r"\{\{table:(.+?)\}\}", rep, text)


for p in sorted(T.glob("*.md")):
    dest = ROOT / "README.md" if p.name == "README.md" else ROOT / "docs/release" / p.name
    dest.write_text(fill(p.read_text(), p.name))
    print("wrote", dest.relative_to(ROOT))
