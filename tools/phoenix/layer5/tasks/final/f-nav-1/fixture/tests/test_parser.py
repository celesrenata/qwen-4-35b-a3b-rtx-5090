import unittest

from cfgparse import parse_ini

SAMPLE = """
# comment
name = demo
[server]
host = example.org
port = 8080
query = a=b&c=d
; another comment
[empty]
"""


class ParserTests(unittest.TestCase):
    def test_sections(self):
        cfg = parse_ini(SAMPLE)
        self.assertEqual(cfg["DEFAULT"], {"name": "demo"})
        self.assertEqual(cfg["server"]["host"], "example.org")
        self.assertEqual(cfg["empty"], {})

    def test_value_with_equals(self):
        self.assertEqual(parse_ini(SAMPLE)["server"]["query"], "a=b&c=d")

    def test_malformed(self):
        with self.assertRaises(ValueError):
            parse_ini("[s]\njust words")


if __name__ == "__main__":
    unittest.main()
