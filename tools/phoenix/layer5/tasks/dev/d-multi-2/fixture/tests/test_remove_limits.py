import unittest

from inventory import Inventory, Item


class RemoveLimitTests(unittest.TestCase):
    def test_remove_more_than_stock(self):
        inv = Inventory()
        inv.add(Item("A1", "bolt", 3, 25))
        with self.assertRaises(ValueError):
            inv.remove("A1", 4)
        self.assertEqual(inv.items()[0].qty, 3)

    def test_remove_exactly_all(self):
        inv = Inventory()
        inv.add(Item("A1", "bolt", 3, 25))
        inv.remove("A1", 3)
        self.assertEqual(inv.items()[0].qty, 0)


if __name__ == "__main__":
    unittest.main()
