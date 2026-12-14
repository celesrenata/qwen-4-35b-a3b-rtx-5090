import unittest

from graphkit import shortest_path

G = {"a": {"b": 10, "c": 1}, "c": {"b": 1}, "b": {"d": 2}}


class PathTests(unittest.TestCase):
    def test_cheaper_indirect(self):
        self.assertEqual(shortest_path(G, "a", "b"), (2, ["a", "c", "b"]))

    def test_longer(self):
        self.assertEqual(shortest_path(G, "a", "d"), (4, ["a", "c", "b", "d"]))

    def test_unreachable(self):
        self.assertIsNone(shortest_path(G, "d", "a"))

    def test_same_node(self):
        self.assertEqual(shortest_path(G, "a", "a"), (0, ["a"]))


if __name__ == "__main__":
    unittest.main()
