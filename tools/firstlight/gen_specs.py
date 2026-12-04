#!/usr/bin/env python3
"""Generate the FIRST LIGHT prompt-id files and the four experiment specs (recipes/foxfire/experiments/fl-*.yaml).
Deterministic; rerun after changing prompts. Specs are plans for separate scoped authorizations, never one combined run."""
from __future__ import annotations

import json
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
EXP = ["nvfp4|NVFP4", "ple|PLE", "gdn|GDN", "qsa|QSA", "hc8"]
RUN = "${FOXFIRE_RUN_ROOT}"
COMMON = ["--max-context", "8192", "--spec", "2", "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024"]
IDS = "results/firstlight/ids"


def gen_ids():
    p = json.loads((ROOT / "results/firstlight/prompts.json").read_text())
    d = ROOT / IDS
    d.mkdir(exist_ok=True)
    for k, v in {**p["prompts"], **p["ramps"]}.items():
        (d / f"{k}.txt").write_text(",".join(map(str, v["token_ids"])) + "\n")


def step(name, run, engine_args, ids_file):
    argv = ["${FOXFIRE_PY}", "tools/firstlight/fl_step.py", "--step", name, "--stdout-file", f"{RUN}/{run}/{name}.stdout",
            "--stderr-file", f"{RUN}/{run}/{name}.stderr"]
    for e in EXP:
        argv += ["--expect", e]
    argv += ["--", "${FOXFIRE_ENGINE_BIN}", "generate", "--model", "${FOXFIRE_PACK}", "--tokens-file", ids_file] + engine_args
    return {"id": name, "argv": argv, "cwd": ".", "timeout_s": 1800, "outputs": [f"{RUN}/{run}/{name}.stdout", f"{RUN}/{run}/{name}.stderr"]}


def serve_step(label, spec, port, checks, max_ctx, max_tokens):
    return {"id": label, "cwd": ".", "timeout_s": 2400, "outputs": [],
            "argv": ["${FOXFIRE_PY}", "tools/firstlight/serve_probe.py", "--label", label, "--prompts", "results/firstlight/prompts.json", "--port", str(port),
                     "--checks", checks, "--max-tokens", str(max_tokens), "--", "${FOXFIRE_ENGINE_BIN}", "serve", "${FOXFIRE_PACK}", "--port", str(port),
                     "--max-context", str(max_ctx), "--spec", str(spec), "--prefill", "256", "--gpu", "0", "--vram-reserve-mib", "1024"]}


def base(eid, desc, hours, cmds, extra_inputs, acceptance):
    return {
        "id": eid, "description": desc, "backend": "gpu", "target": "local", "authorization_step": f"gpu:{eid}",
        "variables": ["FOXFIRE_ENGINE_BIN", "FOXFIRE_PACK", "FOXFIRE_PY", "FOXFIRE_RUN_ROOT"],
        "dependency_locks": ["pins/radixark-repro.lock", "pins/foxfire-candidate.lock"],
        "inputs": [{"kind": "file", "path": "results/firstlight/prompts.json"}, {"kind": "file", "path": "${FOXFIRE_PACK}"},
                   {"kind": "file", "path": "tools/firstlight/fl_step.py"}, {"kind": "file", "path": "tools/firstlight/serve_probe.py"}] + extra_inputs,
        "write_prefixes": [RUN],
        "budgets": {"gpu_memory_gib": 31, "host_memory_gib": 48, "nvme_gib": 5, "wall_time_hours": hours},
        "commands": cmds, "measurements": ["FOXFIRE_MEASURE lines from fl_step.py and serve_probe.py"],
        "recovery": {"mechanism": "no persistent state; a failed or interrupted run leaves only logs under FOXFIRE_RUN_ROOT",
                     "checkpoint_dir": RUN, "resume_command": "re-freeze and re-authorize; there is no resume"},
        "acceptance": acceptance,
    }


def main():
    gen_ids()
    idf = lambda n: {"kind": "file", "path": f"{IDS}/{n}.txt"}
    greedy = f"{IDS}/greedy_short.txt"
    s1 = base("fl-01-load-greedy", "One sequence, 8K context, fp16 KV, MTP as the pack provides it: load, GPU residency, dispatch evidence, deterministic greedy completion", 1.0,
              [{"id": "version", "argv": ["${FOXFIRE_ENGINE_BIN}", "--version"], "cwd": ".", "timeout_s": 60},
               step("load", "fl-01", COMMON + ["--max-new", "1"], greedy),
               step("greedy_run_1", "fl-01", COMMON + ["--max-new", "64"], greedy),
               step("greedy_run_2", "fl-01", COMMON + ["--max-new", "64"], greedy)], [idf("greedy_short")],
              ["every engine step exits 0", "GPU memory delta at load is consistent with 20.06 GiB of resident weights",
               "stderr reports NVFP4 expert, PLE, GDN, QSA and hc8 components", "two greedy runs write byte-identical stdout"])
    s2 = base("fl-02-mtp-off-on", "The same prompt through the server with speculation off (--spec 0) and on (--spec 2)", 1.0,
              [serve_step("mtp_off", 0, 18190, "completion", 8192, 64), serve_step("mtp_on", 2, 18190, "completion", 8192, 64)], [],
              ["both servers become healthy and exit on SIGINT", "greedy completion text identical with MTP off and on, or the first divergence position is reported"])
    s3 = base("fl-03-tokenizer-chat-tools", "Server tokenizer parity with the authoritative encoder, structured JSON, tool-call parsing, short prefill and decode", 1.0,
              [serve_step("mtp_on_default", 2, 18191, "tokenize,completion,json,tool", 16384, 96)], [],
              ["server /tokenize ids equal the encoder ids for all four prompts, or each difference is reported",
               "chat completion with response_format yields valid JSON", "tool call parses to one get_weather call with a city"])
    kv = ["--max-context", "32768", "--spec", "2", "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--kv", "nvfp4"]
    ramp = f"{IDS}/ramp_4096.txt"
    s4 = base("fl-04-kv-allocation-rollback", "--kv nvfp4 at 32K context: measured KV allocation against docs/KV_ALLOCATION_MODEL.md, forced draft rejection against a clean run, shutdown", 1.5,
              [step("kv_load", "fl-04", kv + ["--max-new", "1"], ramp), step("rollback_clean", "fl-04", kv + ["--max-new", "64"], ramp),
               step("rollback_forced", "fl-04", kv + ["--max-new", "64", "--spec-corrupt", "3"], ramp)], [idf("ramp_4096")],
              ["kv_load gives a KV allocation figure to set against the derived model", "forced-rejection stdout equals the clean run stdout (rollback exact), or the divergence is reported"])
    for s in (s1, s2, s3, s4):
        head = "# FIRST LIGHT experiment (prepared only). Needs its own scoped authorization for its exact frozen plan; see docs/FIRST_LIGHT_AUTHORIZATION_PROPOSAL.md.\n"
        (ROOT / "recipes" / "foxfire" / "firstlight" / f"{s['id']}.yaml").write_text(head + yaml.safe_dump(s, sort_keys=False, width=200))
        print("wrote", s["id"])


if __name__ == "__main__":
    main()
