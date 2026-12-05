#!/usr/bin/env python3
"""HAWKEYE indexer-cache inventory (CPU; reads source files, runs nothing). Directive section 6: before any storage-format change of the indexer keys, list EVERY
place that writes, reads, snapshots, restores, serializes or sizes them, so that a change does not touch the main writer and leave a snapshot path incompatible.
Scans the Qwen4 Basalt tree for the indexer key cache of the QSA layers (symbols: the QsaState fields idx_pooled, idx_tail, idx_dead, idx_block_pos, idx_pooled_rows; the
kernel-side names pooled, tail, dead, block_pos of QsaIndexerBuffers and the per-slot structs; the append, score, commit and snapshot entry points; the conversation
snapshot and store `pooled_rows` and kind-4 rows). Each code line that uses one is a site with: file, line, enclosing function, symbol(s), role, subrole and a note.
Roles: writer, reader, snapshot, restoration, serialization, allocation. A line that no rule classifies is `unclassified` and fails the run (exit 1): the rules, not the
reader's memory, decide what the inventory covers. Comment-only lines are counted per file (`comment_mentions`) and are not sites.
  hawkeye_inventory.py --src work/upstream/basalt [--src third_party/basalt] --out results/wildfire/firebreak/hawkeye-inventory.json [--check]
Revisions: work/upstream/basalt is bd262913 (engine UP), third_party/basalt is 53aa09a6 (engine A). Only the first is the layout of any current candidate; the second is listed
so a change is applied to the pin as well when the control engine must stay comparable."""
from __future__ import annotations
import argparse
import json
import pathlib
import re
import sys
ROOT = pathlib.Path(__file__).resolve().parents[2]
SCAN = ("include/basalt/models/qwen4exp", "src/models/qwen4exp", "tests/models/qwen4exp", "tests/core")
SHARED = ("include/basalt/core/conversation_cache.hpp", "include/basalt/core/conversation_store.hpp", "src/core/conversation_store.cpp", "include/basalt/model/adapter.hpp")
EXT = (".cpp", ".hpp", ".cu", ".cuh", ".inc", ".h")
SYMBOLS = ("idx_pooled_rows", "idx_pooled", "idx_tail", "idx_dead", "idx_block_pos", "pooled_rows", "pooled", "QsaIndexerBuffers", "block_pos", "tail_snap", "tail_snap_",
           "qsa_block_scores", "qsa_block_scores_tc", "qsa_block_scores_wide", "qsa_block_scores_two_pass", "indexer_key_append", "native_qsa_indexer_append", "native_qsa_indexer_append_batch",
           "native_qsa_indexer_commit_layers", "qsa_two_pass_keys", "tp_keys_kernel", "block_scores_kernel", "block_scores_tc_kernel", "block_scores_rg_kernel", "block_scores_wide_kernel",
           "qsa_index_step", "row_cells_", "set_row_cells", "disk_row_cells", "kPairRows")
SYM_RE = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(sorted(map(re.escape, SYMBOLS), key=len, reverse=True)) + r")(?![A-Za-z0-9_])")
FUNC_RE = re.compile(r"^(?!\s|#|//|\}|namespace|struct|class|enum|using|template|extern|typedef|static_assert|constexpr|inline constexpr)[A-Za-z_][^;{}]*?\b([A-Za-z_][A-Za-z0-9_:~]*)\s*\(")
LAUNCH_RE = re.compile(r"__launch_bounds__\([^)]*\)\s*")
def is_comment(line: str) -> bool:
    s = line.strip()
    return s.startswith("//") or s.startswith("*") or s.startswith("/*")
def strip_comment(line: str) -> str:
    i = line.find("//")
    return line if i < 0 else line[:i]
