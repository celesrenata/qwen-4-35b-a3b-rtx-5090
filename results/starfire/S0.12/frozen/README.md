# Accuracy qualification inputs

The shipped Basalt score.py accepts offline rows, not the --suite frozen --engine HTTP interface in the ladder. The repository snapshot here is copied from work/starfire/basalt/tools/quality_suite. Run the tests with /run/current-system/sw/bin/python3 -m unittest -q test_score.

Verified /var/lib/foxfire/quality/qwen4-35b-a3b/SHA256SUMS on esnixi. The full BF16 reference has 417 conversations, 409890 tokens, 409473 scored positions and maximum length 32128. Seven conversations exceed the default 5120 limit. Set --max-context 32768. Require exactly 417 outputs in each clean directory. Avoid --smoke and --limit for full scoring.

For D2 survivors use basalt_score.py --pack PACK --ref REF --out NEW_DIR --engine ENGINE --gpu 0 --max-context 32768 per arm, with a reviewed launcher supplying the correct flags and experiment to the engine. The stock script does not forward the candidate flags. Then run score.py REF --basalt A/conv_*.txt --basalt2 B/conv_*.txt --role assistant --boot 2000 --json paired.json. Verify rows and token positions before accepting. Report coverage of each optimized path separately. Teacher-forced scores alone cannot establish speculative verification path execution.
