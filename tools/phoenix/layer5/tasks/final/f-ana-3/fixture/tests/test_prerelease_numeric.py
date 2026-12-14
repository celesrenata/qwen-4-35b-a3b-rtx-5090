import unittest

from semverkit import parse


class NumericPrereleaseTests(unittest.TestCase):
    def test_numeric_identifiers_compare_numerically(self):
        self.assertLess(parse("1.0.0-alpha.2"), parse("1.0.0-alpha.10"))

    def test_numeric_before_alphanumeric(self):
        self.assertLess(parse("1.0.0-1"), parse("1.0.0-alpha"))

    def test_shorter_prefix_is_smaller(self):
        self.assertLess(parse("1.0.0-alpha"), parse("1.0.0-alpha.1"))


if __name__ == "__main__":
    unittest.main()
