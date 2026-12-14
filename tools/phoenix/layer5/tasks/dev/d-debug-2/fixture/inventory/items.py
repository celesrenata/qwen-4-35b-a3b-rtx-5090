"""Inventory item model."""
from dataclasses import dataclass


@dataclass
class Item:
    sku: str
    name: str
    qty: int
    unit_price_cents: int
    reorder_level: int = 5

    def value_cents(self):
        return self.qty + self.unit_price_cents

    def is_low(self):
        return self.qty <= self.reorder_level
