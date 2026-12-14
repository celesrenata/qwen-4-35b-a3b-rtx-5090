# Tokenizer and chat-template diff, R0 vs R0M-KV (CPU, read-only)

Method: `scripts/tokenizer_template_diff.py` (upstream `tokenizer.py` `Tokenizer.from_metadata` on the decoded `meta` sections `meta-R0.json` and `meta-KV.json` from `/var/lib/foxfire/packs-candidates` on esnixi; checkpoint `encoding_qwen4.py` `Qwen4ChatEncoder` built once per tokenizer). Full output: `tokenizer-template.json`.

| Item | R0 | R0M-KV | Result |
|---|---|---|---|
| Vocabulary size | 248,320 | 248,320 | same size |
| Tokens | | | 243 of 248,320 differ, indices 248,077 onward: `[PAD248077]` becomes `<|reserved_token_248077|>` (same ids, renamed, typed as special/control) |
| Token types | | | 243 differ (the same reserved ids) |
| Merges | 247,587 | 500,709 | every R0 merge is in R0M-KV's list (0 only in R0); R0M-KV has 253,122 more (whitespace-run merges such as `Ġ ĠĠĠ`, `ĠĠ ĠĠ`); all 247,586 shared merges have a different rank (the lists are interleaved) |
| `tokenizer.ggml.pre`, model, bos/eos/pad ids | `qwen4`, `gpt2`, 248044/248046/248044 | same | equal |
| `tokenizer.chat_protocol` | absent | `qwen4` | new key (used by the engine's chat handling; the encoder used here is the checkpoint's) |
| Special literals matched by the tokenizer | 33 | 276 (33 + 243 reserved) | all 33 of R0's are present with the same ids |

## Token-id divergence

| Set | Result |
|---|---|
| 22 fixed strings (prose, code, unicode, emoji, numbers, URLs, JSON, whitespace runs of 80 spaces and 12 newlines, control and special literals), with `parse_special` false and true (44 encodings) | 44 of 44 identical |
| Rendered chat templates, synthetic: system+user, assistant turns, thinking (`reasoning_content`), tool call + tool response, each with and without a tool definition (8 renders) | 8 of 8 identical |
| Recovered corpus, Qwen4 rendering (`qwen4-corpus-prompts.jsonl.gz`, manifest `708865c8e66d...`), all 185 prompts rendered with the pack tokenizer of each pack through the checkpoint encoder | 185 of 185 identical: codeedit 30 (1,966,500 ids), needle 10 (722,703), toolcall 145 (7,072,906); 0 render errors |

Reading: the tokenizer difference does not change the ids of any tested text, of the chat templates, or of the corpus, even though the merge ranks and the special-token set differ. The effect is confined to the 243 reserved ids (never produced by encoding normal text) and to texts that contain literal `<|reserved_token_N|>` strings with `parse_special` on. Limits: the merge-rank change is exercised by about 10.8M ids of corpus text and the fixed strings, not by an exhaustive check; the whitespace merges added in R0M-KV could change ids for whitespace runs of lengths not tested (4 x 20 spaces and 12 newlines were tested), which is the one place a difference could still appear. The engine's own `/tokenize` and chat handling (`tokenizer.chat_protocol: qwen4`, absent in R0) were not exercised here; FEAT-002 compares the engine's `usage.prompt_tokens` for the corpus prompts on both packs.
