import unittest

from eventbus import EventBus


class PriorityTests(unittest.TestCase):
    def test_higher_priority_first(self):
        bus, seen = EventBus(), []
        bus.subscribe("t", lambda p: seen.append("low"), priority=1)
        bus.subscribe("t", lambda p: seen.append("high"), priority=10)
        bus.subscribe("t", lambda p: seen.append("mid"), priority=5)
        bus.publish("t")
        self.assertEqual(seen, ["high", "mid", "low"])

    def test_ties_in_subscription_order(self):
        bus, seen = EventBus(), []
        bus.subscribe("t", lambda p: seen.append("a"), priority=2)
        bus.subscribe("t", lambda p: seen.append("b"), priority=2)
        bus.publish("t")
        self.assertEqual(seen, ["a", "b"])


if __name__ == "__main__":
    unittest.main()
