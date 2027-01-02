"""Work-conserving FIFO and bounded interactive priority."""
import json
from pathlib import Path
HERE = Path(__file__).resolve().parent
KEYS = json.loads((HERE/'queue16.json').read_text())
ARRIVAL = [max(0, i//16-1)*1.4 for i in range(len(KEYS))]
INTERACTIVE = [key.startswith('code') for key in KEYS]

class Queue:
    def __init__(self, limit, arrivals=ARRIVAL, interactive=INTERACTIVE, horizon=1.4):
        self.arrivals = arrivals
        self.interactive = interactive
        self.waiting = list(range(len(arrivals)))
        self.limit = limit
        self.horizon = horizon
        self.streak = 0

    def pop(self, now):
        ready = [i for i in self.waiting if self.arrivals[i]<=now]
        if not ready:
            return None
        item = ready[0]
        if self.limit:
            wanted = self.streak < self.limit
            item = next((i for i in ready if self.arrivals[i]-self.arrivals[ready[0]]<=self.horizon+1e-9 and self.interactive[i]==wanted),item)
        self.waiting.remove(item)
        self.streak = self.streak+1 if self.interactive[item] else 0
        return item
