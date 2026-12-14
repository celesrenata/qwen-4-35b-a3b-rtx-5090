import unittest

from graphkit import CycleError, topo_sort


class TopoTests(unittest.TestCase):
    def test_chain(self):
        self.assertEqual(topo_sort({"a": ["b"], "b": ["c"]}), ["a", "b", "c"])

    def test_alphabetical_ties(self):
        self.assertEqual(topo_sort({"a": ["c", "b"], "b": [], "c": []}), ["a", "b", "c"])

    def test_independent_nodes(self):
        self.assertEqual(topo_sort({"z": [], "m": [], "a": []}), ["a", "m", "z"])

    def test_cycle(self):
        with self.assertRaises(CycleError):
            topo_sort({"a": ["b"], "b": ["a"]})


if __name__ == "__main__":
    unittest.main()
