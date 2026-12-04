#!/usr/bin/env python3
"""FIRST LIGHT prompt set (CPU). Token ids come from the checkpoint's authoritative encoder (`encoding_qwen4.py`) tokenised with
the pack's own tokenizer (Basalt `tools/tokenizer.py` over the pack's `gguf_kv`), so the GPU run does not depend on whichever
chat template a server falls back to. Also records how far the two available Jinja templates are from the encoder.

    prepare_prompts.py --pack PACK.basalt --checkpoint DIR --tools third_party/basalt/tools --out results/firstlight/prompts.json
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]

CONVERSATIONS = {
    "greedy_short": [{"role": "user", "content": "In one sentence, what is the capital of France?"}],
    "json_structured": [{"role": "system", "content": "Reply with a single JSON object and nothing else."},
                        {"role": "user", "content": 'Give the keys "city" and "country" for the capital of Japan.'}],
    "tool_call": [{"role": "user", "content": "What is the weather in Paris right now? Use the tool."}],
    "multi_turn": [{"role": "user", "content": "My name is Ada."}, {"role": "assistant", "content": "Nice to meet you, Ada."},
                   {"role": "user", "content": "What is my name?"}],
}
TOOLS = [{"type": "function", "function": {"name": "get_weather", "description": "Current weather for a city",
                                           "parameters": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}}}]
FILLER = "The quick brown fox jumps over the lazy dog. "


def load_encoder(checkpoint: pathlib.Path):
    spec = importlib.util.spec_from_file_location("encoding_qwen4", checkpoint / "encoding_qwen4.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["encoding_qwen4"] = mod
    spec.loader.exec_module(mod)
    return mod


def pack_tokenizer(pack: pathlib.Path, tools: pathlib.Path):
    sys.path.insert(0, str(tools))
    from model_file import ModelFile
    from tokenizer import Tokenizer
    meta = json.loads(ModelFile(str(pack)).read("meta"))
    return Tokenizer.from_metadata(meta["gguf_kv"]), meta


def render_jinja(path: pathlib.Path, msgs, tools=None):
    import jinja2
    env = jinja2.Environment(undefined=jinja2.StrictUndefined)
    env.globals["raise_exception"] = lambda m: (_ for _ in ()).throw(ValueError(m))
    return env.from_string(path.read_text()).render(messages=msgs, add_generation_prompt=True, tools=tools)


def build(pack, checkpoint, tools_dir):
    tok, meta = pack_tokenizer(pack, tools_dir)
    enc_mod = load_encoder(checkpoint)

    class Seg:
        def tokenize_segment(self, text, allow_special=False):
            return tok.encode(text, parse_special=allow_special)

    enc = enc_mod.Qwen4ChatEncoder(Seg())
    prompts, template_report = {}, {}
    templates = {"checkpoint_compat_template": checkpoint / "tokenizer-compat" / "chat_template.jinja",
                 "basalt_serve_default_template": tools_dir.parent / "serve" / "chat_template.jinja"}
    for name, msgs in CONVERSATIONS.items():
        t = TOOLS if name == "tool_call" else None
        ids = enc.render_tokens(msgs, t, add_generation_prompt=True)
        prompts[name] = {"messages": msgs, "tools": t, "token_ids": ids, "n_tokens": len(ids),
                         "text": tok.decode(ids), "sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest()}
        for tname, tpath in templates.items():
            try:
                rendered = tok.encode(render_jinja(tpath, msgs, t), parse_special=True)
                template_report.setdefault(tname, {})[name] = {"identical_to_encoder": rendered == ids, "n_tokens": len(rendered)}
            except Exception as e:  # noqa: BLE001
                template_report.setdefault(tname, {})[name] = {"error": f"{type(e).__name__}: {str(e)[:160]}"}
    # context ramps: filler text under a user turn; sizes are token counts of the finished prompt
    ramps = {}
    for target in (1024, 4096, 8192):
        n = max(1, target // 10)
        while True:
            ids = enc.render_tokens([{"role": "user", "content": FILLER * n + "Summarise the text above in five words."}], None, add_generation_prompt=True)
            if len(ids) >= target - 16 or n > target:
                break
            n += max(1, (target - len(ids)) // 12)
        ramps[f"ramp_{target}"] = {"token_ids": ids, "n_tokens": len(ids), "sha256": hashlib.sha256(json.dumps(ids).encode()).hexdigest()}
    return {"pack_name": meta["name"], "tokenizer": {"pre": meta["gguf_kv"].get("tokenizer.ggml.pre"), "eos_id": meta["gguf_kv"].get("tokenizer.ggml.eos_token_id"),
                                                   "has_chat_template_in_pack": "tokenizer.chat_template" in meta["gguf_kv"]},
            "encoder": "checkpoint encoding_qwen4.py (segments tokenised with allow_special per segment)", "prompts": prompts, "ramps": ramps,
            "template_vs_encoder": template_report, "tool_call_format": {"open": "<tool_call>", "close": "</tool_call>",
                                                                          "body": "<function=NAME>\\n<parameter=KEY>\\nVALUE\\n</parameter>\\n</function>"}}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pack", required=True)
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--tools", default=str(ROOT / "third_party" / "basalt" / "tools"))
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    res = build(pathlib.Path(a.pack), pathlib.Path(a.checkpoint), pathlib.Path(a.tools))
    out = pathlib.Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1) + "\n")
    print(f"wrote {out} sha256={hashlib.sha256(out.read_bytes()).hexdigest()}")
    for t, r in res["template_vs_encoder"].items():
        print(t, {k: v.get("identical_to_encoder", v.get("error", "?")[:40]) for k, v in r.items()})
