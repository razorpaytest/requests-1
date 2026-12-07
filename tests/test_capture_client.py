import importlib.util
import unittest
import uuid
from pathlib import Path
from unittest import mock

import requests

_MODULE_PATH = Path(__file__).parent.parent / "slash-e2e" / "capture_client.py"
_SPEC = importlib.util.spec_from_file_location("capture_client", _MODULE_PATH)
capture_client = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(capture_client)


class FakeResponse:
    """Minimal response double used to exercise the capture client."""

    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self._payload = {} if payload is None else payload

    def json(self):
        return self._payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"{self.status_code} response")


class FakeSession:
    """Session double that replays canned responses in order."""

    def __init__(self, *responses):
        self.responses = list(responses)
        self.posts = []

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        return self.responses.pop(0)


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


class RefundPaymentTests(unittest.TestCase):
    def test_refund_posts_to_the_refund_endpoint(self):
        session = FakeSession(FakeResponse(200, {"status": "refunded"}))
        result = capture_client.refund_payment("pay_123", 50000, session)
        self.assertEqual(result, {"status": "refunded"})
        self.assertEqual(
            session.posts[0][0],
            "https://api.example.test/v1/payments/pay_123/refund",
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


if __name__ == "__main__":
    unittest.main()