KEYWORDS = ("if", "for", "while", "switch", "return", "sizeof", "alignas", "else", "case", "do", "catch", "static_assert", "decltype")
def enclosing(lines: list[str], i: int, header: bool) -> str:
    """The name of the nearest preceding column-0 signature (a line that starts with a type or specifier, has `name(` before any `=`, and does not end in `;`; in a header a
    declaration may end in `;`). A heuristic whose result is part of the committed inventory, so a wrong attribution shows up in a diff."""
    for j in range(i, -1, -1):
        ln = LAUNCH_RE.sub("", lines[j])
        if not ln or ln[0] in " \t#}{/*" or not ln.strip():
            continue
        head = ln.split("(", 1)[0]
        if "(" not in ln or "=" in head or head.split()[0] in KEYWORDS or ln.rstrip().endswith(";") and "{" not in ln and not header:
            continue
        m = re.search(r"([A-Za-z_~][A-Za-z0-9_:~]*)\s*$", head)
        if m and m.group(1) not in KEYWORDS and (len(head.split()) >= 2 or "::" in head):   # a bare `name(` at column 0 is a call, not a signature
            return m.group(1)
    return "<file scope>"
def files_of(src: pathlib.Path) -> list[pathlib.Path]:
    out = []
    for d in SCAN:
        p = src / d
        if p.is_dir():
            out += [f for f in sorted(p.rglob("*")) if f.suffix in EXT]
    out += [src / f for f in SHARED if (src / f).is_file()]
    return out
# ---------------------------------------------------------------- classification rules
# (path regex, function regex or None, line regex or None, role, subrole, note); the first rule that matches wins, so the specific rules come first.
R = []
def rule(path, func, line, role, sub, note):
    R.append((re.compile(path), re.compile(func) if func else None, re.compile(line) if line else None, role, sub, note))
rule(r"^tests/", None, None, "test", "parity or snapshot test", "a storage-format change must update this test's expected layout or buffers")
# --- the append kernels and their host entry points: the writers
rule(r"include/basalt/models/qwen4exp/kernels/", None, None, "binding", "kernel interface declaration", "pointer and layout contract of the kernel entry point: pooled (max_cells/idx_block + 1, idx_dim) f32, spare row last")
rule(r"kernels/qsa_dec_fused_body\.inc$", r"^take_slot$", None, "binding", "per-slot buffers", "loads the slot's tail, dead, pooled and block_pos pointers for the batched post kernel")
rule(r"kernels/(native_qsa_indexer(_body\.inc|\.cu)|qsa_dec_fused(_body\.inc|\.cu))$", None, None, "writer", "append or commit kernel",
     "pools four raw keys (mean, norm, rotation) into row b at the block's first cell and writes the spare row b + 1 from dead; block_pos records the rotary position")
rule(r"kernels/qsa\.cu$", r"^indexer_key_append", None, "writer", "reference append kernel", "the per-token reference of the pooling: FP64, order-fixed; bit-compared with the native kernel")
rule(r"kernels/qsa\.cu$", None, None, "reader", "reference scoring kernel", "qsa_index* scores the pooled rows in double with the head order fixed")
rule(r"kernels/qsa_select(_wide)?\.cu$", None, None, "reader", "scoring kernel", "score(q, b) = sum over 4 heads of relu(q_h . k_b); float4 loads of 128 floats; the open block reads dead; the two-pass kernels also keep key norms (tp_keys)")
rule(r"kernels/", None, None, "reader", "kernel code", "reads indexer buffers")
# --- sizes and allocation
rule(r"decode/layer\.cpp$", r"^(kv_plan|KvPlan \(struct\)|qsa_state_bytes|qsa_state_init|qsa_prompt_layout|qsa_buffers_bytes|qsa_buffers_init)$", None, "allocation", "size formula or carve",
     "pooled_rows = max_cells / idx_block + 2 rows of idx_dim floats; tail, dead and block_pos carved from the state block; with a VMM arena the pooled rows are an arena array")
