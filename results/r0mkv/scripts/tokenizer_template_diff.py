#!/usr/bin/env python3
"""R0 vs R0M-KV tokenizer/chat-protocol diff (CPU, read only).
Inputs: decoded meta sections (meta-R0.json, meta-KV.json from /var/lib/foxfire/packs-candidates on esnixi), the upstream tools dir (Tokenizer),
the checkpoint dir with encoding_qwen4.py, the recovered corpus prompts (ascension-c-corpus). Encodes a fixed string set, small synthetic chat renders
(system, user, assistant with thinking, tool call, tool response) and the rendered corpus prompts with both tokenizers and reports token-id divergence."""
import argparse, gzip, hashlib, importlib.util, json, multiprocessing as mp, pathlib, sys

ap = argparse.ArgumentParser()
ap.add_argument("--meta-r0", required=True)
ap.add_argument("--meta-kv", required=True)
ap.add_argument("--tools", required=True)
ap.add_argument("--checkpoint", required=True)
ap.add_argument("--prompts", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--procs", type=int, default=10)
a = ap.parse_args()
sys.path.insert(0, a.tools)
from tokenizer import Tokenizer  # noqa: E402


def load(p):
    kv = json.load(open(p))["gguf_kv"]
    return kv, Tokenizer.from_metadata(kv)


KV0, T0 = load(a.meta_r0)
KV1, T1 = load(a.meta_kv)
spec = importlib.util.spec_from_file_location("encoding_qwen4", pathlib.Path(a.checkpoint) / "encoding_qwen4.py")
mod = importlib.util.module_from_spec(spec)
sys.modules["encoding_qwen4"] = mod
spec.loader.exec_module(mod)


class Seg:
    def __init__(self, t):
        self.t = t

    def tokenize_segment(self, text, allow_special=False):
        return self.t.encode(text, parse_special=allow_special)


E0, E1 = mod.Qwen4ChatEncoder(Seg(T0)), mod.Qwen4ChatEncoder(Seg(T1))


def sha(o):
    return hashlib.sha256(json.dumps(o, sort_keys=True).encode()).hexdigest()


def first_diff(x, y):
    for i, (p, q) in enumerate(zip(x, y)):
        if p != q:
            return i
    return None if len(x) == len(y) else min(len(x), len(y))


def cmp_ids(x, y):
    return {"n_r0": len(x), "n_kv": len(y), "identical": x == y, "first_diff": first_diff(x, y)}


def static_diff():
    tk0, tk1 = KV0["tokenizer.ggml.tokens"], KV1["tokenizer.ggml.tokens"]
    m0, m1 = KV0["tokenizer.ggml.merges"], KV1["tokenizer.ggml.merges"]
    ty0, ty1 = KV0.get("tokenizer.ggml.token_type") or [], KV1.get("tokenizer.ggml.token_type") or []
    diff_tok = [i for i in range(min(len(tk0), len(tk1))) if tk0[i] != tk1[i]]
    s0, s1 = set(m0), set(m1)
    r0 = {m: i for i, m in enumerate(m0)}
    r1 = {m: i for i, m in enumerate(m1)}
    reordered = sum(1 for m in m0 if m in s1 and r0[m] != r1[m])
    skip = ("tokenizer.ggml.tokens", "tokenizer.ggml.merges", "tokenizer.ggml.token_type")
    keys = sorted(k for k in set(KV0) | set(KV1) if k.startswith("tokenizer.") and k not in skip)
    return {
        "n_tokens": [len(tk0), len(tk1)], "tokens_identical": tk0 == tk1, "n_tokens_differing_at_same_index": len(diff_tok),
        "first_differing_token_indices": diff_tok[:20], "example_token_diffs": [[i, tk0[i], tk1[i]] for i in diff_tok[:10]],
        "n_merges": [len(m0), len(m1)], "merges_only_in_r0": len(s0 - s1), "merges_only_in_kv": len(s1 - s0),
        "merges_in_both_with_different_rank": reordered,
        "example_merges_only_in_r0": [m for m in m0 if m not in s1][:8], "example_merges_only_in_kv": [m for m in m1 if m not in s0][:8],
        "token_types_identical": ty0 == ty1, "n_token_type_diffs": sum(1 for p, q in zip(ty0, ty1) if p != q) + abs(len(ty0) - len(ty1)),
        "other_tokenizer_keys": {k: [KV0.get(k), KV1.get(k)] for k in keys},
        "special_tokens_r0": dict(T0.special_tokens), "special_tokens_equal": T0.special_tokens == T1.special_tokens,
        "n_special_literals": [len(T0.special_tokens), len(T1.special_tokens)],
        "sha256": {"r0_tokens": sha(tk0), "kv_tokens": sha(tk1), "r0_merges": sha(m0), "kv_merges": sha(m1)},
    }


STRINGS = ["Hello, world!", "def f(x):\n    return x * 2\n", "    \tmixed   whitespace\n\n\n", "naïve café – 日本語のテキスト 한국어 العربية",
           "😀 emoji 🚀 ZWJ 👨‍👩‍👧", "1234567890 3.14159 0x1F 1e-9", "https://example.com/a/b?c=d&e=f#g", '{"a": [1, 2, {"b": null}], "c": "d"}',
           "<think>reasoning</think>", "<tool_call>{}</tool_call>", "<|im_start|>user\nhi<|im_end|>", "<|endoftext|>",
           "SELECT * FROM t WHERE id IN (1,2,3);", "    " * 20, "\n" * 12, "a" * 300, "The quick brown fox jumps over the lazy dog. " * 8,
           "import os, sys\nfrom pathlib import Path\n\nclass A:\n    def __init__(self):\n        self.x = 1\n",
           '#include <stdio.h>\nint main(){printf("hi\\n");return 0;}\n', "\u00a0nbsp \u2028 ls \u200b zwsp", "Ünïcödé ǅ ẞ İ", "\x00\x01 control \x7f"]


def string_diff():
    out = []
    for s in STRINGS:
        for ps in (False, True):
            x, y = T0.encode(s, parse_special=ps), T1.encode(s, parse_special=ps)
            out.append({"text": s[:60], "parse_special": ps, **cmp_ids(x, y), "r0_ids": x[:24], "kv_ids": y[:24]})
    return out


SYN = {
    "system+user": [{"role": "system", "content": "You are a helpful assistant."}, {"role": "user", "content": "What is 2+2?"}],
    "assistant": [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "Hello! How can I help?"}, {"role": "user", "content": "thanks"}],
    "thinking": [{"role": "user", "content": "hi"}, {"role": "assistant", "reasoning_content": "The user greets me.", "content": "Hello!"},
                 {"role": "user", "content": "next"}],
    "tool_call+response": [
        {"role": "user", "content": "weather in Paris?"},
        {"role": "assistant", "content": "", "tool_calls": [{"id": "call_1", "type": "function",
                                                              "function": {"name": "get_weather", "arguments": {"city": "Paris", "unit": "c"}}}]},
        {"role": "tool", "tool_call_id": "call_1", "content": '{"temp": 18}'}],
}
SYN_TOOLS = [{"type": "function", "function": {"name": "get_weather", "description": "Get weather",
                                                "parameters": {"type": "object", "properties": {"city": {"type": "string"}, "unit": {"type": "string"}},
                                                               "required": ["city"]}}}]


