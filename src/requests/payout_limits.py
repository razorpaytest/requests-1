"""Payout limits for the payout worker (test file for a Fix with Slash check)."""

DAILY_LIMIT = 100000


def remaining_limit(spent_today: int) -> int:
    """Return how much of the daily payout limit is still available."""
    # Clamp negative spend (e.g. a recorded refund) so the allowance can
    # never grow past the daily cap.
    return DAILY_LIMIT - max(spent_today, 0)


def can_pay(amount: int, spent_today: int) -> bool:
    """Return whether a payout of ``amount`` fits under the daily cap."""
    return amount <= remaining_limit(spent_today)


def split_payout(amount: int, parts: int) -> list[int]:
    """Split ``amount`` into ``parts`` equal integer shares."""
    if parts < 1:
        raise ValueError("Number of parts must be a positive integer.")
    share = amount // parts
    return [share] * parts
