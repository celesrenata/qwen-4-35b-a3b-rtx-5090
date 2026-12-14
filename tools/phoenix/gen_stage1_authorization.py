#!/usr/bin/env python3
"""Generate the PHOENIX IGNITION Stage 1 authorization package (CPU only; reads files, writes under results/phoenix/ignition and docs/phoenix; no engine, no GPU, no ledger write).
  gen_stage1_authorization.py [--flightcheck-repo DIR] [--head SHA] [--root DIR] [--out-dir DIR] [--doc PATH] [--hash-packs]
Inputs: results/phoenix/ignition/stage1-plan.json (FEAT-003), the pinned pack hashes in fixture_refs.json, engine hashes in pins/upstream.lock plus the builder-side sha256sum record
engine-hash-verification.txt, the repository ledger (read, never written), the restoration verifier and window scripts (hashed, unchanged).
Outputs (all under --out-dir, a COPY of nothing in FLIGHTCHECK): stage1-spec.json, stage1-frozen-plan.json (tools/quantize/executor.freeze on that spec; freeze is pure),
stage1-certification.json (tools/phoenix/stage1_certify_adapter.py result), stage1-authorization-manifest.json, and the request document.
Status is FROZEN only if the stub certification passed for ALL generated engine commands; otherwise NOT FROZEN with the exact blocker. Owner fields stay OPEN."""
from __future__ import annotations
import argparse
import hashlib
import json
import math
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import stage1_certify_adapter as adapter  # noqa: E402

OUT_DIR = "results/phoenix/ignition"
DOC = "docs/phoenix/IGNITION_STAGE1_AUTHORIZATION_REQUEST.md"
PLAN_FILE = "results/phoenix/ignition/stage1-plan.json"
LEDGER = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
FALLBACK_UPSTREAM = "7e84cb3512cb79fd0ea613a5f9fc2bedef914dae"
# Budgets of tools/deploy/qwen4-window.sh (STOP_BUDGET, GPU_FREE_BUDGET, RESTORE_BUDGET, MAX_WINDOW) and the 210 s protected reserve and 30 s start margin of
# docs/WILDFIRE2_AUTHORIZATION_REQUEST.md section 4. Cell step timeouts are [H] (no Stage 1 measurement exists); expected time uses the old half-timeout rule, labelled as such.
STOP_BUDGET_S, GPU_FREE_BUDGET_S, RESERVE_S, MARGIN_S, MAX_WINDOW_S = 60, 60, 210, 30, 7200
TIMEOUT_S = {"default": 420, "long_context": 900, "performance": 600}
LONG_CONTEXT = 131072
HOST_SCRIPTS = {"restoration_verifier": "tools/deploy/foxfire-restoration-verify.sh", "window": "tools/deploy/qwen4-window.sh"}
OPEN_FIELDS = {"maintenance_ceiling_s": "OPEN (owner decision: the longest outage the owner accepts)", "authorization_signature": "OPEN (owner signature; none recorded, none consumed)"}
EXPERIMENT_ORDER = "numerical cells, then memory observations, then performance smoke; 128K and 256K only after every shorter numerical cell passes (stage1-plan.json ordering)"


def sha256_file(p) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(16 << 20), b""):
            h.update(b)
    return h.hexdigest()


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, indent=1, ensure_ascii=True, default=str).encode() + b"\n"


def with_hash(obj: dict, field: str) -> dict:
    obj = {k: v for k, v in obj.items() if k != field}
    obj[field] = hashlib.sha256(canonical(obj)).hexdigest()
    return obj


def load_plan(root: pathlib.Path) -> dict:
    return json.loads((pathlib.Path(root) / PLAN_FILE).read_text())


def _timeout(cell: dict) -> int:
    fl = cell["flags"]
    ctx = int(fl[fl.index("--max-context") + 1]) if "--max-context" in fl else 0
    if cell["group"] == "performance":
        return TIMEOUT_S["performance"]
    return TIMEOUT_S["long_context"] if ctx >= LONG_CONTEXT else TIMEOUT_S["default"]


