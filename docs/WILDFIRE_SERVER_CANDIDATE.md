# WILDFIRE server candidate: authoritative Qwen4 encoder (patch 0002)
**Not exposed to OmniRoute or production.** It is a flake output (`.#basalt-server`) and a patch series (`patches/basalt/series.server`). No unit, route or
port uses it; the control engine (`.#basalt`, series unchanged, drv `r1kzd12b...`) is untouched. Qualification of the candidate needs its own authorized window.

## Where prompts became token ids (serve package at basalt `53aa09a6`)
`Service.prepare` -> `_prepare`. With a text-taking engine (`ProcessEngine.takes_text`) and no media, `_prepare_text` renders `chat_template.jinja`
(`render_text`) and sends the string (`GENT`); the engine tokenizes it. Otherwise `encode_prompt` renders and tokenizes with `parse_special=True`
(`plain` spans protect marked literals). `/tokenize`, `/apply-template`, `/v1/completions` (strings only) sit in `handler.py`.

## What the patch changes
* `serve/qwen4_authoritative.py`: the FIRST LIGHT adapter (`tools/firstlight/qwen4_prompt_adapter.py`) vendored; a test asserts the code is identical.
* `server.py`: if `BASALT_QWEN4_ENCODER_DIR` names a directory with the checkpoint's `encoding_qwen4.py`, `svc.authoritative` is set (the encoder's sha256 is logged).
* `service.py`: with `svc.authoritative` set and no media, `_prepare` takes the ids from the encoder (delimiters special, every data segment `allow_special=False`)
  and sends ids to the engine through `_fit`, before the text path. Template kwargs other than `enable_thinking`, `reasoning_effort`, `preserve_thinking` raise.
  Conflicting or unsupported effort values raise (the encoder's rules; `medium` is refused instead of mapped, no defaulting by the server).
* `handler.py`: `/apply-template` answers with `"diagnostic": true` and a note when the authoritative encoder is on; `/tokenize` given `messages` (and the
  chat controls) returns the authoritative ids with `"authoritative": true`.
* Unset variable: every code path and response is as before (upstream serve tests pass on the patched tree).
* `response_format` stays a constraint (grammar) and does not change the prompt. `/v1/completions` (string prompts) and media requests are not routed through the encoder.

## Evidence (CPU only)
* `tests/wildfire/test_server_adapter.py`: full id lists vs the encoder for user, system, continuation, tools, tool responses, structured output, all effort modes,
  conflicts, Unicode, empty messages, long and multi-turn prompts; reserved spellings in user, system, assistant, tool data never become control ids; the naive
  render-then-tokenize path fails the same check (negative control). Runs with the real `encoding_qwen4.py` when the checkpoint is present, synthetic otherwise.
* `results/wildfire/server_rehearsal.json`: real serve package, `--mock-engine`, `CUDA_VISIBLE_DEVICES` empty, `nice 19`, `/tmp` copy removed afterwards.
  The byte-level mock tokenizer makes this a plumbing check; mock output is never qualification.
* `tools/firstlight/serve_probe_v3.py`: v2 plus an `injection` check through `/tokenize` on the candidate server (v2 is unchanged: FL-02/FL-03 hashes depend on it).
