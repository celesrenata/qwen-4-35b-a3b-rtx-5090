"""LRU cache whose entries expire once their age reaches ttl seconds; the clock is injectable."""
import time

from .cache import LRUCache


class TTLCache(LRUCache):
    def __init__(self, capacity, ttl, clock=time.monotonic):
        super().__init__(capacity)
        self.ttl = ttl
        self._clock = clock
        self._stamps = {}

    def put(self, key, value):
        super().put(key, value)
        self._stamps[key] = self._clock()
        for stale in [k for k in self._stamps if k not in self._data]:
            del self._stamps[stale]

    def get(self, key, default=None):
        stamp = self._stamps.get(key)
        if stamp is not None and self._clock() - stamp >= self.ttl:
            del self._data[key]
            del self._stamps[key]
        return super().get(key, default)