rule(r"decode/layer\.cpp$", r"^qsa_state_zero$", None, "restoration", "slot reuse reset", "zeroes tail, dead and the live pooled rows when a sequence slot is reused")
rule(r"decode/layer\.cpp$", r"^qsa_state_copy_cells$", None, "snapshot", "state copy between sequences", "copies the pooled rows the cells reach plus the spare, the tail, the dead row and block_pos (the snapshot copy)")
rule(r"decode/layer\.cpp$", r"^qsa_layer$", r"qsa_block_scores|qsa_two_pass", "reader", "decode scoring call", "passes the pooled rows and dead to the scoring entry point")
rule(r"decode/layer\.cpp$", r"^qsa_layer$", None, "writer", "decode append call", "native_qsa_indexer_append with the state's tail, dead, pooled and block_pos")
rule(r"decode/layer\.cpp$", r"^<using-declaration>$", None, "binding", "type alias", "names the QsaIndexerBuffers struct used by the append calls")
rule(r"decode/layer\.cpp$", None, None, "allocation", "state setup", "state pointers and sizes")
rule(r"decode/layer\.hpp$", None, None, "allocation", "state declaration", "QsaState fields idx_tail, idx_dead, idx_pooled, idx_block_pos, idx_pooled_rows")
rule(r"decode/(layout|session)\.(cpp|hpp)$|plan/plan\.hpp$|prefill/layout\.cpp$|load/dependencies\.hpp$|/meta\.hpp$|cli/options\.cpp$|decode/mtp/helpers\.cpp$|prefill/draft_kv\.cpp$|prefill/run\.cpp$",
     None, None, "allocation", "sizing or declaration", "state-size formulas and per-sequence sizes; keep in step with decode/layer.cpp")
rule(r"decode/verify/pipeline\.cpp$", r"pair_snapshot_bytes", None, "allocation", "pair snapshot size", "kPairRows pooled rows plus block_pos per QSA layer")
rule(r"decode/verify/pipeline\.cpp$", None, None, "restoration", "pair snapshot save or restore (rollback)", "kPairRows pooled rows from the window's first block plus block_pos, copied out and back (the `save` flag) around a pair window")
rule(r"decode/verify/record_qsa\.cpp$", None, r"tail_snap", "restoration", "tail snapshot before a window", "the raw tail is saved before the window's appends so a rejected window can be rolled back")
rule(r"decode/verify/record_qsa\.cpp$", None, r"qsa_block_scores|qsa_two_pass", "reader", "verify-window scoring call", "passes the pooled rows and dead to the scoring entry point")
rule(r"decode/verify/record_qsa\.cpp$", None, None, "writer", "verify-window append", "native_qsa_indexer_append_batch and the fused post kernel get the state's buffers")
rule(r"decode/verify/commit\.cpp$", None, None, "restoration", "commit after accept (re-append kept rows)", "the kept rows are re-appended from tail_snap with native_qsa_indexer_commit_layers: the rollback after a rejected window")
rule(r"decode/verify/(batch_sessions|batch_capture|lifecycle|record_inputs)\.cpp$", None, None, "binding", "per-slot buffers for the batched kernels", "the slot's tail, dead, pooled, block_pos handed to the batched append, commit and scoring kernels")
rule(r"decode/verify/|include/basalt/models/qwen4exp/decode/verify\.hpp$", None, None, "allocation", "declaration", "pointers or sizes of the per-sequence state")
rule(r"prefill/qsa\.cpp$", None, r"qsa_block_scores|qsa_two_pass", "reader", "prefill scoring call", "prefill chunks score against the pooled rows")
rule(r"prefill/qsa\.cpp$", None, None, "writer", "prefill append", "prefill chunks append their keys through the same append kernels (QsaIndexerBuffers)")
# --- conversation state, snapshots and the store
rule(r"conversation/conversation_state\.cpp$", r"save|snapshot_bytes", None, "snapshot", "tail, dead, block_pos regions", "the small indexer regions (z.tail, z.dead, z.block_pos) saved with a conversation state")
rule(r"conversation/conversation_state\.cpp$", r"restore|validate", None, "restoration", "conversation state restore", "validates the indexer pointers and sizes, copies the regions back and rebuilds the spare pooled row from dead")
rule(r"conversation/conversation_state\.cpp$", None, None, "serialization", "state size and segment layout", "per-state byte sizes and the order of the tail, dead, block_pos segments")
rule(r"serve/qfn_slots\.cpp$", r"slot_running_restored", None, "restoration", "rebuild spare pooled row", "after a restore the spare pooled row is a copy of the partial block's dead key")
rule(r"serve/qfn_slots\.cpp$", None, None, "snapshot", "slot running-state regions", "tail, dead, block_pos of each slot's QSA states (the pooled rows travel with the KV pages)")
rule(r"conversation/conversation_snapshot\.cpp$|decode/conversation_snapshot\.hpp$", r"save|capture", None, "snapshot", "KV image capture", "captures the pooled rows with the K/V pages of a layer into the snapshot image")
rule(r"conversation/conversation_snapshot\.cpp$|decode/conversation_snapshot\.hpp$", r"restore|validate|verify|valid|copy", None, "restoration", "KV image restore or check", "pooled_rows of the image must equal the live layer's before the copy back")
rule(r"conversation/conversation_snapshot\.cpp$|decode/conversation_snapshot\.hpp$", None, None, "serialization", "snapshot image layout", "per-layer image: cells, pooled_rows, page_size; the pooled row array is the last pointer of the KV views")
rule(r"core/conversation_store\.cpp$", r"write_job", None, "snapshot", "write conversation blobs (RAM and file cache)", "pooled rows are written as blob kind 4 next to the K/V kinds")
rule(r"core/conversation_store\.cpp$", r"load", None, "restoration", "read conversation blobs", "row sizes and counts are validated against meta[5], meta[6] and the prefix before the rows are used")
rule(r"core/conversation_store\.cpp$|core/conversation_store\.hpp$|core/conversation_cache\.hpp$|model/adapter\.hpp$|serve/qfn_session\.hpp$", None, None, "serialization", "store or blob layout",
     "pooled rows are blob kind 4, row size idx_dim * 4 bytes, rows = prefix / row_cells + 1; meta[5] = pooled_rows, meta[6] = idx_dim; the file format version must change with the row type")
