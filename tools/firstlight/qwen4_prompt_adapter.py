"""Authoritative Qwen4 prompt rendering for a server (CPU only).

The checkpoint's `encoding_qwen4.py` defines the prompt. This adapter is the thin layer a server needs on top of it: it maps an
OpenAI-style chat request to the encoder's arguments, and tokenises segment by segment so that user data can never become a control
token. It adds no text of its own. What it refuses to do:

* render to one string and tokenise with special tokens enabled (what a Jinja template path does): a user message containing
  `<|im_end|>` would then close the turn. The encoder tags each protocol delimiter `allow_special=True` and all data
  `allow_special=False`; this adapter tokenises each segment under its own flag.
* default the reasoning effort. The encoder maps (enable_thinking, reasoning_effort) to one of xhigh, high, low, off
  (`THINKING_MAPPING`); no value means `high`. Unsupported values and conflicting settings raise, they are not corrected.
  Basalt's `serve/chat_template.jinja` instead defaults to `xhigh`, rewrites `high` to `xhigh` and speaks of `medium`, which Qwen4 does not have.
* let `response_format` change the prompt. The encoder has no structured-output text; a server enforces a schema by constrained
  decoding. The adapter accepts the field and returns it as `constraint` for the server to apply.

`tokenize_segment(text, allow_special)` is supplied by the caller (the pack's tokenizer in the server, tiktoken in the parity test).
"""
from __future__ import annotations

import hashlib
import importlib.util
import pathlib
import sys
from dataclasses import dataclass, field
from typing import Any, Callable, Mapping

ENCODER_FILE = "encoding_qwen4.py"
KNOWN_REQUEST_KEYS = {"messages", "tools", "reasoning_effort", "enable_thinking", "preserve_thinking", "chat_template_kwargs",
                      "add_generation_prompt", "response_format", "tool_choice", "model", "stream", "max_tokens", "temperature"}


@dataclass(frozen=True)
class Rendered:
    ids: list[int]
    text: str
    effective_reasoning_effort: str | None
    constraint: Mapping[str, Any] | None = None
    encoder_sha256: str = field(default="", compare=False)


class Qwen4PromptAdapter:
    def __init__(self, checkpoint_dir: str | pathlib.Path, tokenize_segment: Callable[..., list[int]]):
        path = pathlib.Path(checkpoint_dir) / ENCODER_FILE
        spec = importlib.util.spec_from_file_location("encoding_qwen4_authoritative", path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = mod          # dataclasses in the encoder resolve their own module by name
        spec.loader.exec_module(mod)
        self._mod = mod
        self.encoder_sha256 = hashlib.sha256(path.read_bytes()).hexdigest()

        class _Tok:
            def tokenize_segment(self, text, allow_special=False):
                return tokenize_segment(text, allow_special=allow_special)

            def decode(self, ids, **kw):
                raise NotImplementedError

        self._enc = mod.Qwen4ChatEncoder(_Tok())

    def _controls(self, request: Mapping[str, Any]) -> dict[str, Any]:
        kw = dict(request.get("chat_template_kwargs") or {})
        out = {"enable_thinking": request.get("enable_thinking", kw.get("enable_thinking")),
               "reasoning_effort": request.get("reasoning_effort", kw.get("reasoning_effort")),
               "preserve_thinking": request.get("preserve_thinking", kw.get("preserve_thinking", True))}
        unknown = set(kw) - {"enable_thinking", "reasoning_effort", "preserve_thinking"}
        if unknown:
            raise ValueError(f"unsupported chat_template_kwargs: {sorted(unknown)}")
        return out

    def render(self, request: Mapping[str, Any]) -> Rendered:
        unknown = set(request) - KNOWN_REQUEST_KEYS
        if unknown:
            raise ValueError(f"unsupported request fields: {sorted(unknown)}")
        if not request.get("messages"):
            raise ValueError("messages is required and must not be empty")
        controls = self._controls(request)
        effort = self._mod.Qwen4ChatEncoder.normalize_thinking_controls(controls["enable_thinking"], controls["reasoning_effort"])
        segs = self._enc.encode(list(request["messages"]), request.get("tools") or None,
                                add_generation_prompt=request.get("add_generation_prompt", True), **controls)
        ids = self._enc.to_tokens(segs)
        return Rendered(ids=ids, text="".join(s.text for s in segs), effective_reasoning_effort=effort,
                        constraint=request.get("response_format"), encoder_sha256=self.encoder_sha256)
