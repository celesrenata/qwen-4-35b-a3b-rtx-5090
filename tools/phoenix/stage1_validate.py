#!/usr/bin/env python3
"""PHOENIX Stage 1 evidence validators (CPU only; reads the files a cell produced, runs nothing). A successful engine exit is not a qualification: the verdict of every cell is written here.
  stage1_validate.py gate --run-root R --plan-id P --layer L --cells A,B,... --engine-root ROOT --engine-sha256 SHA
  stage1_validate.py <kind> --run-root R --plan-id P --cell ID --engine-root ROOT --engine-sha256 SHA      kind: load cut ids forced regress mtp overlap grade perf observe identity
  stage1_validate.py precondition --run-root R --plan-id P --window N [--prior-run-root R ...] [--require-cells A,B] [--gpu-mib-max 31583] [--min-free-mib 1024]
Writes <run root>/gates/<cell>.verdict.json (schema phoenix-stage1-verdict-v1: cell, plan id, run root, threshold and its numbers, measured values, verdict pass|recorded|fail, problems,
evidence sha256s). Exit 0 pass/recorded, 1 fail, 5 refused (precondition: the plan must not start), 2 usage.
Thresholds are read from results/phoenix/ignition/stage1-plan.json, never retyped. Evidence paths derive from runtime_context.RuntimeContext (run root, plan id, cell id): evidence of
another cell or another plan is refused. Parsers are the repository's own: divergence.parse_stdout, logits_compare, task_eval.grade, spec_counters, vram_measure, kv_measure,
dflash2_repr_check, server_regress.compare."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys
HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "tools" / "wildfire"))
import agreement_parse as ap_  # noqa: E402
import dflash2_repr_check as rc  # noqa: E402
import divergence  # noqa: E402
import kv_measure  # noqa: E402
import logits_compare as lc  # noqa: E402
import runtime_context as rctx  # noqa: E402
import spec_counters  # noqa: E402
import stage1_cells as sc  # noqa: E402
import stage1_drive as drive  # noqa: E402
import task_eval  # noqa: E402
import vram_measure  # noqa: E402
SCHEMA = "phoenix-stage1-verdict-v1"
KINDS = ("load", "cut", "ids", "forced", "regress", "mtp", "overlap", "grade", "perf", "observe", "diag")
OK_VERDICTS = ("pass", "recorded")
class Evidence(Exception):
    """Evidence that is missing, malformed or of another cell: the cell fails with this reason."""
def sha256_file(p) -> str:
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def thresholds() -> dict:
    return sc.load_plan()["thresholds"]
def read_text(p) -> str:
    try:
        return pathlib.Path(p).read_text(errors="replace")
    except OSError as e:
        raise Evidence(f"missing evidence file {p}: {e.strerror}")
def read_json(p):
    t = read_text(p)
    try:
        return json.loads(t)
    except ValueError as e:
        raise Evidence(f"malformed JSON {p}: {e}")
def plan_cell(cid: str) -> dict:
    return sc.plan_cells()[cid]
def flag_value(flags: list[str], name: str) -> str | None:
    return flags[flags.index(name) + 1] if name in flags and flags.index(name) + 1 < len(flags) else None
class Ctx:
    """One cell's evidence: every path derives from (run root, plan id, cell id)."""
    def __init__(self, run_root: str, plan_id: str, cell: str):
        self.rt = rctx.from_ids(run_root, plan_id, cell)
        self.cell, self.run_root, self.plan_id = cell, str(run_root), plan_id
        self.evidence: dict[str, str] = {}
    def path(self, *parts: str) -> str:
        name = "/".join(parts)
        if not name or name.startswith("/") or ".." in name.split("/"):
            raise rctx.ContextError(f"evidence name {name!r} leaves the cell directory")
        p = self.rt.cell_file(self.cell, name)
        self.rt.verify_same_cell(p)
        return p
    def hashed(self, p: str) -> str:
        self.rt.verify_same_cell(p)
        try:
            self.evidence[os.path.relpath(p, self.run_root)] = sha256_file(p)
        except OSError as e:
            raise Evidence(f"missing evidence file {p}: {e.strerror}")
        return p
# ---------------------------------------------------------------- the identity block shared by every kind
def gpu_rows(path: str) -> list[dict]:
    rows = []
    for ln in read_text(path).splitlines():
        if ln.strip():
            try:
                r = json.loads(ln)
            except ValueError:
                raise Evidence(f"malformed gpu sample line in {path}")
            if not all(isinstance(r.get(k), (int, float)) for k in ("used_mib", "total_mib")):
                raise Evidence(f"gpu sample without used_mib/total_mib in {path}")
            rows.append(r)
    if not rows:
        raise Evidence(f"no gpu samples in {path}")
    return rows
def expected_flags(cid: str, variant_ops: str = "") -> list[str]:
    """The cell's engine flags after the binary and its --model/--tokens-file/--diag-logits bindings, from the frozen cell definition."""
    argv = sc.cell(cid)["argv"]
    if cid in sc.GENERATE:
        flags = argv[4:]
    else:
        flags = argv[argv.index("serve") + 2:]
    return drive.apply_ops(flags, variant_ops)
def _strip(flags: list[str]) -> list[str]:
    out, i = [], 0
    while i < len(flags):
        if flags[i] in ("--diag-logits", "--tokens-file"):
            i += 2
            continue
        out.append(flags[i])
        i += 1
    return out
def identity(c: Ctx, args, problems: list[str], measured: dict) -> dict | None:
    """Common evidence of every launching cell: harness files, engine identity, effective argv, memory limits. Returns runs.json (generate / serve-regress) or None."""
    spec = sc.SPEC[c.cell]
    try:
        for p in (c.rt.step_stdout, c.rt.step_stderr):
            c.hashed(p)
        rows = gpu_rows(c.hashed(c.rt.gpu_jsonl))
    except Evidence as e:
        problems.append(str(e))
        rows = []
    except rctx.ContextError as e:
        problems.append(str(e))
        rows = []
    if rows:
        peak = max(r["used_mib"] for r in rows)
        free = min(r["total_mib"] - r["used_mib"] for r in rows)
        measured.update(gpu_samples=len(rows), gpu_first_used_mib=rows[0]["used_mib"], gpu_peak_used_mib=peak, gpu_min_free_mib=free, gpu_total_mib=rows[0]["total_mib"])
        if peak > sc.GPU_MIB_MAX:
            problems.append(f"peak whole-device usage {peak:.0f} MiB exceeds {sc.GPU_MIB_MAX} MiB")
        if free < sc.MIN_FREE_MIB:
            problems.append(f"minimum free VRAM {free:.0f} MiB is below {sc.MIN_FREE_MIB} MiB")
        if rows[0]["used_mib"] > sc.PRE_LOAD_USED_MAX_MIB:
            problems.append(f"GPU used {rows[0]['used_mib']:.0f} MiB before load exceeds {sc.PRE_LOAD_USED_MAX_MIB} MiB (SR3)")
    engine_bin = str(pathlib.Path(args.engine_root) / "bin" / "basalt")
    try:
        sha = sha256_file(engine_bin)
    except OSError as e:
        sha = None
        problems.append(f"engine binary {engine_bin} unreadable: {e.strerror}")
    measured["engine_sha256"] = sha
    if sha is not None and sha != args.engine_sha256:
        problems.append(f"engine sha256 {sha[:8]} is not the frozen {args.engine_sha256[:8]}")
    if spec.get("serve") == "bench-pair":
        return bench_pair_runs(c, problems, measured)
    if spec.get("serve") == "bench":
        return None
    if spec["kind"] in ("load", "cut", "ids", "forced", "mtp", "overlap"):
        return generate_runs(c, problems, measured)
    if spec["kind"] == "regress":
        return regress_runs(c, problems, measured)
    return None
