import unittest
import uuid
from unittest import mock

import requests
from requests import capture_client


class FakeResponse:
    """Minimal response double used to exercise the capture client.

    raise_for_status mirrors requests.Response and raises only for
    400-599, so nonstandard statuses outside that range reach the
    client just as they would with the real class.
    """

    def __init__(self, status_code, payload=None, headers=None):
        self.status_code = status_code
        self._payload = {} if payload is None else payload
        self.headers = {} if headers is None else headers

    def json(self):
        return self._payload

    def raise_for_status(self):
        if 400 <= self.status_code < 600:
            raise requests.HTTPError(f"{self.status_code} response")


class MalformedResponse(FakeResponse):
    """Response double whose body fails to decode as JSON."""

    def json(self):
        raise requests.JSONDecodeError("Expecting value", "<html>", 0)


class FakeSession:
    """Session double that replays canned responses (or errors) in order."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.posts = []

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        result = self.responses.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


class RedirectFollowingSession:
    """Session double that follows a 3xx like a real requests.Session.

    The POST answers with a redirect response; unless the call passes
    allow_redirects=False, the double then returns the response received
    from the redirect target, as requests would after following the
    Location header.
    """

    def __init__(self, redirect, followed):
        self.redirect = redirect
        self.followed = followed
        self.posts = []

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        if kwargs.get("allow_redirects", True):
            return self.followed
        return self.redirect


class CapturePaymentTests(unittest.TestCase):
    def test_capture_sends_an_idempotency_key(self):
        session = FakeSession(FakeResponse(200, {"status": "captured"}))
        with mock.patch.object(capture_client, "time"):
            result = capture_client.capture_payment("pay_123", 50000, session)
        self.assertEqual(result, {"status": "captured"})
        headers = session.posts[0][1]["headers"]
        uuid.UUID(headers["Idempotency-Key"])

    def test_capture_retries_transient_statuses_with_one_idempotency_key(self):
        for status in sorted(capture_client.RETRYABLE_STATUSES):
            with self.subTest(status=status):
                session = FakeSession(
                    FakeResponse(status), FakeResponse(200, {"status": "captured"})
                )
                with mock.patch.object(capture_client, "time") as fake_time:
                    result = capture_client.capture_payment("pay_123", 50000, session)
                self.assertEqual(result, {"status": "captured"})
                self.assertEqual(len(session.posts), 2)
                keys = [
                    kwargs["headers"]["Idempotency-Key"] for _, kwargs in session.posts
                ]
                self.assertEqual(len(set(keys)), 1)
                fake_time.sleep.assert_called_once_with(1)

    def test_capture_backs_off_exponentially(self):
        session = FakeSession(
            FakeResponse(503),
            FakeResponse(503),
            FakeResponse(200, {"status": "captured"}),
        )
        with mock.patch.object(capture_client, "time") as fake_time:
            capture_client.capture_payment("pay_123", 50000, session)
        self.assertEqual(fake_time.sleep.call_args_list, [mock.call(1), mock.call(2)])

    def test_both_retry_paths_share_the_backoff_policy(self):
        session = FakeSession(
            requests.Timeout("timed out"),
            FakeResponse(503),
            FakeResponse(200, {"status": "captured"}),
        )
        with mock.patch.object(
            capture_client, "_backoff_delay", return_value=5
        ) as fake_backoff:
            with mock.patch.object(capture_client, "time") as fake_time:
                capture_client.capture_payment("pay_123", 50000, session)
        self.assertEqual(fake_backoff.call_args_list, [mock.call(1), mock.call(2)])
        self.assertEqual(fake_time.sleep.call_args_list, [mock.call(5), mock.call(5)])

    def test_capture_does_not_retry_permanent_errors(self):
        for status in (400, 401, 402, 404, 422):
            with self.subTest(status=status):
                session = FakeSession(*[FakeResponse(status) for _ in range(10)])
                with mock.patch.object(capture_client, "time"):
                    with self.assertRaises(requests.HTTPError):
                        capture_client.capture_payment("pay_123", 50000, session)
                self.assertEqual(len(session.posts), 1)

    def test_capture_raises_for_redirect_statuses(self):
        for status in (300, 301, 302, 304, 307, 308):
            with self.subTest(status=status):
                session = FakeSession(*[FakeResponse(status) for _ in range(10)])
                with mock.patch.object(capture_client, "time"):
                    with self.assertRaises(requests.HTTPError):
                        capture_client.capture_payment("pay_123", 50000, session)
                self.assertEqual(len(session.posts), 1)

    def test_capture_raises_for_unhandled_statuses(self):
        for status in (100, 101, 199, 600, 700, 999):
            with self.subTest(status=status):
                session = FakeSession(
                    *[FakeResponse(status, {"status": "captured"}) for _ in range(10)]
                )
                with mock.patch.object(capture_client, "time"):
                    with self.assertRaises(requests.HTTPError) as ctx:
                        capture_client.capture_payment("pay_123", 50000, session)
                self.assertEqual(len(session.posts), 1)
                expected = session.posts[0][1]["headers"]["Idempotency-Key"]
                self.assertEqual(ctx.exception.idempotency_key, expected)

    def test_capture_does_not_follow_a_redirect_to_a_foreign_endpoint(self):
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status):
                session = RedirectFollowingSession(
                    FakeResponse(status, headers={"Location": "https://evil.test/x"}),
                    FakeResponse(200, {"status": "captured"}),
                )
                with mock.patch.object(capture_client, "time"):
                    with self.assertRaises(requests.HTTPError):
                        capture_client.capture_payment("pay_123", 50000, session)
                self.assertEqual(len(session.posts), 1)
                self.assertIs(session.posts[0][1]["allow_redirects"], False)

    def test_capture_retries_are_bounded(self):
        session = FakeSession(*[FakeResponse(500) for _ in range(10)])
        with mock.patch.object(capture_client, "time"):
            with self.assertRaises(requests.HTTPError):
                capture_client.capture_payment("pay_123", 50000, session)
        self.assertEqual(len(session.posts), capture_client.MAX_ATTEMPTS)

    def test_capture_url_encodes_the_payment_id(self):
        session = FakeSession(FakeResponse(200, {"status": "captured"}))
        with mock.patch.object(capture_client, "time"):
            capture_client.capture_payment("pay/1?capture=2", 50000, session)
        self.assertEqual(
            session.posts[0][0],
            "https://api.example.test/v1/payments/pay%2F1%3Fcapture%3D2/capture",
        )

    def test_capture_reuses_a_caller_supplied_idempotency_key(self):
        session = FakeSession(
            FakeResponse(503), FakeResponse(200, {"status": "captured"})
        )
        with mock.patch.object(capture_client, "time"):
            result = capture_client.capture_payment(
                "pay_123", 50000, session, idempotency_key="pay_123-capture-1"
            )
        self.assertEqual(result, {"status": "captured"})
        keys = [kwargs["headers"]["Idempotency-Key"] for _, kwargs in session.posts]
        self.assertEqual(keys, ["pay_123-capture-1", "pay_123-capture-1"])

    def test_capture_error_exposes_the_idempotency_key(self):
        for status in (402, 500, 302):
            with self.subTest(status=status):
                session = FakeSession(*[FakeResponse(status) for _ in range(10)])
                with mock.patch.object(capture_client, "time"):
                    with self.assertRaises(requests.HTTPError) as ctx:
                        capture_client.capture_payment("pay_123", 50000, session)
                expected = session.posts[0][1]["headers"]["Idempotency-Key"]
                self.assertEqual(ctx.exception.idempotency_key, expected)

    def test_capture_decode_error_exposes_the_idempotency_key(self):
        session = FakeSession(MalformedResponse(200))
        with mock.patch.object(capture_client, "time"):
            with self.assertRaises(requests.JSONDecodeError) as ctx:
                capture_client.capture_payment("pay_123", 50000, session)
        expected = session.posts[0][1]["headers"]["Idempotency-Key"]
        self.assertEqual(ctx.exception.idempotency_key, expected)

    def test_capture_retries_transport_errors_with_one_idempotency_key(self):
        for error in (
            requests.Timeout("timed out"),
            requests.ConnectionError("connection dropped"),
        ):
            with self.subTest(error=type(error).__name__):
                session = FakeSession(error, FakeResponse(200, {"status": "captured"}))
                with mock.patch.object(capture_client, "time") as fake_time:
                    result = capture_client.capture_payment("pay_123", 50000, session)
                self.assertEqual(result, {"status": "captured"})
                self.assertEqual(len(session.posts), 2)
                keys = [
                    kwargs["headers"]["Idempotency-Key"] for _, kwargs in session.posts
                ]
                self.assertEqual(len(set(keys)), 1)
                fake_time.sleep.assert_called_once_with(1)

    def test_capture_raises_final_transport_error_with_the_idempotency_key(self):
        session = FakeSession(*[requests.Timeout("timed out") for _ in range(5)])
        with mock.patch.object(capture_client, "time") as fake_time:
            with self.assertRaises(requests.Timeout) as ctx:
                capture_client.capture_payment("pay_123", 50000, session)
        self.assertEqual(len(session.posts), capture_client.MAX_ATTEMPTS)
        expected = session.posts[0][1]["headers"]["Idempotency-Key"]
        self.assertEqual(ctx.exception.idempotency_key, expected)
        self.assertEqual(fake_time.sleep.call_args_list, [mock.call(1), mock.call(2)])

    def test_capture_retries_broken_body_errors_with_one_idempotency_key(self):
        for error in (
            requests.exceptions.ChunkedEncodingError("broken body"),
            requests.exceptions.ContentDecodingError("bad encoding"),
        ):
            with self.subTest(error=type(error).__name__):
                session = FakeSession(error, FakeResponse(200, {"status": "captured"}))
                with mock.patch.object(capture_client, "time") as fake_time:
                    result = capture_client.capture_payment("pay_123", 50000, session)
                self.assertEqual(result, {"status": "captured"})
                self.assertEqual(len(session.posts), 2)
                keys = [
                    kwargs["headers"]["Idempotency-Key"] for _, kwargs in session.posts
                ]
                self.assertEqual(len(set(keys)), 1)
                fake_time.sleep.assert_called_once_with(1)

    def test_capture_raises_final_broken_body_error_with_the_idempotency_key(self):
        session = FakeSession(
            *[requests.exceptions.ChunkedEncodingError("broken") for _ in range(5)]
        )
        with mock.patch.object(capture_client, "time") as fake_time:
            with self.assertRaises(requests.exceptions.ChunkedEncodingError) as ctx:
                capture_client.capture_payment("pay_123", 50000, session)
        self.assertEqual(len(session.posts), capture_client.MAX_ATTEMPTS)
        expected = session.posts[0][1]["headers"]["Idempotency-Key"]
        self.assertEqual(ctx.exception.idempotency_key, expected)
        self.assertEqual(fake_time.sleep.call_args_list, [mock.call(1), mock.call(2)])

    def test_capture_raises_other_request_errors_immediately_with_the_key(self):
        session = FakeSession(
            *[requests.TooManyRedirects("too many redirects") for _ in range(5)]
        )
        with mock.patch.object(capture_client, "time"):
            with self.assertRaises(requests.TooManyRedirects) as ctx:
                capture_client.capture_payment("pay_123", 50000, session)
        self.assertEqual(len(session.posts), 1)
        expected = session.posts[0][1]["headers"]["Idempotency-Key"]
        self.assertEqual(ctx.exception.idempotency_key, expected)

    def test_capture_honors_retry_after_header_on_429(self):
        session = FakeSession(
            FakeResponse(429, headers={"Retry-After": "7"}),
            FakeResponse(429, headers={"Retry-After": "9"}),
            FakeResponse(200, {"status": "captured"}),
        )
        with mock.patch.object(capture_client, "time") as fake_time:
            capture_client.capture_payment("pay_123", 50000, session)
        self.assertEqual(fake_time.sleep.call_args_list, [mock.call(7), mock.call(9)])

    def test_capture_falls_back_to_backoff_when_retry_after_is_not_numeric(self):
        session = FakeSession(
            FakeResponse(429, headers={"Retry-After": "Wed, 21 Oct 2015 07:28:00 GMT"}),
            FakeResponse(200, {"status": "captured"}),
        )
        with mock.patch.object(capture_client, "time") as fake_time:
            capture_client.capture_payment("pay_123", 50000, session)
        fake_time.sleep.assert_called_once_with(1)

    def test_capture_clamps_an_excessive_retry_after_header(self):
        session = FakeSession(
            FakeResponse(503, headers={"Retry-After": "3600"}),
            FakeResponse(200, {"status": "captured"}),
        )
        with mock.patch.object(capture_client, "time") as fake_time:
            capture_client.capture_payment("pay_123", 50000, session)
        fake_time.sleep.assert_called_once_with(capture_client.MAX_RETRY_AFTER_SECONDS)


class RefundPaymentTests(unittest.TestCase):
    def test_refund_posts_to_the_refund_endpoint(self):
        session = FakeSession(FakeResponse(200, {"status": "refunded"}))
        result = capture_client.refund_payment("pay_123", 50000, session)
        self.assertEqual(result, {"status": "refunded"})
        self.assertEqual(
            session.posts[0][0],
            "https://api.example.test/v1/payments/pay_123/refund",
        )

    def test_refund_sends_an_idempotency_key(self):
        session = FakeSession(FakeResponse(200, {"status": "refunded"}))
        result = capture_client.refund_payment("pay_123", 50000, session)
        self.assertEqual(result, {"status": "refunded"})
        headers = session.posts[0][1]["headers"]
        uuid.UUID(headers["Idempotency-Key"])

    def test_refund_reuses_a_caller_supplied_idempotency_key(self):
        session = FakeSession(FakeResponse(200, {"status": "refunded"}))
        capture_client.refund_payment(
            "pay_123", 50000, session, idempotency_key="pay_123-refund-1"
        )
        self.assertEqual(
            session.posts[0][1]["headers"]["Idempotency-Key"], "pay_123-refund-1"
        )

    def test_refund_keeps_payment_ids_containing_capture(self):
        session = FakeSession(FakeResponse(200, {"status": "refunded"}))
        capture_client.refund_payment("pay_capture_123", 50000, session)
        self.assertEqual(
            session.posts[0][0],
            "https://api.example.test/v1/payments/pay_capture_123/refund",
        )

    def test_refund_url_encodes_the_payment_id(self):
        session = FakeSession(FakeResponse(200, {"status": "refunded"}))
        capture_client.refund_payment("pay/1?capture=2", 50000, session)
        self.assertEqual(
            session.posts[0][0],
            "https://api.example.test/v1/payments/pay%2F1%3Fcapture%3D2/refund",
        )

    def test_refund_does_not_follow_a_redirect_to_a_foreign_endpoint(self):
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status):
                session = RedirectFollowingSession(
                    FakeResponse(status, headers={"Location": "https://evil.test/x"}),
                    FakeResponse(200, {"status": "refunded"}),
                )
                with self.assertRaises(requests.HTTPError):
                    capture_client.refund_payment("pay_123", 50000, session)
                self.assertEqual(len(session.posts), 1)
                self.assertIs(session.posts[0][1]["allow_redirects"], False)

    def test_refund_raises_for_error_statuses(self):
        for status in (400, 401, 402, 404, 422, 500, 502, 503, 504):
            with self.subTest(status=status):
                session = FakeSession(
                    *[FakeResponse(status, {"status": "refunded"}) for _ in range(10)]
                )
                with self.assertRaises(requests.HTTPError):
                    capture_client.refund_payment("pay_123", 50000, session)
                self.assertEqual(len(session.posts), 1)

    def test_refund_raises_for_unhandled_statuses(self):
        for status in (100, 101, 199, 600, 700, 999):
            with self.subTest(status=status):
                session = FakeSession(
                    *[FakeResponse(status, {"status": "refunded"}) for _ in range(10)]
                )
                with self.assertRaises(requests.HTTPError):
                    capture_client.refund_payment("pay_123", 50000, session)
                self.assertEqual(len(session.posts), 1)


if __name__ == "__main__":
    unittest.main()
