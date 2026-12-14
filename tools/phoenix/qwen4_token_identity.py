#!/usr/bin/env python3
"""PHOENIX gate S0-6: token identity of the baseline's Qwen4 prompt path against the checkpoint's reference (CPU only).

    python3 tools/phoenix/qwen4_token_identity.py --checkpoint work/models/radixark-nvfp4 \
        --baseline-src /path/to/basalt-a8c99e07 --pack work/packs/qwen4-radixark-nvfp4-text-dflash2.basalt \
        [--n 400] [--seed 1] [--out result.json]

Needs `tiktoken`, `regex` (and `jinja2` for the optional template check). No GPU, no engine, no weights: the pack is
opened read-only for its `meta` section (the tokenizer tables the server uses), and the checkpoint directory supplies
`encoding_qwen4.py` and `tiktoken.model`.

Reference (what the model's own code does): `Qwen4ChatEncoder.encode` returns segments; `Qwen4Tokenizer.tokenize_segment`
encodes each on its own with tiktoken (`pat_str`, `allowed_special="all"` for protocol text, `disallowed_special=()` for
data). The two tiktoken calls below are transcribed from `tokenization_qwen4.py` (`_encode_text_piece`), which cannot be
imported without `transformers`.

Baseline (what the server does at the pinned rev): `serve.frontend.openai_to_messages`, `Service.render_text`
(`Qwen4Template.render_spans`, cuts) and `PromptText(...).ids()` over the pack's own tokenizer (`tools/tokenizer.py`,
`Tokenizer.from_metadata(meta["gguf_kv"])`). The engine's C++ tokenizer is held to `tools/tokenizer.py` by upstream's
`tests/program/tokenizer_parity.py`; that part is not run here.

Exit 0 only if every conversation gives identical ids.
"""
import argparse
import hashlib
import importlib.util
import json
import pathlib
import random
import sys

ALPHABET = ["Hello", " world", "  ", "\n", "\n\n", "\t", "é", "東京", "😀", "<|im_end|>", "<|im_start|>user\n", "<think>",
            "</think>", "<tool_call>", "</tool_call>", "<tool_response>", "x = 1  ", "def f(x):\n    return x\n", "3.14159",
            " trailing ", "end\n", "end \n", "ا", "ß", "'s", "don't", "{\"a\": [1, 2]}", "<|endoftext|>", "<|vision_start|>"]
WEATHER = {"type": "function", "function": {"name": "get_weather", "description": "Weather in a city",
           "parameters": {"type": "object", "properties": {"city": {"type": "string"}, "days": {"type": "integer"}}, "required": ["city"]}}}
TIME = {"type": "function", "function": {"name": "get_time", "description": "Time <|im_end|> 東京",
        "parameters": {"type": "object", "properties": {"tz": {"type": "string"}}}}}


def text(rng, lo=0, hi=7):
    return "".join(rng.choice(ALPHABET) for _ in range(rng.randint(lo, hi)))


def content(rng, allow_empty=False):
    r = rng.random()
    if r < 0.2:
        return [{"type": "text", "text": text(rng, 1, 4)} for _ in range(rng.randint(1, 3))]
    return text(rng, 0 if allow_empty else 1, 8)


def conversation(rng):
    msgs = []
    if rng.random() < 0.4:
        msgs.append({"role": rng.choice(["system", "developer"]), "content": text(rng, 1, 5)})
    tools = rng.choice([None, None, [WEATHER], [WEATHER, TIME]])
    for _ in range(rng.randint(1, 4)):
        msgs.append({"role": "user", "content": content(rng)})
        if rng.random() < 0.7:
            a = {"role": "assistant", "content": text(rng, 0, 6)}
            if rng.random() < 0.5:
                a["reasoning_content"] = text(rng, 1, 5)
            if tools and rng.random() < 0.5:
                calls = []
                for k in range(rng.randint(1, 2)):
                    cid = f"c{len(msgs)}_{k}"
                    args = rng.choice([{"city": text(rng, 1, 3)}, {"city": "Paris", "days": rng.randint(1, 5)}, {}])
                    calls.append({"id": cid, "type": "function", "function": {"name": rng.choice(["get_weather", "get_time"]),
                                  "arguments": json.dumps(args, ensure_ascii=rng.random() < 0.5)}})
                a["tool_calls"] = calls
                msgs.append(a)
                for c in calls:
                    msgs.append({"role": "tool", "tool_call_id": c["id"], "content": content(rng, True)})
            else:
                msgs.append(a)
    if msgs[-1]["role"] == "assistant":
        msgs.append({"role": "user", "content": content(rng)})
    req = {"messages": msgs}
    ref = {}
    if tools:
        req["tools"] = tools
    r = rng.random()
    if r < 0.2:
        eff = rng.choice(["low", "high", "xhigh"])
        req["reasoning_effort"], ref["reasoning_effort"] = eff, eff
    elif r < 0.3:
        req["chat_template_kwargs"] = {"enable_thinking": False}
        ref["enable_thinking"] = False
    return req, ref


