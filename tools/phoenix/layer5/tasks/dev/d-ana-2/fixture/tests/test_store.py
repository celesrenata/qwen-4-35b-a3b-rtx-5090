import unittest

from inventory import Inventory, Item


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.inv = Inventory()
        self.inv.add(Item("B2", "nut", 3, 100))
        self.inv.add(Item("A1", "bolt", 10, 25))

    def test_add_merges_same_sku(self):
        self.inv.add(Item("A1", "bolt", 5, 25))
        self.assertEqual(self.inv.items()[0].qty, 15)

    def test_total_value(self):
        self.assertEqual(self.inv.total_value_cents(), 550)

    def test_low_stock_sorted(self):
        self.inv.add(Item("0Z", "washer", 1, 1))
        self.assertEqual(self.inv.low_stock(), ["0Z", "B2"])

    def test_remove(self):
        self.inv.remove("A1", 4)
        self.assertEqual(self.inv.items()[0].qty, 6)

    def test_remove_unknown_sku(self):
        with self.assertRaises(KeyError):
            self.inv.remove("nope", 1)

    def test_remove_zero(self):
        with self.assertRaises(ValueError):
            self.inv.remove("A1", 0)


if __name__ == "__main__":
    unittest.main()
