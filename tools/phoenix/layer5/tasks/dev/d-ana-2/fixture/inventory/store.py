"""In-memory inventory store."""


class Inventory:
    def __init__(self):
        self._items = {}

    def add(self, item):
        """Add an item; if the sku exists, increase its quantity."""
        if item.sku in self._items:
            self._items[item.sku].qty += item.qty
        else:
            self._items[item.sku] = item

    def remove(self, sku, qty):
        """Remove qty units. Raises KeyError for an unknown sku and ValueError
        when qty is not positive or exceeds the stock on hand (stock is then unchanged)."""
        item = self._items[sku]
        if qty <= 0 or qty > item.qty:
            raise ValueError("invalid quantity")
        item.qty -= qty

    def total_value_cents(self):
        return sum(i.value_cents() for i in self._items.values())

    def low_stock(self):
        """Skus needing reorder, sorted alphabetically."""
        return sorted(i.sku for i in self._items.values() if i.is_low())

    def items(self):
        return [self._items[k] for k in sorted(self._items)]
