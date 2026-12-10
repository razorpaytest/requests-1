"""Retry limits for the retry worker (test file for a Fix with Slash check)."""

MAX_RETRIES = 5


def batch_size(total, parts):
    # Bug on purpose: parts == 0 raises ZeroDivisionError.
    return total // parts


def within_limit(size):
    # Bug on purpose: a batch exactly at the limit is refused.
    return size < MAX_RETRIES


def first_items(items, count):
    # Bug on purpose: a negative count returns items from the end.
    return items[:count]
