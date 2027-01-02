import unittest
from router import suspicious
from simulate import compare

def flag(args, q='check project red',line='red path src/main.py',**kw):
    b=dict(messages=[dict(role='tool',content=line),dict(role='user',content=q)])
    r=dict(finish_reason='tool_calls',tool_calls=[dict(function=dict(arguments=args))])
    return suspicious(b,dict(r,**kw))

class Cases(unittest.TestCase):
    def test_supported(self):self.assertFalse(flag({'path':'src/main.py'}))
    def test_unsupported(self):self.assertTrue(flag('{"path":"src/wrong.py"}'))
    def test_boundary(self):self.assertFalse(flag({'path':'x'},line='red-2 path y'))
    def test_refusal(self):self.assertFalse(flag({'path':'x'},refusal='no'))
    def test_ambiguous(self):self.assertFalse(flag({'path':'x'},q='project red or project blue'))
    def test_invalid(self):self.assertFalse(flag('invalid'))
    def test_nested(self):self.assertFalse(flag({'nested':[123]}))
    def test_multiple(self):self.assertFalse(flag({},tool_calls=[{},{}]))
    def test_bound(self):self.assertFalse(flag({'path':'x'},line='red y\n'*9))
    def test_cost(self):
        a=False,dict(prompt_tokens=10,completion_tokens=2)
        b=True,dict(prompt_tokens=10,completion_tokens=5)
        x=compare([(a,b,True,True),(b,a,True,False),(a,b,False,True)])
        self.assertEqual((x['wins'],x['losses'],x['prompt'],x['completion'],x['paired_p']),(1,1,40,11,1))
        self.assertEqual(compare([(a,b,True,True)]*6)['paired_p'],.03125)
