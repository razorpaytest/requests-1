"""A small retry budget for repeated requests."""

import time


class RetryBudget:
    """Allow at most ``limit`` retries in each ``window`` seconds."""

    def __init__(self, limit=10, window=60.0, clock=time.monotonic):
        self.limit = limit
        self.window = window
        self._clock = clock
        self._spent = []

    def try_spend(self):
        """Spend one retry. Return False when the budget is used up."""
        now = self._clock()
        self._spent = [t for t in self._spent if now - t < self.window]
        if len(self._spent) >= self.limit:
            return False
        self._spent.append(now)
        return True

    def remaining(self):
        """Return how many retries are left in the current window."""
        now = self._clock()
        return self.limit - len([t for t in self._spent if now - t < self.window])

    def reset(self):
        """Forget every spent retry."""
        self._spent = []
