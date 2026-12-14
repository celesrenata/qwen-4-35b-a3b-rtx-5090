import unittest

from textkit import wrap_text


class WrapTests(unittest.TestCase):
    def test_simple(self):
        self.assertEqual(wrap_text("the quick brown fox", 10), ["the quick", "brown fox"])

    def test_exact_width_fits(self):
        self.assertEqual(wrap_text("abc def", 7), ["abc def"])

    def test_long_word_gets_own_line(self):
        self.assertEqual(wrap_text("supercalifragilistic a", 5), ["supercalifragilistic", "a"])

    def test_empty(self):
        self.assertEqual(wrap_text("", 10), [])


if __name__ == "__main__":
    unittest.main()
