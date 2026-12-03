#!/usr/bin/env python3
"""Send one transactional email via the utobo Email API (standard library only).

    export UTOBO_EMAIL_API_KEY=ut_live_...
    python send_email.py "Acme <hello@acme.com>" user@example.com "Hi" "<p>Hello</p>"

The /send-email endpoint is the TRANSACTIONAL channel (receipts, OTPs, resets).
For newsletters/promotions use campaign drafts (manage-campaigns), not this.
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

BASE_URL = os.environ.get("UTOBO_EMAIL_BASE_URL", "https://api.email.utobo.com/functions/v1")


def send_email(payload: dict, *, api_key: str | None = None, idempotency_key: str | None = None) -> dict:
    key = api_key or os.environ.get("UTOBO_EMAIL_API_KEY")
    if not key:
        raise SystemExit("Set UTOBO_EMAIL_API_KEY (ut_live_...).")

    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "User-Agent": "utobo-email-skill/1.0",
    }
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key

    req = urllib.request.Request(
        f"{BASE_URL}/send-email",
        data=json.dumps(payload).encode(),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        body = e.read().decode()
        try:
            err = json.loads(body)
            # New envelope uses `name`+`message`; older uses `error`.
            reason = err.get("name") or err.get("error") or e.reason
            msg = err.get("message") or err.get("error") or body
        except json.JSONDecodeError:
            reason, msg = e.reason, body
        raise SystemExit(f"send failed [{e.code} {reason}]: {msg}")


if __name__ == "__main__":
    if len(sys.argv) < 5:
        raise SystemExit('usage: send_email.py "From <a@b.com>" to@x.com "Subject" "<p>html</p>"')
    _, frm, to, subject, html = sys.argv[:5]
    out = send_email(
        {"from": frm, "to": to, "subject": subject, "html": html},
        idempotency_key=sys.argv[5] if len(sys.argv) > 5 else None,
    )
    print(json.dumps(out, indent=2))