def generate_runs(c: Ctx, problems: list[str], measured: dict) -> dict | None:
    spec, pc = sc.SPEC[c.cell], plan_cell(c.cell)
    try:
        doc = read_json(c.hashed(c.path("runs.json")))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return None
    if doc.get("schema") != "phoenix-stage1-runs-v1" or doc.get("mode") != "generate" or not isinstance(doc.get("runs"), list):
        problems.append("runs.json is not a phoenix-stage1 generate record")
        return None
    if doc.get("cell") != c.cell:
        problems.append(f"runs.json belongs to cell {doc.get('cell')!r}, not {c.cell!r}")
        return None
    variants = {"base": ""} | {v.split(":", 1)[0]: v.split(":", 1)[1] for v in spec.get("variants", [])}
    ids_files = sorted(p.name for p in (ROOT / spec["ids_dir"]).glob("*.txt")) if "ids_dir" in spec else [pathlib.Path(sc.ids_path(spec["ids"])).name]
    want = {(f, v, k) for f in ids_files for v in variants for k in range(1, spec["runs"] + 1)}
    got = {(r.get("ids"), r.get("variant"), r.get("run")) for r in doc["runs"]}
    if got != want:
        problems.append(f"runs.json holds {len(got)} runs, the cell requires {len(want)}: missing {sorted(want - got)[:3]}, unexpected {sorted(got - want)[:3]}")
    pack_name = pathlib.Path(sc.load_plan()["packs"][pc["pack"]]["path"]).name
    for r in doc["runs"]:
        name = r.get("stem", "?")
        if r.get("returncode") != 0:
            problems.append(f"{name}: engine exit {r.get('returncode')}")
        argv = r.get("argv") or []
        if not argv or "--model" not in argv or pathlib.Path(argv[argv.index("--model") + 1]).name != pack_name:
            problems.append(f"{name}: effective argv does not name pack {pack_name}")
        flags = _strip(argv[argv.index("--model") + 4:]) if "--model" in argv and len(argv) > argv.index("--model") + 4 else []
        if ("--diag-logits" in argv) != ("--diag-logits" in sc.cell(c.cell)["argv"]):
            problems.append(f"{name}: --diag-logits presence differs from the frozen argv")
        if flags != _strip(expected_flags(c.cell, variants.get(r.get("variant"), ""))):
            problems.append(f"{name}: effective flags {flags} differ from the frozen flags")
        for k in ("stdout", "stderr"):
            try:
                p = c.hashed(c.path(r[k]))
                if sha256_file(p) != r.get(f"{k}_sha256"):
                    problems.append(f"{name}: {k} differs from its recorded sha256")
            except (Evidence, KeyError, rctx.ContextError) as e:
                problems.append(f"{name}: {k} evidence: {e}")
        if r.get("logits") and not (c.cell in sc.BLOCKED_GATES and not os.path.isfile(c.path(r["logits"]))):   # blocked S1-06: the engine wrote no file (defect)
            try:
                c.hashed(c.path(r["logits"]))
            except (rctx.ContextError, OSError) as e:
                problems.append(f"{name}: logits file: {e}")
    measured["runs"] = len(doc["runs"])
    return doc
def bench_pair_runs(c: Ctx, problems: list[str], measured: dict) -> dict | None:
    try:
        doc = read_json(c.hashed(c.path("runs.json")))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return None
    if doc.get("schema") != "phoenix-stage1-runs-v1" or doc.get("mode") != "serve-bench" or doc.get("cell") != c.cell:
        problems.append(f"runs.json is not the serve-bench record of cell {c.cell!r} (cell {doc.get('cell')!r})")
        return None
    want = ["base"] + [v.split(":", 1)[0] for v in sc.SPEC[c.cell].get("variants", [])]
    for name in want:
        cmd = (doc.get("commands") or {}).get(name)
        if not cmd or cmd.get("returncode") != 0:
            problems.append(f"serve arm {name}: {'not run' if not cmd else 'exit ' + str(cmd.get('returncode'))}")
    return doc
def regress_runs(c: Ctx, problems: list[str], measured: dict) -> dict | None:
    try:
        doc = read_json(c.hashed(c.path("runs.json")))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return None
    if doc.get("schema") != "phoenix-stage1-runs-v1" or doc.get("mode") != "serve-regress" or doc.get("cell") != c.cell:
        problems.append(f"runs.json is not the serve-regress record of cell {c.cell!r} (cell {doc.get('cell')!r})")
        return None
    for name in ("reference", "run"):
        cmd = (doc.get("commands") or {}).get(name)
        if not cmd or cmd.get("returncode") != 0:
            problems.append(f"server_regress {name}: {'not run' if not cmd else 'exit ' + str(cmd.get('returncode'))}")
    return doc
def prompt_completion(stdout_text: str, n_ids: int, max_new: int | None, eos: set[int], name: str, problems: list[str]) -> dict:
    r = divergence.parse_stdout(stdout_text)
    pi, oi = r.get("prompt_ids"), r.get("output_ids")
    if pi is None or oi is None:
        problems.append(f"{name}: stdout has no `prompt :` / `output :` lines")
        return r
    if len(pi) != n_ids:
        problems.append(f"{name}: engine reports {len(pi)} prompt ids, the ids file has {n_ids}")
    if not oi:
        problems.append(f"{name}: no generated ids")
    elif max_new is not None and (len(oi) > max_new or (len(oi) < max_new and oi[-1] not in eos)):
        problems.append(f"{name}: {len(oi)} completion ids for --max-new {max_new} without an EOS end")
    return r
def runs_by(doc: dict) -> dict[tuple[str, str, int], dict]:
    return {(r["ids"], r["variant"], r["run"]): r for r in doc["runs"]}
def stdout_of(c: Ctx, r: dict) -> str:
    return read_text(c.path(r["stdout"]))
def stderr_of(c: Ctx, r: dict) -> str:
    return read_text(c.path(r["stderr"]))
def eos_of(c: Ctx) -> set[int]:
    v = flag_value(plan_cell(c.cell)["flags"], "--eos-ids")
    return {int(x) for x in v.split(",")} if v else set()
def max_new_of(c: Ctx) -> int | None:
    v = flag_value(sc.cell(c.cell)["argv"], "--max-new")
    return int(v) if v else None
