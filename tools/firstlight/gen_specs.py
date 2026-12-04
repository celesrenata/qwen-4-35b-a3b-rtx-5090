#!/usr/bin/env python3
"""Generate the FIRST LIGHT prompt-id files and the four experiment specs (recipes/foxfire/firstlight/fl-*.yaml).
Deterministic; rerun after changing prompts. Specs are plans for separate scoped authorizations, never one combined run."""
from __future__ import annotations

import json
import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
# stderr patterns counted as dispatch evidence (log wording only). The last three are engine lines read from the pinned source:
# dispatch.cpp:113 expert placement, token_path.cpp:84 and :293 the resident-expert GPU hit path.
EXP = ["nvfp4|NVFP4", "ple|PLE", "gdn|GDN", "qsa|QSA", "hc8", "experts live in VRAM", "R4 hit path ON", "token graph hit path"]
RUN = "${FOXFIRE_RUN_ROOT}"
PROFILE = "results/firstlight/expert-profile-qwen4exp-40x256.prof"
# `basalt` has no `generate` subcommand: the CLI takes its flags directly (src/program/cli/arguments.cpp rejects an unknown first
# word with "unknown argument"); "basalt generate" is only the log label. Each choice below is explicit, so the frozen argv and not
# an engine default states the configuration:
#   --kv fp16          the engine default (cli/options.cpp:83), now written out
#   --spec 2           the MTP window. With prompt lookup on by default (--suffix-draft 3) the engine widens it to mtp_max_t=2,
#                      spec=4 (cli/options.cpp normalize_speculation_options). That is the existing configuration, left unchanged
#   --expert-profile   needed by --spec for a 40x256 pack (decode.cpp:62); a placeholder, see make_expert_profile.py
#   --eos-ids          stop_eos is off in generate mode unless ids are given. 248046 <|im_end|>, 248044 <|endoftext|> (generation_config.json)
COMMON = ["--max-context", "8192", "--kv", "fp16", "--spec", "2", "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024",
          "--expert-profile", PROFILE, "--eos-ids", "248046,248044"]
IDS = "results/firstlight/ids"
# FL-01 must fit the 30-minute maintenance window: version 60 s + three engine steps of 420 s = 1,320 s of step timeouts, inside
# `qwen4-window run 1500` (RuntimeMaxSec); the deadman fires at 1500 + 300 s = 1,800 s. Production restore itself takes seconds
# (observed on esnixi: Inkling stop 2 to 5 s idle, ready in 3 s, weights loaded in about 10 s).
FL01_STEP_S = 420
# Everything a command may see is frozen: the executor runs it with exactly this environment (hermetic_env), nothing inherited.
ENV = {"PATH": "/run/current-system/sw/bin", "HOME": f"{RUN}/home", "XDG_CACHE_HOME": f"{RUN}/home/.cache", "TMPDIR": f"{RUN}/tmp",
       "LANG": "C.UTF-8", "CUDA_VISIBLE_DEVICES": "0", "CUDA_MODULE_LOADING": "LAZY",
       "FL_NVIDIA_SMI": "/run/current-system/sw/bin/nvidia-smi"}
# Scripts that run (or run the run) are plan inputs: a change to any of them changes plan_sha256.
CODE_INPUTS = ["tools/firstlight/fl_step.py", "tools/firstlight/serve_probe.py", "tools/firstlight/validate.py",
               "tools/quantize/executor.py", "tools/quantize/experiments.py", "tools/quantize/ledger.py", "tools/foxfire_env.py"]
VARIABLES = ["FOXFIRE_ENGINE_BIN", "FOXFIRE_ENGINE_ROOT", "FOXFIRE_CLOSURE_MANIFEST", "FOXFIRE_PACK", "FOXFIRE_PY", "FOXFIRE_RUN_ROOT"]


def gen_ids():
    p = json.loads((ROOT / "results/firstlight/prompts.json").read_text())
    d = ROOT / IDS
    d.mkdir(exist_ok=True)
    for k, v in {**p["prompts"], **p["ramps"]}.items():
        (d / f"{k}.txt").write_text(",".join(map(str, v["token_ids"])) + "\n")


