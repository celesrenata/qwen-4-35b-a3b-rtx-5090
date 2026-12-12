# CR-06: audit of upstream jesdga95/basalt PR #2384 against the CROWN qualification tools

## PR facts (read with git in /Users/celes/work/basalt-up after `git fetch origin`, 2026-12-12)

- Title: "tools: distribution_agreement's KLD reads the P lines as the log probabilities they are". One file, `tools/distribution_agreement.py`, 3 insertions and 4 deletions. No engine or library file changes.
- PR head `9739a256769605d58dc25494e7ad69f7d3c8093a` (author date 2026-12-12T07:41:29+02:00), fetched as `refs/pull/2384/head`. Its parent is `2dcd8c26119ad69410f5e956c42df2e1e34cd35a`, which is also the merge base with origin/main. The PR is not in origin/main.
- `origin/main` at fetch time: `35b7a4bb4291dcfa26a311eb4f254dc009988467`. The checkout our engines are built from, `HEAD`: `8487f553530ff20b56e8e391a783a671dc7e405c` (255 commits behind origin/main).
- The defect: the tool read the engine's `P` lines, which carry natural-log probabilities, as probabilities (`if pk > 0 and qk > 0: k += pk * math.log(pk / qk)`). Log probabilities are never positive, so the guard skipped every token and the printed KLD was 0. The fix is `k += math.exp(lp) * (lp - lq)`; `max |dp|` changes from a difference of log probabilities read as probabilities to `abs(lp - lq)`.

## Files affected as files

- `tools/wildfire/upstream_tools/distribution_agreement.py` (our vendored copy), lines 139 to 144: the same loop (`pk, qk = pd[tok], qd[tok]`, `if pk > 0 and qk > 0: k += pk * math.log(pk / qk)`, `mx = max(mx, abs(pk - qk))`). Affected as a file.
- A grep of `tools/`, `tests/`, `docs/crown`, `results/crown` and `results/revised` for `distribution_agreement` finds only that file. For `agreement_parse` it finds the WILDFIRE campaign generators and `tools/wildfire/logits_compare.py`; none of them is a CROWN tool, and `agreement_parse.py` does not compute a KLD. Nothing under `tools/crown`, `docs/crown` or `results/crown` references the vendored tool.

## Per-estimator verdict (the code that computes the qualification KLD)

| Estimator | Code read | Verdict |
|---|---|---|
| `basalt-bench --quality` (E3, Tier 1 engine-side KLD) | upstream `src/program/quality_suite.cpp` lines 666 to 686: `p = exp(rlp)`, `kl += p * (rlp - tlp)`, plus the leftover mass term `Lp * log(Lp / Lq)`. The reference and engine values are log probabilities and are exponentiated before they weight the sum. | Not affected |
| wikitext KLD gate (`--kld`, not used for qualification, listed for completeness) | upstream `include/basalt/program/ppl_gate.hpp` line 216: `kld += exp(lb) * (lb - lg[i] + lse)` | Not affected |
| `tools/crown/tier1_report.py` (Tier 1 recompute) | lines 135 to 139: `kl = sum(exp(r_lp) * (r_lp - qd))` plus the leftover term. It also recomputes the engine's own KLD and raises when they differ by more than 1e-5 (lines 231 to 233), so an always-zero defect would be caught. | Not affected |
| Gate v2 E2 scorer, `score_v2.py` and its inputs `r0mkv_stats.py` and `compare_r0mkv.py` (esnixi `/var/lib/foxfire/crown/gate2/g1/scripts`) | `r0mkv_stats.py` lines 22 to 25: `pa = exp(al[k])`, renormalised over the shared set, then `pa/za * log(pa/za / (pb/zb))`. `compare_r0mkv.py` line 100: `exp(la) * (la - lb)` after a log-sum-exp normalisation. `score_v2.py` only consumes the per-position `kld` those compute. | Not affected |
| `tools/wildfire/upstream_tools/forced_score_agreement.py` | Compares per-position NLL and top-1 flips from the engine's `score=N` rows. It has no KLD term. | Not affected (no KLD computed) |
| `tools/wildfire/upstream_tools/distribution_agreement.py` (vendored) | Lines 139 to 144 as quoted above. | Affected, but no CROWN qualification result was produced with it |

Cross-check by arithmetic: the qualification KLDs are nonzero (E3 0.072744 on the finalist, E2 0.008121), which the always-zero defect cannot produce, and the R0-against-R0 control prints KLD 0 as it must (Gate v2 determinism check, 48,055 positions, KLD 0, 0 flips).

## Decision

No affected dependency is demonstrated, so nothing is re-scored. The only affected file is the vendored `distribution_agreement.py`, which no CROWN estimator calls. Proposed, not made: when the upstream 0.7.3 track next refreshes the vendored tools, take the one-line fix from `9739a256` (`k += math.exp(lp) * (lp - lq)` and `mx = max(mx, abs(lp - lq))`); until then, do not cite a KLD printed by that tool (it prints 0). The upstream 0.7.3 track owns that file and it was not edited here.