# ---------------------------------------------------------------- kinds
def serve_repr(c: Ctx, stdout_path: str, home_dir: str, measured: dict, problems: list[str], key: str) -> None:
    """dflash2_repr_check.serve_check over the engine log the server named on its stdout, which must lie in this cell's own HOME, and the consumed proposals."""
    stdout_text = read_text(c.hashed(stdout_path))
    named = rc.ENGINE_LOG_RE.findall(stdout_text)
    log = named[0] if len(set(named)) == 1 else None
    if log is None or not log.startswith(home_dir + "/.cache/basalt/") or not log.endswith("/engine.log"):
        problems.append(f"{key}: the engine log named on the server stdout ({named[:1]}) is not under this cell's HOME {home_dir}")
        return
    log_text = read_text(log)
    prop = read_text(c.hashed(c.path("proposals.jsonl")))
    blocked = c.cell in sc.BLOCKED_PROPOSAL_EVIDENCE
    # blocked proposal half: min_windows 0 keeps the representation half (and malformed proposal lines) gating; the window count is recorded only
    verdict, why, facts = rc.serve_check(stdout_text, {log: log_text}, c.spec_repr, None, prop, min_windows=0 if blocked else rc.MIN_WINDOWS)
    measured[key] = {"repr_verdict": verdict, "proposals": facts.get("proposals"), "load_lines": facts.get("load_lines")}
    if blocked:
        measured[key]["proposal_evidence"] = {"status": "blocked", "reason": sc.BLOCKED_PROPOSAL_EVIDENCE[c.cell]}
        dl = c.path(f"{c.cell}.draft.log")
        if os.path.isfile(dl):              # diagnostic only: per-window accept counts from the server's --draft-log; never a pass criterion
            d = spec_counters.parse_draft_log(read_text(c.hashed(dl)))
            measured[key]["draft_log_diagnostic"] = {"qualifies": False, "windows": d["windows"], "drafter": d["drafter"], "lookup": d["lookup"], "width_hist": d["width_hist"]}
    if verdict != "pass":
        problems.append(f"{key}: serve-check {verdict}: {why[:2]}")
def bench_counts(path: str, items: str, arm: str, problems: list[str], key: str) -> list[dict]:
    b = read_json(path)
    recs = b.get("requests")
    if not isinstance(recs, list) or not recs:
        problems.append(f"{key}: bench.json holds no requests")
        return []
    if b.get("arm") != arm:
        problems.append(f"{key}: bench.json arm {b.get('arm')!r} is not {arm!r}")
    if sorted(r.get("id") for r in recs) != sorted(items.split(",")):
        problems.append(f"{key}: bench.json requests {[r.get('id') for r in recs]} differ from the cell's items {items}")
    for r in recs:
        if not r.get("counts_valid"):
            problems.append(f"{key}: {r.get('id')}: prompt/completion counts invalid ({r.get('prompt_tokens')}, {r.get('completion_tokens')}, error {r.get('error')})")
    return recs
def check_load_serve(c: Ctx, measured: dict, problems: list[str]) -> str:
    spec = sc.SPEC[c.cell]
    c.spec_repr = spec["repr"]
    recs = bench_counts(c.hashed(c.rt.bench_json), spec["items"], c.cell.lower(), problems, "bench")
    measured["bench"] = [{k: r.get(k) for k in ("id", "prompt_tokens", "completion_tokens", "finish_reason")} for r in recs]
    serve_repr(c, c.rt.server_stdout, c.path("home"), measured, problems, "repr")
    return "pass"
def check_mtp_serve(c: Ctx, doc: dict, measured: dict, problems: list[str]) -> str:
    spec = sc.SPEC[c.cell]
    c.spec_repr = spec["repr"]
    base = bench_counts(c.hashed(c.rt.bench_json), spec["items"], c.cell.lower(), problems, "base")
    for v in [x.split(":", 1)[0] for x in spec["variants"]]:
        other = bench_counts(c.hashed(c.path(v, "bench.json")), spec["items"], f"{c.cell.lower()}-{v}", problems, v)
        by = {r["id"]: r for r in base}
        for r in other:
            b = by.get(r["id"])
            same = b is not None and b.get("completion_text") == r.get("completion_text") and b.get("completion_tokens") == r.get("completion_tokens")
            measured[f"{r['id']}:{v}"] = {"identical": same, "completion_tokens": [None if b is None else b.get("completion_tokens"), r.get("completion_tokens")]}
            if not same:
                problems.append(f"{r['id']}: base and {v} arms differ (mtp_exact)")
    serve_repr(c, c.rt.server_stdout, c.path("home"), measured, problems, "repr")
    if c.cell in sc.BLOCKED_GATES:
        return "recorded"                    # text and counts agree and the drafter ran; token identity (the threshold) is not shown: no qualification is claimed
    return "pass"
def check_load(c: Ctx, doc: dict, measured: dict, problems: list[str]) -> str:
    spec = sc.SPEC[c.cell]
    if spec.get("serve"):
        return check_load_serve(c, measured, problems)
    for r in doc["runs"]:
        out, err = stdout_of(c, r), stderr_of(c, r)
        pc = prompt_completion(out, r["n_ids"], max_new_of(c), eos_of(c), r["stem"], problems)
        alloc = kv_measure.parse_alloc_log(err)
        measured[r["stem"]] = {"prompt_tokens": len(pc.get("prompt_ids") or []), "completion_tokens": len(pc.get("output_ids") or []), "output_ids_sha256": hashlib.sha256(json.dumps(pc.get("output_ids")).encode()).hexdigest(),
                               "kv_main_bytes": alloc["main_bytes"], "expert_cache_slots": alloc["expert_cache_slots"]}
        if alloc["main_bytes"] is None:
            problems.append(f"{r['stem']}: no `kv cuda0` allocation line in stderr (the load was not observed)")
        if spec.get("resident") and rc.RESIDENT_LINE not in err:
            problems.append(f"{r['stem']}: stderr lacks `{rc.RESIDENT_LINE}`")
        if spec.get("repr"):
            verdict, why = rc.check(err, spec["repr"], engine="updf")
            measured[r["stem"]]["repr"] = verdict
            if verdict != "pass":
                problems.append(f"{r['stem']}: loaded-representation check {verdict}: {why[:2]}")
    return "pass"
def check_cut(c: Ctx, doc: dict, measured: dict, problems: list[str]) -> str:
    for r in doc["runs"]:
        out, err = stdout_of(c, r), stderr_of(c, r)
        pc = prompt_completion(out, r["n_ids"], max_new_of(c), eos_of(c), r["stem"], problems)
        ids = [int(x) for x in re.findall(r"-?\d+", read_text(c.path(r["ids_used"])))]
        if pc.get("prompt_ids") is not None and pc["prompt_ids"] != ids:
            problems.append(f"{r['stem']}: engine prompt ids differ from the adapter's ids file")
        m = re.findall(r"\bcut=(-?\d+)", out + "\n" + err)
        if not m and c.cell in sc.BLOCKED_GATES:
            pass                                 # cut_behaviour blocked: the generate path reports no cut= (recorded below as an empty list); no qualification is claimed
        elif not m:
            problems.append(f"{r['stem']}: no `cut=` value reported by the engine")
        elif {int(x) for x in m} != {len(ids)}:
            problems.append(f"{r['stem']}: engine cut={sorted(set(m))} differs from the adapter's {len(ids)}")
        measured[r["stem"]] = {"prompt_tokens": len(pc.get("prompt_ids") or []), "cut": [int(x) for x in m], "adapter_cut": len(ids)}
    return "recorded" if c.cell in sc.BLOCKED_GATES else "pass"
