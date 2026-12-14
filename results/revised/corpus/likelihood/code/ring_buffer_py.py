class RingBuffer:
    """Fixed-capacity FIFO that overwrites the oldest entry when full."""

    def __init__(self, capacity):
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._data = [None] * capacity
        self._head = 0
        self._size = 0

    def push(self, item):
        tail = (self._head + self._size) % len(self._data)
        if self._size == len(self._data):
            self._data[self._head] = item
            self._head = (self._head + 1) % len(self._data)
        else:
            self._data[tail] = item
            self._size += 1

    def pop(self):
        if not self._size:
            raise IndexError("pop from empty buffer")
        item = self._data[self._head]
        self._data[self._head] = None
        self._head = (self._head + 1) % len(self._data)
        self._size -= 1
        return item

    def __iter__(self):
        for i in range(self._size):
            yield self._data[(self._head + i) % len(self._data)]

    def __len__(self):
        return self._size
