# utobo Email — webhooks

Register an HTTPS endpoint, receive signed JSON events, verify the signature, respond
`2xx` fast. Manage endpoints with `manage-webhooks` (scope `webhooks:manage`).

## 1. Create an endpoint

```bash
curl -X POST https://api.email.utobo.com/functions/v1/manage-webhooks \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{
    "action": "create",
    "url": "https://yourapp.com/hooks/utobo",
    "event_types": ["email.delivered","email.bounced","email.complained"]
  }'
# → { "ok": true, "endpoint": {...}, "secret": "whsec_...", "warning": "shown once" }
```

Store the `whsec_...` **secret** — it is shown only once (use `rotate_secret` if lost).
`event_types` defaults to `["*"]` (all). Per-plan endpoint caps apply.

## 2. Event types

`contact.created`, `contact.updated`, `contact.deleted`, `contact.unsubscribed`,
`contact.suppressed`, `email.sent`, `email.delivered`, `email.opened`, `email.clicked`,
`email.bounced`, `email.complained`, `email.received`, `campaign.completed`,
`sequence.enrolled`, `form.submitted`. (`opened`/`clicked` are high-volume — subscribe
only if you need them.) Consumers must **ignore unknown `type` values** — new events are
added over time.

## 3. Delivery format

`POST` JSON to your URL, `Content-Type: application/json`, 10-second timeout, one event
per request. Any `2xx` = success; anything else (incl. timeout, 3xx) = failure → retried.

Body envelope:
```json
{ "id": "evt_...", "type": "email.delivered", "created_at": "...", "data": { ... } }
```

Headers on every delivery:
| Header | Value |
|---|---|
| `x-utobo-signature` | `sha256=<hex HMAC-SHA256(secret, "<timestamp>.<rawBody>")>` |
| `x-utobo-timestamp` | `<unix-milliseconds>` |
| `x-utobo-event` | event type, e.g. `email.delivered` |
| `x-utobo-delivery` | this attempt's delivery id (changes per retry) |
| `User-Agent` | `utobo-webhooks/1` |

## 4. Verify the signature

Recompute the HMAC over the exact string `"<x-utobo-timestamp>.<raw request body>"`
using your endpoint's `whsec_` secret, compare in constant time, and reject stale
timestamps (recommended tolerance ≤5 min). **Use the raw bytes** — never a
re-serialized body.

Node/Express:
```js
import crypto from "node:crypto";

// app.use("/hooks/utobo", express.raw({ type: "application/json" }))
function verify(req, secret) {
  const ts = req.get("x-utobo-timestamp");
  const sig = (req.get("x-utobo-signature") || "").replace(/^sha256=/, "");
  if (!ts || Math.abs(Date.now() - Number(ts)) > 5 * 60 * 1000) return false;
  const expected = crypto
    .createHmac("sha256", secret)
    .update(`${ts}.`)
    .update(req.body) // raw Buffer
    .digest("hex");
  const a = Buffer.from(expected), b = Buffer.from(sig);
  return a.length === b.length && crypto.timingSafeEqual(a, b);
}
```

Python: use `scripts/verify_webhook.py` (stdlib only).

## 5. Manage & debug

- `list` → endpoints · `update { id, url?|event_types?|status? }` (`status`:
  `active`|`paused`|`disabled`) · `delete { id }`.
- `rotate_secret { id }` → new `whsec_` (old stops validating).
- `test { id }` → sends a signed `webhook.test` ping to the URL.
- `deliveries { id, limit?≤200 }` → recent attempts with response codes (use for debugging
  failures/retries).

## 6. Zapier / Make (REST hooks)

- `subscribe { url, event }` → `{ ok, id, url }` — one event type per subscription.
- `unsubscribe { id }` · `sample { event }` → a sample payload for mapping.
