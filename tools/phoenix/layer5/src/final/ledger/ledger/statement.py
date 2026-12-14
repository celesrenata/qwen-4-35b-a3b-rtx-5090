"""Account statements."""
from .money import format_cents


def statement(account):
    """One line per history entry with the running balance, then the closing balance.

    Entry line: '%10s %10s  %s' % (amount, running balance, memo), amounts formatted
    with format_cents. The running balance starts from the balance the account had
    before its first history entry. The last line is 'closing balance: ' + the
    formatted current balance. Lines are joined with newlines.
    """
    running = account.balance - sum(amount for amount, _ in account.history)
    lines = []
    for amount, memo in account.history:
        running += amount
        lines.append("%10s %10s  %s" % (format_cents(amount), format_cents(running), memo))
    lines.append("closing balance: " + format_cents(account.balance))
    return "\n".join(lines)
