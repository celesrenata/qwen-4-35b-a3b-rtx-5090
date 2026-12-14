import unittest

from cfgparse import interpolate, parse_ini

CFG = parse_ini("root = /srv\n[app]\ndata = ${root}/data\nlogs = ${data}/logs\nloop = ${loop}\n")


class InterpTests(unittest.TestCase):
    def test_default_fallback(self):
        self.assertEqual(interpolate(CFG, "app", "data"), "/srv/data")

    def test_nested(self):
        self.assertEqual(interpolate(CFG, "app", "logs"), "/srv/data/logs")

    def test_cycle(self):
        with self.assertRaises(ValueError):
            interpolate(CFG, "app", "loop")

    def test_unknown(self):
        cfg = parse_ini("[s]\na = ${nope}\n")
        with self.assertRaises(KeyError):
            interpolate(cfg, "s", "a")


if __name__ == "__main__":
    unittest.main()