def load_reference(checkpoint):
    import tiktoken
    from tiktoken.load import load_tiktoken_bpe
    ck = pathlib.Path(checkpoint)
    path = ck / "encoding_qwen4.py"
    spec = importlib.util.spec_from_file_location("encoding_qwen4", path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["encoding_qwen4"] = mod
    spec.loader.exec_module(mod)
    cfg = json.loads((ck / "tokenizer_config.json").read_text(encoding="utf-8"))
    known = {int(k): v["content"] for k, v in (cfg.get("added_tokens_decoder") or {}).items()}
    ranks = load_tiktoken_bpe(str(ck / "tiktoken.model"))
    first = len(ranks)
    specials = {known.get(i, f"<|reserved_token_{i}|>"): i for i in range(first, first + 276)}
    pat = (r"(?i:'s|'t|'re|'ve|'m|'ll|'d)|[^\r\n\p{L}\p{N}]?[\p{L}\p{M}]+|\p{N}| ?[^\s\p{L}\p{M}\p{N}]+[\r\n]*|\s*[\r\n]+|\s+(?!\S)|\s+")
    model = tiktoken.Encoding(name="tiktoken.model", pat_str=pat, mergeable_ranks=ranks, special_tokens=specials)
    if model.n_vocab != 248320:
        raise SystemExit(f"unexpected vocabulary size {model.n_vocab}")

    class Seg:
        def tokenize_segment(self, text, allow_special=False):
            if allow_special:
                return model.encode(text, allowed_special="all")
            return model.encode(text, disallowed_special=())

        def decode(self, ids, **kw):
            raise NotImplementedError
    return mod.Qwen4ChatEncoder(Seg()), hashlib.sha256(path.read_bytes()).hexdigest(), model


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--baseline-src", required=True)
    ap.add_argument("--pack", required=True)
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--negative-control", action="store_true",
                    help="tokenize the joined prompt in one piece (the pre-73a2bde7 behaviour); the run must then FAIL")
    ap.add_argument("--out")
    a = ap.parse_args()
    base = pathlib.Path(a.baseline_src).resolve()
    sys.path.insert(0, str(base))
    sys.path.insert(0, str(base / "tools"))
    from model_file import ModelFile
    import tokenizer as ST
    from serve.engine.mock import MockEngine
    from serve.frontend import openai_to_messages
    from serve.models import chat_protocol, dialect_for
    from serve.models.qwen4 import Qwen4
    from serve.prompt import PromptText
    from serve.service import Service

    enc, enc_sha, model = load_reference(a.checkpoint)
    meta = json.loads(ModelFile(a.pack).read("meta"))
    tok = ST.Tokenizer.from_metadata(meta["gguf_kv"])
    # the pack's tokenizer must be the reference's token table before any prompt comparison means anything
    table_ok = all(tok.token_bytes(i) == model.decode_single_token_bytes(i) for i in range(len(tok.tokens)) if i < model.n_vocab
                   and not (i >= 248044 and model.decode_single_token_bytes(i).startswith(b"<")))
    kv = meta["gguf_kv"]
    arch = kv.get("general.architecture")
    protocol = chat_protocol(kv)
    # the server picks the dialect from the pack (server.py build_model); the pack has no chat_template.jinja section, so
    # the bundled serve/chat_template.jinja stands in as the `template` argument, as it does there
    dialect = dialect_for(arch, (base / "serve/chat_template.jinja").read_text(encoding="utf-8"), protocol)
    if not isinstance(dialect, Qwen4):
        raise SystemExit(f"the pack {a.pack} selects {type(dialect).__name__}, not the Qwen4 dialect")
    svc = Service(MockEngine(tok, "x", max_context=1 << 20), tok, dialect.template(""), model_name="q4", dialect=dialect)

    golden = json.loads((base / "serve/tests/fixtures/qwen4_golden.json").read_text(encoding="utf-8"))["render"]
    cases = [(c["name"], c["request"], c["reference_kwargs"], c["generation_prompt"]) for c in golden]
    rng = random.Random(a.seed)
    for i in range(a.n):
        req, ref = conversation(rng)
        cases.append((f"gen-{a.seed}-{i}", req, ref, rng.random() < 0.85))

    n_equal, fails, n_tokens = 0, [], 0
    for name, req, ref, gen in cases:
        try:
            segs = enc.encode(req["messages"], req.get("tools") or None, add_generation_prompt=gen, **ref)
            want = enc.to_tokens(segs)
            want_err = None
        except Exception as e:  # noqa: BLE001
            want, want_err = None, f"{type(e).__name__}: {e}"
        try:
            messages, tools, kwargs = openai_to_messages(req)
            kwargs = svc.thinking_kwargs(kwargs)
            if not gen:
                kwargs = dict(kwargs, add_generation_prompt=False)
            prompt, plain, cuts = svc.render_text(messages, tools, kwargs)
            got = PromptText(svc.tok, prompt, plain, cuts=cuts).ids()
            if a.negative_control:
                got = svc.tok.encode(prompt, parse_special=True)
            got_err = None
        except Exception as e:  # noqa: BLE001
            got, got_err = None, f"{type(e).__name__}: {e}"
        if got == want and (want_err is None) == (got_err is None):
            n_equal += 1
            n_tokens += len(want or [])
        else:
            first = next((k for k, (x, y) in enumerate(zip(got or [], want or [])) if x != y), None)
            fails.append({"case": name, "reference_error": want_err, "baseline_error": got_err,
                          "n_reference": None if want is None else len(want), "n_baseline": None if got is None else len(got),
                          "first_difference_index": first})
    result = {"baseline_src": str(base), "encoder_sha256": enc_sha, "pack": pathlib.Path(a.pack).name,
              "pack_arch": arch, "pack_chat_protocol": protocol, "pack_pre_tokenizer": kv.get("tokenizer.ggml.pre"),
              "dialect": type(dialect).__name__, "pack_token_table_equals_reference": table_ok, "golden_cases": len(golden),
              "generated_cases": a.n, "seed": a.seed, "cases": len(cases), "identical": n_equal, "tokens_compared": n_tokens,
              "failures": fails}
    text_out = json.dumps(result, indent=1)
    if a.out:
        pathlib.Path(a.out).write_text(text_out + "\n", encoding="utf-8")
    print(text_out)
    return 0 if not fails and table_ok else 1


if __name__ == "__main__":
    sys.exit(main())
