import unittest

from ledger import Account, InsufficientFunds, transfer


class AtomicTests(unittest.TestCase):
    def test_failed_transfer_changes_nothing(self):
        a, b = Account("a", 100), Account("b", 5)
        with self.assertRaises(InsufficientFunds):
            transfer(a, b, 200, "x")
        self.assertEqual((a.balance, b.balance), (100, 5))
        self.assertEqual(a.history, [])
        self.assertEqual(b.history, [])


if __name__ == "__main__":
    unittest.main()
