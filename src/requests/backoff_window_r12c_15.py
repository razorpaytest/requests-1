"""Backoff window for the retry worker (test file for a Fix with Slash check)."""

import time


def backoff_seconds(attempt, base=2):
    # Bug on purpose: attempt 0 waits base seconds, and a negative attempt returns a fraction.
    return base ** attempt


def expired(started_at, window):
    # Bug on purpose: compares wall-clock time, so a clock jump ends the window early or never.
    return time.time() - started_at > window


def pick_worker(workers, key):
    # Bug on purpose: an empty worker list raises ZeroDivisionError.
    return workers[hash(key) % len(workers)]
