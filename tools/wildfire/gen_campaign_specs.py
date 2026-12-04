#!/usr/bin/env python3
"""WILDFIRE campaign generator: every frozen spec, in order, and results/wildfire/campaign/frozen-plans.json. Deterministic; CPU only; records no authorization.
Order (docs/WILDFIRE_CAMPAIGN.md): 1 wf-01 FL-04 v2 | 2 wf-02 MTP/speculation (server, --draft-log counters) | 3 wf-03 unprofiled baseline | 4 wf-04 FL-03 v2 token parity
(serve_probe_v3 on the server candidate) | 5 wf-05 Nsight Systems stage 1 | 6 wf-06 CUDA 13.3 vs 13.5 | 7 wf-07 native FP4 candidate (FEAT-002 produced a compilable one).
wf-08 (Nsight Compute stage 2) is a template for a later window: its kernel filter comes from wf-05, so it is listed and never frozen.
Each plan gets its own experiment id, authorization step `gpu:<id>`, run directory `${FOXFIRE_RUN_ROOT}/executor-<id>` (a window's run root is created once and
shared by the plans of that window), spec file `recipes/foxfire/wildfire/campaign/<id>.yaml` and hash. A plan whose worst-case duration exceeds what qwen4-window.sh
can run at all (MAX_WINDOW 7,200 s minus the window overhead) is split into parts at step boundaries, keeping a guarded step with the step it calibrates on.
Plan hash. The executor hashes the 44 GB pack and the engine tree; those exist only on the host. `plan_sha256_precomputed` is executor.freeze with the host variable values,
the host repository root and hash_inputs=False (the Python version is pinned to the host's 3.14.10): it detects drift of the spec text and the plan layout and
is NOT the hash an authorization may name. `plan_sha256` is null here; `campaign.py freeze` on the host fills it with hash_inputs=True, exactly as FL-01 did.
Windows. tools/wildfire/partition.py with the cap parameter (default: the largest FIRST LIGHT window, 1,580 s; the owner may change it with --cap). The run root of a
window is a plan variable, so the plan hashes depend on the cap; changing it means regenerating."""
from __future__ import annotations
import argparse
import hashlib
import json
import pathlib
import sys
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
for d in ("tools", "tools/firstlight", "tools/wildfire"):
    sys.path.insert(0, str(ROOT / d))
import foxfire_env  # noqa: E402,F401
import campaign as cp  # noqa: E402
import gen_baseline_specs as g03  # noqa: E402
import gen_specs as gs  # noqa: E402
import gen_wf01_spec as g01  # noqa: E402
import gen_wf05_08_specs as g05  # noqa: E402
import gen_wf06_spec as g06  # noqa: E402
import gen_wf07_spec as g07  # noqa: E402
import partition as part  # noqa: E402
from foxfire_quantize import executor as xe  # noqa: E402

