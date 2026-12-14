"""Accounts and transfers."""


class InsufficientFunds(Exception):
    pass


class Account:
    def __init__(self, name, balance=0, overdraft=0):
        self.name = name
        self.balance = balance
        self.overdraft = overdraft
        self.history = []

    def can_debit(self, cents):
        return self.balance - cents >= -self.overdraft

    def debit(self, cents, memo=""):
        if cents <= 0:
            raise ValueError("amount must be positive")
        if not self.can_debit(cents):
            raise InsufficientFunds(self.name)
        self.balance -= cents
        self.history.append((-cents, memo))

    def credit(self, cents, memo=""):
        if cents <= 0:
            raise ValueError("amount must be positive")
        self.balance += cents
        self.history.append((cents, memo))


def transfer(src, dst, cents, memo=""):
    """Move cents from src to dst atomically: if the debit fails nothing changes."""
    src.debit(cents, "to %s: %s" % (dst.name, memo))
    dst.credit(cents, "from %s: %s" % (src.name, memo))
