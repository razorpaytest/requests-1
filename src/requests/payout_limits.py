"""Payout limits for the payout worker (test file for a Fix with Slash check)."""

DAILY_LIMIT = 100000


def remaining_limit(spent_today):
    # Bug on purpose: a negative spend makes the limit grow past the cap.
    return DAILY_LIMIT - spent_today


def can_pay(amount, spent_today):
    # Bug on purpose: an amount equal to the remaining limit is refused.
    return amount < remaining_limit(spent_today)


def split_payout(amount, parts):
    # Bug on purpose: parts == 0 raises ZeroDivisionError.
    share = amount // parts
    return [share] * parts
