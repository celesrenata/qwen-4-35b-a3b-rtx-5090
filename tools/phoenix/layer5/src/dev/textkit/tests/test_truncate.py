import unittest

from textkit import truncate_words


class TruncateTests(unittest.TestCase):
    def test_cut(self):
        self.assertEqual(truncate_words("a b c d", 2), "a b...")

    def test_short_text_unchanged(self):
        self.assertEqual(truncate_words("a b", 5), "a b")

    def test_exact_limit_unchanged(self):
        self.assertEqual(truncate_words("a b", 2), "a b")

    def test_custom_suffix(self):
        self.assertEqual(truncate_words("a b c", 1, suffix="~"), "a~")


if __name__ == "__main__":
    unittest.main()
