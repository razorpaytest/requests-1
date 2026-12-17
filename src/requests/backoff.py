"""Backoff delays for retries."""


def backoff_delays(base=0.5, factor=2.0, attempts=5, cap=30.0):
    """Return the delay before each retry attempt, capped at ``cap`` seconds."""
    delays = []
    delay = base
    for _ in range(attempts):
        delays.append(min(delay, cap))
        delay = delay * factor
    return delays


def total_delay(delays):
    """Return the summed wait of all delays, in seconds."""
    return sum(delays)
