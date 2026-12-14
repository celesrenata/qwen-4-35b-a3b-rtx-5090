import unittest

from semverkit import satisfies


class RangeTests(unittest.TestCase):
    def test_compound(self):
        self.assertTrue(satisfies("1.5.0", ">=1.2.0,<2.0.0"))
        self.assertFalse(satisfies("2.0.0", ">=1.2.0,<2.0.0"))

    def test_strictly_greater(self):
        self.assertFalse(satisfies("1.0.0", ">1.0.0"))
        self.assertTrue(satisfies("1.0.1", ">1.0.0"))

    def test_less_equal_and_equal(self):
        self.assertTrue(satisfies("1.0.0", "<=1.0.0"))
        self.assertTrue(satisfies("1.0.0", "==1.0.0"))
        self.assertFalse(satisfies("1.0.1", "==1.0.0"))

    def test_bad_clause(self):
        with self.assertRaises(ValueError):
            satisfies("1.0.0", "~1.0.0")


if __name__ == "__main__":
    unittest.main()
