import unittest

from graphkit import connected_components


class ComponentTests(unittest.TestCase):
    def test_components(self):
        got = connected_components(["d", "a", "b", "c", "e"], [("a", "b"), ("c", "b")])
        self.assertEqual(got, [["a", "b", "c"], ["d"], ["e"]])

    def test_no_edges(self):
        self.assertEqual(connected_components(["b", "a"], []), [["a"], ["b"]])

    def test_result_order_is_sorted(self):
        got = connected_components(["z", "y", "a", "b"], [("z", "y"), ("b", "a")])
        self.assertEqual(got, [["a", "b"], ["y", "z"]])


if __name__ == "__main__":
    unittest.main()
