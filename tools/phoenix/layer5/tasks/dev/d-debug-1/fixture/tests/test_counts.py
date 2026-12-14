import unittest
from collections import Counter

from textkit import word_count


class CountTests(unittest.TestCase):
    def test_word_count(self):
        self.assertEqual(word_count("It's the end, the END"), Counter({"the": 2, "end": 2, "it's": 1}))

    def test_empty(self):
        self.assertEqual(word_count(""), Counter())


if __name__ == "__main__":
    unittest.main()
