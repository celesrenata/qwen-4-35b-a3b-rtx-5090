import unittest

from inventory import Item


class ItemTests(unittest.TestCase):
    def test_value(self):
        self.assertEqual(Item("A", "a", 3, 250).value_cents(), 750)

    def test_is_low_at_level(self):
        self.assertTrue(Item("A", "a", 5, 1, reorder_level=5).is_low())

    def test_not_low_above_level(self):
        self.assertFalse(Item("A", "a", 6, 1, reorder_level=5).is_low())


if __name__ == "__main__":
    unittest.main()
