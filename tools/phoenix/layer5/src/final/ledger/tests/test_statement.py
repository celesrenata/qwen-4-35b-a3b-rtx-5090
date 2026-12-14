import unittest

from ledger import Account, statement


class StatementTests(unittest.TestCase):
    def test_statement(self):
        acct = Account("a", balance=1000)
        acct.credit(250, "pay")
        acct.debit(100, "food")
        lines = statement(acct).split("\n")
        self.assertEqual(lines[0], "%10s %10s  %s" % ("2.50", "12.50", "pay"))
        self.assertEqual(lines[1], "%10s %10s  %s" % ("-1.00", "11.50", "food"))
        self.assertEqual(lines[2], "closing balance: 11.50")

    def test_empty_history(self):
        self.assertEqual(statement(Account("a", 99)), "closing balance: 0.99")


if __name__ == "__main__":
    unittest.main()
