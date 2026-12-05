# SPECTRE: speculation controls, yield reconciliation and the round boundary (OVERDRIVE FEAT-003)

Evidence classes: **log** (Campaign R `cr-03` stdout, engine report lines), **source** (control `53aa09a6`, `load/decode.cpp`, `cli/options.cpp`), **trace** (Nsight Systems numbers recorded by the earlier analysis, not re-derived here), **not measured** (every arm of the control matrix, any candidate).

## 1. The yield identity, reproduced

`python3 tools/wildfire/spectre_reconcile.py tests/wildfire/fixtures/cr03_base_8K_a.stdout --max-new 256` (the fixture is `cr-03-baseline/base_8K_a.stdout` without its `prompt :` line):

```
256 delivered = 140 rounds + 117 accepted - 1 truncated   (cause: max-new, inferred)
```

- Every window of width T carries T-1 drafts and always yields one more token (the verifier's bonus), so a window commits `accepted + 1` tokens: committed = rounds + accepted = 257.
- `produced` is empty when the loop starts (teacher forcing, `token_path.cpp:170`). The first window is a width-1 window and its bonus token is the first generated token, so there is **no separate initial token** to add.
- The last window committed 257 - 256 = 1 token more than `--max-new` allowed; the loop stops `produced` at `max_new` (`decode.cpp:311`), so that token is never delivered. Without a `spectre counters` line (patch 0004, not in the control engine that produced cr-03) the cause is inferred from `--max-new` and the last id; with the line the EOS-cut and `--max-new`-cut tokens are counted exactly and cross-checked against committed - delivered. EOS ends the loop before drafting (`decode.cpp:316`), the length limit skips the draft call.
- Drafts: 148 offered, 117 accepted, 31 rejected. Lookup (`suffix drafts`): 11 windows, 18 accepted of 30. Drafter (MTP) windows: 148 - 30 = 118 offered, 99 accepted. `tokens per round 1.84` in the engine's own line is committed per round, 257/140 = 1.836.
- Width histogram `T1:11 T2:118 T3:3 T4:8`, mean 2.06 although the verifier cap is 4: the allocated width (4) is not the proposal depth (mean 1.06 drafts per window).

Unprofiled yield, not profiled medians (`decode 256 tokens in 902.1 ms`, the engine's own mean over all 140 rounds): 6.444 ms per round, 0.2849 committed tokens per ms (257 / 902.1), 283.78 delivered tok/s. `cr-03` 8K run b: 6.418 ms per round, 284.92 tok/s. 32K: 6.796 ms per round, 258.01 tok/s (128 new tokens, 73 rounds, 56 accepted: 128 = 73 + 56 - 1). The profiled median round of 6.22 ms is a different statistic (profiled, median) and is not substituted anywhere.

## 2. What each control arm is (source)

| arm | command | what it measures |
|---|---|---|
| default | generate `--spec 2` | MTP depth 1 plus prompt lookup (`--suffix-draft 3` is on by default, `options.hpp:120`). Verifier width is `min(spec + 2, 8) = 4` (`cli/options.cpp:164`). Campaign R's "4-token window" is this: MTP windows of width 1 or 2 plus lookup windows up to width 4 |
| MTP only | `--suffix-draft 0` | width is `spec` |
| T1 windows | `--spec 2 --suffix-draft 0 --mtp-max-t 1` | windows of width 1, but the drafter is loaded and `mtp.draft` runs after every window (`decode.cpp:323`). **Not a no-speculation reference**; labelled as such in the matrix |
| depth | `--spec 3, 4, 6, 8` with and without lookup | latency/yield curve as the verifier widens |
| **true no-speculation** | **server** `--spec 0` (or 1) | the only arm without the drafter: generate mode refuses `--spec < 2` (`load/model.cpp:67`); `cli/options.cpp:155` normalizes server 0/1 to no drafter |

Pipelined windows (`serve/verify.cpp:61`) need a two-stage layer split, so they do not apply on one GPU. `tools/wildfire/spectre_matrix.py --write` freezes the arms as `results/wildfire/overdrive/spectre-control-matrix.json` (13 cells: 11 generate at 256 new tokens on the 8K coding prompt, 2 server). Nothing in it has been run.

The objective is committed tokens per GPU millisecond. `spectre_reconcile.py` prints one row per run (`commit/rnd`, `ms/round`, `commit/ms`, delivered tok/s) so the width sweep gives the curve directly; a wider window is better only if committed per ms rises, because a wider verify costs more (the trace's hc8 time per verify launch alone goes 1.34, 1.68, 1.92, 2.20 ms for widths 1 to 4, `docs/HC_FIRE_ANALYSIS.md`).

## 3. The round boundary (source for the dependency, trace numbers recorded earlier)

Order inside a round (`decode.cpp:262-330`): build the window (host) -> `ver.run` (verify graph; the host blocks until `outv` is read back) -> host computes accepted count `a` by comparing `window` with `outv` -> `ver.commit(a+1)` (asynchronous, `set_commit_async`) -> host appends the tokens to `produced` and the lookup index -> `mtp.draft(T, outv, p, a, ...)` -> host sets `x`, `p`, then the next iteration builds its window from the draft ids and launches the next verify graph.

The CPU dependency that holds the next graph back: the next window's content (`drafts[]` or lookup `sbuf[]`) and its width T (which selects which captured verify graph to launch) are computed on the host from `a` and from `mtp.draft`'s read-back probabilities (`dprob`, `draft_keep`). The next graph cannot be launched until the host has `a` (one device-to-host read), has run the draft call (its own launch and read-back), and has chosen T. Recorded trace numbers: GPU idle about 152 us after the verify ends and about 314 us before the next verify starts, about 466 us per round in total; the next graph's launch API call precedes its first kernel by about 481 us. This is 7% of the 6.44 ms unprofiled round.

Options, none implemented, each with its constraint:

1. Device-resident accepted count: compute `a` on the GPU in the commit/draft graphs. Safe if the arithmetic is the same integer comparison; the host still needs `a` for the token stream, but off the critical path.
2. Draft inside the commit graph: needs the draft kernel chain to be graph-capturable with `a` as a device value (the MTP draft already runs as captured graphs, `mtp.prewarm`), and a device-side choice of T among a fixed set of graphs (conditional or fixed max-width graph with masked tail rows).
3. Launch the next verify graph at the widest T and mask: removes the host's T decision, costs the wider verify's extra time every round.

Every option must keep exact target sampling and state rollback: the commit of `a+1` positions, the recurrent (GDN) state and the KV of rejected rows. That is why none is attempted without the rollback qualification (`cr-02` rollback cell on the control) as the baseline; any candidate needs its own rollback cell and token-equality cell against the control.

## 4. Counters available

Stock report: `speculation` (rounds, offered, accepted), `window sizes`, `suffix drafts`, `accepted per round`, `verify window`, `mtp` ms per round, `output`, `decode`. Patch 0004 (`spectre counters`): non-lookup (MTP) windows, drafts and accepted, lookup windows, drafts and accepted, EOS-cut windows and tokens, `--max-new`-cut tokens; applied in `basalt-spectre-candidate` and `basalt-upstream-assimilation`. Server: `/metrics` (offered, accepted, generation tokens) and `--draft-log` W lines per window. EOS and length truncation are covered by `tests/wildfire/test_spec_eos.py`.
