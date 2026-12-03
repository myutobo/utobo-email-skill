---
name: utobo-email
description: >-
  Integrate utobo Email (api.email.utobo.com) from code: send transactional email,
  manage contacts / suppression / lists / segments, import subscribers, enroll
  contacts into sequences, create and schedule campaign drafts, run Lead Finder,
  read the inbox, and register HMAC-signed webhooks. Use whenever the user wants to
  send email through utobo, manage utobo subscribers, build utobo sequences or
  automations, verify a sending domain, or set up utobo webhooks — with a ut_live_
  API key.
---

# utobo Email API

Call the **utobo Email** public REST API with an API key. This skill covers the
stable, API-key-accessible surface; load the files in `references/` for full detail.

## Prerequisites
- A utobo Email account with a **verified sending domain** (required before any send).
- An **API key**: create one in the utobo Email dashboard → **Settings → API keys**
  (Integrations). Keys look like `ut_live_...`, are **org-scoped**, and carry explicit
  **scopes** (e.g. `emails:send`, `contacts:write`). A key can be locked to one domain.
- Export it: `export UTOBO_EMAIL_API_KEY=ut_live_...`. Never hard-code or commit a key.

## Base URL & auth
- Base URL: `https://api.email.utobo.com/functions/v1`
- Headers: `Authorization: Bearer $UTOBO_EMAIL_API_KEY` and `Content-Type: application/json`

## What you can do (API-key surface)
| Resource | Endpoint (function) | Common use |
|---|---|---|
| Send transactional email | `POST /send-email` | receipts, OTPs, password resets |
| Email status | `GET /send-email/{id}` | check `sent` / `failed` |
| Contacts | `manage-contacts` | get · unsubscribe · resubscribe · delete |
| Tags | `manage-contact-tags` | tag / bulk-tag subscribers |
| Import | `import-contacts` | bulk CSV import + job status |
| Segments | `manage-segments` | tag-based audiences |
| Ad-hoc audience | `materialize-recipients` | build a list from subscriber ids |
| Campaigns | `manage-campaigns` | create / update / schedule **drafts** |
| Sequences | `manage-sequence` | enroll / unenroll contacts |
| Webhooks | `manage-webhooks` | subscribe to events (HMAC-signed) |
| Forms | `manage-forms` | hosted sign-up forms + submissions |
| Inbox | `manage-received` | read received mail |
| Lead Finder | `lead-finder` | find & import B2B leads (credits) |

Most `manage-*` endpoints are **`POST /<function>`** with a JSON body
`{"action":"...", ...}`. `send-email`, `import-contacts`, and `manage-contacts` also
use REST verbs/paths. Full specs: **references/api.md**.

## Three things to know before coding
1. **`/send-email` is the transactional channel only** (receipts, resets, OTPs). It
   ignores *marketing* unsubscribes so system mail lands, but blocks bulk marketing.
   Newsletters/promos go through **campaign drafts** (`manage-campaigns`) — the API can
   create and schedule a draft, but never fires a promotional blast on its own.
2. **Two error shapes coexist.** Newer endpoints return
   `{ "error", "name", "message" }` (machine code in `name`); older ones return just
   `{ "error" }`. Always read `name ?? error`. The HTTP status + `name` give the reason —
   e.g. `domain_not_verified` (422), `rate_limit_exceeded` (429),
   `insufficient_scope` (403), `all_recipients_suppressed` (422).
3. **Scopes are enforced.** Your key must carry the scope an action needs
   (`emails:send`, `emails:read`, `contacts:read/write`, `lists:read/write`,
   `sequences:write`, `campaigns:read/write`, `webhooks:manage`, `inbox:read`,
   `forms:read/write`, `ai:write`). Missing scope → `insufficient_scope` (403).

## Quick start — send one email

```bash
curl -X POST https://api.email.utobo.com/functions/v1/send-email \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: welcome-user-42" \
  -d '{
    "from": "Acme <hello@acme.com>",
    "to": "user@example.com",
    "subject": "Welcome",
    "html": "<p>Your account is ready.</p>"
  }'
# → { "id": "<uuid>", "message": "Email sent." }
```

Node SDK (`npm install utobo-email`):

```ts
import { UtoboEmail } from "utobo-email";
const client = new UtoboEmail(process.env.UTOBO_EMAIL_API_KEY);
const { data, error } = await client.emails.send({
  from: "Acme <hello@acme.com>",
  to: "user@example.com",
  subject: "Welcome",
  html: "<p>Your account is ready.</p>",
});
if (error) throw new Error(error.message);
```

More flows (import, sequences, campaign drafts, Lead Finder): **references/recipes.md**.

## Limits & safety
- `/send-email`: **≤50 recipients** per request; **100/min** per key, **500/min** per org,
  **10/min** per IP (fail-closed). `Idempotency-Key` header makes retries safe (replay is
  permanent per org; same key + different body → `idempotency_conflict` 409).
- Rate-limit headers on responses: `X-RateLimit-Limit`, `X-RateLimit-Remaining`,
  `X-RateLimit-Reset`; honor `Retry-After` on 429.
- Suppression (unsubscribes, bounces, complaints) is enforced server-side — don't try to
  bypass it. Only send to contacts you have consent/lawful basis to email.

## Reference files
- **references/api.md** — every endpoint: methods, actions, params, scopes, limits, responses.
- **references/webhooks.md** — events, delivery envelope, and HMAC signature verification.
- **references/recipes.md** — copy-paste examples for the common flows.
- **scripts/verify_webhook.py** — stdlib webhook-signature verifier.
- **scripts/send_email.py** — stdlib minimal sender.
