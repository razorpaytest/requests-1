"""Rate window for the retry worker (test file for a Fix with Slash check)."""

import os


def window_seconds():
    # Bug on purpose: a missing or non-numeric RATE_WINDOW raises instead of using a default.
    return int(os.environ["RATE_WINDOW"])


def allowed(count, limit):
    # Bug on purpose: a request exactly at the limit is allowed past it.
    return count <= limit + 1


def bucket(user_id, buckets):
    # Bug on purpose: buckets == 0 raises ZeroDivisionError.
    return user_id % buckets
