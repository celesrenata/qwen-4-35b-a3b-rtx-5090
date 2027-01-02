# STARFIRE S0.22 offline replay, 28 December 2026

Exploratory. Both cohorts were inspected before design. No requests, execution, production edits or C data. Keep the archive private.

| Correct tool tasks | A | B | Combined |
|---|---:|---:|---:|
| Low |111|106|217|
| High |124|123|247|
| S0.20 selective |133|131|264|
| Also check labelled notes after overflow |135|131|266|
| Also flag multiple calls when exactly one requested |136|131|267|
| Diagnostic only, also include empty stop |137|134|271|
| Oracle choosing the better recorded response |137|135|272|

Candidate replaces 65 of 290 proposals with the recorded high-effort answer. Five extra selections beyond S0.20 cost 173777 prompt and 2944 completion tokens before any prefix reuse, yielding three extra successes on A and zero on B. No observed regressions. Insufficient evidence to promote. No throughput conclusion. The archive omits refusal fields, so missing calls cannot be separated from refusals. Keep empty stops diagnostic only. Flags measure literal support in one synthetic format. They do not validate intent or authorize any action. Do not dispatch proposals. Even perfect selection leaves 18 joint failures. Next compare grounded generation with unmodified generation on independent cases after GPU stability is established.

From this directory run
```sh
PYTHONPATH=../S0.20 python3 -B -m unittest -v test_policy
cd ../S0.19
PYTHONPATH=.:../S0.20 python3 -B ../S0.22-replay/replay.py
```

Previous boot kernel journal in PST shows mapping allocation failure 21:21:35.108020, DRM mapping warning .108227, first Xid 31 on Hyprland .125021 and Xid 44 on Quickshell .136018. Basalt was among later affected clients. This sequence does not establish root cause. Avoid concurrent replay on the display GPU.
