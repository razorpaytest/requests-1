"""Payment capture client used by the checkout worker."""

import time
import uuid
from typing import Any
from urllib.parse import quote

import requests

CAPTURE_URL = "https://api.example.test/v1/payments/{payment_id}/capture"
REFUND_URL = "https://api.example.test/v1/payments/{payment_id}/refund"

MAX_ATTEMPTS = 3
MAX_RETRY_AFTER_SECONDS = 60
RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})
# Transport errors that are retried. Like a timeout or connection
# reset, a response body that breaks while it is being read (raised as
# ChunkedEncodingError or ContentDecodingError by session.post itself)
# leaves the capture's outcome ambiguous; resending is safe because
# every attempt reuses the same Idempotency-Key. Any other
# requests.RequestException is raised immediately with the key
# attached.
RETRYABLE_TRANSPORT_ERRORS = (
    requests.Timeout,
    requests.ConnectionError,
    requests.exceptions.ChunkedEncodingError,
    requests.exceptions.ContentDecodingError,
)


def _backoff_delay(attempt: int) -> int:
    """Exponential backoff in seconds (1s, 2s, ...) for a 1-based attempt.

    Shared by the transport-error and retryable-response paths so the
    backoff policy stays identical in both.
    """
    return 2 ** (attempt - 1)


def _retry_delay(response: requests.Response, attempt: int) -> int:
    """Seconds to wait before the next attempt for a retryable response.

    A numeric Retry-After header, as advertised by a rate-limiting gateway
    on a 429, is honored up to MAX_RETRY_AFTER_SECONDS so a misbehaving
    gateway cannot stall the caller; anything else falls back to
    exponential backoff.
    """
    retry_after = response.headers.get("Retry-After")
    if retry_after is not None:
        try:
            return min(max(0, int(retry_after)), MAX_RETRY_AFTER_SECONDS)
        except ValueError:
            pass
    return _backoff_delay(attempt)


def _decode_body(response: requests.Response, idempotency_key: str) -> dict[str, Any]:
    """Decode a response body, attaching the idempotency key on failure.

    A malformed body raises requests.JSONDecodeError carrying the key as
    its ``idempotency_key`` attribute, like every other error raised by
    capture_payment.
    """
    try:
        return response.json()
    except requests.JSONDecodeError as error:
        error.idempotency_key = idempotency_key
        raise


def capture_payment(
    payment_id: str,
    amount: int,
    session: requests.Session,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Capture a payment with a bounded retry policy.

    At most MAX_ATTEMPTS attempts are made in total. Transient gateway
    errors (429 and the 5xx statuses in RETRYABLE_STATUSES) and
    transport failures (the ambiguous errors in
    RETRYABLE_TRANSPORT_ERRORS, e.g. requests.Timeout,
    requests.ConnectionError, or a response body that breaks while it
    is being read) are retried, waiting between attempts for a numeric
    Retry-After header when the gateway advertises one and otherwise
    backing off exponentially (1s, 2s, ...); permanent 4xx responses
    fail immediately without a retry, and so does any other non-2xx
    response, such as a redirect, a 1xx, or a 6xx status. Every attempt
    of a capture sends the same Idempotency-Key header, so a retry
    after an ambiguous failure cannot capture the payment twice; pass
    idempotency_key to keep using the same key across invocations,
    e.g. when re-driving a failed capture from a queue.
    Raises requests.HTTPError when the capture did not succeed, re-raises
    the final transport error when the gateway could not be reached (any
    other requests.RequestException raised while sending is re-raised
    the same way, without a retry), and may raise a JSON decoding error
    for a malformed success body; the raised exception carries the
    idempotency key as its ``idempotency_key`` attribute.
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
                allow_redirects=False,
            )
        except requests.RequestException as error:
            if attempt == MAX_ATTEMPTS or not isinstance(
                error, RETRYABLE_TRANSPORT_ERRORS
            ):
                error.idempotency_key = idempotency_key
                raise
            time.sleep(_backoff_delay(attempt))
            continue
        if 200 <= response.status_code < 300:
            return _decode_body(response, idempotency_key)
        if response.status_code not in RETRYABLE_STATUSES:
            break
        if attempt < MAX_ATTEMPTS:
            time.sleep(_retry_delay(response, attempt))
    # Every path out of the loop leaves a response behind: the last
    # transport error re-raises, so response is only None if the loop
    # never ran.
    assert response is not None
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
    # raise_for_status() raises only for 400-599, so a response that
    # survives it (1xx, or 6xx and beyond) is a nonstandard failure;
    # never decode it as a successful capture.
    error = requests.HTTPError(
        f"Capture returned unhandled status {response.status_code}",
        response=response,
    )
    error.idempotency_key = idempotency_key
    raise error


def refund_payment(
    payment_id: str,
    amount: int,
    session: requests.Session,
    idempotency_key: str | None = None,
) -> dict[str, Any]:
    """Refund a payment once; the caller handles a failure.

    Like a capture, the refund is sent with an Idempotency-Key header
    (a fresh one unless idempotency_key is supplied), so a retry after
    an ambiguous failure cannot refund the payment twice.
    """
    if idempotency_key is None:
        idempotency_key = str(uuid.uuid4())
    response = session.post(
        REFUND_URL.format(payment_id=quote(payment_id, safe="")),
        json={"amount": amount},
        headers={"Idempotency-Key": idempotency_key},
        timeout=5,
        allow_redirects=False,
    )
    if 300 <= response.status_code < 400:
        raise requests.HTTPError(
            f"Refund returned redirect status {response.status_code}",
            response=response,
        )
    response.raise_for_status()
    if not 200 <= response.status_code < 300:
        # raise_for_status() raises only for 400-599, so a response that
        # survives it (a 1xx, or 6xx and beyond) is a nonstandard
        # failure; never decode it as a successful refund.
        raise requests.HTTPError(
            f"Refund returned unhandled status {response.status_code}",
            response=response,
        )
    return response.json()
