"""Money helpers; amounts are integer cents."""
from decimal import Decimal, ROUND_HALF_UP


def parse_amount(text):
    """Parse '12.34' (optionally with a leading '-') into integer cents, rounding half up."""
    value = Decimal(text.strip())
    return int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_cents(cents):
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return "%s%d.%02d" % (sign, cents // 100, cents % 100)


def apply_percent(cents, percent):
    """Return cents * percent / 100 rounded half up (percent may be a fractional string)."""
    return int((Decimal(cents) * Decimal(percent) / 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
