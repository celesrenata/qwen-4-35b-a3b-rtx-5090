"""Synchronous publish/subscribe bus."""


class EventBus:
    def __init__(self):
        self._subs = {}
        self._counter = 0

    def subscribe(self, topic, handler, priority=0, once=False):
        """Register handler; higher priority runs first, ties in subscription order.

        Returns a token for unsubscribe.
        """
        self._counter += 1
        entry = (-priority, self._counter, handler, once)
        self._subs.setdefault(topic, []).append(entry)
        self._subs[topic].sort(key=lambda e: (e[0], e[1]))
        return (topic, self._counter)

    def unsubscribe(self, token):
        """Remove a subscription; returns True if something was removed."""
        topic, ident = token
        before = len(self._subs.get(topic, []))
        self._subs[topic] = [e for e in self._subs.get(topic, []) if e[1] != ident]
        return len(self._subs[topic]) != before

    def publish(self, topic, payload=None):
        """Call matching handlers and return how many were invoked.

        A handler registered with once=True is removed before it is called.
        """
        entries = list(self._subs.get(topic, []))
        for entry in entries:
            if entry[3]:
                self.unsubscribe((topic, entry[1]))
        for _, _, handler, _ in entries:
            handler(payload)
        return len(self._subs.get(topic, []))
