"""Payment capture client used by the checkout worker."""

import time
import uuid
from urllib.parse import quote

import requests

CAPTURE_URL = "https://api.example.test/v1/payments/{payment_id}/capture"
REFUND_URL = "https://api.example.test/v1/payments/{payment_id}/refund"

MAX_ATTEMPTS = 3
RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})


def capture_payment(payment_id: str, amount: int, session: requests.Session) -> dict:
    """Capture a payment with a bounded retry policy.

    At most MAX_ATTEMPTS attempts are made in total. Only transient gateway
    errors (429 and the 5xx statuses in RETRYABLE_STATUSES) are retried, with
    exponential backoff between attempts (1s, 2s, ...); permanent 4xx
    responses fail immediately without a retry. Every attempt of a capture
    sends the same Idempotency-Key header, so a retry after an ambiguous
    failure cannot capture the payment twice. Raises requests.HTTPError when
    the capture did not succeed.
    """
    idempotency_key = str(uuid.uuid4())
    response = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        response = session.post(
            CAPTURE_URL.format(payment_id=quote(payment_id, safe="")),
            json={"amount": amount, "currency": "INR"},
            headers={"Idempotency-Key": idempotency_key},
            timeout=5,
        )
        if response.status_code < 300:
            return response.json()
        if response.status_code not in RETRYABLE_STATUSES:
            break
        if attempt < MAX_ATTEMPTS:
            time.sleep(2 ** (attempt - 1))
    if 300 <= response.status_code < 400:
        raise requests.HTTPError(
            f"Capture returned redirect status {response.status_code}",
            response=response,
        )
    response.raise_for_status()
    return response.json()


def refund_payment(payment_id: str, amount: int, session: requests.Session) -> dict:
    """Refund a payment once; the caller handles a failure."""
    response = session.post(
        REFUND_URL.format(payment_id=quote(payment_id, safe="")),
        json={"amount": amount},
        timeout=5,
    )
    response.raise_for_status()
    return response.json()
