#!/usr/bin/env python3
"""B5: build the immutable fixture binding from b5-scan.json and the regenerated hashes.
Usage: b5_build_binding.py <scan.json> <regen.json> <out.json>"""
import hashlib, json, subprocess, sys
INK = "/Users/celes/sources/celesrenata/inkling-2-mini-rtx-5090"
IQ = "tools/inkling2-quality"
NIX_TOK = "/nix/store/4qqr30v3ljmydaczhf1yz324l77727qm-source/tools/tokenizer.py"

def sh(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()

def git(*a):
    return subprocess.check_output(["git", "-C", INK, *a], text=True).strip()

scan, regen = json.load(open(sys.argv[1])), json.load(open(sys.argv[2]))
rec_path = INK + "/results/prod-bench-20261201/qual/results.json"
rec = json.load(open(rec_path))["run"]["prompt_hashes"]
assert regen["prompt_hashes"] == rec, "regenerated hashes differ from the recorded run"
lines = sorted(f"{t}/{k}={v}" for t, d in rec.items() for k, v in d.items())
files = scan["files"]
tree = hashlib.sha256("\n".join(f"{p} {v['sha256']}" for p, v in sorted(files.items())).encode()).hexdigest()
fixtures = {p: v["sha256"] for p, v in sorted(files.items())
            if p.startswith(("codeedit/", "fixtures/", "iq/tests/fixtures_")) or p in ("iq/toolcall_tools.py", "iq/profiles.py", "iq/splits.py", "iq/rng.py", "iq/corpus.py")}
runs = {}
for r in scan["runs_with_prompt_hashes"]:
    if r["profile"] == "full3" and r["seed"] in (2000, 2001, 2002) and r["split_argv"] == ["qualification"]:
        runs.setdefault(r["path"].split("inkling-2-mini-rtx-5090/")[-1], {k: r[k] for k in ("seed", "harness_git_rev", "n_hashes", "hash_set_digest", "sha256", "tests")})
doc = {
    "schema": "foxfire.b5.corpus-binding/1",
    "status": "RECOVERED",
    "claim": "The historical Inkling full3 / seed 2000 / qualification-split prompts (needle, toolcall, codeedit at 32K and 128K) regenerate byte-identically on CPU from the committed generators and corpus; the 185 prompt hashes recorded by the 2026-12-01 run all match.",
    "not_claimed": ["Prompts for any other tokenizer (Qwen) equal these hashes; they do not, see tokenizer_dependence.",
                    "Held-out (seeds 9000-9004) data was ever run or is present: no holdout ledger exists."],
    "source_repo": {"path": INK, "head": git("rev-parse", "HEAD"), "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
                    "harness_tree_git": git("rev-parse", f"HEAD:{IQ}"), "corpus_tree_git": git("rev-parse", f"HEAD:{IQ}/corpus"),
                    "recorded_harness_git_rev": "d69eaae00ab1d5ffd5bf91fe22a723504cd2632d",
                    "harness_files": scan["harness_tree_files"], "harness_tree_sha256_of_path_sha_lines": tree},
    "corpus": {"manifest": f"{IQ}/corpus/MANIFEST.json", "manifest_sha256": files["corpus/MANIFEST.json"]["sha256"],
               "files": scan["manifest_files"], "total_bytes": scan["manifest_total_bytes"], "manifest_mismatch": scan["manifest_mismatch"],
               "repos": {"basalt": "6035661ec669231b1c94ff07544a9fe76282972c", "qwen": "3f259077600c616255d5326c2a84e36a2bbcf832",
                         "click": "cf19179e8e2fd54c601378cec9e0d21bb12b6fb1 (8.5.1; default_filler false)"}},
    "generators": {"entrypoint": f"{IQ}/inkling2-quality run --profile full3 --split qualification --seed 2000 --tests toolcall,codeedit,needle --context 32K,128K",
                   "profile": "full3 (iq/profiles.py: PROFILES/ITEMS/BUILD_OPTS)", "toolcall_variant": "v3",
                   "needle_per_prompt": 3, "codeedit_pool": "v2 (codeedit/tasks2.json, tests2/), task ids narrowed by split bucket (sha256(id)[:8] mod 4 in {1,2})",
                   "fixture_sha256": fixtures},
    "tokenizer": {"model": "thinkingmachines/Inkling-2-Mini", "hf_revision": "c9d028302cd0f035fdf8e7e91f089a4ce94d2195",
                  "tokenizer_json_sha256": regen["tokenizer_json_sha256"], "n_vocab": 200058, "pre": "inkling2",
                  "implementation": "Basalt tools/tokenizer.py (nix store 4qqr30v3...-source)", "implementation_sha256": sh(NIX_TOK),
                  "parse_special": True, "note": "the engine's /tokenize parses control literals; without parse_special only 124 of 185 hashes match"},
    "tokenizer_dependence": "The filler is cut at a token budget, so prompt hashes depend on the tokenizer. A Qwen engine yields different hashes for the same generators and seed; its hashes must be registered from its own tokenizer before S1-20 can bind per-prompt hashes.",
    "qualification_fixture": {"profile": "full3", "split": "qualification", "seed": 2000, "kv_label": "nvfp4", "max_context": 144384,
                              "recorded_run": "results/prod-bench-20261201/qual/results.json", "recorded_run_sha256": sh(rec_path),
                              "prompt_hash_counts": {t: len(d) for t, d in rec.items()}, "prompt_hash_set_sha256": hashlib.sha256("\n".join(lines).encode()).hexdigest(),
                              "regenerated_match": regen["compare"], "prompt_hashes": rec},
    "corroborating_recorded_runs": runs,
    "data_roles": {
        "qualification (held-out from tuning)": "split qualification: seeds 2000-2009, code-edit buckets {1,2}. Used here.",
        "development / calibration": "split development: seeds 100-199, bucket {0}. Used for tuning (e.g. ratfire2 quality-3, seed 101). NOT usable as qualification.",
        "regression / screening": "seed 1234, all code-edit tasks. Every archived full/full2/full3 screen (2026-11-27..29). Not qualification.",
        "holdout": "seeds 9000-9004, bucket {3}, once per label via results/holdout-ledger.json. No ledger and no holdout results found; never run.",
        "unrelated": "results/ignition_calibration (this repo) is weight/KV calibration text for quantization, a different dataset."},
}
json.dump(doc, open(sys.argv[3], "w"), indent=1, sort_keys=True)
print("binding written", hashlib.sha256(open(sys.argv[3], "rb").read()).hexdigest())
