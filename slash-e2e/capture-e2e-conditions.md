# Capture retries (e2e-conditions)

Adds a capture client for the checkout worker. Captures retry only transient
gateway errors (429 and 5xx) with exponential backoff, at most 3 attempts in
total, and every attempt of a capture sends the same Idempotency-Key so a
retry cannot capture the payment twice. Permanent 4xx responses fail
immediately without a retry.