CAMPAIGN_ID = "wildfire-foxfire-v1"
OUT_DIR = ROOT / "recipes" / "foxfire" / "wildfire" / "campaign"
MANIFEST = ROOT / "results" / "wildfire" / "campaign" / "frozen-plans.json"
HOST_REPO = pathlib.Path("/var/lib/foxfire/repo")
HOST_PYTHON = "3.14.10"
HOST_RUNS = "/var/lib/foxfire/runs"
ENGINES = {   # out paths from `nix eval .#packages.x86_64-linux.<output>.outPath` (same nixpkgs pin); `built` says whether the output exists on the builder
    "control": {"flake_output": "basalt", "out": "/nix/store/fz9bdvysna2saxp9kzy99znlsfn0pgrm-basalt-qwen4-0.6.2", "built": True,
                "closure_manifest": "results/firstlight/closure-manifest.txt"},
    "server": {"flake_output": "basalt-server", "out": "/nix/store/gr9d77ghd0iq4snw2snl0xwrxiikc78m-basalt-qwen4-server-0.6.2", "built": False,
               "closure_manifest": "results/wildfire/closure/server-closure-manifest.txt"},
    "fp4": {"flake_output": "basalt-fp4-candidate", "out": "/nix/store/iaj996pabhasjgv6am6zbkph8f0kjm8n-basalt-qwen4-fp4-candidate-0.6.2", "built": True,
            "closure_manifest": "results/wildfire/closure/fp4-closure-manifest.txt"},
}
HOST_VARS = {
    "FOXFIRE_PACK": "/var/lib/foxfire/packs/qwen4-radixark-nvfp4-text.basalt",
    "FOXFIRE_PY": "/nix/store/lrbl9zw21sx5x1pgnbm4ll8nnrkls1z9-python3-3.14.10-env/bin/python3",
    "FOXFIRE_SERVE_PY": "/nix/store/mq61277ykd8r0ch4xd4y2bwz15kkr4sr-python3-3.14.10-env",
    "FOXFIRE_REPO_ROOT": str(HOST_REPO),
    "FOXFIRE_NSYS_BIN": "/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425/bin/nsys",
    "FOXFIRE_NSYS_ROOT": "/nix/store/3zhw2mh5w7jdfxsbrm12jk9ldwry6jlm-cuda13.3-nsight_systems-2026.1.3.425",
    "FOXFIRE_ENGINE_BIN_135": "/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2/bin/basalt",
    "FOXFIRE_ENGINE_ROOT_135": "/nix/store/5c5m225dhrflyzigmwx4l4if8kmm7m33-basalt-qwen4-0.6.2",
    "FOXFIRE_CLOSURE_MANIFEST_135": "/var/lib/foxfire/repo/results/wildfire/closure/cuda135-closure-manifest.txt",
    "FOXFIRE_ENCODER_DIR": "/var/lib/foxfire/checkpoint/qwen4",      # ASSUMED path: staging must place the checkpoint's encoding_qwen4.py here (blocker if absent)
}
PRECOMPUTED_ASSUMPTIONS = ["FOXFIRE_ENCODER_DIR (host path of the checkpoint directory holding encoding_qwen4.py is not known to this repository)",
                           "closure manifests of the server, fp4 and 13.5 engines (staged later; control uses results/firstlight/closure-manifest.txt)"]
MEMORY = {"host_mib_max": 48 * 1024, "gpu_mib_max": 31 * 1024}       # the specs' own budgets: host_memory_gib 48, gpu_memory_gib 31 (5090: 32,607 MiB)


# ---------------------------------------------------------------- the seven specs
def _keep_exp(fn):
    def w(*a, **k):
        saved = gs.EXP
        try:
            return fn(*a, **k)
        finally:
            gs.EXP = saved
    return w


def _server_step(label, spec, port, checks, max_ctx, max_tokens, run, probe="serve_probe_v2.py", draft_log=False, env=None):
    st = gs.serve_step(label, spec, port, checks, max_ctx, max_tokens, run)
    st["argv"][1] = f"tools/firstlight/{probe}"
    if draft_log:
        path = f"{gs.RUN}/{run}/{label}.draft.log"
        st["argv"] += ["--draft-log", path]
        st["outputs"].append(path)
    if env:
        st["env"].update(env)
    return st