# lines whose enclosing function the column-0 heuristic cannot find (a using-declaration, and a struct member of the KV plan)
FUNCTION_OVERRIDES = {("src/models/qwen4exp/decode/layer.cpp", "using basalt::kernels::QsaIndexerBuffers"): "<using-declaration>",
                      ("src/models/qwen4exp/decode/layer.cpp", "int64_t pages = 0, slots = 0, pooled_rows = 0"): "KvPlan (struct)"}
class Unclassified(Exception):
    pass
def classify(rel: str, func: str, code: str):
    for pat, fpat, lpat, role, sub, note in R:
        if pat.search(rel) and (fpat is None or fpat.search(func)) and (lpat is None or lpat.search(code)):
            return role, sub, note
    return "unclassified", "", ""
def scan_tree(src: pathlib.Path) -> dict:
    sites, comments = [], {}
    files = files_of(src)
    for f in files:
        rel = f.relative_to(src).as_posix()
        lines = f.read_text(errors="replace").splitlines()
        in_block = False
        for i, line in enumerate(lines):
            raw = line
            if in_block:
                if "*/" in line:
                    in_block = False
                if SYM_RE.search(raw):
                    comments[rel] = comments.get(rel, 0) + 1
                continue
            if line.strip().startswith("/*") and "*/" not in line:
                in_block = True
                if SYM_RE.search(raw):
                    comments[rel] = comments.get(rel, 0) + 1
                continue
            if is_comment(line):
                if SYM_RE.search(raw):
                    comments[rel] = comments.get(rel, 0) + 1
                continue
            code = strip_comment(line)
            syms = sorted({m.group(1) for m in SYM_RE.finditer(code)})
            if not syms and "idx_key_dim" in code and re.search(r"conversation/|conversation_store|qfn_slots", rel):
                syms = ["idx_key_dim"]          # the row width in a size or key of the snapshot and store code (elsewhere it is only a weight shape)
            if not syms:
                continue
            hdr = f.suffix in (".hpp", ".h", ".cuh")
            func = enclosing(lines, i, hdr) if (not hdr or "/kernels/" in rel) else "<declaration>"
            for (ofile, otext), oname in FUNCTION_OVERRIDES.items():
                if rel == ofile and otext in code:
                    func = oname
            role, sub, note = classify(rel, func, code)
            sites.append({"file": rel, "line": i + 1, "function": func, "symbols": syms, "role": role, "subrole": sub, "note": note, "text": code.strip()[:160]})
    return {"files_scanned": len(files), "files_with_sites": len({s["file"] for s in sites}), "sites": sites, "comment_mentions": dict(sorted(comments.items()))}
