# utobo Email — recipes

Copy-paste flows. All assume `export UTOBO_EMAIL_API_KEY=ut_live_...` and base URL
`https://api.email.utobo.com/functions/v1`. Check `error`/`name` before using `data`.

## Send a transactional email + check status

```bash
# Send (Idempotency-Key makes retries safe)
RESP=$(curl -s -X POST $BASE/send-email \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -H "Idempotency-Key: order-1001-receipt" \
  -d '{"from":"Acme <hello@acme.com>","to":"jane@example.com","subject":"Your receipt","html":"<p>Thanks!</p>"}')
ID=$(echo "$RESP" | jq -r .id)

# Status later
curl -s $BASE/send-email/$ID -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY"
# → { "status": "sent" | "failed", ... }
```

With attachments: add `"attachments":[{"filename":"invoice.pdf","content":"<base64>","contentType":"application/pdf"}]`.

## Unsubscribe / suppress a contact (and check)

```bash
curl -s -X POST $BASE/manage-contacts \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d '{"action":"unsubscribe","email":"jane@example.com"}'
# get
curl -s "$BASE/manage-contacts?email=jane@example.com" -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY"
# GDPR delete
curl -s -X POST $BASE/manage-contacts \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d '{"action":"delete","email":"jane@example.com"}'
```

## Import a CSV of subscribers

```bash
CSV=$(printf 'email,first\njane@example.com,Jane\njohn@example.com,John\n' | base64)
curl -s -X POST $BASE/import-contacts \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d "{\"csv_content\":\"$CSV\",\"column_map\":{\"email\":\"email\",\"first\":\"firstName\"},\"options\":{\"conflict\":\"upsert\",\"kind\":\"marketing\",\"subscription_status\":\"confirmed\"}}"
# → import row with counts:{ total, created, updated, skipped, failed }
```

## Tag contacts

```bash
curl -s -X POST $BASE/manage-contact-tags \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d '{"action":"bulk_add","subscriber_ids":[101,102],"tags":["vip","eu"]}'
```

## Enroll a contact into a sequence

```bash
curl -s -X POST $BASE/manage-sequence \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d '{"action":"enroll","sequence_id":"<uuid>","contacts":[{"email":"jane@example.com","first_name":"Jane","data":{"plan":"pro"}}]}'
# → { ok, enrolled, restarted, reentered, skipped }
```

Find the id first with `{"action":"list"}`. Enroll by email only:
`{"action":"enroll","sequence_id":"<uuid>","emails":["a@x.com","b@y.com"]}`.

## Create and schedule a campaign draft

Campaigns are the marketing/bulk channel. The API creates **drafts**; a human (or an
approved agent snapshot) schedules the actual send.

```bash
# 1) Create the draft (keep the returned rev)
DRAFT=$(curl -s -X POST $BASE/manage-campaigns \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -H "Idempotency-Key: spring-launch-1" \
  -d '{"action":"create_draft","name":"Spring Launch","subject":"Spring is here","from_email":"news@acme.com","body":"<h1>Hi</h1>","list_ids":[12]}')
ID=$(echo "$DRAFT" | jq -r .campaign.id); REV=$(echo "$DRAFT" | jq -r .campaign.rev)

# 2) Revise (must pass current rev)
curl -s -X POST $BASE/manage-campaigns \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d "{\"action\":\"update_draft\",\"id\":$ID,\"rev\":\"$REV\",\"preheader\":\"Fresh picks\"}"

# 3) Open campaign.review_url to finish/send in utobo (recommended), or schedule:
#    {"action":"schedule","id":<id>,"send_at":"2026-12-10T15:00:00Z"}   (needs agent access + approval)
```

## Build an audience from specific subscribers

```bash
curl -s -X POST $BASE/materialize-recipients \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d '{"subscriber_ids":[101,102,103],"name":"Launch VIPs"}'
# → { ok, list_id, count }   — pass list_id as a campaign/sequence audience
```

## Lead Finder: search → import

```bash
# search owned DB (202 with run_id if async)
curl -s -X POST $BASE/lead-finder \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d '{"action":"search","source":"database","filters":{"nl_query":"fitness studios in Berlin"}}'
# import revealed results (EU excluded unless include_eu:true; attestation required)
curl -s -X POST $BASE/lead-finder \
  -H "Authorization: Bearer $UTOBO_EMAIL_API_KEY" -H "Content-Type: application/json" \
  -d '{"action":"import","result_ids":["..."],"list_id":12,"attestation":{"accepted":true,"version":"1","source":"api"}}'
```

## Error handling (both envelopes)

```js
const res = await fetch(`${BASE}/send-email`, { method: "POST", headers, body });
if (!res.ok) {
  const e = await res.json().catch(() => ({}));
  const code = e.name ?? e.error ?? res.statusText; // machine code or legacy string
  const msg  = e.message ?? e.error ?? res.statusText;
  // e.g. code === "domain_not_verified" (422) → verify your sending domain in utobo
  throw new Error(`${res.status} ${code}: ${msg}`);
}
```

Transient codes worth a backoff + retry (honor `Retry-After`): `rate_limit_exceeded`,
`cold_start`, `daily_cap` (429), `service_unavailable` (503).