def step(name, run, engine_args, ids_file, timeout_s=1800):
    argv = ["${FOXFIRE_PY}", "tools/firstlight/fl_step.py", "--step", name, "--smi-interval", "0.5",
            "--mkdir", f"{RUN}/home", "--mkdir", f"{RUN}/tmp", "--mkdir", f"{RUN}/{run}", "--stdout-file", f"{RUN}/{run}/{name}.stdout",
            "--stderr-file", f"{RUN}/{run}/{name}.stderr"]
    for e in EXP:
        argv += ["--expect", e]
    argv += ["--", "${FOXFIRE_ENGINE_BIN}", "--model", "${FOXFIRE_PACK}", "--tokens-file", ids_file] + engine_args
    return {"id": name, "argv": argv, "cwd": ".", "env": dict(ENV), "hermetic_env": True, "timeout_s": timeout_s,
            "outputs": [f"{RUN}/{run}/{name}.stdout", f"{RUN}/{run}/{name}.stderr", f"{RUN}/{run}/{name}.stdout.gpu.jsonl"]}


SERVE_VARIABLES = VARIABLES + ["FOXFIRE_SERVE_PY", "FOXFIRE_REPO_ROOT"]
# The server runs from the engine's install root (cli/serve.cpp changes directory to it), so every file it is given is absolute, and
# the interpreter is the pinned serve-python env (jinja2, regex, pillow, pypdf, psutil), never `python3` from the frozen PATH.
SERVE_ENV = {**ENV, "PYTHONDONTWRITEBYTECODE": "1"}      # the install root is a read-only store tree
SERVE_PROFILE = "${FOXFIRE_REPO_ROOT}/" + PROFILE
def serve_step(label, spec, port, checks, max_ctx, max_tokens, run):
    # `basalt serve MODEL [--python PY] [server args]` is cli/serve.cpp. --port and --gpu are server options; --max-context, --spec,
    # --prefill, --vram-reserve-mib and --expert-profile are engine flags, all listed by `basalt --list-flags` (checked on esnixi).
    return {"id": label, "cwd": ".", "env": dict(SERVE_ENV), "hermetic_env": True, "timeout_s": 2400,
            "outputs": [f"{RUN}/{run}/{label}.server.stdout", f"{RUN}/{run}/{label}.server.stderr", f"{RUN}/{run}/{label}.metrics.txt"],
            "argv": ["${FOXFIRE_PY}", "tools/firstlight/serve_probe_v2.py", "--label", label, "--prompts", "results/firstlight/prompts.json", "--port", str(port),
                     "--checks", checks, "--max-tokens", str(max_tokens), "--mkdir", f"{RUN}/home", "--mkdir", f"{RUN}/tmp",
                     "--server-log-dir", f"{RUN}/{run}", "--", "${FOXFIRE_ENGINE_BIN}", "serve", "${FOXFIRE_PACK}",
                     "--python", "${FOXFIRE_SERVE_PY}/bin/python3", "--port", str(port),
                     "--max-context", str(max_ctx), "--spec", str(spec), "--prefill", "256", "--gpu", "0", "--vram-reserve-mib", "1024",
                     "--expert-profile", SERVE_PROFILE]}