def summarize(tree: dict) -> dict:
    roles: dict[str, int] = {}
    for s in tree["sites"]:
        roles[s["role"]] = roles.get(s["role"], 0) + 1
    by_file: dict[str, dict] = {}
    for s in tree["sites"]:
        d = by_file.setdefault(s["file"], {})
        d[s["role"]] = d.get(s["role"], 0) + 1
    return {"sites": len(tree["sites"]), "by_role": dict(sorted(roles.items())), "files": by_file, "unclassified": roles.get("unclassified", 0)}
# Layout facts, each with the line it was read at (checked against the source by the test when the tree is present).
LAYOUT_FACTS = [
    ("pooled row", "idx_dim = 128 float32 = 512 B per row; one row per idx_block = 4 cells (128 B per cell)", "src/models/qwen4exp/decode/layer.cpp", r"pooled_rows \* s\.idx_dim \* 4"),
    ("pooled rows", "max_cells / idx_block + 2 (the drafter's ring state keeps 2)", "src/models/qwen4exp/decode/layer.cpp", r"p\.pooled_rows = max_cells / s\.idx_block \+ 2"),
    ("tail", "(idx_block - 1) x idx_dim floats = 1,536 B per layer, raw keys of the block being filled", "src/models/qwen4exp/decode/layer.cpp", r"st\.idx_tail = c\.take<float>\(\(uint64_t\) \(s\.idx_block - 1\) \* s\.idx_dim\)"),
    ("dead", "idx_dim floats = 512 B per layer, the spare slot's key, constant for the sequence; the spare pooled row is a copy of it", "src/models/qwen4exp/decode/layer.cpp", r"st\.idx_dead = c\.take<float>"),
    ("block_pos", "one int32 per layer: the rotary position of the last completed block", "src/models/qwen4exp/decode/layer.cpp", r"st\.idx_block_pos = c\.take<int32_t>\(1\)"),
    ("paging", "with a VMM KV arena the pooled rows are an arena array (pages with the K/V); otherwise a plain array", "src/models/qwen4exp/decode/layer.cpp", r"st\.idx_pooled = \(float\*\) a->array\(n_own\)"),
    ("snapshot copy", "pooled rows r0 .. min(cell1 / idx_block + 2, rows of dst and src), then tail, dead, block_pos", "src/models/qwen4exp/decode/layer.cpp", r"cell1 / s\.idx_block \+ 2"),
    ("store blob", "kind 4 = pooled rows, row bytes = idx_dim * 4, rows = prefix / idx_block + 1; meta[5] = pooled_rows, meta[6] = idx_dim", "src/core/conversation_store.cpp",
     r"const int64_t meta\[7\] = \{kv\.format, kv\.cells, kv\.heads, kv\.head_dim, kv\.page_size, kv\.pooled_rows, kv\.idx_dim\}"),
    ("snapshot image", "per layer: cells, pooled_rows, page_size compared on restore; the image holds the pooled row array as the last pointer of the KV views", "src/models/qwen4exp/conversation/conversation_snapshot.cpp",
     r"image\.pooled_rows = l\.pooled_rows"),
]
def build(srcs: list[pathlib.Path]) -> dict:
    out = {"schema": 1, "scope": "indexer key cache of the Qwen4 QSA layers (10 of 40 layers); every code line using a listed symbol is a site",
           "symbols": list(SYMBOLS), "roles": ["writer", "reader", "snapshot", "restoration", "serialization", "allocation", "binding", "test"], "trees": {}}
    for s in srcs:
        tree = scan_tree(s)
        label = {"work/upstream/basalt": "bd262913 (engine UP)", "third_party/basalt": "53aa09a6 (engine A, pin)"}.get(s.as_posix().split(ROOT.as_posix() + "/")[-1], s.name)
        out["trees"][label] = {**tree, "summary": summarize(tree)}
    return out
