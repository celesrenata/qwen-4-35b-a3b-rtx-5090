set -e
source path.sh
export PYTHONPATH=$PWD/candidate:$PYTHONPATH FOXFIRE_MIXED_JSON=1 FOXFIRE_TOOL_CONTINUATION=1
"$py" -B tests.py
"$py" -B test59.py
"$py" -B testoff.py
"$py" -B test60.py
export FOXFIRE_ADAPTIVE_MIXED=1
unset FOXFIRE_MIXED_JSON FOXFIRE_TOOL_CONTINUATION
"$py" -B -m unittest serve.tests.test_parallel serve.tests.test_grammar serve.tests.test_call_in_thinking serve.tests.test_thinking_budget_dialects serve.tests.test_text_prompt serve.tests.test_qwen4_dialect serve.tests.test_prompt_progress serve.tests.test_reasoning_effort
