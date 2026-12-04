#!/usr/bin/env python3
"""COMBUSTION Campaign R (RECONNAISSANCE): small frozen plans in ONE window with one absolute deadline. Deterministic; CPU only; records no authorization.
Writes recipes/foxfire/wildfire/campaign-r/<id>.yaml and results/wildfire/campaign-r/frozen-plans.json (same schema as gen_campaign_specs.py, read by
tools/wildfire/campaign.py and tools/deploy/qwen4-campaign.sh unchanged).

Window semantics. The window's total_s is the owner's outage cap (1,800 s), not the sum of plan worst cases. The controller launches a plan only while
its worst case still fits before the restore budget (campaign.py: remaining < estimate_s -> not_started, authorization unconsumed), so plans that do not
fit are deferred with their evidence boundary intact; completed plans keep their evidence.

Budgets come from FIRST LIGHT measurements (docs/FL01_RESULTS.md, results/firstlight/fl-01-r2/window/): Inkling stop 4 to 6 s, restore and verify 3 to 6 s,
plan re-freeze about 27 s (executor 29.5 s total minus 4 steps), warm engine load 17.8 s including 11.8 s first-use, decode 251 to 258 tok/s.
Step worst case = 90 s (3x the measured load plus first use) + prompt / 500 tok/s (a floor; no long-prompt rate is measured yet) + new / 20 tok/s.
Plan worst case = steps + FREEZE_S (60 s, 2x measured) + RELEASE_S (30 s). Expected values use 2,000 tok/s prefill and 200 tok/s decode and are
labelled as assumptions until Campaign R measures them.

Every engine step runs through tools/wildfire/baseline_harness.py (fl_step.py plus power, SM/memory clocks, temperature, host RSS). Fixed-length
generation (no --eos-ids) so outputs are comparable across cells. Generate mode is one process per cell; the serve-mode `--prefill` behaviour that a
shared warm process would need is unobserved, so warm reuse is limited to the page cache (recorded per step), not a shared process."""
from __future__ import annotations
import json
import math
import pathlib
import sys
import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
for d in ("tools", "tools/firstlight", "tools/wildfire", "tools/wildfire/nsight"):
    sys.path.insert(0, str(ROOT / d))
import foxfire_env  # noqa: E402,F401
import campaign as cp  # noqa: E402
import gen_campaign_specs as gcs  # noqa: E402
import gen_specs as gs  # noqa: E402
import partition as part  # noqa: E402

CAMPAIGN_ID = "combustion-r-v1"
OUT_DIR = ROOT / "recipes" / "foxfire" / "wildfire" / "campaign-r"
MANIFEST = ROOT / "results" / "wildfire" / "campaign-r" / "frozen-plans.json"
CAP_S = 1800
FREEZE_S, RELEASE_S = 60, 30
RUN_ROOT = f"{gcs.HOST_RUNS}/cr-w1-r1"
IDS = "results/wildfire/ids"
HARNESS = "tools/wildfire/baseline_harness.py"
PROMPT_TOKENS = {"8K": 7663, "16K": 15799, "32K": 32250}           # results/wildfire/ids/coding_*.txt
MIN_CHUNKS = 3                                                       # a sweep prompt holds at least this many chunks
CONTEXT = {"8K": 8192, "16K": 16384, "32K": 32768}
EXPECT = ["experts live in VRAM", "session is up", "prompt experts", "fused flat NVFP4", "MMQ|mmq", "NVFP4|nvfp4"]
HOST = {"hostname": "esnixi", "booted_nixos_generation": 485, "booted_system": "/nix/store/vhvk2l7ywk5phbx92glbbacm4wjk2ikk-nixos-system-esnixi-27.05.20261201.c555305",
        "current_nixos_generation": 487, "current_system": "/nix/store/5456gnsknnsmda803sbymkzn0mzvb2ij-nixos-system-esnixi-27.05.20261201.c555305",
        "nvidia_driver": "620.85.02", "kernel": "7.3.7", "gpu": "NVIDIA GeForce RTX 5090 GPU-e01f787f-ca21-d5f8-9c7a-be4a6d531f62 (the only NVIDIA GPU)",
        "recorded": "2026-12-04: owner rebooted into generation 485 at 13:02 (confirmed as the WILDFIRE baseline) and switched live to 487 at 13:34; "
                    "plan hashes do not depend on the generation, the window records production identity at T0"}
