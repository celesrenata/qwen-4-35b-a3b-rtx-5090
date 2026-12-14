import unittest

from eventbus import EventBus, collect, only_if


class FilterTests(unittest.TestCase):
    def test_only_if(self):
        seen = []
        handler = only_if(lambda p: p > 1, collect(seen))
        handler(1)
        handler(2)
        self.assertEqual(seen, [2])

    def test_collect_with_bus(self):
        bus, seen = EventBus(), []
        bus.subscribe("t", collect(seen))
        bus.publish("t", "x")
        self.assertEqual(seen, ["x"])


if __name__ == "__main__":
    unittest.main()
