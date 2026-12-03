#!/usr/bin/env python3
"""Verify a utobo Email webhook signature (standard library only).

Each delivery carries these headers:
  x-utobo-signature: sha256=<hex HMAC-SHA256(secret, "<timestamp>.<rawBody>")>
  x-utobo-timestamp: <unix-milliseconds>
  x-utobo-event:     <event type, e.g. email.delivered>
  x-utobo-delivery:  <delivery id>

Sign the string "<timestamp>.<raw_request_body>" with your endpoint's signing
secret (the `whsec_...` shown once when you created/rotated the endpoint), compare
in constant time, and reject stale timestamps.

Usage (as a module):
    from verify_webhook import verify
    ok = verify(secret, timestamp_header, raw_body_bytes, signature_header)
"""
from __future__ import annotations

import hashlib
import hmac
import time

# Reject deliveries whose timestamp is older/newer than this (replay protection).
TOLERANCE_MS = 5 * 60 * 1000  # 5 minutes


def verify(
    secret: str,
    timestamp_header: str,
    raw_body: bytes,
    signature_header: str,
    *,
    tolerance_ms: int = TOLERANCE_MS,
    now_ms: int | None = None,
) -> bool:
    """Return True iff the signature is valid and the timestamp is fresh.

    raw_body MUST be the exact bytes received, before any JSON re-serialization.
    """
    if not (secret and timestamp_header and signature_header):
        return False

    # Freshness check.
    try:
        ts = int(timestamp_header)
    except (TypeError, ValueError):
        return False
    current = now_ms if now_ms is not None else int(time.time() * 1000)
    if abs(current - ts) > tolerance_ms:
        return False

    # Recompute HMAC over "<timestamp>.<body>".
    signed = f"{timestamp_header}.".encode() + raw_body
    expected = hmac.new(secret.encode(), signed, hashlib.sha256).hexdigest()

    # Header is "sha256=<hex>"; accept with or without the prefix.
    received = signature_header.split("=", 1)[1] if "=" in signature_header else signature_header
    return hmac.compare_digest(expected, received)


if __name__ == "__main__":
    # Tiny self-test with a fixed secret/body.
    secret = "whsec_example"
    body = b'{"id":"evt_1","type":"email.delivered","data":{}}'
    ts = str(int(time.time() * 1000))
    sig = "sha256=" + hmac.new(
        secret.encode(), f"{ts}.".encode() + body, hashlib.sha256
    ).hexdigest()
    assert verify(secret, ts, body, sig) is True
    assert verify(secret, ts, body + b"tampered", sig) is False
    print("verify_webhook self-test passed")