BEGIN, END = "<!-- BEGIN GENERATED: hawkeye-checklist -->", "<!-- END GENERATED: hawkeye-checklist -->"
ROLE_ORDER = ["allocation", "writer", "binding", "reader", "snapshot", "restoration", "serialization"]
def touch_points(tree: dict) -> list[dict]:
    """Non-test sites grouped by (file, function, role): the places a storage-format change has to visit."""
    g: dict[tuple, dict] = {}
    for s in tree["sites"]:
        if s["role"] == "test":
            continue
        k = (s["role"], s["file"], s["function"])
        e = g.setdefault(k, {"role": s["role"], "file": s["file"], "function": s["function"], "subrole": s["subrole"], "lines": []})
        e["lines"].append(s["line"])
    return sorted(g.values(), key=lambda e: (ROLE_ORDER.index(e["role"]), e["file"], e["lines"][0]))
def render_checklist(doc: dict, label: str) -> str:
    tree = doc["trees"][label]
    tp = touch_points(tree)
    tests = sorted({s["file"] for s in tree["sites"] if s["role"] == "test"})
    out = [f"A storage-format change of the indexer keys must touch these {len(tp)} places ({sum(len(e['lines']) for e in tp)} code lines) in {label}, plus {len(tests)} test files.", ""]
    for role in ROLE_ORDER:
        rows = [e for e in tp if e["role"] == role]
        out += [f"**{role}** ({len(rows)})", "", "| done | file | function | lines | what |", "|---|---|---|---|---|"]
        for e in rows:
            ls = ", ".join(map(str, e["lines"][:6])) + (f" (+{len(e['lines']) - 6})" if len(e["lines"]) > 6 else "")
            out.append(f"| [ ] | `{e['file']}` | `{e['function']}` | {ls} | {e['subrole']} |")
        out.append("")
    out += ["**tests that encode the current layout**", ""] + [f"- [ ] `{t}`" for t in tests] + [""]
    return "\n".join(out)
def write_doc(doc: dict, path: pathlib.Path, label: str) -> None:
    text = path.read_text()
    i, j = text.index(BEGIN), text.index(END)
    path.write_text(text[:i + len(BEGIN)] + "\n" + render_checklist(doc, label) + text[j:])
def layout_fact_check(src: pathlib.Path) -> list[str]:
    bad = []
    for name, _, rel, pat in LAYOUT_FACTS:
        f = src / rel
        if not f.is_file() or not re.search(pat, f.read_text(errors="replace")):
            bad.append(f"{name}: pattern not found in {rel}")
    return bad
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", action="append", default=[])
    ap.add_argument("--out", required=True)
    ap.add_argument("--doc", help="rewrite the generated checklist block of this markdown file")
    ap.add_argument("--check", action="store_true", help="exit 1 when the committed file differs from a regeneration")
    a = ap.parse_args(argv)
    srcs = [pathlib.Path(s) if pathlib.Path(s).is_absolute() else ROOT / s for s in (a.src or ["work/upstream/basalt", "third_party/basalt"])]
    for s in srcs:
        if not s.is_dir():
            print(f"hawkeye_inventory: {s} is not a directory", file=sys.stderr)
            return 2
    doc = build(srcs)
    doc["layout_facts"] = [{"name": n, "fact": f, "file": p, "checked_pattern": pat} for n, f, p, pat in LAYOUT_FACTS]
    text = json.dumps(doc, indent=1, sort_keys=True) + "\n"
    out = pathlib.Path(a.out)
    if a.check:
        return 0 if out.exists() and out.read_text() == text else 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text)
    if a.doc:
        write_doc(doc, pathlib.Path(a.doc), next(iter(doc["trees"])))
    for label, t in doc["trees"].items():
        s = t["summary"]
        print(f"{label}: {s['sites']} sites in {t['files_with_sites']} of {t['files_scanned']} files; " + ", ".join(f"{k} {v}" for k, v in s["by_role"].items()) + f"; unclassified: {s['unclassified']}")
    return 1 if any(t["summary"]["unclassified"] for t in doc["trees"].values()) else 0
if __name__ == "__main__":
    sys.exit(main())
