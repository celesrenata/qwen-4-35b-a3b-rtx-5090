import test_wire,unittest
from serve.models import qwen4
assert hasattr(qwen4,'_wire_tool')
suite=unittest.defaultTestLoader.loadTestsFromNames(['serve.tests.test_grammar','serve.tests.test_tool_param_decode','serve.tests.test_tool_choice','serve.tests.test_tool_markup_retry','serve.tests.test_tool_order','serve.tests.test_qwen4_dialect','serve.tests.test_qwen4_encoder','serve.tests.test_qwen_dialect'])
result=unittest.TextTestRunner().run(suite)
raise SystemExit(not result.wasSuccessful())
