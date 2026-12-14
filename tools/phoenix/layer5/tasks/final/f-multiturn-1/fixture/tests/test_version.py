import unittest

from semverkit import parse


class VersionTests(unittest.TestCase):
    def test_parse_and_str(self):
        self.assertEqual(str(parse("1.2.3-rc.1")), "1.2.3-rc.1")

    def test_invalid(self):
        for bad in ["1.2", "a.b.c", "1.2.3-", ""]:
            with self.assertRaises(ValueError, msg=bad):
                parse(bad)

    def test_numeric_order(self):
        self.assertLess(parse("1.2.3"), parse("1.10.0"))

    def test_release_after_prerelease(self):
        self.assertLess(parse("1.0.0-alpha"), parse("1.0.0"))

    def test_prerelease_alpha_order(self):
        self.assertLess(parse("1.0.0-alpha"), parse("1.0.0-beta"))
        self.assertLess(parse("1.0.0-alpha.1"), parse("1.0.0-alpha.2"))


if __name__ == "__main__":
    unittest.main()
