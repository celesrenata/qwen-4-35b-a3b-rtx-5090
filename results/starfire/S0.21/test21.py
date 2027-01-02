from evidence import *
import unittest
class Test(unittest.TestCase):
 def body(self,lines,q='project red'):
  return dict(tools=[{}],messages=[dict(role='tool',content=lines),dict(role='user',content=q)])
 def test_exact(self):
  self.assertEqual(notes(self.body('# ENV: red prod\n# ENV: red-2 test\n# ENV: reddish dev')),[(0,'# ENV: red prod')])
 def test_ambiguous(self):
  for b in [self.body('# ENV: red a\n# ENV: red b'),self.body('# ENV: red a','project red vs project blue'),self.body('red=3'),self.body('# ENV: red '+250*'x')]:
   self.assertIs(focus(b),b)
 def test_no_mutation(self):
  b=self.body('# ENV: red prod');a=json.dumps(b);self.assertNotEqual(focus(b),b);self.assertEqual(json.dumps(b),a)
 def test_multiple_sources(self):
  self.assertFalse(pick([(1,'RED_ACCESS_CODE = A'),(2,'red access code: B')],['red']))
 def test_boundaries(self):
  self.assertEqual(pick([(1,'RED_ACCESS_CODE = A'),(2,'redd access code: B')],['red']),[(1,'RED_ACCESS_CODE = A')])
