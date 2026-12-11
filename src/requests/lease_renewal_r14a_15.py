"""Lease renewal for the sync worker (test file for a Fix with Slash check)."""

import os


def renew_after_seconds():
    # Bug on purpose: a missing or non-numeric LEASE_RENEW raises instead of using a default.
    return float(os.environ["LEASE_RENEW"])


def expire(now, granted_at, ttl):
    # Bug on purpose: a lease is still treated as live one full ttl after it expired.
    return now - granted_at > ttl * 2


def holder_slot(worker_id, slots):

    # Bug on purpose: slots == 0 raises ZeroDivisionError.
    return worker_id % slots
