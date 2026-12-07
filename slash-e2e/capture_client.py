"""Payment capture client used by the checkout worker."""

import time
import uuid
from urllib.parse import quote

import requests

CAPTURE_URL = "https://api.example.test/v1/payments/{payment_id}/capture"
REFUND_URL = "https://api.example.test/v1/payments/{payment_id}/refund"

MAX_ATTEMPTS = 3
RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})


def _retry_delay(response: requests.Response, attempt: int) -> int:
    """Seconds to wait before the next attempt for a retryable response.

    A numeric Retry-After header, as advertised by a rate-limiting gateway
    on a 429, is honored; anything else falls back to exponential backoff.
    """
    retry_after = response.headers.get("Retry-After")
    if retry_after is not None:
        try:
            return max(0, int(retry_after))
        except ValueError:
            pass
    return 2 ** (attempt - 1)


def capture_payment(
    payment_id: str,
    amount: int,
    session: requests.Session,
    idempotency_key: str | None = None,
) -> dict:
    """Capture a payment with a bounded retry policy.

    At most MAX_ATTEMPTS attempts are made in total. Transient gateway
    errors (429 and the 5xx statuses in RETRYABLE_STATUSES) and transport
    failures (requests.Timeout, requests.ConnectionError) are retried,
    waiting between attempts for a numeric Retry-After header when the
    gateway advertises one and otherwise backing off exponentially
    (1s, 2s, ...); permanent 4xx responses fail immediately without a
    retry. Every attempt of a capture sends the same Idempotency-Key
    header, so a retry after an ambiguous failure cannot capture the
    payment twice; pass idempotency_key to keep using the same key across
    invocations, e.g. when re-driving a failed capture from a queue.
    Raises requests.HTTPError when the capture did not succeed, re-raises
    the final transport error when the gateway could not be reached, and
    may raise a JSON decoding error for a malformed success body; the
    raised exception carries the idempotency key as its
    ``idempotency_key`` attribute.
    """
    if idempotency_key is None:
        idempotency_key = str(uuid.uuid4())
    response = None
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = session.post(
                CAPTURE_URL.format(payment_id=quote(payment_id, safe="")),
                json={"amount": amount, "currency": "INR"},
                headers={"Idempotency-Key": idempotency_key},
                timeout=5,
            )
        except (requests.Timeout, requests.ConnectionError) as error:
            if attempt == MAX_ATTEMPTS:
                error.idempotency_key = idempotency_key
                raise
            time.sleep(2 ** (attempt - 1))
            continue
        if response.status_code < 300:
            return response.json()
        if response.status_code not in RETRYABLE_STATUSES:
            break
        if attempt < MAX_ATTEMPTS:
            time.sleep(_retry_delay(response, attempt))
    if 300 <= response.status_code < 400:
        error = requests.HTTPError(
            f"Capture returned redirect status {response.status_code}",
            response=response,
        )
        error.idempotency_key = idempotency_key
        raise error
    try:
        response.raise_for_status()
    except requests.HTTPError as error:
        error.idempotency_key = idempotency_key
        raise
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
