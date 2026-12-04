#!/usr/bin/env python3
"""Function-level static comparison of two compiled engines (CUDA 13.3 control vs CUDA 13.5) from `cuobjdump` text.
Reads files only; never runs a CUDA program. tools/deploy/sass_audit.py is imported, not modified.

    sass_compare.py audit SASS_TXT RES_TXT OUT.json[.gz]      sass_audit.py figures plus per-function code size in bytes
    sass_compare.py compare CONTROL_AUDIT CANDIDATE_AUDIT --control-lelf F --candidate-lelf F --control-lptx F --candidate-lptx F
                    [--out-json J] [--out-md M]

Identity: the mangled symbol is demangled with c++filt (anonymous-namespace hashes disappear in the demangled form; when c++filt is
missing the hashes are stripped textually). The key is the full demangled name including template arguments and the signature (plus `@file.cu` for anonymous-namespace symbols), so
`dm_vram_kernel<23, 8>` of one toolchain matches the same instantiation of the other. Totals are reported next to, never instead of,
the per-function rows."""
from __future__ import annotations
import argparse
import gzip
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "deploy"))
import sass_audit  # noqa: E402

SPOTLIGHT = ("dm_peer_kernel", "dm_gu_kernel", "dm_vram_kernel", "dm_vram_tma_kernel", "native_q6_k_staged_kernel", "gdn_commit_layers_pipe_kernel",
             "hc_fused_kernel", "block_topk_reg_kernel", "kv_post_seg_kernel", "prefill::fp4")
FAMILIES = ("HMMA", "IMMA", "QMMA", "OMMA", "DMMA", "BMMA")
COUNT_FIELDS = ("LDL", "STL", "UTMALDG", "UTMASTG", "UTMAREDG", "LDGSTS", "LDGDEPBAR", "LDSM", "BAR", "CALL")
OMMA_FP4 = re.compile(r"^OMMA\.SF\.16864\.F32\.E2M1\.E2M1\.UE4M3(\.\w+)?$")
_ANON = re.compile(r"_GLOBAL__N__[0-9a-f]{8}_\d+_(.+?)_cu_[0-9a-f]{8}")
# library inline-namespace versions change with the CCCL release: `cub::_V_300304_SM_1200` (CCCL 3.3.4) vs `cub::_V_300500_SM_1200` (3.5.0)
_LIBVER = re.compile(r"_V_\d+_SM_(\d+)")
_ADDR = re.compile(r"^\s+/\*([0-9a-f]{4,})\*/")
_TOOLCHAIN_HASH = re.compile(r"\b[0-9a-f]{8}\b")


def strip_mangled(name: str) -> str:
    """Textual fallback: drop the per-translation-unit hashes of anonymous-namespace symbols."""
    return _LIBVER.sub(r"_V_x_SM_\1", _ANON.sub(r"_GLOBAL__N__\1_cu", name))


