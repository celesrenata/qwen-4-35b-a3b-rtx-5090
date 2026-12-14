import unittest

from inventory import Inventory, Item, render_report


class ReportTests(unittest.TestCase):
    def test_report(self):
        inv = Inventory()
        inv.add(Item("B2", "nut", 3, 100))
        inv.add(Item("A1", "bolt", 10, 25))
        lines = render_report(inv).split("\n")
        self.assertEqual(lines[1].split(), ["A1", "bolt", "10", "$2.50"])
        self.assertEqual(lines[2].split(), ["B2", "nut", "3", "$3.00"])
        self.assertEqual(lines[-1], "TOTAL: $5.50")


if __name__ == "__main__":
    unittest.main()
