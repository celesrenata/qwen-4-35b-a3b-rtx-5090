# STARFIRE greedy lookup width

Experimental patch for the Qwen4 STQ Basalt port at `b10bb5c4e559155273970451ce51dd3029fcb9c5`. This standalone patch uses the shared serve loop. It was tested on the [tile4Limit engine](../../../results/starfire/stq4468/long-prefill/gather120/clean-port/tile4Limit.patch). Do not stack it with the first lookup-only prototype. It does not require the older adaptive drafting patch.

From this folder, run `bash test.sh /absolute/path/to/unpatched/port`. This checks applicability and runs CPU boundary and isolation tests in a temporary directory. Apply [the patch](0001-greedy-lookup-8-16.patch) from the target checkout with `git apply`, then rebuild the engine.

Set `STARFIRE_ADAPTIVE_VERIFY=1` only on the candidate engine process and use `--spec 14 --suffix-draft 3 --drafter dflash2 --greedy`. On this pin these options reserve 16 rows, including two additional lookup rows. The 8-row neural block stays unchanged. Each request starts with an 8-row limit. A perfect 7-draft neural block or at least 85% acceptance of seven or more lookup proposals permits 16 rows on the next lookup decision. Otherwise the limit returns to eight. Shorter windows remain valid. Check observed W widths and batch A decision records in the draft log. The environment switch is read at process startup or first use. Leave it unset for normal operation.

[Results and recommendation](../../../results/starfire/stq4468/adaptive120/README.md) · [Reproduction and limitations](../../../results/starfire/stq4468/adaptive120/METHOD.md)
