import unittest

from schedkit import merge_intervals, overlaps


class IntervalTests(unittest.TestCase):
    def test_overlapping(self):
        self.assertEqual(merge_intervals([(1, 3), (2, 4)]), [(1, 4)])

    def test_touching(self):
        self.assertEqual(merge_intervals([(1, 2), (2, 3)]), [(1, 3)])

    def test_disjoint_and_unsorted(self):
        self.assertEqual(merge_intervals([(5, 6), (1, 2)]), [(1, 2), (5, 6)])

    def test_nested(self):
        self.assertEqual(merge_intervals([(1, 10), (2, 3)]), [(1, 10)])

    def test_overlaps(self):
        self.assertFalse(overlaps((1, 3), (3, 5)))
        self.assertTrue(overlaps((1, 4), (3, 5)))


if __name__ == "__main__":
    unittest.main()
