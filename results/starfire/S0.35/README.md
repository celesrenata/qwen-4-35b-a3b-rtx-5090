# S0.35 • feasible draft allocation

Use foxfire-s035.patch after S0.33 and S0.34. In the existing experimental draft cost path, SF35_FEASIBLE restricts the marginal candidates to tokens a slot can actually verify under the session window, context and output limits. Skip the new restriction for pending prompt reads, suffix, tree or guarded slots. The original path is the control inside the same binary.

See ../S0.34/README.md for the 1K pilot design. Append cost35:cost guard35:guard to the batch command there. The driver chooses the S0.35 binary for both, enables BASALT_EXP_DRAFT_COST and sets SF35_FEASIBLE only for guard35. The shared adaptive reference gbase is the S0.34 binary without its kernel flags. All arms retain the 16-slot fully resident setting. See ../S0.33/pilots.py and raw output there.

All 145 sequences including warmups matched gbase for each arm. The adjusted cost model scored 1693.96 tokens/s against 1691.15 for the original cost model (+0.17%) and 1705.90 for gbase (−0.70%). Relative to gbase, proposed drafts fell from 14660 to 14227 but accepted drafts fell from 11526 to 11294 and slot windows rose from 5369 to 5424. Keep the cost path disabled. This short pilot does not establish a difference at long contexts.