def build_commands(plan: dict) -> list[dict]:
    """One engine command per planned cell that launches the engine (flags non-empty). Observe-only memory cells and blocked cells launch nothing."""
    out = []
    for c in plan["cells"]:
        if c["status"] != "planned" or not c["flags"]:
            continue
        pack = plan["packs"][c["pack"]]
        out.append({"id": c["id"], "kind": "engine", "argv": ["${" + plan["engine"]["env_var"] + "}", *c["flags"]], "env": {pack["env_var"]: pack["path"]}, "timeout_s": _timeout(c),
                    "cwd": ".", "pack": c["pack"], "group": c["group"], "outputs": []})
    return out


def split_windows(commands: list[dict]) -> list[dict]:
    """Greedy, order-preserving: a window holds commands while admission + reserve + margin stays within MAX_WINDOW_S. -> [{id, commands, admission_s, expected_s, ceiling_s}]"""
    fixed = STOP_BUDGET_S + GPU_FREE_BUDGET_S
    wins, cur = [], []
    for c in commands:
        if cur and fixed + sum(x["timeout_s"] for x in cur) + c["timeout_s"] + RESERVE_S + MARGIN_S > MAX_WINDOW_S:
            wins.append(cur)
            cur = []
        cur.append(c)
    if cur:
        wins.append(cur)
    res = []
    for i, w in enumerate(wins, 1):
        adm = fixed + sum(x["timeout_s"] for x in w)
        res.append({"id": f"W{i}", "commands": [x["id"] for x in w], "admission_s": adm, "expected_s": fixed // 2 + sum(x["timeout_s"] for x in w) // 2 + RESERVE_S,
                    "ceiling_s": math.ceil((adm + RESERVE_S + MARGIN_S) / 100) * 100})
    return res


def host_steps(root: pathlib.Path) -> list[dict]:
    """The independent restoration verifier and the window deadman path, exactly as the scripts document them. Placeholders are per-window values; the scripts are hashed, not edited."""
    v, w = HOST_SCRIPTS["restoration_verifier"], HOST_SCRIPTS["window"]
    steps = [
        ("host-arm-verifier", [v, "arm", "${MANIFEST}", "${WINDOW}", "${LAUNCH_LOG}", "${SNAPSHOT_OUT}", "${ARM_RECORD}", "${VERDICT_OUT}"]),
        ("host-check-armed", [v, "check-armed", "${ARM_RECORD}", "${MANIFEST}", "${WINDOW}"]),
        ("host-window-run-deadman", [w, "run", "${WINDOW_SECONDS}", "--precheck", "${PRECHECK_CMD}", "--", "${WINDOW_CMD}"]),
        ("host-verify-restoration", [v, "verify", "${MANIFEST}", "${WINDOW}", "${LAUNCH_LOG}", "${SNAPSHOT_OUT}"]),
        ("host-scan-experimental", [v, "scan-experimental"]),
    ]
    return [{"id": i, "kind": "host", "argv": a, "unchanged_script": a[0], "script_sha256": sha256_file(root / a[0]) if (root / a[0]).is_file() else "absent",
             "note": "production-impacting: never run by CPU preparation; run only inside an authorized window"} for i, a in steps]


def engine_identities(root: pathlib.Path, plan: dict) -> list[dict]:
    lock = {}
    for ln in (root / "pins/upstream.lock").read_text().splitlines():
        if "=" in ln and not ln.startswith("#"):
            k, v = ln.split("=", 1)
            lock[k.strip()] = v.strip()
    rec = root / OUT_DIR / "engine-hash-verification.txt"
    verified = {}
    if rec.is_file():
        for ln in rec.read_text().splitlines():
            m = re.match(r"^([0-9a-f]{64})\s+(/nix/store/\S+)", ln)
            if m:
                verified[m.group(2)] = m.group(1)
    e = plan["engine"]
    rows = [{"id": "U7-cuda133", "toolchain": "CUDA 13.3 (initial numerical reference)", "flake_output": e["flake_output"], "store_path": e["store_path"], "bin_sha256": e["bin_sha256"],
             "used_in_stage1": True},
            {"id": "U7-cuda135", "toolchain": "CUDA 13.5 (later isolated comparison; not used in Stage 1)", "flake_output": "basalt-up07-r0d-cuda135",
             "store_path": lock.get("phoenix_up07_r0d_cuda135_store", ""), "bin_sha256": lock.get("phoenix_up07_r0d_cuda135_basalt_sha256", ""), "used_in_stage1": False}]
    for r in rows:
        bin_path = r["store_path"] + "/bin/basalt"
        local = pathlib.Path(bin_path)
        if local.is_file():
            r["sha256_check"] = {"how": "sha256sum here", "value": sha256_file(local), "matches": sha256_file(local) == r["bin_sha256"], "tag": "V"}
        elif bin_path in verified:
            r["sha256_check"] = {"how": f"sha256sum on the nix builder gremlin-1 (record {OUT_DIR}/engine-hash-verification.txt)", "value": verified[bin_path],
                                 "matches": verified[bin_path] == r["bin_sha256"], "tag": "V"}
        else:
            r["sha256_check"] = {"how": "store path not readable here and no builder record", "value": None, "matches": None, "tag": "U"}
    return rows