def _ids_of(c: Ctx, r: dict, name: str, problems: list[str]) -> list[int] | None:
    pc = prompt_completion(stdout_of(c, r), r["n_ids"], max_new_of(c), eos_of(c), name, problems)
    return pc.get("output_ids")
def check_ids(c: Ctx, doc: dict, measured: dict, problems: list[str]) -> str:
    spec, by = sc.SPEC[c.cell], runs_by(doc)
    files = sorted({r["ids"] for r in doc["runs"]})
    for f in files:
        if spec.get("chunk_pair"):
            pairs = [(by.get((f, "base", 1)), by.get((f, "c256", 1)))]
        else:
            pairs = [(by.get((f, "base", 1)), by.get((f, "base", 2)))]
        for a, b in pairs:
            if a is None or b is None:
                problems.append(f"{f}: a run of the pair is missing")
                continue
            ia, ib = _ids_of(c, a, a["stem"], problems), _ids_of(c, b, b["stem"], problems)
            same = ia is not None and ia == ib
            measured[f"{a['stem']}~{b['stem']}"] = {"identical": same, "n": len(ia or []), "first_difference": next((i for i, (x, y) in enumerate(zip(ia or [], ib or [])) if x != y), None)}
            if not same:
                problems.append(f"{a['stem']} and {b['stem']}: generated ids differ (token_identity)")
    return "pass"
def check_forced(c: Ctx, doc: dict, measured: dict, problems: list[str]) -> str:
    th, spec, by = thresholds()[plan_cell(c.cell)["threshold"]], sc.SPEC[c.cell], runs_by(doc)
    f = next(iter({r["ids"] for r in doc["runs"]}))
    for pa, pb in spec["pairs"]:
        (va, ka), (vb, kb) = (pa.split(".r")[0], int(pa.split(".r")[1])), (pb.split(".r")[0], int(pb.split(".r")[1]))
        a, b = by.get((f, va, ka)), by.get((f, vb, kb))
        if a is None or b is None or not a.get("logits") or not b.get("logits"):
            problems.append(f"{pa}~{pb}: a run or its diag-logits file is missing")
            continue
        if c.cell in sc.BLOCKED_GATES and not all(os.path.isfile(c.path(r["logits"])) for r in (a, b)):
            measured[f"{pa}~{pb}"] = {"diag_logits_written": False}
            continue                                 # engine defect (BLOCKED_GATES): the flag writes nothing; no qualification is claimed
        for r in (a, b):
            prompt_completion(stdout_of(c, r), r["n_ids"], max_new_of(c), eos_of(c), r["stem"], problems)
        try:
            cmp_ = lc.compare_files(c.path(a["logits"]), c.path(b["logits"]))
        except (ValueError, OSError) as e:
            problems.append(f"{pa}~{pb}: logits not comparable: {e}")
            continue
        m = {k: cmp_[k] for k in ("rows_a", "rows_b", "rows_compared", "max_abs_dnll", "max_abs_dlogit", "kl_max", "verdict")}
        m["divergence"] = cmp_["divergence"]
        measured[f"{pa}~{pb}"] = m
        exp_rows = max_new_of(c)
        if cmp_["rows_compared"] == 0 or cmp_["rows_a"] != cmp_["rows_b"] or (exp_rows and cmp_["rows_a"] > exp_rows):
            problems.append(f"{pa}~{pb}: {cmp_['rows_a']} and {cmp_['rows_b']} rows, {cmp_['rows_compared']} comparable (--max-new {exp_rows})")
        if cmp_["divergence"] is not None and th.get("top1_must_agree"):
            problems.append(f"{pa}~{pb}: top-1 differs at row {cmp_['divergence']['row']} (margin {min(cmp_['divergence']['margin_a'], cmp_['divergence']['margin_b']):.4f})")
        if cmp_["max_abs_dnll"] is not None and not cmp_["max_abs_dnll"] < th["noise_max"]:
            problems.append(f"{pa}~{pb}: max |dNLL| {cmp_['max_abs_dnll']:.4f} is not below {th['noise_max']} nats ({cmp_['verdict']})")
    return "recorded" if c.cell in sc.BLOCKED_GATES else "pass"
def check_regress(c: Ctx, doc: dict, measured: dict, problems: list[str]) -> str:
    spec = sc.SPEC[c.cell]
    base = pathlib.Path(c.path("run"))
    try:
        summary = read_json(c.hashed(c.path("run", "run.json")))
        ref = read_json(c.hashed(c.path("ref", "reference.json")))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return "pass"
    want = spec["scenarios"].split(",")
    if sorted(summary.get("scenarios", {})) != sorted(want):
        problems.append(f"run.json holds scenarios {sorted(summary.get('scenarios', {}))}, the cell requires {sorted(want)}")
    from server_regress import compare as sr_compare
    for sub in ("ref", "run"):
        d = pathlib.Path(c.path(sub))
        try:
            bad = sr_compare.verify_manifest(d)
        except OSError as e:
            problems.append(f"{sub}/MANIFEST.sha256 unreadable: {e.strerror}")
            continue
        if bad:
            problems.append(f"{sub}: files differ from MANIFEST.sha256: {bad[:3]}")
    for s in want:
        try:
            r = read_json(c.hashed(str(base / f"{s}.json")))
        except Evidence as e:
            problems.append(str(e))
            continue
        measured[s] = {"status": r.get("status"), "requests": r.get("requests"), "compared": r.get("compared"), "mismatches": len(r.get("mismatches") or [])}
        if r.get("status") != "pass" or r.get("mismatches") or r.get("failed_assertions"):
            problems.append(f"scenario {s}: status {r.get('status')}, {len(r.get('mismatches') or [])} mismatches, {len(r.get('failed_assertions') or [])} failed assertions")
        if not r.get("requests"):
            problems.append(f"scenario {s}: no requests recorded")
        for rec in r.get("records") or []:
            if rec.get("key") not in (ref.get("records") or {}):
                problems.append(f"scenario {s}: request {str(rec.get('key'))[:40]} has no reference record")
                break
    return "pass"