def base(eid, desc, hours, cmds, extra_inputs, acceptance, serve=False):
    inputs = [{"kind": "file", "path": "results/firstlight/prompts.json"}, {"kind": "file", "path": "${FOXFIRE_PACK}"},
              {"kind": "file", "path": PROFILE}, {"kind": "tree", "path": "${FOXFIRE_ENGINE_ROOT}"},
              {"kind": "file", "path": "${FOXFIRE_CLOSURE_MANIFEST}"}]
    inputs += [{"kind": "file", "path": c} for c in CODE_INPUTS] + extra_inputs
    if serve:
        inputs += [{"kind": "tree", "path": "${FOXFIRE_SERVE_PY}"}, {"kind": "file", "path": "tools/firstlight/serve_probe_v2.py"}]
    return {
        "id": eid, "description": desc, "backend": "gpu", "target": "local", "authorization_step": f"gpu:{eid}",
        "variables": SERVE_VARIABLES if serve else VARIABLES,
        "dependency_locks": ["pins/radixark-repro.lock", "pins/foxfire-candidate.lock", "pins/basalt.lock"],
        "inputs": inputs,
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
    version = {"id": "version", "argv": ["${FOXFIRE_ENGINE_BIN}", "--version"], "cwd": ".", "env": dict(ENV), "hermetic_env": True, "timeout_s": 60}
    s1 = base("fl-01-load-greedy", "One GPU, one sequence, 8K context, fp16 KV, MTP as the pack provides it: one-token smoke, then two greedy completions of one authoritative-encoder prompt; memory before load, after load and at peak; dispatch evidence; EOS behaviour", 0.5,
              [version,
               step("load", "fl-01", COMMON + ["--max-new", "1"], greedy, FL01_STEP_S),
               step("greedy_run_1", "fl-01", COMMON + ["--max-new", "64"], greedy, FL01_STEP_S),
               step("greedy_run_2", "fl-01", COMMON + ["--max-new", "64"], greedy, FL01_STEP_S)], [idf("greedy_short")],
              ["every engine step exits 0 and stdout and stderr are separate files",
               "one-token smoke yields exactly one generated token id",
               "GPU memory is recorded before launch, after loading (the engine's `session is up` line) and at peak; allocation findings are recorded, and residency is judged by a person against the engine's placement line, never by a threshold",
               "stderr reports NVFP4 expert, PLE, GDN, QSA and hc8 components (log evidence only)",
               "two greedy runs produce identical generated token ids (stdout bytes differ: timing lines)",
               "generated ids, EOS position and the way the run ended (eos or max-new) are captured"])
    s2 = base("fl-02-mtp-off-on", "The same prompt through the server with speculation off (--spec 0) and on (--spec 2)", 1.0,
              [serve_step("mtp_off", 0, 18190, "tokenize,completion", 8192, 64, "fl-02"), serve_step("mtp_on", 2, 18190, "tokenize,completion", 8192, 64, "fl-02")], [],
              ["both servers become healthy and exit on SIGINT", "greedy completion text identical with MTP off and on, or the first divergence position is reported"], serve=True)
    s3 = base("fl-03-tokenizer-chat-tools", "Server tokenizer parity with the authoritative encoder, structured JSON, tool-call parsing, short prefill and decode. The server's default chat template is a diagnostic subject, not the authority", 1.0,
              [serve_step("mtp_on_default", 2, 18191, "tokenize,template,completion,json,tool", 16384, 96, "fl-03")], [],
              ["server /tokenize ids equal the encoder ids for all four prompts, or each difference is reported",
               "chat completion with response_format yields valid JSON", "tool call parses to one get_weather call with a city"], serve=True)
    kv = ["--max-context", "32768", "--spec", "2", "--prefill", "256", "--greedy", "--gpu", "0", "--vram-reserve-mib", "1024", "--kv", "nvfp4",
          "--expert-profile", PROFILE, "--eos-ids", "248046,248044"]
    ramp = f"{IDS}/ramp_4096.txt"
    s4 = base("fl-04-kv-allocation-rollback", "--kv nvfp4 at 32K context: measured KV allocation against docs/KV_ALLOCATION_MODEL.md, forced draft rejection against a clean run, shutdown", 1.5,
              [step("kv_load", "fl-04", kv + ["--max-new", "1"], ramp), step("rollback_clean", "fl-04", kv + ["--max-new", "64"], ramp),
               step("rollback_forced", "fl-04", kv + ["--max-new", "64", "--spec-corrupt", "3"], ramp)], [idf("ramp_4096")],
              ["kv_load gives a KV allocation figure to set against the derived model", "forced-rejection generated ids equal the clean run's (rollback exact), or the divergence is reported"])
    # FL-01 declares its whole write boundary: command outputs, the executor's own run records (inside the run root) and the
    # ledger it consumes the authorization in. The executor refuses any other run_dir or ledger; the unit's ReadWritePaths are these.
    s1["run_dir"] = f"{RUN}/executor"
    s1["ledger"] = "docs/QUANTIZATION_EXECUTION_LEDGER.md"
    for s in (s1, s2, s3, s4):
        head = "# FIRST LIGHT experiment (prepared only). Needs its own scoped authorization for its exact frozen plan; see docs/FIRST_LIGHT_AUTHORIZATION_PROPOSAL.md.\n"
        (ROOT / "recipes" / "foxfire" / "firstlight" / f"{s['id']}.yaml").write_text(head + yaml.safe_dump(s, sort_keys=False, width=200))
        print("wrote", s["id"])


if __name__ == "__main__":
    main()
