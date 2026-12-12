"""python3 -m unittest discover -s tools/crown/mtbench -p 'test_enginelog.py'"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import enginelog as E  # noqa: E402

LOG = """boot noise
basalt serve: prompt 9000 tokens = 8192 reused + 808 read in 1250.5 ms (646.1 tok/s), 40 generated in 800.0 ms (50.0 tok/s), x
basalt serve: prompt 12000 tokens = 4096 reused + 3904 of 7904 read in 6000.0 ms (650.7 tok/s), 12 generated in 300.0 ms (40.0 tok/s)
basalt serve: prompt 55 tokens = 0 reused + 0 of 55 read in 0.0 ms (0.0 tok/s), 3 generated in 90.0 ms (33.3 tok/s)
basalt serve: host K/V share: slot 1 reuses 8192 positions of slot 0's checkpoint: 40 of 40 layers shared, 128 chunk mappings without a copy, 3.5 MiB of boundary copied, more
basalt serve: prompt kept the ids of slot 0 from token 100 on: the same bytes in other pieces (+2 tokens; 90 held ids, 7 of them past the first difference)
basalt serve: KV ledger: gpu 1 MiB host 512.0 MiB committed
basalt serve: KV ledger: gpu 1 MiB host 700 MiB pinned
basalt serve: host K/V: slot 1 backs 3 chunks, pool 100.5 of 24576 MiB committed
basalt serve: host K/V: slot 1 gives back 3 chunks, pool 90.0 of 24576 MiB committed
"""


class T(unittest.TestCase):
    def test_done(self):
        d = E.done_lines(LOG)
        self.assertEqual(len(d), 3)
        self.assertEqual((d[0]["prompt"], d[0]["reused"], d[0]["read"], d[0]["of"]), (9000, 8192, 808, 808))
        self.assertEqual((d[1]["read"], d[1]["of"], d[1]["prefill_ms"]), (3904, 7904, 6000.0))
        self.assertEqual((d[2]["reused"], d[2]["read"], d[2]["generated"], d[2]["decode_tok_s"]), (0, 0, 3, 33.3))

    def test_share_respell(self):
        s = E.share_lines(LOG)
        self.assertEqual(s, [dict(slot=1, positions=8192, source=0, layers_shared=40, layers=40, chunks=128, boundary_mib=3.5)])
        r = E.respell_lines(LOG)
        self.assertEqual((r[0]["source"], r[0]["at"], r[0]["delta"], r[0]["past_first_difference"]), ("slot 0", 100, 2, 7))

    def test_ledger_pool(self):
        self.assertEqual(E.ledger_host_mib(LOG), 700.0)
        self.assertEqual(E.pool_last_mib(LOG), (90.0, 24576.0))

    def test_negative(self):
        # file names and substrings are not engine lines
        fake = "prompt 9000 tokens = 8192 reused + 808 read\nnote: reused.log read.txt\n"
        self.assertEqual(E.done_lines(fake), [])
        self.assertEqual(E.share_lines(fake), [])
        self.assertIsNone(E.ledger_host_mib(fake))
        self.assertIsNone(E.pool_last_mib(fake))

    def test_crash_err(self):
        self.assertFalse(E.crashed(LOG))
        self.assertTrue(E.crashed("x\nSegmentation fault\n"))
        self.assertEqual(E.err_lines("ok\nERR boom\nbasalt serve: error x\n"), ["ERR boom", "basalt serve: error x"])


if __name__ == "__main__":
    unittest.main()