def demangle(names: list[str]) -> dict[str, str]:
    """Batch-demangle with c++filt; names it cannot demangle (or all, if it is missing) fall back to strip_mangled()."""
    out = {n: strip_mangled(n) for n in names}
    try:
        res = subprocess.run(["c++filt"], input="\n".join(names) + "\n", capture_output=True, text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return out
    lines = res.stdout.split("\n")
    if len(lines) >= len(names):
        for n, d in zip(names, lines):
            if d and d != n:
                out[n] = _LIBVER.sub(r"_V_x_SM_\1", d)
    return out


def identity(demangled: str) -> dict:
    """Split a demangled kernel name into namespace, kernel name and template arguments (return type and parameter list dropped)."""
    s = demangled.replace("(anonymous namespace)", "{anon}")
    if s.startswith("void "):
        s = s[5:]
    depth, cut = 0, len(s)
    for i, c in enumerate(s):
        if c == "<":
            depth += 1
        elif c == ">":
            depth -= 1
        elif c == "(" and depth == 0:
            cut = i
            break
    head, targs = s[:cut], ""
    if head.endswith(">"):
        depth = 0
        for i in range(len(head) - 1, -1, -1):
            depth += (head[i] == ">") - (head[i] == "<")
            if depth == 0:
                head, targs = head[:i], s[:cut][i + 1:-1]
                break
    ns, _, kernel = head.rpartition("::")
    return {"namespace": ns.replace("{anon}", "(anonymous namespace)"), "kernel": kernel, "template_args": targs}


def code_sizes(sass_path: str) -> dict[str, int]:
    """Bytes of code per function: address of the last instruction plus 16 (SM120 instructions are 16 bytes). First cubin occurrence wins."""
    sizes: dict[str, int] = {}
    cur, last = None, 0
    for line in open(sass_path, errors="replace"):
        m = sass_audit.FUNC.match(line)
        if m:
            if cur is not None:
                sizes[cur] = last + 16
            name = m.group(1)
            cur, last = (None, 0) if name in sizes else (name, 0)
            continue
        if cur is None:
            continue
        a = _ADDR.match(line)
        if a:
            last = int(a.group(1), 16)
    if cur is not None:
        sizes[cur] = last + 16
    return sizes


def build_audit(sass_path: str, res_path: str) -> dict:
    funcs, res, sizes = sass_audit.parse_sass(sass_path), sass_audit.parse_res(res_path), code_sizes(sass_path)
    doc = {"functions": {}}
    for name, d in funcs.items():
        doc["functions"][name] = {"counts": dict(d["counts"]), "mma": dict(d["mma"]), "ninstr": d["ninstr"], "size": sizes.get(name, -1),
                                  **res.get(name, {"reg": -1, "stack": -1, "shared": -1, "local": -1})}
    return doc


def load_audit(path: str) -> dict:
    op = gzip.open if path.endswith(".gz") else open
    with op(path, "rt") as f:
        return json.load(f)["functions"]


def family_counts(entry: dict) -> dict:
    fam: Counter = Counter()
    for op, n in entry.get("mma", {}).items():
        base = op.split(".")[0]
        if base in FAMILIES:
            fam[base] += n
    return dict(fam)


def keyed(audit: dict) -> tuple[dict, dict]:
    """-> ({identity key: entry}, {identity key: mangled}); a key collision keeps the first entry and is counted by the caller."""
    dm = demangle(list(audit))
    out, mangled, dup = {}, {}, Counter()
    for name, v in audit.items():
        k = dm[name]
        tu = _ANON.search(name)
        if tu:                       # same anonymous-namespace name in different source files stays distinct
            k = f"{k} @{tu.group(1)}.cu"
        if k in out:
            dup[k] += 1
            continue
        out[k] = v
        mangled[k] = name
    return out, mangled


def _row(a: dict, b: dict) -> dict:
    fa, fb = family_counts(a), family_counts(b)
    ca, cb = a.get("counts", {}), b.get("counts", {})
    row = {"reg": [a.get("reg"), b.get("reg")], "stack": [a.get("stack"), b.get("stack")], "local": [a.get("local"), b.get("local")],
           "shared": [a.get("shared"), b.get("shared")], "ninstr": [a.get("ninstr"), b.get("ninstr")], "size": [a.get("size"), b.get("size")],
           "mma_families": [fa, fb], "mma_ops": [a.get("mma", {}), b.get("mma", {})]}
    for f in COUNT_FIELDS:
        row[f] = [ca.get(f, 0), cb.get(f, 0)]
    return row


def flags(row: dict) -> list[str]:
    out = []
    if (row["reg"][0] or 0) < (row["reg"][1] or 0):
        out.append("reg_increase")
    if (row["reg"][0] or 0) > (row["reg"][1] or 0):
        out.append("reg_decrease")
    if (row["stack"][0] == 0 and (row["stack"][1] or 0) > 0) or (row["local"][0] == 0 and (row["local"][1] or 0) > 0):
        out.append("new_spill")
    if row["stack"][1] != row["stack"][0] or row["local"][1] != row["local"][0]:
        out.append("stack_or_local_changed")
    if row["shared"][0] != row["shared"][1]:
        out.append("shared_changed")
    if row["mma_families"][0] != row["mma_families"][1]:
        out.append("mma_family_count_changed")
    if row["mma_ops"][0] != row["mma_ops"][1]:
        out.append("mma_instruction_mix_changed")
    if row["LDL"][0] != row["LDL"][1] or row["STL"][0] != row["STL"][1]:
        out.append("local_mem_instr_changed")
    if any(row[f][0] != row[f][1] for f in ("UTMALDG", "UTMASTG", "UTMAREDG")):
        out.append("tma_changed")
    if row["LDGSTS"][0] != row["LDGSTS"][1]:
        out.append("async_copy_changed")
    if row["ninstr"][0] != row["ninstr"][1]:
        out.append("ninstr_changed")
    if row["size"][0] != row["size"][1]:
        out.append("size_changed")
    return out


def compare(control: dict, candidate: dict, dm_control: dict | None = None) -> dict:
    """Compare two audits (mangled name -> entry). `dm_control` is unused; kept out of the signature of callers."""
    ca, _ = keyed(control)
    cb, _ = keyed(candidate)
    missing = sorted(set(ca) - set(cb))
    added = sorted(set(cb) - set(ca))
    rows, flagged = {}, Counter()
    for k in sorted(set(ca) & set(cb)):
        r = _row(ca[k], cb[k])
        r["flags"] = flags(r)
        rows[k] = r
        for f in r["flags"]:
            flagged[f] += 1
    return {"control_functions": len(ca), "candidate_functions": len(cb), "common": len(rows), "missing_in_candidate": missing,
            "added_in_candidate": added, "rows": rows, "flag_counts": dict(flagged)}


def totals(audit: dict) -> dict:
    t: Counter = Counter()
    for v in audit.values():
        t["functions"] += 1
        t["ninstr"] += v.get("ninstr", 0)
        t["size"] += max(v.get("size", 0), 0)
        for f, n in family_counts(v).items():
            t[f"mma_{f}"] += n
        for f in COUNT_FIELDS:
            t[f] += v.get("counts", {}).get(f, 0)
        if v.get("local", 0) > 0 or v.get("stack", 0) > 0:
            t["functions_with_stack_or_local"] += 1
        if any(OMMA_FP4.match(op) for op in v.get("mma", {})):
            t["functions_with_native_e2m1_omma"] += 1
    return dict(t)


def spotlight(cmp: dict, patterns=SPOTLIGHT) -> dict:
    out = {}
    for pat in patterns:
        keys = [k for k in cmp["rows"] if pat in k]
        miss = [k for k in cmp["missing_in_candidate"] if pat in k]
        add = [k for k in cmp["added_in_candidate"] if pat in k]
        ent = {"instances_common": len(keys), "missing_in_candidate": miss, "added_in_candidate": add}
        if not keys and not miss:
            ent["absent_reason"] = "no function with this name exists in the control binary either" if not add else "only in candidate"
        fl: Counter = Counter()
        for k in keys:
            fl.update(cmp["rows"][k]["flags"])
        ent["flag_counts"] = dict(fl)
        if keys:
            rr = [cmp["rows"][k] for k in keys]
            ent["reg_control_max"] = max(r["reg"][0] for r in rr)
            ent["reg_candidate_max"] = max(r["reg"][1] for r in rr)
            ent["max_reg_delta"] = max(r["reg"][1] - r["reg"][0] for r in rr)
            ent["local_candidate_max"] = max(r["local"][1] for r in rr)
            ent["stack_candidate_max"] = max(r["stack"][1] for r in rr)
            ent["shared_changed"] = sum(1 for r in rr if r["shared"][0] != r["shared"][1])
            ent["size_control_total"] = sum(r["size"][0] for r in rr)
            ent["size_candidate_total"] = sum(r["size"][1] for r in rr)
            ent["ninstr_control_total"] = sum(r["ninstr"][0] for r in rr)
            ent["ninstr_candidate_total"] = sum(r["ninstr"][1] for r in rr)
            ent["mma_families_control"] = dict(sum((Counter(r["mma_families"][0]) for r in rr), Counter()))
            ent["mma_families_candidate"] = dict(sum((Counter(r["mma_families"][1]) for r in rr), Counter()))
            ent["tma_control"] = sum(r[f][0] for r in rr for f in ("UTMALDG", "UTMASTG", "UTMAREDG"))
            ent["tma_candidate"] = sum(r[f][1] for r in rr for f in ("UTMALDG", "UTMASTG", "UTMAREDG"))
            ent["ldgsts_control"] = sum(r["LDGSTS"][0] for r in rr)
            ent["ldgsts_candidate"] = sum(r["LDGSTS"][1] for r in rr)
            worst = max(keys, key=lambda k: cmp["rows"][k]["reg"][1] - cmp["rows"][k]["reg"][0])
            ent["worst_reg_instance"] = {"key": worst, "reg": cmp["rows"][worst]["reg"]}
        out[pat] = ent
    return out


def parse_arch_lists(lelf_path: str, lptx_path: str) -> dict:
    elf_arch, ptx_arch = Counter(), Counter()
    for line in open(lelf_path, errors="replace"):
        m = re.search(r"\.(sm_\d+[a-z]?)\.cubin", line)
        if m:
            elf_arch[m.group(1)] += 1
    for line in open(lptx_path, errors="replace"):
        m = re.search(r"\.(sm_\d+[a-z]?)\.ptx", line)
        if m:
            ptx_arch[m.group(1)] += 1
    return {"cubins": sum(elf_arch.values()), "cubin_arch": dict(elf_arch), "ptx_files": sum(ptx_arch.values()), "ptx_arch": dict(ptx_arch)}


def render_md(doc: dict) -> str:
    c = doc["compare"]
    L = ["# CUDA 13.3 control vs CUDA 13.5 static function comparison", "",
         f"Control: `{doc['control']['sha256']}` ({doc['control']['store_path']})  ",
         f"Candidate: `{doc['candidate']['sha256']}` ({doc['candidate']['store_path']})  ",
         "Static only: `cuobjdump -lelf/-lptx/-sass/-res-usage`. No CUDA program was run. Functions are matched by demangled name "
         "including template arguments; aggregate totals are context only.", "",
         "## Embedded cubins and PTX", "", "| | cubins | cubin archs | PTX files | PTX archs | sm_120a OMMA functions |", "|---|---|---|---|---|---|"]
    for w in ("control", "candidate"):
        a = doc["arch"][w]
        L.append(f"| {w} | {a['cubins']} | {a['cubin_arch']} | {a['ptx_files']} | {a['ptx_arch']} | {doc['totals'][w].get('functions_with_native_e2m1_omma', 0)} |")
    L += ["", "`cuobjdump` labels the architecture `sm_120` for both; OMMA with E2M1 operands only assembles for sm_120a, so its presence is the "
          "evidence that the sm_120a native FP4 target was used.", "", "## Totals (context, not a per-function comparison)", "",
          "| metric | control | candidate |", "|---|---|---|"]
    keys = sorted(set(doc["totals"]["control"]) | set(doc["totals"]["candidate"]))
    for k in keys:
        L.append(f"| {k} | {doc['totals']['control'].get(k, 0)} | {doc['totals']['candidate'].get(k, 0)} |")
    L += ["", "## Function matching", "",
          f"Control functions {c['control_functions']}, candidate {c['candidate_functions']}, matched {c['common']}, "
          f"missing in candidate {len(c['missing_in_candidate'])}, added in candidate {len(c['added_in_candidate'])}.", "",
          "Flag counts over matched functions: " + (", ".join(f"{k}={v}" for k, v in sorted(c["flag_counts"].items())) or "none"), "",
          "## Spotlight kernels", "",
          "| kernel | matched | missing | added | reg ctl max | reg cand max | max reg delta | cand local max | cand stack max | size ctl | size cand | flags |",
          "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for pat, e in doc["spotlight"].items():
        if e["instances_common"]:
            L.append(f"| {pat} | {e['instances_common']} | {len(e['missing_in_candidate'])} | {len(e['added_in_candidate'])} | {e['reg_control_max']} | "
                     f"{e['reg_candidate_max']} | {e['max_reg_delta']} | {e['local_candidate_max']} | {e['stack_candidate_max']} | "
                     f"{e['size_control_total']} | {e['size_candidate_total']} | {e['flag_counts'] or 'none'} |")
        else:
            L.append(f"| {pat} | 0 | {len(e['missing_in_candidate'])} | {len(e['added_in_candidate'])} | | | | | | | | {e.get('absent_reason', '')} |")
    L += ["", "## Matrix and async-copy detail for the spotlight kernels", "", "| kernel | MMA families ctl | MMA families cand | TMA ctl/cand | LDGSTS ctl/cand |", "|---|---|---|---|---|"]
    for pat, e in doc["spotlight"].items():
        if e["instances_common"]:
            L.append(f"| {pat} | {e['mma_families_control']} | {e['mma_families_candidate']} | {e['tma_control']}/{e['tma_candidate']} | {e['ldgsts_control']}/{e['ldgsts_candidate']} |")
    L += ["", "## Missing and added functions", ""]
    for title, key in (("Missing in the 13.5 binary", "missing_in_candidate"), ("Added in the 13.5 binary", "added_in_candidate")):
        names = c[key]
        L.append(f"{title}: {len(names)}" + ("" if not names else ""))
        for n in names[:40]:
            L.append(f"* `{n}`")
        if len(names) > 40:
            L.append(f"* ... {len(names) - 40} more in sass-compare.json")
        L.append("")
    reg = doc["regressions"]
    sp = reg["new_spills"]
    L += ["## Regressions (any matched function)", "",
          f"* register increases: {reg['reg_increase_count']} (largest +{reg['reg_increase_max']})",
          f"* new stack or local memory where the control had none: {reg['new_spill_count']}",
          f"* functions changed in code size: {reg['size_changed_count']}", ""]
    L.append(f"* functions at the 255-register cap: control {reg['at_reg_cap'][0]}, candidate {reg['at_reg_cap'][1]}")
    L += ["", "Largest register increases (control -> candidate):", ""]
    for r in reg["worst_reg_increases"]:
        L.append(f"* `{r['key'][:150]}` reg {r['reg'][0]} -> {r['reg'][1]}, local {r['local']}, stack {r['stack']}")
    L += ["", "Functions with new stack or local memory (control had none), largest first:", ""]
    for r in sp[:20]:
        L.append(f"* `{r['key'][:150]}` stack {r['stack']}, local {r['local']}, reg {r['reg']}")
    if len(sp) > 20:
        L.append(f"* ... {len(sp) - 20} more in sass-compare.json")
    L.append("")
    return "\n".join(L)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("audit")
    a.add_argument("sass")
    a.add_argument("res")
    a.add_argument("out")
    c = sub.add_parser("compare")
    c.add_argument("control")
    c.add_argument("candidate")
    for n in ("control-lelf", "candidate-lelf", "control-lptx", "candidate-lptx"):
        c.add_argument("--" + n, required=True)
    c.add_argument("--control-store", default="")
    c.add_argument("--candidate-store", default="")
    c.add_argument("--control-sha256", default="")
    c.add_argument("--candidate-sha256", default="")
    c.add_argument("--out-json")
    c.add_argument("--out-md")
    ns = ap.parse_args(argv)
    if ns.cmd == "audit":
        doc = build_audit(ns.sass, ns.res)
        op = gzip.open if ns.out.endswith(".gz") else open
        with op(ns.out, "wt") as f:
            json.dump(doc, f)
        print(f"{len(doc['functions'])} functions")
        return 0
    ctl, cand = load_audit(ns.control), load_audit(ns.candidate)
    cmp = compare(ctl, cand)
    rows = cmp["rows"]
    inc = sorted((k for k, r in rows.items() if "reg_increase" in r["flags"]), key=lambda k: rows[k]["reg"][0] - rows[k]["reg"][1])
    doc = {"control": {"sha256": ns.control_sha256, "store_path": ns.control_store}, "candidate": {"sha256": ns.candidate_sha256, "store_path": ns.candidate_store},
           "arch": {"control": parse_arch_lists(ns.control_lelf, ns.control_lptx), "candidate": parse_arch_lists(ns.candidate_lelf, ns.candidate_lptx)},
           "totals": {"control": totals(ctl), "candidate": totals(cand)},
           "spotlight": spotlight(cmp),
           "regressions": {"reg_increase_count": len(inc), "reg_increase_max": max((rows[k]["reg"][1] - rows[k]["reg"][0] for k in inc), default=0),
                           "new_spill_count": cmp["flag_counts"].get("new_spill", 0), "size_changed_count": cmp["flag_counts"].get("size_changed", 0),
                           "at_reg_cap": [sum(1 for r in rows.values() if r["reg"][0] == 255), sum(1 for r in rows.values() if r["reg"][1] == 255)],
                           "new_spills": [{"key": k, "reg": r["reg"], "stack": r["stack"], "local": r["local"]} for k, r in sorted(
                               ((k, r) for k, r in rows.items() if "new_spill" in r["flags"]), key=lambda kr: -(kr[1]["stack"][1] + kr[1]["local"][1]))],
                           "worst_reg_increases": [{"key": k, "reg": rows[k]["reg"], "local": rows[k]["local"], "stack": rows[k]["stack"]} for k in inc[:15]]},
           "compare": {**{k: v for k, v in cmp.items() if k != "rows"},
                       "changed_rows": {k: r for k, r in rows.items() if r["flags"] and any(p in k for p in SPOTLIGHT) or "reg_increase" in r["flags"] or "new_spill" in r["flags"]}}}
    if ns.out_json:
        json.dump(doc, open(ns.out_json, "w"), indent=1, sort_keys=True)
    md = render_md(doc)
    if ns.out_md:
        open(ns.out_md, "w").write(md)
    print(md[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