def check_mtp(c: Ctx, doc: dict, measured: dict, problems: list[str]) -> str:
    if sc.SPEC[c.cell].get("serve"):
        return check_mtp_serve(c, doc, measured, problems)
    spec, by = sc.SPEC[c.cell], runs_by(doc)
    files = sorted({r["ids"] for r in doc["runs"]})
    spec_n = int(flag_value(plan_cell(c.cell)["flags"], "--spec") or 2)
    for f in files:
        base = by.get((f, "base", 1))
        if base is None:
            problems.append(f"{f}: base run missing")
            continue
        ib = _ids_of(c, base, base["stem"], problems)
        for v in [x for x in {r["variant"] for r in doc["runs"]} if x != "base"]:
            o = by.get((f, v, 1))
            if o is None:
                problems.append(f"{f}: variant {v} missing")
                continue
            io = _ids_of(c, o, o["stem"], problems)
            same = ib is not None and ib == io
            measured[f"{f}:{v}"] = {"identical": same, "n": len(ib or [])}
            if not same:
                problems.append(f"{f}: base and {v} generated ids differ (mtp_exact)")
        counters = divergence.parse_stdout(stdout_of(c, base))
        measured[f"{f}:base"] = {"rounds": counters.get("rounds"), "drafts_accepted": counters.get("drafts_accepted"), "drafts_proposed": counters.get("drafts_proposed"), "window_sizes": counters.get("window_sizes")}
        if spec.get("repr"):
            err, out = stderr_of(c, base), stdout_of(c, base)
            verdict, why = rc.check(err, spec["repr"], engine="updf")
            if verdict != "pass":
                problems.append(f"{f}: loaded-representation check {verdict}: {why[:2]}")
            never, facts = rc.never_drafted(out, spec_n)
            measured[f"{f}:base"]["never_drafted"] = never
            if never:
                problems.append(f"{f}: the drafter never drafted ({facts})")
    return "pass"
def check_overlap(c: Ctx, doc: dict, measured: dict, problems: list[str]) -> str:
    spec, by = sc.SPEC[c.cell], runs_by(doc)
    f = next(iter({r["ids"] for r in doc["runs"]}), None)
    a, b = by.get((f, "base", 1)), by.get((f, "ref", 1))
    if a is None or b is None:
        problems.append("the overlap arm or its reference arm is missing")
        return "recorded"
    for r in (a, b):
        want = sc.n_ids(sc.ids_path(spec["ids"]))
        if r["n_ids"] != want:
            problems.append(f"{r['stem']}: {r['n_ids']} prompt ids, the cell's ids file has {want}")
    ia, ib = _ids_of(c, a, a["stem"], problems), _ids_of(c, b, b["stem"], problems)
    if ia is None or ib is None or not ia or not ib:
        return "recorded"
    first = next((i for i, (x, y) in enumerate(zip(ia, ib)) if x != y), None if len(ia) == len(ib) else min(len(ia), len(ib)))
    measured["overlap_result"] = "identical" if first is None else "diverged"
    measured["first_divergence_index"] = first
    measured["completion_tokens"] = [len(ia), len(ib)]
    return "recorded"
def check_grade(c: Ctx, doc, measured: dict, problems: list[str]) -> str:
    spec = sc.SPEC[c.cell]
    try:
        outputs = read_json(c.hashed(c.path("outputs.json")))
        report = read_json(c.hashed(c.path("report.json")))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return "pass"
    want = spec["tasks"].split(",")
    if not isinstance(outputs, dict) or sorted(outputs) != sorted(want):
        problems.append(f"outputs.json holds tasks {sorted(outputs) if isinstance(outputs, dict) else type(outputs).__name__}, the cell requires {sorted(want)}")
        return "pass"
    tasks = [task_eval.task_by_id(t) for t in want]
    g = task_eval.grade(outputs, tasks)
    measured["graded"] = {tid: {"pass": r["pass"], "errors": r.get("errors")} for tid, r in g["tasks"].items()}
    if (report.get("grade") or {}).get("tasks") and {k: v.get("pass") for k, v in report["grade"]["tasks"].items()} != {k: v["pass"] for k, v in g["tasks"].items()}:
        problems.append("report.json grade differs from the grade recomputed from outputs.json")
    max_new = task_eval.MAX_NEW[spec["task_class"]]
    for tid in want:
        meta = (report.get("requests") or {}).get(tid) or {}
        u = meta.get("usage") or {}
        if meta.get("status") != 200 or not all(isinstance(u.get(k), int) and u[k] > 0 for k in ("prompt_tokens", "completion_tokens")):
            problems.append(f"{tid}: no valid request record (status {meta.get('status')}, usage {u})")
        elif u["completion_tokens"] > max_new:
            problems.append(f"{tid}: {u['completion_tokens']} completion tokens exceed max_new {max_new}")
        if not g["tasks"][tid]["pass"]:
            problems.append(f"{tid}: graded fail {g['tasks'][tid].get('errors')}")
    return "pass"
def check_perf(c: Ctx, doc, measured: dict, problems: list[str]) -> str:
    spec = sc.SPEC[c.cell]
    try:
        b = read_json(c.hashed(c.rt.bench_json))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return "recorded"
    recs = b.get("requests")
    if not isinstance(recs, list) or not recs:
        problems.append("bench.json holds no requests")
        return "recorded"
    if b.get("arm") != c.cell.lower():
        problems.append(f"bench.json arm {b.get('arm')!r} is not this cell's arm {c.cell.lower()!r}")
    if sorted(r.get("id") for r in recs) != sorted(spec["items"].split(",")):
        problems.append(f"bench.json requests {[r.get('id') for r in recs]} differ from the cell's items {spec['items']}")
    for r in recs:
        if not r.get("counts_valid"):
            problems.append(f"{r.get('id')}: prompt/completion counts invalid ({r.get('prompt_tokens')}, {r.get('completion_tokens')}, error {r.get('error')})")
    if (b.get("done_gate") or {}).get("result") == "fail":
        problems.append(f"server done-line gate failed: {b['done_gate'].get('reasons')}")
    measured["requests"] = [{k: r.get(k) for k in ("id", "prompt_tokens", "completion_tokens", "ttft_s", "decode_tok_s", "engine_decode_tok_s", "finish_reason")} for r in recs]
    if spec.get("repr"):
        c.spec_repr = spec["repr"]
        serve_repr(c, c.rt.server_stdout, c.path("home"), measured, problems, "repr")
    try:
        stdout_text = read_text(c.hashed(c.rt.server_stdout))
        done = spec_counters.parse_done_lines(stdout_text)
        measured["done_lines"] = len(done)
        measured["server_done"] = [x for x in (spec_counters.parse_server_done_line(l) for l in stdout_text.splitlines()) if x]
        measured["prefill"] = prefill_record(c, stdout_text)
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))

    try:
        v = vram_measure.measure(gpu_rows(c.rt.gpu_jsonl))
        measured["vram"] = {k: v.get(k) for k in ("baseline_used_mib", "peak_used_mib", "min_free_mib", "steady_free_mib")}
    except Evidence:
        pass
    return "recorded"
PREFILL_PATH_RE = re.compile(r"prefill (MMQ|native[^,;]*|FP4[^,;]*|dp4a[^,;]*)", re.I)
def prefill_record(c: Ctx, stdout_text: str) -> dict:
    """The prefill chunk the server reported (`prefill=N` on its banner) and every logged prefill kernel-path phrase, from the server stdout/stderr and the engine log it names."""
    banner = re.findall(r"\bprefill=(\d+)", stdout_text)
    texts = {"server.stdout": stdout_text}
    for name in ("bench.server.stderr",):
        p = os.path.join(c.run_root, c.cell, name)
        if os.path.isfile(p):
            texts[name] = read_text(p)
    for log in rc.ENGINE_LOG_RE.findall(stdout_text)[:1]:
        if os.path.isfile(log):
            texts["engine.log"] = read_text(log)
    paths = {k: sorted(set(m.group(0) for m in PREFILL_PATH_RE.finditer(v))) for k, v in texts.items()}
    argv_chunk = flag_value(plan_cell(c.cell)["flags"], "--prefill") if c.cell in sc.plan_cells() else None
    return {"argv_chunk": argv_chunk, "server_reported_chunk": sorted(set(banner)), "kernel_path_logged": {k: v for k, v in paths.items() if v} or "not logged"}
