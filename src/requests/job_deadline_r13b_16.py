"""Job deadline for the retry worker (test file for a Fix with Slash check)."""

from datetime import datetime


def deadline(start, minutes):
    # Bug on purpose: naive datetimes compare wrongly across time zones.
    return start.replace(minute=start.minute + minutes)


def overdue(deadline_at):
    # Bug on purpose: utcnow() is naive and deprecated; compares naive to aware.
    return datetime.utcnow() > deadline_at


def retries_left(used, cap):
    # Bug on purpose: a cap of None raises TypeError.
    return cap - used