@_keep_exp
def build_wf02() -> dict:
    steps = [{"id": "version", "argv": ["${FOXFIRE_ENGINE_BIN}", "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": 60},
             _server_step("mtp_off", 0, 18190, "tokenize,completion", 8192, 64, "wf-02", draft_log=True),
             _server_step("mtp_on", 2, 18190, "tokenize,completion", 8192, 64, "wf-02", draft_log=True)]
    spec = gs.base("wf-02-mtp-speculation", "FL-02 v2: the same prompt through the control server with speculation off (--spec 0) and on (--spec 2), with the server's "
                   "--draft-log (per-window width, accepted drafts, lookup share, pre/window/post milliseconds) and /metrics counters for tools/wildfire/spec_counters.py", 1.4,
                   steps, [{"kind": "file", "path": "tools/wildfire/spec_counters.py"}],
                   ["both servers become healthy and exit on SIGINT",
                    "greedy completion text identical with MTP off and on, or the first divergence position is reported",
                    "spec_counters.py reconciles /metrics and the draft log of mtp_on (violations listed, never hidden); mtp_off has no speculation windows",
                    "no throughput number from this plan is a production figure"], serve=True)
    return spec


@_keep_exp
def build_wf04() -> dict:
    steps = [_server_step("mtp_on_encoder", 2, 18191, "tokenize,injection,template,completion,json,tool", 16384, 96, "wf-04", probe="serve_probe_v3.py",
                          env={"BASALT_QWEN4_ENCODER_DIR": "${FOXFIRE_ENCODER_DIR}"})]
    spec = gs.base("wf-04-fl03-v2-token-parity", "FL-03 v2: server /tokenize parity with the authoritative Qwen4 encoder on the server candidate (patch 0002, "
                   "BASALT_QWEN4_ENCODER_DIR set), reserved-spelling injection controls, structured JSON, tool-call parsing, short decode", 1.0, steps,
                   [{"kind": "file", "path": "tools/firstlight/serve_probe_v3.py"}, {"kind": "file", "path": "${FOXFIRE_ENCODER_DIR}/encoding_qwen4.py"}],
                   ["server /tokenize ids equal the encoder ids for all four prompts, or each difference is reported",
                    "the injection check reports every reserved spelling in user, system and tool data as ordinary pieces (all_ok true), with a control id found",
                    "chat completion with response_format yields valid JSON", "tool call parses to one get_weather call with a city",
                    "/v1/completions string prompts and media requests do not use the encoder (documented limit)"], serve=True)
    spec["variables"] = list(spec["variables"]) + ["FOXFIRE_ENCODER_DIR"]
    return spec


PLANS = [  # order, id, builder, engine role, ports, staging prerequisites
    (1, "wf-01-fl04-v2", g01.build, "control", [], []),
    (2, "wf-02-mtp-speculation", build_wf02, "control", [18190], []),
    (3, "wf-03-baseline-unprofiled", g03.build, "control", [], ["fixed_coding_128K and fixed_coding_256K self-skip when their allocation precheck fails"]),
    (4, "wf-04-fl03-v2-token-parity", build_wf04, "server", [18191],
     ["build and stage .#basalt-server (out path known, not built on the builder)", "FOXFIRE_ENCODER_DIR: checkpoint directory with encoding_qwen4.py on the host"]),
    (5, "wf-05-nsys-stage1", g05.build_stage1, "control", [], ["stage .#nsight-closure (pins/nsight.lock) on the host", "RmProfilingAdminOnly=1: nsys is expected to work unprivileged for CUDA traces; ncu (wf-08) needs root"]),
    (6, "wf-06-cuda133-vs-135", g06.build, "control", [], ["stage the CUDA 13.5 closure (docs/CUDA135_STATIC_AUDIT.md) and export FOXFIRE_*_135"]),
    (7, "wf-07-fp4-dispatch-candidate", g07.build, "fp4", [], ["stage .#basalt-fp4-candidate on the host and write its closure manifest"]),
]
TEMPLATES = [{"experiment_id": "wf-08-ncu-stage2", "frozen": False, "requires": "results of wf-05-nsys-stage1 (report.py select-for-ncu fills FOXFIRE_NCU_KERNEL_REGEX)",
              "spec_path": "recipes/foxfire/wildfire/wf-08-ncu-stage2.yaml", "root_required": True,
              "note": "ncu needs root on the host (RmProfilingAdminOnly=1): a separate decision and window; no plan hash exists"}]


# ---------------------------------------------------------------- splitting
def _calib_dep(step: dict) -> str | None:
    a = step["argv"]
    if "--guard-calib-gpu-jsonl" in a:
        return pathlib.PurePosixPath(a[a.index("--guard-calib-gpu-jsonl") + 1]).name.removesuffix(".stdout.gpu.jsonl")
    return None


def group_steps(commands: list[dict]) -> list[list[dict]]:
    """Atomic groups in order: a step that calibrates on an earlier step joins that step's group (it must run in the same window and run root)."""
    by_id = {c["id"]: c for c in commands}
    groups: list[list[dict]] = []
    home: dict[str, list[dict]] = {}
    for c in commands:
        dep = _calib_dep(c)
        if dep and dep in by_id:
            home[dep].append(c)
            home[c["id"]] = home[dep]
            continue
        g = [c]
        groups.append(g)
        home[c["id"]] = g
    return groups


def split_spec(spec: dict, max_plan_s: int) -> list[dict]:
    """One spec or, when its worst case exceeds max_plan_s, parts at group boundaries. The `version` command is the head of every part."""
    cmds = spec["commands"]
    total = part.plan_estimate_s([c["timeout_s"] for c in cmds])
    if total <= max_plan_s:
        return [spec]
    head = [c for c in cmds if c["id"] == "version"]
    body = [c for c in cmds if c["id"] != "version"]
    base_s = sum(c["timeout_s"] for c in head) + part.FREEZE_S + part.PLAN_RELEASE_S
    parts, cur, cur_s = [], [], base_s
    for g in group_steps(body):
        gs_s = sum(c["timeout_s"] for c in g)
        if cur and cur_s + gs_s > max_plan_s:
            parts.append(cur)
            cur, cur_s = [], base_s
        cur += g
        cur_s += gs_s
    if cur:
        parts.append(cur)
    out = []
    for i, cs in enumerate(parts, 1):
        s = json.loads(json.dumps(spec))
        s["id"] = f"{spec['id']}-p{i}"
        s["authorization_step"] = f"gpu:{s['id']}"
        s["commands"] = json.loads(json.dumps(head + cs))
        s["description"] = f"{spec['description']} [part {i} of {len(parts)}: {', '.join(c['id'] for c in cs)}]"
        s["budgets"] = {**s["budgets"], "wall_time_hours": round(sum(c["timeout_s"] for c in s["commands"]) / 3600, 2)}
        out.append(s)
    return out


def finalize(spec: dict) -> dict:
    s = json.loads(json.dumps(spec))
    s["run_dir"] = f"{gs.RUN}/executor-{s['id']}"
    s["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    return s


# ---------------------------------------------------------------- precomputed freeze
def host_env(plan_role: str, run_root: str, spec_vars: list[str]) -> dict[str, str]:
    eng = ENGINES[plan_role]
    env = dict(HOST_VARS)
    env.update({"FOXFIRE_ENGINE_BIN": eng["out"] + "/bin/basalt", "FOXFIRE_ENGINE_ROOT": eng["out"],
                "FOXFIRE_CLOSURE_MANIFEST": f"{HOST_REPO}/{eng['closure_manifest']}", "FOXFIRE_RUN_ROOT": run_root})
    missing = [v for v in spec_vars if v not in env]
    if missing:
        raise KeyError(f"host variables missing for {missing}")
    return {v: env[v] for v in spec_vars}


def precompute(spec: dict, role: str, run_root: str) -> str:
    """executor.freeze at this checkout with the host variable values and hash_inputs=False, then the body is normalised to the host layout: the repository root
    becomes /var/lib/foxfire/repo, every input and executable counts as present (the host has them), Python is the host's. Hashes are the executor's own `_canonical`."""
    env = host_env(role, run_root, list(spec.get("variables", [])))
    saved_v = sys.version
    sys.version = HOST_PYTHON + " (host)"
    try:
        with cp.overlay(env):
            body = json.loads(json.dumps(xe.freeze(spec, root=ROOT, hash_inputs=False).body, default=str))
    finally:
        sys.version = saved_v
    fix = lambda v: v.replace(str(ROOT), str(HOST_REPO)) if isinstance(v, str) else v
    for key in ("commands", "rollback_commands"):
        for c in body[key]:
            c["cwd"] = fix(c["cwd"])
            for ek in ("executable", "wrapped_executable"):
                if ek in c:
                    c[ek]["path"] = c["argv"][0] if ek == "executable" else c["argv"][c["argv"].index("--") + 1]
    for i in body["inputs"]:
        i.pop("missing", None)
        i["path"] = fix(i["path"])
    body["boundaries"] = {k: fix(v) for k, v in body["boundaries"].items()}
    return xe.hashlib.sha256(xe._canonical(body)).hexdigest()


def window_run_root(idx: int) -> str:
    return f"{HOST_RUNS}/wf-w{idx}-r1"


def ports_of(spec: dict) -> list[int]:
    out = []
    for c in spec["commands"]:
        if "--port" in c["argv"]:
            out.append(int(c["argv"][c["argv"].index("--port") + 1]))
    return sorted(set(out))


# ---------------------------------------------------------------- build everything
def build(cap_s: int = part.DEFAULT_CAP_S, out_dir: pathlib.Path = OUT_DIR) -> dict:
    max_plan_s = part.MAX_WINDOW_S - part.Budgets().overhead_s
    entries = []          # (order, spec, role, ports, staging, forced_split_from)
    for order, eid, builder, role, ports, staging in PLANS:
        spec = _keep_exp(builder)()
        if spec["id"] != eid:
            raise AssertionError(f"{eid}: builder produced {spec['id']}")
        parts = split_spec(spec, max_plan_s)
        for s in parts:
            entries.append((order, finalize(s), role, ports, staging, eid if len(parts) > 1 else None))
    estimates = [(s["id"], part.plan_estimate_s([c["timeout_s"] for c in s["commands"]])) for _, s, *_ in entries]
    windows = part.partition(estimates, cap_s)
    win_of = {pid: w.index for w in windows for pid in w.plans}
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.yaml"):
        old.unlink()
    plans = []
    for (order, s, role, ports, staging, split_from), (_, est) in zip(entries, estimates):
        w = win_of[s["id"]]
        rr = window_run_root(w)
        head = (f"# WILDFIRE campaign plan {s['id']} (engine role {role}; window {w} at cap {cap_s} s). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                "# Generated by tools/wildfire/gen_campaign_specs.py. Do not edit.\n")
        path = out_dir / f"{s['id']}.yaml"
        path.write_text(head + yaml.safe_dump(s, sort_keys=False, width=200))
        reloaded = yaml.safe_load(path.read_text())
        plans.append({"order": order, "experiment_id": s["id"], "authorization_step": s["authorization_step"], "engine_role": role,
                      "spec_path": f"recipes/foxfire/wildfire/campaign/{s['id']}.yaml", "spec_sha256": cp.spec_canonical_sha256(reloaded),
                      "plan_sha256_precomputed": precompute(reloaded, role, rr), "plan_sha256": None, "window": w, "run_root": rr,
                      "run_dir": f"{rr}/executor-{s['id']}", "estimate_s": est, "steps": [c["id"] for c in s["commands"]],
                      "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]}, "memory": dict(MEMORY), "ports": ports,
                      "required_evidence": cp.required_evidence(reloaded), "staging_prerequisites": staging, "split_from": split_from,
                      "engine": {"role": role, **{k: ENGINES[role][k] for k in ("flake_output", "out", "built")}}})
    wins = []
    for w in windows:
        d = w.to_dict()
        d["run_root"] = window_run_root(w.index)
        wins.append(d)
    return {"schema": 1, "campaign_id": CAMPAIGN_ID, "base_commit": "0afc51f", "precomputed": True, "host_frozen": False,
            "cap": {"default_s": part.DEFAULT_CAP_S, "used_s": cap_s, "owner_may_change": True,
                    "basis": "largest window FIRST LIGHT budgeted (1,580 s; achieved outages 12, 54 and 67 s); plan hashes depend on the cap through the run root"},
            "budgets": {"stop_s": part.STOP_BUDGET_S, "gpu_free_s": part.GPU_FREE_BUDGET_S, "kill_grace_s": part.KILL_GRACE_S, "restore_s": part.RESTORE_BUDGET_S,
                        "overhead_s": part.Budgets().overhead_s, "freeze_s": part.FREEZE_S, "plan_release_s": part.PLAN_RELEASE_S, "max_window_s": part.MAX_WINDOW_S,
                        "estimate": "sum of step timeouts + freeze + engine release; every step is counted at its timeout"},
            "precomputed_assumptions": PRECOMPUTED_ASSUMPTIONS, "host_python": HOST_PYTHON, "host_vars": {k: v for k, v in sorted(HOST_VARS.items())},
            "plans": plans, "windows": wins, "templates": TEMPLATES,
            "omitted": [], "conditional": {"fixed_coding_128K/256K": "inside wf-03 parts: each runs behind the allocation precheck and prints `skipped` when refused",
                                           "wf-07": "included: FEAT-002 produced a compilable candidate (patch 0003, built on gremlin-1)"}}


def alt_caps(caps=(1580, 3600, 7200)) -> dict:
    """Window counts at other caps, from the same plan estimates (no files written)."""
    max_plan_s = part.MAX_WINDOW_S - part.Budgets().overhead_s
    est = []
    for _, eid, builder, *_ in PLANS:
        for s in split_spec(_keep_exp(builder)(), max_plan_s):
            est.append((s["id"], part.plan_estimate_s([c["timeout_s"] for c in s["commands"]])))
    return {str(c): {"windows": len(w), "exceeding_cap": sum(x.exceeds_cap for x in w), "layout": [x.to_dict() for x in w]} for c in caps for w in [part.partition(est, c)]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cap", type=int, default=part.DEFAULT_CAP_S, help="maximum outage per window in seconds (default: FIRST LIGHT's largest budget; owner may change)")
    a = ap.parse_args(argv)
    m = build(a.cap)
    m["alternative_caps"] = alt_caps()
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    print(f"wrote {MANIFEST.relative_to(ROOT)}: {len(m['plans'])} plans, {len(m['windows'])} windows at cap {a.cap} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