def check_observe(c: Ctx, doc, measured: dict, problems: list[str]) -> str:
    """M-xx rows: read the producing cell's gpu samples and allocation lines; P-07: minimum free VRAM over this window's P cells."""
    pc = plan_cell(c.cell)
    producers = [pc["observed_in"]] if c.cell.startswith("M-") else [i for i in sc.LAYERS["L9"] + sc.LAYERS["L10"] + sc.LAYERS["L9D"] if (pathlib.Path(c.run_root) / c.plan_id / f"{i}.stdout.gpu.jsonl").exists()]
    if not producers:
        problems.append("no producing cell left evidence in this run root")
        return "recorded"
    mins = []
    for p in producers:
        pctx = Ctx(c.run_root, c.plan_id, p)
        try:
            rows = gpu_rows(pctx.hashed(pctx.rt.gpu_jsonl))
        except (Evidence, rctx.ContextError) as e:
            problems.append(f"producer {p}: {e}")
            continue
        free = min(r["total_mib"] - r["used_mib"] for r in rows)
        mins.append(free)
        measured[p] = {"baseline_used_mib": rows[0]["used_mib"], "peak_used_mib": max(r["used_mib"] for r in rows), "min_free_mib": free, "compare_with": pc.get("compare_with")}
        if free < sc.MIN_FREE_MIB:
            problems.append(f"{p}: minimum free VRAM {free:.0f} MiB is below {sc.MIN_FREE_MIB} MiB")
        if p in sc.GENERATE:
            try:
                runs = read_json(pctx.path("runs.json"))["runs"]
                measured[p]["kv_alloc"] = kv_measure.parse_alloc_log(read_text(pctx.path(runs[0]["stderr"])))
            except (Evidence, KeyError, IndexError, rctx.ContextError):
                pass
    if mins:
        measured["window_min_free_mib"] = min(mins)
    return "recorded"
def dx_row(rows: dict, pos: int) -> dict | None:
    r = rows.get(pos)
    if r is None:
        return None
    top = sorted(r["alts"].items(), key=lambda kv: -kv[1])
    out = {"pos": pos, "target": r["target"], "nll": r["nll"], "top": [[t, lp] for t, lp in top[:3]]}
    if len(top) >= 2:
        out["top1_top2_margin_nats"] = round(top[0][1] - top[1][1], 4)
    out["target_is_top1"] = bool(top) and top[0][0] == r["target"]
    return out
def check_diag(c: Ctx, doc, measured: dict, problems: list[str]) -> str:
    """S1-09 diagnostic only: the forced stream's rows at the divergence (generated index 32, stream position DX_SCORE_FROM + 32), for this chunk size; c256 also compares itself
    with c1024 (agreement_parse.forced_score_compare). Never pass: the verdict is `recorded`; only missing or malformed evidence is a problem."""
    measured["diagnostic_only"] = True
    try:
        rows = ap_.parse_score_tsv(read_text(c.hashed(c.path("score.tsv"))))
    except (Evidence, rctx.ContextError) as e:
        problems.append(str(e))
        return "recorded"
    if not rows:
        problems.append("score.tsv holds no rows")
        return "recorded"
    pos = sc.DX_SCORE_FROM + sc.DX_DIVERGE_AT
    measured["rows"] = len(rows)
    measured["at_divergence"] = dx_row(rows, pos)
    measured["min_margin_rows"] = sorted((dx_row(rows, p) for p in rows), key=lambda r: r.get("top1_top2_margin_nats", 99))[:3]
    if measured["at_divergence"] is None:
        problems.append(f"no row at stream position {pos}")
    if c.cell == "S1-09-DX-c256":
        other = Ctx(c.run_root, c.plan_id, "S1-09-DX-c1024")
        try:
            ref = ap_.parse_score_tsv(read_text(other.hashed(other.path("score.tsv"))))
            cmp_ = ap_.forced_score_compare(ref, rows)
            measured["vs_c1024"] = {k: cmp_.get(k) for k in cmp_ if k not in ("rows",)}
            a, b = dx_row(ref, pos), dx_row(rows, pos)
            if a and b:
                flip = a["top"][0][0] != b["top"][0][0]
                measured["reading"] = ("near-tie flip: top-1 differs between chunk sizes at the divergence and both top-1/top-2 margins are below 0.05 nats" if flip and max(a.get("top1_top2_margin_nats", 9), b.get("top1_top2_margin_nats", 9)) < ap_.NOISE_NATS
                                       else "top-1 differs at the divergence with a margin at or above the noise bound: a larger deviation than a near-tie" if flip
                                       else "teacher-forced top-1 agrees at the divergence: the free-running difference does not come from the forced rows at this position")
        except (Evidence, rctx.ContextError, KeyError, ValueError) as e:
            problems.append(f"c1024 comparison: {e}")
    return "recorded"
CHECKS = {"diag": check_diag, "load": check_load, "cut": check_cut, "ids": check_ids, "forced": check_forced, "regress": check_regress, "mtp": check_mtp, "overlap": check_overlap, "grade": check_grade,
          "perf": check_perf, "observe": check_observe}
def kind_of(cell: str) -> str:
    if cell in sc.DX_CELLS:
        return "diag"
    return sc.SPEC[cell]["kind"] if cell in sc.SPEC else "observe"
