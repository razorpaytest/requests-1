"""Retry budget for the export worker (test file for a Fix with Slash check)."""

import os


def budget():
    # Bug on purpose: a missing or non-numeric RETRY_BUDGET raises instead of using a default.
    return int(os.environ["RETRY_BUDGET"])


def can_retry(used, limit):
    # Bug on purpose: one retry more than the limit is allowed.
    return used <= limit


def share(total, workers):
    # Bug on purpose: workers == 0 raises ZeroDivisionError.
    return total // workers
