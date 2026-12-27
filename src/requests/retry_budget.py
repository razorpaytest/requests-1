"""A small retry budget for repeated requests."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable


class RetryBudget:
    """Allow at most ``limit`` retries in each ``window`` seconds."""

    def __init__(
        self,
        limit: int = 10,
        window: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limit: int = limit
        self.window: float = window
        self._clock: Callable[[], float] = clock
        self._spent: list[float] = []
        self._lock: threading.Lock = threading.Lock()

    def try_spend(self) -> bool:
        """Spend one retry. Return False when the budget is used up."""
        now = self._clock()
        with self._lock:
            self._spent = [t for t in self._spent if now - t < self.window]
            if len(self._spent) >= self.limit:
                return False
            self._spent.append(now)
            return True

    def remaining(self) -> int:
        """Return how many retries are left in the current window."""
        now = self._clock()
        return self.limit - len([t for t in self._spent if now - t < self.window])

    def reset(self) -> None:
        """Forget every spent retry."""
        self._spent = []