def pack_identities(root: pathlib.Path, plan: dict, hash_packs: bool) -> list[dict]:
    doc = json.loads((root / OUT_DIR / "fixture_refs.json").read_text())
    refs, source = doc["entries"], pathlib.Path(doc["source"])
    rows = []
    for name, p in sorted(plan["packs"].items()):
        ref = refs.get(p["path"], {})
        row = {"id": name, "path": p["path"], "sha256": ref.get("sha256"), "bytes": ref.get("bytes"), "modified": p["modified"], "source": "fixture_refs.json (hash-pinned read-only reference)"}
        f = next((x for x in (root / p["path"], source / p["path"]) if x.is_file()), None)
        if f is not None:
            row["bytes_on_disk"] = f.stat().st_size
            row["size_matches"] = f.stat().st_size == row["bytes"]
            if hash_packs:
                row["sha256_recomputed"] = sha256_file(f)
                row["hash_matches"] = row["sha256_recomputed"] == row["sha256"]
        rows.append(row)
    return rows


def ledger_identity(root: pathlib.Path) -> dict:
    p = root / LEDGER
    if not p.is_file():
        return {"path": LEDGER, "sha256": None, "tag": "U"}
    text = p.read_text()
    heads = re.findall(r"^## Entry (\S+) \((\w+)\)$", text, re.M)
    return {"path": LEDGER, "bytes": p.stat().st_size, "sha256": sha256_file(p), "entries": len(heads), "last_entry": {"timestamp": heads[-1][0], "kind": heads[-1][1]} if heads else None,
            "scope": "repository copy, read only; the host copy under /var/lib/foxfire/repo/docs is not reachable from this machine [U] and is never written by this package",
            "authorizations_recorded_or_consumed_by_this_package": 0}