def validate_cell(run_root: str, plan_id: str, cell: str, args) -> dict:
    """The verdict document of one cell (not written)."""
    kind = kind_of(cell)
    c = Ctx(run_root, plan_id, cell)
    problems: list[str] = []
    measured: dict = {}
    verdict = "pass"
    skip = pathlib.Path(run_root) / cell / "dependency_failed.json"
    if kind == "observe" and cell in sc.plan_cells() and sc.plan_cells()[cell].get("observed_in"):
        prod_skip = pathlib.Path(run_root) / sc.plan_cells()[cell]["observed_in"] / "dependency_failed.json"
        if prod_skip.is_file() and not skip.is_file():
            skip = prod_skip
            cell_for_skip = sc.plan_cells()[cell]["observed_in"]
        else:
            cell_for_skip = cell
    else:
        cell_for_skip = cell
    guard_rec = pathlib.Path(run_root) / cell / "guard.json"
    if skip.is_file():
        try:
            d = json.loads(skip.read_text())
        except ValueError:
            d = {"malformed": True}
        out = {"schema": SCHEMA, "cell": cell, "plan_id": plan_id, "run_root": str(run_root), "kind": kind, "verdict": "dependency_failed", "dependency": d, "problems": [] if d.get("cell") == cell_for_skip else ["dependency_failed.json of another cell"],
               "measured": {}, "evidence_sha256": {f"{cell}/dependency_failed.json": sha256_file(skip)}}
        if out["problems"]:
            out["verdict"] = "fail"
        return out
    if guard_rec.is_file():
        try:
            g = json.loads(guard_rec.read_text())
            measured["guard"] = g
            if g.get("cell") != cell:
                problems.append("guard.json of another cell")
            elif g.get("returncode") != 0:
                problems.append(f"the cell's command exited {g.get('returncode')}{' (killed at the guard timeout)' if g.get('timed_out') else ''}")
        except ValueError:
            problems.append("guard.json malformed")
    try:
        if kind == "diag":
            verdict = check_diag(c, None, measured, problems)
        elif kind == "observe":
            verdict = check_observe(c, None, measured, problems)
        else:
            doc = identity(c, args, problems, measured)
            if kind in ("grade", "perf") or sc.SPEC[cell].get("serve") == "bench" or doc is not None:
                try:
                    verdict = CHECKS[kind](c, doc, measured, problems)
                except Evidence as e:
                    problems.append(str(e))
                except (rctx.ContextError, KeyError, ValueError, TypeError, IndexError) as e:
                    problems.append(f"evidence of another cell or malformed: {type(e).__name__}: {e}")
    except Evidence as e:
        problems.append(str(e))
    except rctx.ContextError as e:
        problems.append(str(e))
    if kind == "perf" and sc.SPEC.get(cell, {}).get("dflash2"):
        g = measured.get("guard") or {}
        if g.get("timed_out") or not measured.get("server_done"):
            measured["dflash2_1734_signature"] = {"suspected": True, "guard_timed_out": bool(g.get("timed_out")), "server_done_lines": len(measured.get("server_done") or []),
                                                  "why": "the DFlash2 request with 4-bit KV did not complete (guard timeout or no server done line); logs kept in the cell directory",
                                                  "classification": "engine defect (upstream #1734: lazy CUDA module loading vs a running verify graph)"}
    th_name = plan_cell(cell)["threshold"] if cell in sc.plan_cells() else None
    out = {"schema": SCHEMA, "cell": cell, "plan_id": plan_id, "run_root": str(run_root), "kind": kind, "threshold": th_name, "threshold_values": thresholds().get(th_name) if th_name else None,
           "engine_sha256": args.engine_sha256, "measured": measured, "problems": problems, "evidence_sha256": dict(sorted(c.evidence.items()))}
    out["verdict"] = "fail" if problems else verdict
    if cell in sc.BLOCKED_GATES:
        out["qualification"] = {"status": "blocked", "reason": sc.BLOCKED_GATES[cell]}
    if cell in sc.UNQUALIFIED_RUN or (cell == "P-07" and any(x in sc.UNQUALIFIED_RUN for x in sc.launching_ids())):
        out["qualification"] = {"status": "UNQUALIFIED", "owner_exception": sc.OWNER_EXCEPTION, "failed_prerequisites": dict(sc.PRIOR_FAILED),
                                "not_run_prerequisites": sorted(d for d in (plan_cell(cell).get("depends_on") or []) if d in sc._dependency_failed() or d in sc.BLOCKED)}
        if out["verdict"] == "pass":
            out["verdict"] = "recorded"
    if cell in sc.DX_CELLS:
        out["qualification"] = {"status": "diagnostic_only", "reason": "S1-09 diagnostic: its threshold is unchanged and this cell qualifies nothing"}
        if out["verdict"] == "pass":
            out["verdict"] = "recorded"
    if cell in sc.BLOCKED_PROPOSAL_EVIDENCE:
        q = out.setdefault("qualification", {"status": "representation_only", "reason": "the loaded-representation gate is qualified; the proposal-log half is blocked"})
        q["proposal_evidence"] = {"status": "blocked", "reason": sc.BLOCKED_PROPOSAL_EVIDENCE[cell]}
        q["dflash2_throughput_and_acceptance"] = "measured, not qualified"
    def why_unqualified(d: str) -> str:
        if d in sc.BLOCKED:
            return "cell blocked: " + sc.BLOCKED[d][:120]
        if d in sc.BLOCKED_GATES:
            return "gate blocked: " + sc.BLOCKED_GATES[d]
        return "proposal evidence blocked: " + sc.BLOCKED_PROPOSAL_EVIDENCE[d][:160]
    deps = [d for d in (plan_cell(cell).get("depends_on") or []) if d in sc.BLOCKED or d in sc.BLOCKED_GATES or d in sc.BLOCKED_PROPOSAL_EVIDENCE] if cell in sc.plan_cells() else []
    if deps:
        out["unqualified_dependencies"] = {d: why_unqualified(d) for d in deps}
    return out
def write_verdict(run_root: str, doc: dict, name: str | None = None) -> str:
    d = pathlib.Path(run_root) / "gates"
    d.mkdir(parents=True, exist_ok=True)
    p = d / f"{name or doc['cell']}.verdict.json"
    p.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    return str(p)
