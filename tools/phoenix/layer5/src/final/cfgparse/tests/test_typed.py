import unittest

from cfgparse import get_bool, get_int, get_list, parse_ini

CFG = parse_ini("[s]\nn = 42\nflag = Yes\nbad = maybe\nitems = a, b ,, c\n")


class TypedTests(unittest.TestCase):
    def test_int(self):
        self.assertEqual(get_int(CFG, "s", "n"), 42)
        self.assertEqual(get_int(CFG, "s", "missing", 7), 7)

    def test_bool(self):
        self.assertTrue(get_bool(CFG, "s", "flag"))
        with self.assertRaises(ValueError):
            get_bool(CFG, "s", "bad")

    def test_list(self):
        self.assertEqual(get_list(CFG, "s", "items"), ["a", "b", "c"])
        self.assertEqual(get_list(CFG, "s", "missing", []), [])


if __name__ == "__main__":
    unittest.main()