MEASURED = {"stop_s": [4, 3, 4], "restore_verify_s": [3, 3, 6], "outage_s": [12, 54, 67], "freeze_s_approx": 27, "warm_load_step_s": 17.8,
            "first_use_prefill_ms": 11780, "decode_tok_s": [258, 251], "source": "results/firstlight/fl-01-r2/window/outage-*.txt, docs/FL01_RESULTS.md"}


def ceil10(x: float) -> int:
    return int(math.ceil(x / 10.0) * 10)


def worst_s(prompt: int, new: int) -> int:
    return ceil10(90 + prompt / 500 + new / 20)


def expected_s(prompt: int, new: int) -> float:
    return round(25 + prompt / 2000 + new / 200, 1)


def engine_args(length: str, *, chunk: int = 256, kv: str = "fp16", new: int = 32, extra: list[str] | None = None) -> list[str]:
    return (["--max-context", str(CONTEXT[length]), "--kv", kv, "--spec", "2", "--prefill", str(chunk), "--greedy", "--gpu", "0",
             "--vram-reserve-mib", "1024", "--expert-profile", gs.PROFILE] + (extra or []) + ["--max-new", str(new)])


def hstep(eid: str, name: str, length: str, args: list[str], new: int) -> dict:
    run = f"{gs.RUN}/{eid}"
    argv = ["${FOXFIRE_PY}", HARNESS, "run", "--step", name, "--smi-interval", "0.5", "--mkdir", f"{gs.RUN}/home", "--mkdir", f"{gs.RUN}/tmp",
            "--mkdir", run, "--stdout-file", f"{run}/{name}.stdout", "--stderr-file", f"{run}/{name}.stderr"]
    for e in EXPECT:
        argv += ["--expect", e]
    argv += ["--", "${FOXFIRE_ENGINE_BIN}", "--model", "${FOXFIRE_PACK}", "--tokens-file", f"{IDS}/coding_{length}.txt"] + args
    return {"id": name, "argv": argv, "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": worst_s(PROMPT_TOKENS[length], new),
            "outputs": [f"{run}/{name}.stdout", f"{run}/{name}.stderr", f"{run}/{name}.stdout.gpu.jsonl"],
            "_expected_s": expected_s(PROMPT_TOKENS[length], new)}


