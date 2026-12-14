import unittest

from ledger import Account, InsufficientFunds, transfer


class AccountTests(unittest.TestCase):
    def test_debit_to_overdraft_limit(self):
        acct = Account("a", balance=100, overdraft=50)
        acct.debit(150)
        self.assertEqual(acct.balance, -50)

    def test_debit_beyond_overdraft(self):
        acct = Account("a", balance=100, overdraft=50)
        with self.assertRaises(InsufficientFunds):
            acct.debit(151)

    def test_nonpositive_amount(self):
        with self.assertRaises(ValueError):
            Account("a", 10).credit(0)

    def test_transfer(self):
        a, b = Account("a", 500), Account("b")
        transfer(a, b, 200, "rent")
        self.assertEqual((a.balance, b.balance), (300, 200))
        self.assertEqual(a.history, [(-200, "to b: rent")])
        self.assertEqual(b.history, [(200, "from a: rent")])

    def test_transfer_insufficient_raises(self):
        a, b = Account("a", 100), Account("b")
        with self.assertRaises(InsufficientFunds):
            transfer(a, b, 200)


if __name__ == "__main__":
    unittest.main()