# ---------------------------------------------------------------- precondition
def gpu_total_mib() -> float | None:
    smi = os.environ.get("FL_NVIDIA_SMI", "nvidia-smi")
    try:
        r = subprocess.run([smi, "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        return float(r.stdout.strip().splitlines()[0]) if r.returncode == 0 else None
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None
def precondition(a) -> tuple[int, dict]:
    why: list[str] = []
    total = gpu_total_mib()
    if total is None:
        why.append("the GPU capacity query failed (fail closed)")
    elif total - a.min_free_mib < a.gpu_mib_max:
        why.append(f"runtime capacity {total:.0f} MiB - {a.min_free_mib} MiB reserve = {total - a.min_free_mib:.0f} MiB is below the {a.gpu_mib_max} MiB limit")
    need = [x for x in (a.require_cells or "").split(",") if x]
    seen = {}
    roots = a.prior_run_root or []
    pids = getattr(a, "prior_plan_id", None) or []
    if pids and len(pids) != len(roots):
        why.append(f"{len(pids)} --prior-plan-id for {len(roots)} --prior-run-root")
    for i, root in enumerate(roots):
        want_pid = pids[i] if i < len(pids) else None
        for p in pathlib.Path(root, "gates").glob("*.verdict.json"):
            try:
                d = json.loads(p.read_text())
            except ValueError:
                why.append(f"{p}: malformed verdict")
                continue
            if d.get("schema") == SCHEMA and d.get("cell") == p.name.removesuffix(".verdict.json") and str(d.get("plan_id", "")).startswith("phoenix-stage1-w") and d.get("run_root") == str(root):
                if want_pid is not None and d.get("plan_id") != want_pid:
                    why.append(f"{p.name}: verdict of plan {d.get('plan_id')!r}, the run root {root} belongs to {want_pid!r}")
                    continue
                seen[d["cell"]] = d
    for cell in need:
        d = seen.get(cell)
        if d is None:
            why.append(f"no valid verdict for {cell} in {a.prior_run_root}")
        elif d.get("verdict") not in ("pass", "recorded") or d.get("problems"):
            why.append(f"{cell}: verdict {d.get('verdict')}")
    doc = {"schema": SCHEMA, "cell": f"pre-w{a.window}", "plan_id": a.plan_id, "run_root": str(a.run_root), "kind": "precondition", "gpu_total_mib": total, "gpu_mib_max": a.gpu_mib_max,
           "min_free_mib": a.min_free_mib, "required_cells": need, "problems": why, "verdict": "fail" if why else "pass", "measured": {}, "evidence_sha256": {}}
    return (5 if why else 0), doc
# ---------------------------------------------------------------- command line
def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    def common(p):
        p.add_argument("--run-root", required=True)
        p.add_argument("--plan-id", required=True)
        p.add_argument("--engine-root")
        p.add_argument("--engine-sha256")
    g = sub.add_parser("gate")
    common(g)
    g.add_argument("--layer", required=True)
    g.add_argument("--cells", required=True)
    for k in KINDS + ("identity",):
        p = sub.add_parser(k)
        common(p)
        p.add_argument("--cell", required=True)
    gd = sub.add_parser("guard")
    gd.add_argument("--run-root", required=True)
    gd.add_argument("--cell", required=True)
    gd.add_argument("--requires", default="")
    gd.add_argument("--timeout", type=float, required=True)
    gd.add_argument("command", nargs=argparse.REMAINDER)
    sm = sub.add_parser("summary")
    sm.add_argument("--run-root", required=True)
    sm.add_argument("--plan-id", required=True)
    sm.add_argument("--cells", required=True)
    g.add_argument("--record-only", action="store_true", help="exit 0 whatever the verdicts (a fail is carried by the verdict file; gate-final decides the plan's outcome)")
    pre = sub.add_parser("precondition")
    pre.add_argument("--run-root", required=True)
    pre.add_argument("--plan-id", required=True)
    pre.add_argument("--window", type=int, required=True)
    pre.add_argument("--prior-run-root", action="append")
    pre.add_argument("--prior-plan-id", action="append")
    pre.add_argument("--require-cells")
    pre.add_argument("--gpu-mib-max", type=int, default=sc.GPU_MIB_MAX)
    pre.add_argument("--min-free-mib", type=int, default=sc.MIN_FREE_MIB)
    a = ap.parse_args(argv)
    if a.cmd == "guard":
        return guard(a)
    if a.cmd == "summary":
        return summary(a)
    if a.cmd == "precondition":
        rc_, doc = precondition(a)
        write_verdict(a.run_root, doc, doc["cell"])
        print(json.dumps({"cell": doc["cell"], "verdict": doc["verdict"], "problems": doc["problems"]}, sort_keys=True))
        return rc_
    if not a.engine_root or not a.engine_sha256:
        print("--engine-root and --engine-sha256 are required", file=sys.stderr)
        return 2
    cells = a.cells.split(",") if a.cmd == "gate" else [a.cell]
    bad = 0
    for cell in cells:
        if a.cmd not in ("gate", "identity") and kind_of(cell) != a.cmd:
            print(f"{cell} is a `{kind_of(cell)}` cell, not `{a.cmd}`", file=sys.stderr)
            return 2
        doc = validate_cell(a.run_root, a.plan_id, cell, a)
        if a.cmd == "gate":
            doc["layer"] = a.layer
        write_verdict(a.run_root, doc)
        print(json.dumps({"cell": cell, "verdict": doc["verdict"], "problems": doc["problems"][:3]}, sort_keys=True))
        bad += doc["verdict"] == "fail"
    return 0 if (a.cmd == "gate" and a.record_only) else (1 if bad else 0)
def guard(a) -> int:
    """Tolerant step guard: skip when an in-plan dependency's verdict is not pass/recorded (writes <cell>/dependency_failed.json), else run the command in its own process group,
    kill it at --timeout, write <cell>/guard.json (returncode, timed_out, wall_s) and exit 0. The command's stdout and stderr pass through unchanged."""
    import signal
    import time
    cmd = a.command[1:] if a.command and a.command[0] == "--" else a.command
    d = pathlib.Path(a.run_root) / a.cell
    d.mkdir(parents=True, exist_ok=True)
    bad = {}
    for req in [x for x in a.requires.split(",") if x]:
        p = pathlib.Path(a.run_root) / "gates" / f"{req}.verdict.json"
        try:
            v = json.loads(p.read_text())
            if v.get("cell") != req or v.get("run_root") != str(a.run_root) or v.get("verdict") not in OK_VERDICTS or v.get("problems"):
                bad[req] = v.get("verdict") if v.get("cell") == req and v.get("run_root") == str(a.run_root) else "verdict of another cell or run root"
        except (OSError, ValueError):
            bad[req] = "no verdict"
    if bad:
        (d / "dependency_failed.json").write_text(json.dumps({"cell": a.cell, "requires": a.requires.split(","), "not_passed": bad, "skipped_command": cmd}, indent=1, sort_keys=True) + "\n")
        print(f"guard {a.cell}: skipped, dependency not passed: {bad}")
        return 0
    t0 = time.time()
    proc = subprocess.Popen(cmd)                 # same process group as the harness: the controller's memory monitor and release check keep seeing it
    timed_out = False
    try:
        rc_ = proc.wait(timeout=a.timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        for pid in reversed(descendants(proc.pid)):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass
        proc.kill()
        rc_ = proc.wait()
    (d / "guard.json").write_text(json.dumps({"cell": a.cell, "returncode": rc_, "timed_out": timed_out, "wall_s": round(time.time() - t0, 2), "command": cmd}, indent=1, sort_keys=True) + "\n")
    print(f"guard {a.cell}: command exited {rc_}{' (timeout)' if timed_out else ''}", file=sys.stderr)
    return 0
def descendants(root: int) -> list[int]:
    """Child processes of root, breadth first, from /proc (Linux); [] where /proc has no stat files."""
    kids: dict[int, list[int]] = {}
    for st in pathlib.Path("/proc").glob("[0-9]*/stat"):
        try:
            f = st.read_text().rsplit(")", 1)[1].split()
            kids.setdefault(int(f[1]), []).append(int(st.parent.name))
        except (OSError, IndexError, ValueError):
            continue
    out, todo = [], [root]
    while todo:
        for k in kids.get(todo.pop(0), []):
            out.append(k)
            todo.append(k)
    return out
def summary(a) -> int:
    """gate-final: the verdict of every named cell; exit 1 if any is fail or missing."""
    out, bad = {}, []
    for cell in a.cells.split(","):
        p = pathlib.Path(a.run_root) / "gates" / f"{cell}.verdict.json"
        try:
            v = json.loads(p.read_text())
            out[cell] = v.get("verdict") if v.get("cell") == cell and v.get("plan_id") == a.plan_id and v.get("run_root") == str(a.run_root) else "foreign"
        except (OSError, ValueError):
            out[cell] = "missing"
        if out[cell] in ("fail", "missing", "foreign"):
            bad.append(cell)
    doc = {"schema": SCHEMA, "cell": "summary", "plan_id": a.plan_id, "run_root": str(a.run_root), "verdicts": out, "failed": bad, "verdict": "fail" if bad else "pass"}
    write_verdict(a.run_root, doc, "summary")
    (pathlib.Path(a.run_root) / "gates" / "summary.verdict.json").rename(pathlib.Path(a.run_root) / "gates" / "summary.json")
    print(json.dumps({"failed": bad, "verdicts": out}, sort_keys=True))
    return 1 if bad else 0
if __name__ == "__main__":
    sys.exit(main())
