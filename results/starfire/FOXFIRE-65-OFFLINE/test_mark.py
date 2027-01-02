import unittest
from pathlib import Path
from slot_trace import mark
class MarkTest(unittest.TestCase):
    def test_observed_drained_trace(self):
        path=Path('runs/raw-direct/slots.jsonl')
        self.assertEqual(mark(path)[:2],(16,len(path.read_text().splitlines())-1))
    def test_busy_trace(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as td:
            p=Path(td)/'events'
            p.write_text('{"slots":16}\n[1,42,0,true,1,1,30]\n')
            with self.assertRaises(RuntimeError):mark(p)
if __name__=='__main__': unittest.main()