def render_pair(messages, tools):
    kw = dict(add_generation_prompt=True)
    return E0.render_tokens(messages, tools, **kw), E1.render_tokens(messages, tools, **kw)


def synthetic():
    out = []
    for k, m in SYN.items():
        for tools in (None, SYN_TOOLS):
            try:
                x, y = render_pair(m, tools)
                out.append({"case": k, "tools": bool(tools), **cmp_ids(x, y), "r0_text": E0.render_string(m, tools, add_generation_prompt=True)[:200]})
            except Exception as e:
                out.append({"case": k, "tools": bool(tools), "error": f"{type(e).__name__}: {e}"})
    return out


def corpus_one(row):
    try:
        x, y = render_pair(row["messages"], row.get("tools") or None)
    except Exception as e:
        return {"id": row["id"], "error": f"{type(e).__name__}: {e}"}
    r = cmp_ids(x, y)
    r.update(id=row["id"], n_ids_differing_when_same_length=(sum(1 for p, q in zip(x, y) if p != q) if len(x) == len(y) else None),
             prompt_tokens_manifest=row.get("n_prompt_tokens"))
    if r["first_diff"] is not None:
        d = r["first_diff"]
        r["context_r0"] = T0.decode(x[max(0, d - 4):d + 6])
        r["context_kv"] = T1.decode(y[max(0, d - 4):d + 6])
    return r


def main():
    rows = [json.loads(line) for line in gzip.open(a.prompts, "rt")]
    with mp.Pool(a.procs) as p:
        corp = p.map(corpus_one, rows, chunksize=1)
    ok = [c for c in corp if "error" not in c]
    cat = {}
    for c in ok:
        k = c["id"].split("-")[0]
        s = cat.setdefault(k, {"n": 0, "identical": 0, "len_equal_not_identical": 0, "length_differs": 0, "total_r0": 0, "total_kv": 0})
        s["n"] += 1
        s["identical"] += c["identical"]
        s["total_r0"] += c["n_r0"]
        s["total_kv"] += c["n_kv"]
        if not c["identical"]:
            s["len_equal_not_identical" if c["n_r0"] == c["n_kv"] else "length_differs"] += 1
    res = {"static": static_diff(), "strings": string_diff(), "synthetic_chat": synthetic(), "corpus_by_category": cat,
           "corpus_errors": [c for c in corp if "error" in c][:5], "corpus_n": len(corp), "corpus": corp}
    json.dump(res, open(a.out, "w"), indent=1)
    brief = {"static": {k: v for k, v in res["static"].items() if not k.startswith("example") and k != "special_tokens_r0"},
             "corpus_by_category": cat, "corpus_errors": len(res["corpus_errors"]),
             "strings_identical": sum(s["identical"] for s in res["strings"]), "strings_n": len(res["strings"]),
             "synthetic": [(s["case"], s["tools"], s.get("identical"), s.get("error")) for s in res["synthetic_chat"]]}
    print(json.dumps(brief, indent=1)[:6000])


if __name__ == "__main__":
    main()
