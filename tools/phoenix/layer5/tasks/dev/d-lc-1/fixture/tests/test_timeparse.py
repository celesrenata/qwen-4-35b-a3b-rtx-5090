import unittest

from schedkit import format_hhmm, parse_hhmm


class TimeTests(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_hhmm("09:30"), 570)

    def test_bad_inputs(self):
        for bad in ["25:00", "12:60", "abc", "12", "12:3x", ""]:
            with self.assertRaises(ValueError, msg=bad):
                parse_hhmm(bad)

    def test_format(self):
        self.assertEqual(format_hhmm(570), "09:30")


if __name__ == "__main__":
    unittest.main()
