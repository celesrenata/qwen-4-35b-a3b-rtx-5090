import unittest

from eventbus import EventBus


class BusTests(unittest.TestCase):
    def test_subscription_order(self):
        bus, seen = EventBus(), []
        bus.subscribe("t", lambda p: seen.append("first"))
        bus.subscribe("t", lambda p: seen.append("second"))
        self.assertEqual(bus.publish("t"), 2)
        self.assertEqual(seen, ["first", "second"])

    def test_once(self):
        bus, seen = EventBus(), []
        bus.subscribe("t", seen.append, once=True)
        self.assertEqual(bus.publish("t", 1), 1)
        self.assertEqual(bus.publish("t", 2), 0)
        self.assertEqual(seen, [1])

    def test_unsubscribe(self):
        bus, seen = EventBus(), []
        token = bus.subscribe("t", seen.append)
        self.assertTrue(bus.unsubscribe(token))
        self.assertFalse(bus.unsubscribe(token))
        bus.publish("t", 1)
        self.assertEqual(seen, [])

    def test_unknown_topic(self):
        self.assertEqual(EventBus().publish("nobody"), 0)


if __name__ == "__main__":
    unittest.main()
