import unittest

from textkit import slugify


class SlugTests(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(slugify("Hello, World!"), "hello-world")

    def test_collapses_runs(self):
        self.assertEqual(slugify("a  --  b"), "a-b")

    def test_trims(self):
        self.assertEqual(slugify("  Hi  "), "hi")

    def test_max_length(self):
        self.assertEqual(slugify("abc def ghi", max_length=7), "abc-def")

    def test_max_length_no_trailing_dash(self):
        self.assertEqual(slugify("abc def ghi", max_length=4), "abc")


if __name__ == "__main__":
    unittest.main()
