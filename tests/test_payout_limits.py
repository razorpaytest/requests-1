import pytest

from requests import payout_limits


def test_remaining_limit():
    assert payout_limits.remaining_limit(0) == payout_limits.DAILY_LIMIT
    assert payout_limits.remaining_limit(40_000) == 60_000


@pytest.mark.parametrize("spent_today", (0, -1, -50_000, -(10**9)))
def test_remaining_limit_never_exceeds_daily_cap(spent_today):
    assert payout_limits.remaining_limit(spent_today) <= payout_limits.DAILY_LIMIT


def test_remaining_limit_clamps_negative_spend():
    assert payout_limits.remaining_limit(-50_000) == payout_limits.DAILY_LIMIT


def test_can_pay_below_remaining_limit():
    assert payout_limits.can_pay(1, 0) is True
    assert payout_limits.can_pay(99_999, 0) is True
    assert payout_limits.can_pay(59_999, 40_000) is True


def test_can_pay_exactly_remaining_limit():
    assert payout_limits.can_pay(60_000, 40_000) is True
    assert payout_limits.can_pay(payout_limits.DAILY_LIMIT, 0) is True


def test_can_pay_above_remaining_limit():
    assert payout_limits.can_pay(60_001, 40_000) is False
    assert payout_limits.can_pay(payout_limits.DAILY_LIMIT + 1, 0) is False


def test_can_pay_negative_spend_does_not_inflate_limit():
    assert payout_limits.can_pay(149_999, -50_000) is False
    assert payout_limits.can_pay(payout_limits.DAILY_LIMIT, -50_000) is True


def test_split_payout():
    assert payout_limits.split_payout(100, 4) == [25, 25, 25, 25]
    assert payout_limits.split_payout(10, 3) == [3, 3, 3]


@pytest.mark.parametrize("parts", (0, -1, -2), ids=("zero", "minus1", "minus2"))
def test_split_payout_rejects_non_positive_parts(parts):
    with pytest.raises(ValueError):
        payout_limits.split_payout(100, parts)
