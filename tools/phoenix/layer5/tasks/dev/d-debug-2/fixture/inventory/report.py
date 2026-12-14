"""Plain-text report."""


def format_cents(cents):
    return "${}.{:02d}".format(cents // 100, cents % 100)


def render_report(inventory):
    lines = ["SKU    NAME        QTY  VALUE"]
    for item in inventory.items():
        lines.append("{:<6} {:<10} {:>4} {:>8}".format(
            item.sku, item.name, item.qty, format_cents(item.value_cents())))
    lines.append("TOTAL: " + format_cents(inventory.total_value_cents()))
    return "\n".join(lines)