def git_head(root: pathlib.Path) -> str:
    return subprocess.run(["git", "-C", str(root), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def build_spec(plan: dict, commands: list[dict]) -> dict:
    binp = plan["engine"]["store_path"] + "/bin/basalt"
    cmds = [{"id": c["id"], "argv": [binp if a == "${" + plan["engine"]["env_var"] + "}" else a for a in c["argv"]], "env": c["env"], "cwd": ".", "timeout_s": c["timeout_s"], "outputs": []}
            for c in commands]
    return {"id": "ignition-stage1-frozen-copy", "backend": "gpu", "authorization_step": "IGNITION-STAGE1 (OPEN: none recorded)", "commands": cmds, "target": "local",
            "write_prefixes": ["results/phoenix/ignition"], "run_dir": "results/phoenix/ignition/stage1-run", "inputs": [{"kind": "file", "path": PLAN_FILE}],
            "budgets": {}, "acceptance": ["every gate of stage1-plan.json passes", "restoration verifier VERIFIED"], "measurements": []}


def freeze_copy(root: pathlib.Path, spec: dict) -> dict:
    import foxfire_env  # noqa: F401
    from foxfire_quantize import executor as xe
    plan = xe.freeze(spec, root=root, hash_inputs=True)  # pure: no execution, no write, no authorization
    return json.loads(plan.to_json())


def blocker(cert: dict) -> str | None:
    if cert["status"] == "CERTIFIED":
        return None
    if cert["status"] == "NOT CERTIFIED":
        return "FLIGHTCHECK certified harness unavailable: " + "; ".join(cert["reasons"])
    if cert["status"] == "NO SUPPORTED COMMANDS":
        return "certified stub harness (FLIGHTCHECK 5926c37) supports 0 of %d generated commands: they are generate-mode argv and generate mode is a GPU-only contract; the commands stay unexecuted until a GPU window" % cert["commands_total"]
    return "stub certification failed for: " + ", ".join(cert["reasons"])


def build_package(root: pathlib.Path, wt: str | None, head: str | None = None, hash_packs: bool = False) -> dict:
    root = pathlib.Path(root)
    plan = load_plan(root)
    commands = build_commands(plan)
    hosts = host_steps(root)
    cert = adapter.certify(wt, commands + hosts)
    wins = split_windows(commands)
    spec = build_spec(plan, commands)
    frozen = freeze_copy(root, spec)
    blk = blocker(cert)
    manifest = {
        "id": "ignition-stage1-authorization", "status": "FROZEN" if blk is None else "NOT FROZEN", "blocker": blk,
        "upstream": {"primary": plan["engine"]["upstream"], "fallback": FALLBACK_UPSTREAM, "release_tag_v0_7_0_adopted": False},
        "local_head": head or git_head(root), "local_head_meaning": "phoenix HEAD at generation, i.e. the parent of the commit that stores this package",
        "engines": engine_identities(root, plan), "packs": pack_identities(root, plan, hash_packs),
        "stage1_plan": {"path": PLAN_FILE, "plan_sha256": plan["plan_sha256"], "file_sha256": sha256_file(root / PLAN_FILE), "cells": len(plan["cells"]), "engine_commands": len(commands)},
        "frozen_plan": {"path": f"{OUT_DIR}/stage1-frozen-plan.json", "plan_sha256": frozen["plan_sha256"], "spec_sha256": frozen["spec_sha256"],
                        "note": "executor.freeze on a spec copy under results/phoenix/ignition; executable hashes are null where the store path is not readable here; the hash also covers this worktree's absolute path"},
        "experiment_order": EXPERIMENT_ORDER, "thresholds": plan["thresholds"], "stop_rules": plan["stop_rules"],
        "windows": wins, "window_rules": {"stop_budget_s": STOP_BUDGET_S, "gpu_free_budget_s": GPU_FREE_BUDGET_S, "protected_restoration_reserve_s": RESERVE_S, "start_margin_s": MARGIN_S,
                                          "max_window_s": MAX_WINDOW_S, "timeouts_s": TIMEOUT_S, "timeout_tag": "H (no Stage 1 measurement exists)",
                                          "expected_rule": "half-timeout rule of WILDFIRE2_AUTHORIZATION_REQUEST.md section 4, kept for comparison only",
                                          "ceiling_rule": "admission + 210 s reserve + 30 s margin, rounded up to 100 s"},
        "outage": {"expected_total_s": sum(w["expected_s"] for w in wins), "absolute_ceiling_total_s": sum(w["ceiling_s"] for w in wins), "windows": len(wins)},
        "commands": [{k: c[k] for k in ("id", "kind", "argv", "env", "timeout_s")} for c in commands], "host_steps": hosts,
        "certification": cert, "ledger": ledger_identity(root), "open_fields": OPEN_FIELDS,
        "free_vram_reserve_mib": 1024, "forbidden": plan["constraints"]["forbidden"],
        "cpu_certification": "see docs/phoenix/IGNITION_PYTEST_FAILURE_LEDGER.md and results/phoenix/ignition/{pytest-*,cuda135-cpu-tests}.txt",
    }
    return {"manifest": with_hash(manifest, "manifest_sha256"), "spec": spec, "frozen": frozen, "certification": cert}


def render_doc(m: dict) -> str:
    st = m["status"]
    L = [f"# IGNITION Stage 1 authorization request ({st})", "",
         f"**Status: {st}.** This document asks for authorization and records none. It permits no GPU use, production stop or engine run; no authorization is recorded or consumed. "
         "Generated by `tools/phoenix/gen_stage1_authorization.py` from `results/phoenix/ignition/stage1-authorization-manifest.json` (authoritative). Evidence tags: [V] verified, [M] prior measurement, [C] calculated, [H] hypothesis, [U] unknown.", ""]
    if m["blocker"]:
        L += [f"**Blocker (why NOT FROZEN):** {m['blocker']} [V, `tools/phoenix/stage1_certify_adapter.py`, `results/phoenix/ignition/stage1-certification.json`].", "",
              "The package is frozen only when every generated engine command the certified stub supports has run against it (at least one) and the rest are documented as GPU-only (docs/phoenix/IGNITION_B4_CONTRACTS.md). Until then no window may be requested.", ""]
    L += ["## 1. Identities", "", f"- Upstream baseline `{m['upstream']['primary']}`; fallback `{m['upstream']['fallback']}`; the v0.7.0 release tag is not adopted [V, pins/upstream.lock].",
          f"- Local commit: `{m['local_head']}` on branch `phoenix`; {m['local_head_meaning']}.",
          f"- Stage 1 plan `{m['stage1_plan']['path']}`: plan_sha256 `{m['stage1_plan']['plan_sha256']}`, file sha256 `{m['stage1_plan']['file_sha256']}`, {m['stage1_plan']['cells']} cells, {m['stage1_plan']['engine_commands']} engine commands.",
          f"- Frozen plan copy `{m['frozen_plan']['path']}`: plan_sha256 `{m['frozen_plan']['plan_sha256']}` ({m['frozen_plan']['note']}).",
          f"- Manifest sha256 (`stage1-authorization-manifest.json`, over its canonical JSON without this field): `{m['manifest_sha256']}`.", "",
          "### Engines", "", "| id | toolchain | store path | bin/basalt SHA-256 | check | in Stage 1 |", "|---|---|---|---|---|---|"]
    for e in m["engines"]:
        c = e["sha256_check"]
        chk = f"[{c['tag']}] {c['how']}: " + ("matches" if c["matches"] else "MISMATCH" if c["matches"] is False else "not checked")
        L.append(f"| {e['id']} | {e['toolchain']} | `{e['store_path']}` | `{e['bin_sha256']}` | {chk} | {'yes' if e['used_in_stage1'] else 'no'} |")
    L += ["", "### Packs (never modified)", "", "| id | path | SHA-256 | bytes | source |", "|---|---|---|---|---|"]
    for p in m["packs"]:
        extra = ""
        if "size_matches" in p:
            extra = f"; size on disk {'matches' if p['size_matches'] else 'DIFFERS'} [V]"
        if "hash_matches" in p:
            extra += f"; recomputed hash {'matches' if p['hash_matches'] else 'DIFFERS'} [V]"
        L.append(f"| {p['id']} | `{p['path']}` | `{p['sha256']}` | {p['bytes']:,} | {p['source']}{extra} |")
    L += ["", "### Host ledger (read only)", "", f"- `{m['ledger']['path']}`: sha256 `{m['ledger'].get('sha256')}`, {m['ledger'].get('bytes', 0):,} bytes, {m['ledger'].get('entries')} entries, last entry "
          f"`{(m['ledger'].get('last_entry') or {}).get('timestamp')}` ({(m['ledger'].get('last_entry') or {}).get('kind')}). {m['ledger'].get('scope', '')}", "",
          "## 2. Experiment order", "", m["experiment_order"] + ".", "", "| cell | pack | timeout s | window |", "|---|---|---:|---|"]
    win_of = {cid: w["id"] for w in m["windows"] for cid in w["commands"]}
    for c in m["commands"]:
        L.append(f"| {c['id']} | `{c['env'].get('FOXFIRE_PACK', '').split('/')[-1]}` | {c['timeout_s']} | {win_of.get(c['id'])} |")
    L += ["", "Observe-only memory cells (M-01 to M-11) read inside the numerical cells and launch no engine; S1-20 is blocked (no RATFIRE/FOXFIRE corpus locally) and does not gate the start of the window [V, IGNITION_STAGE1_PLAN.md]. A Stage 1 pass without S1-20 is not a promotion basis: synthetic retrieval alone must not promote a candidate, so promotion stays open until a coding-agent corpus cell has run [per directive section 5].", "",
          "## 3. Thresholds and stop conditions", "", "Thresholds are data in the plan and were fixed before any run.", "", "| threshold | definition |", "|---|---|"]
    for k, v in m["thresholds"].items():
        L.append(f"| {k} | {v.get('what') or v.get('source') or json.dumps(v, sort_keys=True)[:200]} |")
    L += ["", "| stop | rule | action |", "|---|---|---|"]
    for r in m["stop_rules"]:
        L.append(f"| {r['id']} | {r['rule']} | {r['action']} |")
    r = m["window_rules"]
    L += ["", f"Free-VRAM reserve {m['free_vram_reserve_mib']} MiB retained. Forbidden: {m['forbidden']['sessions']} sessions x {m['forbidden']['context_per_session']:,} positions ({m['forbidden']['reason']}).", "",
          "## 4. Outage and windows", "",
          f"Each window is its own single-use authorization. Rules: stop {r['stop_budget_s']} s, GPU release {r['gpu_free_budget_s']} s, protected restoration reserve {r['protected_restoration_reserve_s']} s, start margin "
          f"{r['start_margin_s']} s, window cap {r['max_window_s']} s. Step timeouts are [H] ({r['timeouts_s']}); {r['expected_rule']}; ceiling = {r['ceiling_rule']}.", "",
          "| window | cells | admission s | expected s | absolute outage ceiling s |", "|---|---|---:|---:|---:|"]
    for w in m["windows"]:
        L.append(f"| {w['id']} | {w['commands'][0]} to {w['commands'][-1]} ({len(w['commands'])}) | {w['admission_s']:,} | {w['expected_s']:,} | {w['ceiling_s']:,} |")
    o = m["outage"]
    L += ["", f"Total over {o['windows']} windows: expected {o['expected_total_s']:,} s, absolute ceiling {o['absolute_ceiling_total_s']:,} s [C on H]. Later windows run only if every gate of the earlier ones passed.", "",
          "## 5. Restoration steps (unchanged scripts)", "", "| step | argv | script sha256 |", "|---|---|---|"]
    for h in m["host_steps"]:
        L.append(f"| {h['id']} | `{' '.join(h['argv'])}` | `{h['script_sha256']}` |")
    L += ["", "The independent restoration verifier and the `qwen4-window.sh` deadman path are not edited, wrapped or weakened. GPU execution waits for FLIGHTCHECK to release the hardware, Inkling to be restored and the verifier to pass.", "",
          "## 6. Certification evidence", "", "- CPU certification (FEAT-001): " + m["cpu_certification"] + ".",
          f"- Stub certification: **{m['certification']['status']}** ({m['certification']['commands_total']} engine commands; host steps not run: {len(m['certification']['host_steps_not_run'])}).", ""]
    if m["certification"]["reasons"]:
        L += ["  Reasons: " + "; ".join(m["certification"]["reasons"]) + ".", ""]
    L += ["## 7. Open fields (owner)", ""] + [f"- `{k}`: {v}" for k, v in sorted(m["open_fields"].items())]
    return "\n".join(L) + "\n"


def write_package(root: pathlib.Path, pkg: dict, out_dir: pathlib.Path, doc: pathlib.Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    doc.parent.mkdir(parents=True, exist_ok=True)
    for name, obj in (("stage1-spec.json", pkg["spec"]), ("stage1-frozen-plan.json", pkg["frozen"]), ("stage1-certification.json", pkg["certification"]),
                      ("stage1-authorization-manifest.json", pkg["manifest"])):
        (out_dir / name).write_bytes(canonical(obj))
    doc.write_text(render_doc(pkg["manifest"]))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--flightcheck-repo", default=os.environ.get("FLIGHTCHECK_REPO") or adapter.default_repo())
    ap.add_argument("--head")
    ap.add_argument("--out-dir", default=OUT_DIR)
    ap.add_argument("--doc", default=DOC)
    ap.add_argument("--hash-packs", action="store_true", help="recompute the pack SHA-256 (89 GB read)")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    od, doc = pathlib.Path(a.out_dir), pathlib.Path(a.doc)
    od, doc = (od if od.is_absolute() else root / od), (doc if doc.is_absolute() else root / doc)
    pkg = build_package(root, a.flightcheck_repo, a.head, a.hash_packs)
    write_package(root, pkg, od, doc)
    m = pkg["manifest"]
    print(f"{m['status']}: manifest_sha256={m['manifest_sha256']} frozen_plan_sha256={m['frozen_plan']['plan_sha256']} windows={len(m['windows'])}" + (f"\nblocker: {m['blocker']}" if m["blocker"] else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