def version() -> dict:
    return {"id": "version", "argv": ["${FOXFIRE_ENGINE_BIN}", "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True, "timeout_s": 30,
            "_expected_s": 1.0}


def nsys_step(eid: str, name: str, length: str, args: list[str], new: int, duration: int) -> dict:
    st = hstep(eid, name, length, args, new)
    out = f"{gs.RUN}/{eid}/{name}"
    prof = ["${FOXFIRE_NSYS_BIN}", "profile", "--trace=cuda,nvtx,osrt", "--cuda-graph-trace=node", "--sample=none", "--cpuctxsw=none",
            f"--duration={duration}", "--force-overwrite=true", "--export=sqlite", "-o", out]
    a = st["argv"]
    i = a.index("${FOXFIRE_ENGINE_BIN}")
    st["argv"] = a[:i] + prof + ["--"] + a[i:]
    st["outputs"] += [f"{out}.nsys-rep", f"{out}.sqlite"]
    st["timeout_s"] = ceil10(1.5 * st["timeout_s"] + 30)             # tracing overhead plus the sqlite export
    st["_expected_s"] = round(2 * st["_expected_s"] + 30, 1)
    return st


def spec(eid: str, desc: str, steps: list[dict], acceptance: list[str], extra_inputs: list[dict] | None = None, nsys: bool = False) -> dict:
    lengths = sorted({c["argv"][c["argv"].index("--tokens-file") + 1] for c in steps if "--tokens-file" in c["argv"]})
    inputs = [{"kind": "file", "path": p} for p in lengths] + [{"kind": "file", "path": f} for f in
                                                                (HARNESS, "tools/wildfire/spec_counters.py", "tools/quantize/kv_alloc.py")]
    s = gs.base(eid, desc, round(sum(c["timeout_s"] for c in steps) / 3600, 2), steps, inputs + (extra_inputs or []), acceptance)
    if nsys:
        s["variables"] = list(s["variables"]) + ["FOXFIRE_NSYS_BIN", "FOXFIRE_NSYS_ROOT"]
        s["inputs"].append({"kind": "tree", "path": "${FOXFIRE_NSYS_ROOT}"})
    s["authorization_step"] = f"gpu:{eid}"
    return gcs.finalize(s)


def sweep_lengths(chunk: int) -> list[str]:
    """Prompts substantially longer than the chunk: at least MIN_CHUNKS full chunks."""
    return [n for n in ("8K", "16K", "32K") if PROMPT_TOKENS[n] >= MIN_CHUNKS * chunk]


def sweep(chunk: int, order_note: str) -> dict:
    eid = f"cr-04-prefill-c{chunk}"
    lengths = sweep_lengths(chunk)
    steps = [version()] + [hstep(eid, f"pf_{n}_c{chunk}", n, engine_args(n, chunk=chunk, extra=["--stats"]), 32) for n in lengths]
    toks = ", ".join(f"{PROMPT_TOKENS[n]:,}" for n in lengths)
    return spec(eid, f"Control-engine prefill chunk sweep, chunk {chunk}: coding prompts of {toks} tokens (each at least 3 chunks long; the "
                f"final partial chunk is (n-1) mod {chunk} tokens and runs MMQ when below 1,024), 32 fixed new tokens, --stats. {order_note}",
                steps, ["every step exits 0", "prefill ms, tok/s and time to first token are read from the engine report per cell",
                        "the prompt-expert path is read from stderr as LOG evidence only; native FP4 execution is claimed only from cr-05 kernel names",
                        "generated ids are compared with the chunk-256 cell of the same prompt (first divergence position), never assumed equal",
                        "peak GPU memory from the 0.5 s samples minus the chunk-256 cell of the same prompt is the workspace cost (sampled, not exact)"])


def build() -> list[tuple[dict, str]]:
    r1 = "cr-01-kv-nvfp4-smoke"
    p1 = spec(r1, "NVFP4 KV smoke at 16K: the 15,799-token coding prompt with --kv fp16 (reference) and --kv nvfp4, MTP --spec 2, 64 fixed new tokens",
              [version(), hstep(r1, "kv_fp16_16K", "16K", engine_args("16K", new=64), 64),
               hstep(r1, "kv_nvfp4_16K", "16K", engine_args("16K", kv="nvfp4", new=64), 64)],
              ["both steps exit 0", "the engine's KV allocation lines for fp16 and nvfp4 are recorded and set against docs/KV_ALLOCATION_MODEL.md",
               "nvfp4 generated ids versus fp16: first divergence position reported, never assumed equal"])
    r2 = "cr-02-rollback-smoke"
    p2 = spec(r2, "Forced speculative rejection and rollback smoke: --spec-corrupt 3 with --kv nvfp4 on the same 16K prompt and flags as cr-01 kv_nvfp4_16K",
              [version(), hstep(r2, "rb_nvfp4_forced3_16K", "16K", engine_args("16K", kv="nvfp4", new=64, extra=["--spec-corrupt", "3"]), 64)],
              ["the step exits 0", "generated ids equal cr-01 kv_nvfp4_16K (rollback exact) or the first divergence is reported",
               "rejected drafts are visible in the engine's MTP counters (forced rejection actually happened)"])
    r3 = "cr-03-baseline"
    p3 = spec(r3, "Clean unprofiled baseline with FIRST LIGHT flags (--prefill 256, --kv fp16, --spec 2): coding 8K twice (256 fixed new tokens; the "
              "second run measures warm repeatability) and coding 32K (128 fixed new tokens)",
              [version(), hstep(r3, "base_8K_a", "8K", engine_args("8K", new=256), 256), hstep(r3, "base_8K_b", "8K", engine_args("8K", new=256), 256),
               hstep(r3, "base_32K", "32K", engine_args("32K", new=128), 128)],
              ["every step exits 0", "base_8K_a and base_8K_b generate identical ids", "decode tok/s, MTP tokens per round, prefill tok/s, power and energy are reported"])
    r5 = "cr-05-nsys"
    p5 = spec(r5, "Nsight Systems runtime timeline: prefill of the 16K prompt at chunk 256 (MMQ expected) and chunk 1024 (native FP4 expected), and decode "
              "of the 8K prompt at --spec 2 (64 new). Kernel names prove which prompt-expert path ran; the cr-03/cr-04 unprofiled cells are the throughput controls",
              [version(), {"id": "nsys_version", "argv": ["${FOXFIRE_NSYS_BIN}", "--version"], "cwd": ".", "env": dict(gs.ENV), "hermetic_env": True,
                           "timeout_s": 30, "_expected_s": 2.0},
               nsys_step(r5, "nsys_prefill_16K_c256", "16K", engine_args("16K", chunk=256, new=1), 1, 150),
               nsys_step(r5, "nsys_prefill_16K_c1024", "16K", engine_args("16K", chunk=1024, new=1), 1, 150),
               nsys_step(r5, "nsys_decode_8K_spec2", "8K", engine_args("8K", new=64), 64, 150)],
              ["every step exits 0 and leaves a .sqlite that tools/wildfire/nsight/report.py parses",
               "native FP4 prompt-expert execution is claimed only if prefill::fp4 kernels appear in nsys_prefill_16K_c1024 and not in nsys_prefill_16K_c256",
               "profiled throughput is labelled instrumented; busy-union time is reported next to summed kernel time"], nsys=True)
    r6 = sweep(8192, "CONDITIONAL on resource safety: runs last so an allocation failure ends nothing else; the controller's GPU ceiling (31 GiB) applies.")
    r6["id"] = "cr-06-prefill-c8192"
    r6["authorization_step"] = "gpu:cr-06-prefill-c8192"
    r6["run_dir"] = f"{gs.RUN}/executor-cr-06-prefill-c8192"
    for c in r6["commands"]:
        c["argv"] = [x.replace("cr-04-prefill-c8192", "cr-06-prefill-c8192") for x in c["argv"]]
        c["outputs"] = [x.replace("cr-04-prefill-c8192", "cr-06-prefill-c8192") for x in c.get("outputs", [])]
    core = "Core cell: runs before the Nsight Systems plan."
    ext = "Extension cell: runs after the Nsight Systems plan and is deferred first when time is short."
    return [(p1, "1 NVFP4 KV smoke"), (p2, "2 forced rejection and rollback smoke"), (p3, "3 clean baseline"),
            (sweep(256, core), "4 prefill sweep (core)"), (sweep(1024, core), "4 prefill sweep (core)"),
            (p5, "5 Nsight Systems"), (sweep(2048, ext), "4 prefill sweep (extension)"), (sweep(4096, ext), "4 prefill sweep (extension)"),
            (sweep(512, ext), "4 prefill sweep (extension)"),
            (r6, "4 prefill sweep (conditional 8192)")]


def strip_private(s: dict) -> tuple[dict, list[float]]:
    exp = [c.pop("_expected_s") for c in s["commands"]]
    return s, exp


def make(out_dir: pathlib.Path = OUT_DIR) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.yaml"):
        old.unlink()
    plans = []
    for order, (s, priority) in enumerate(build(), 1):
        s, exp = strip_private(s)
        path = out_dir / f"{s['id']}.yaml"
        path.write_text(f"# COMBUSTION Campaign R plan {s['id']} (priority {priority}). Prepared only: needs its own scoped authorization for its exact host plan hash.\n"
                        "# Generated by tools/wildfire/gen_campaign_r.py. Do not edit.\n" + yaml.safe_dump(s, sort_keys=False, width=200))
        reloaded = yaml.safe_load(path.read_text())
        est = part.plan_estimate_s([c["timeout_s"] for c in s["commands"]], FREEZE_S, RELEASE_S)
        plans.append({"order": order, "priority": priority, "experiment_id": s["id"], "authorization_step": s["authorization_step"], "engine_role": "control",
                      "spec_path": f"recipes/foxfire/wildfire/campaign-r/{s['id']}.yaml", "spec_sha256": cp.spec_canonical_sha256(reloaded),
                      "plan_sha256_precomputed": gcs.precompute(reloaded, "control", RUN_ROOT), "plan_sha256": None, "window": 1, "run_root": RUN_ROOT,
                      "run_dir": f"{RUN_ROOT}/executor-{s['id']}", "estimate_s": est, "expected_s": round(sum(exp) + MEASURED["freeze_s_approx"] + 5, 1),
                      "steps": [c["id"] for c in s["commands"]], "step_timeouts_s": {c["id"]: c["timeout_s"] for c in s["commands"]},
                      "memory": dict(gcs.MEMORY), "ports": [], "required_evidence": cp.required_evidence(reloaded), "staging_prerequisites": [],
                      "split_from": None, "engine": {"role": "control", **{k: gcs.ENGINES["control"][k] for k in ("flake_output", "out", "built")}}})
    b = part.Budgets()
    plan_s = sum(p["estimate_s"] for p in plans)
    window = {"index": 1, "plans": [p["experiment_id"] for p in plans], "plan_s": plan_s, "overhead_s": b.overhead_s, "total_s": CAP_S, "cap_s": CAP_S,
              "exceeds_cap": False, "required_cap_s": None, "exceeds_max_window": False, "max_outage_s": CAP_S, "run_root": RUN_ROOT,
              "semantics": "total_s is the absolute outage cap; plans whose worst case no longer fits are not started (deferred, authorization unconsumed)",
              "expected_s": round(sum(p["expected_s"] for p in plans) + 15, 1)}
    return {"schema": 1, "campaign_id": CAMPAIGN_ID, "base_commit": "c1db47b", "precomputed": True, "host_frozen": False, "host": HOST, "measured_basis": MEASURED,
            "cap": {"default_s": CAP_S, "used_s": CAP_S, "owner_may_change": True, "basis": "COMBUSTION directive: Campaign R maximum outage 1,800 s"},
            "budgets": {"stop_s": b.stop_s, "gpu_free_s": b.gpu_free_s, "kill_grace_s": b.kill_grace_s, "restore_s": b.restore_s, "overhead_s": b.overhead_s,
                        "freeze_s": FREEZE_S, "plan_release_s": RELEASE_S, "max_window_s": part.MAX_WINDOW_S,
                        "estimate": "step worst case 90 s + prompt/500 tok/s + new/20 tok/s; plan = steps + freeze + release",
                        "expected": "25 s + prompt/2000 tok/s + new/200 tok/s per step (assumed rates), + 27 s measured freeze + 5 s release per plan"},
            "precomputed_assumptions": gcs.PRECOMPUTED_ASSUMPTIONS[:1], "host_python": gcs.HOST_PYTHON,
            "host_vars": {k: v for k, v in sorted(gcs.HOST_VARS.items())}, "plans": plans, "windows": [window], "templates": [], "omitted": [], "conditional": {
                "cr-06-prefill-c8192": "runs last; an allocation failure is fatal to the window by design and nothing is scheduled after it"}}


def main() -> int:
    m = make()
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(m, indent=1, sort_keys=True) + "\n")
    print(f"wrote {MANIFEST.relative_to(ROOT)}: {len(m['plans'])} plans, worst-case sum {m['windows'][0]['plan_s']} s, expected {m['windows'][0]['expected_s']} s, cap {CAP_S} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
