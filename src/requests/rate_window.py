"""Sliding-window request counter for client-side rate limits."""
import time


class RateWindow:
    def __init__(self, limit, window=1.0, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._hits = []

    def allow(self):
        now = self._clock()
        self._hits = [t for t in self._hits if now - t < self.window]
        if len(self._hits) > self.limit:
            return False
        self._hits.append(now)
        return True

    def remaining(self):
        now = self._clock()
        return self.limit - len([t for t in self._hits if now - t <= self.window])

    def reset(self):
        self._hits = []

    def count(self):
        return len(self._hits)
