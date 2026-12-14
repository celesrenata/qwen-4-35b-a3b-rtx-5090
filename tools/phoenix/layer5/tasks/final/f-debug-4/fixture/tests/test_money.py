import unittest

from ledger import apply_percent, format_cents, parse_amount


class MoneyTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_amount("12.34"), 1234)
        self.assertEqual(parse_amount("-0.5"), -50)

    def test_parse_rounds_half_up(self):
        self.assertEqual(parse_amount("0.005"), 1)
        self.assertEqual(parse_amount("0.004"), 0)

    def test_format(self):
        self.assertEqual(format_cents(1234), "12.34")
        self.assertEqual(format_cents(-5), "-0.05")

    def test_percent(self):
        self.assertEqual(apply_percent(1000, "7.5"), 75)
        self.assertEqual(apply_percent(1001, "50"), 501)


if __name__ == "__main__":
    unittest.main()
