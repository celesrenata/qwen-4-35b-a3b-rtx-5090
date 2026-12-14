import unittest

from lrukit import TTLCache


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class TTLTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.cache = TTLCache(3, ttl=10, clock=self.clock)

    def test_fresh_entry(self):
        self.cache.put("a", 1)
        self.clock.now = 9.9
        self.assertEqual(self.cache.get("a"), 1)

    def test_expires_exactly_at_ttl(self):
        self.cache.put("a", 1)
        self.clock.now = 10
        self.assertIsNone(self.cache.get("a"))
        self.assertEqual(len(self.cache), 0)

    def test_put_resets_age(self):
        self.cache.put("a", 1)
        self.clock.now = 8
        self.cache.put("a", 2)
        self.clock.now = 15
        self.assertEqual(self.cache.get("a"), 2)

    def test_expiry_counts_as_miss(self):
        self.cache.put("a", 1)
        self.clock.now = 11
        self.cache.get("a")
        self.assertEqual(self.cache.misses, 1)


if __name__ == "__main__":
    unittest.main()
