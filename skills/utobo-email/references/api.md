# utobo Email API — full reference

All endpoints share one base URL and bearer auth. Read **Conventions** first; it
explains routing, scopes, and the two error shapes that apply everywhere.

## Conventions

- **Base URL:** `https://api.email.utobo.com/functions/v1` (CloudFront → edge functions).
- **Auth:** `Authorization: Bearer ut_live_<key>` (legacy `av_live_` still accepted).
  Keys are org-scoped; a key may be locked to one verified domain.
- **Routing:** most `manage-*` endpoints are `POST /<function>` with a JSON body that
  includes `"action": "..."`. REST-style exceptions: `send-email` (POST/GET),
  `import-contacts` (POST/GET), `manage-contacts` (POST, plus `GET`/`DELETE ?email=`).
  `materialize-recipients` has a single operation (no `action`).
- **Scopes** (your key's `permissions`): `emails:send`, `emails:read`,
  `contacts:read`, `contacts:write`, `lists:read`, `lists:write`, `sequences:write`,
  `campaigns:read`, `campaigns:write`, `analytics:read`, `webhooks:manage`,
  `inbox:read`, `forms:read`, `forms:write`, `templates:read`, `templates:write`,
  `brand:read`, `brand:write`, `ai:write`. Legacy `manage` = all scopes; legacy `send`
  = `emails:send`+`emails:read`. Missing scope → `insufficient_scope` (403).
  (Reserved but not yet enforced anywhere: `campaigns:send`, `analytics:read`,
  `suppressions:read/write`, `domains:read`. There is no `sequences:read` — sequence
  reads use `sequences:write`.)
- **Error envelopes (handle both):**
  - Newer: `{ "error": <msg>, "name": <machine_code>, "message": <msg>, "details"? }`
    with header `X-Utobo-Version: 2026-09-01`.
  - Older: `{ "error": <msg> }` (sometimes `+ "code"`).
  - Read `name ?? error`. Machine codes: `unauthorized` (401), `insufficient_scope`/
    `forbidden` (403), `not_found` (404), `method_not_allowed` (405),
    `validation_error` (400), `domain_not_verified` (422), `all_recipients_suppressed`
    (422), `rate_limit_exceeded` (429), `quota_exceeded`/`subscription_inactive`/
    `sending_paused`/`under_review` (403), `cold_start`/`daily_cap` (429),
    `content_blocked`/`marketing_via_transactional` (422), `idempotency_conflict`/
    `conflict` (409), `service_unavailable` (503), `internal_error` (500).
- **Rate-limit headers** (when a limit was checked): `X-RateLimit-Limit`,
  `X-RateLimit-Remaining`, `X-RateLimit-Reset` (unix secs), `X-RateLimit-Resource`
  (`ip`|`key`|`org`); `Retry-After` on 429. Limiting is fail-closed.
- **Idempotency:** `Idempotency-Key` **header** is honored by `send-email` and by
  `manage-campaigns` `create_draft`. (`manage-package` uses an `idempotency_key` body
  field instead.) No other endpoint reads it.
- **Agent opt-in gate:** a few "agent-platform" endpoints reject API keys unless the
  workspace has turned on agent access (`organizations.settings → agents.enabled`).
  Applies to: `manage-rss`, `manage-templates`, `manage-brand`, `manage-package`,
  `manage-approvals`, and the `schedule`/`cancel_schedule`/`request_schedule` actions of
  `manage-campaigns`. Error: `"Agent access is not enabled for this workspace."` (403).
  (Draper gates on the `ai:write` scope instead.)

---

## Emails — `send-email`

The **transactional** channel: ignores *marketing* unsubscribes (so receipts/resets
land) but blocks bulk-marketing abuse. For newsletters/promos use **Campaigns**.

| Method / Path | Scope | Purpose |
|---|---|---|
| `POST /send-email` | `emails:send` | Send one email immediately |
| `GET /send-email/{id}` | `emails:read` | Retrieve a send's status |

**POST body:** `from` (req, one mailbox, `"Name <a@b.com>"` ok), `to` (req, string or
array), `subject` (req), `html` and/or `text` (at least one), `reply_to` (string/array,
≤5), `cc`, `bcc`, `attachments` (`[{filename, content: <base64>, contentType?}]`),
`headers` (object, ≤20; addressing/identity/`content-*`/`x-ses-*`/`resent-*`/`arc-*`
names are refused).

**Limits:** ≤50 recipients total (to+cc+bcc). Per 1-min window: 100/key, 500/org, 10/IP.
From-domain must be org-verified (`domain_not_verified` 422). A domain-scoped key must
send from its domain. Suppressed recipients are stripped; if all are stripped →
`all_recipients_suppressed` (422). Plan/quota/cold-start/daily-cap/subscription/
content-risk gates may return their codes above. Marketing-via-transactional abuse →
`marketing_via_transactional` (422).

**Idempotency:** `Idempotency-Key` header (1–256 chars); replay is permanent per org;
same key + different body → `idempotency_conflict` (409); failed sends stay retryable.

**Success (200):** `{ "id": "<uuid>", "message": "Email sent." }`
**GET (200):** `{ id, from, to, subject, status: "sent"|"failed", ses_message_id, created_at }`

> No batch endpoint and no scheduled send here. Scheduling exists only for campaign drafts.

---

## Contacts — `manage-contacts`

Routing: `POST {action}`, or `GET ?email=` (→ `get`), or `DELETE ?email=` (→ `delete`).
`email` required (single address). Rate limit 100/key, 500/org per min. Newer envelope.

| action | scope | effect → success body |
|---|---|---|
| `unsubscribe` | `contacts:write` | status `unsubscribed` + per-org suppression → `{ email, status:"unsubscribed", suppressed:true, found }` |
| `resubscribe` | `contacts:write` | clears suppression, status `enabled` → `{ email, status, suppressed:false, found }` |
| `delete` | `contacts:write` | hard-deletes the subscriber (GDPR) → `{ email, deleted }` |
| `get` | `contacts:read` | → `{ email, found, status, suppressed }` |

## Contact tags — `manage-contact-tags`

Older envelope. Subscriber ids are numeric.

| action | scope | params → success |
|---|---|---|
| `set` | `contacts:write` | `subscriber_id`, `tags: string[]` → `{ ok, tags }` |
| `bulk_add` | `contacts:write` | `subscriber_ids: number[]`, `tags` → `{ ok, updated }` |
| `bulk_remove` | `contacts:write` | `subscriber_ids`, `tags` → `{ ok, updated }` |
| `retag` | `ai:write` | `subscriber_ids[]` or `all_untagged:true` (≤50k) → `{ ok, queued, truncated }`; needs AI tagging enabled |

## Imports — `import-contacts`

Older envelope.

| Method / Path | Scope | Purpose |
|---|---|---|
| `POST /import-contacts` | `contacts:write` | Create + process a CSV import (synchronous) |
| `GET /import-contacts/{id}` | any | Import status/counts |
| `GET /import-contacts` | any | History (`?page`, `?per_page≤100`) |

**POST body:** `csv_content` (req, base64 CSV), `column_map` (req; map a column to
`"email"`; other values: `firstName,lastName,name,status,phone,company,jobTitle,address,
city,state,zip,country,website,tags,notes,source`, or `custom.<field>`), `options`
(`{ conflict:"upsert"|"skip", list_ids:number[], subscription_status:"confirmed"|
"unconfirmed", kind:"marketing"|"outreach" }`), `filename`. **Limits:** 10 MB, 100k rows;
20/key, 50/org per min. Returns the import row with
`counts:{ total, created, updated, skipped, failed }`.

## Segments — `manage-segments`

Older envelope. Default action `list`. Segment **reads need no scope** (any valid key).

| action | scope | params → success |
|---|---|---|
| `list` | — | → `{ ok, segments }` |
| `preview` | — | `filter:{ match:"all"|"any", tags:string[] }` → `{ ok, count }` |
| `preview_all` | — | → `{ ok, counts }` |
| `create` | `lists:write` | `name`, `filter` (≥1 tag) → `{ ok, segment }` |
| `update` | `lists:write` | `id`, `name?`, `filter?` → `{ ok, segment }` |
| `refresh` | `lists:write` | `id` → re-materializes |
| `delete` | `lists:write` | `id` → `{ ok }` |

## Ad-hoc audience — `materialize-recipients`

Single op (no `action`). Scope `lists:write`. Body: `subscriber_ids: number[]` and/or
`list_id` (reuse), `name` (default "Direct recipients"). Adds only this org's
`enabled` subscribers → `{ ok, list_id, count }`. Use the returned `list_id` as a
campaign/sequence audience.

---

## Campaigns — `manage-campaigns`

**Drafts + scheduling only — never sends immediately.** Newer envelope.

| action | scope | params → success |
|---|---|---|
| `list` | `campaigns:read` | `page?`, `per_page?≤100`, `query?`, `status?:string[]` → `{ ok, campaigns, page, per_page, total }` |
| `get` | `campaigns:read` | `id` → `{ ok, campaign }` |
| `report` | `campaigns:read` | `id` → `{ ok, campaign, report }` |
| `audiences` | `lists:read` | `page?`, `per_page?≤200`, `query?` → `{ ok, audiences:[{id,name,kind,count}] }` |
| `create_draft` | `campaigns:write` | `name?, subject?, from_email?, reply_to?, preheader?, body?(=html), content_type?, tags?, list_ids?` — Idempotency-Key aware → `{ ok, campaign }` (201) |
| `update_draft` | `campaigns:write` | `id`, **`rev`** (req), same fields — stale `rev` → `conflict` (409) |
| `request_schedule` | `campaigns:write` + agent opt-in | `id`, `send_at` (future ISO) → requests human approval |
| `schedule` | `campaigns:write` + agent opt-in | `id`, `send_at` — API key needs an approved snapshot, else `forbidden` |
| `cancel_schedule` | `campaigns:write` + agent opt-in | `id` → back to draft |

`campaign` carries `{ id, uuid, name, subject, from_email, reply_to, preheader, body,
content_type, tags, type, status, send_at, stats:{to_send,sent,views,clicks,bounces},
audiences, rev, review_url, created_at, updated_at }`. `rev` is the optimistic-concurrency
token required to `update_draft`.

## Sequences — `manage-sequence`

Older envelope. API keys may use only: `list, get, enroll, enroll_list, unenroll`
(others → `action_not_allowed` 403). All require `sequences:write`. 60/min per key.

| action | params → success |
|---|---|
| `list` | → `{ ok, sequences }` |
| `get` | `id` (uuid) → `{ ok, sequence, steps, edges, list_ids }` |
| `enroll` | `sequence_id` + **either** `emails:string[]` **or** `contacts:[{email, first_name?, last_name?, data?}]` → `{ ok, enrolled, restarted, reentered, skipped }`. Per-contact `data` ≤32 KB. Over limit → `sequence_quota_exceeded` (402). A sequence whose trigger is `order_paid` refuses manual enroll (400). |
| `enroll_list` | `sequence_id` → enrolls the sequence's own lists/contacts → `{ ok, enrolled, skipped }` |
| `unenroll` | `sequence_id`, `emails:string[]` → `{ ok, unenrolled }` |

Dashboard-only (not API-key): `create, update, delete, save_graph, save_step_content,
preflight, stats`. Enrolling emits the `sequence.enrolled` webhook.

---

## Webhooks — `manage-webhooks`

Scope `webhooks:manage`. Older envelope. See **webhooks.md** for the delivery envelope,
headers, and signature verification. Actions: `create, list, update, rotate_secret,
delete, test, deliveries, event_types`, plus Zapier `subscribe, unsubscribe, sample`.

- `create { url(https), description?, event_types?:string[] }` → `{ ok, endpoint,
  secret:"whsec_...", warning }` (secret shown **once**; defaults `["*"]`). Per-plan cap.
- `list` → `{ ok, endpoints }` · `update { id, url?|description?|event_types?|status? }`
  (`status`: `active`|`paused`|`disabled`) · `rotate_secret { id }` → new `secret` ·
  `delete { id }` · `test { id }` (signed `webhook.test` ping) ·
  `deliveries { id, limit?≤200 }` · `event_types` → `{ ok, event_types }`.
- Zapier: `subscribe { url, event }`, `unsubscribe { id }`, `sample { event }`.

## Forms — `manage-forms`

Older envelope. `create,update` → `forms:write`; `list,get,submissions` → `forms:read`.
60/min per key. Form ids are UUIDs.

- `list` → `{ forms }` · `get { id }` → `{ form }`
- `create { form:{ name(req), ... } }` → `{ form }` (201; slug auto-assigned)
- `update { id, form:{...} }` → `{ form }`
- `submissions { form_id, limit?≤100, before? }` → `{ submissions:[{id,email,name,status,
  outcome,created_at,confirmed_at}], next_before }`

Writable form fields: `name, status, list_id, list_ids, sequence_id, double_optin,
turnstile, collect_name, redirect_url, copy, consent_text, require_consent, fields, tags,
notify_emails, theme, blocked_domains, block_free_email, embed_mode`.

## Inbox — `manage-received`

Read-only; every action needs `inbox:read`. Older envelope. 60/min per key. Default `list`.

- `list { limit?≤100, before?(ISO), unread_only? }` → `{ ok, received:[summary], next_before }`.
  summary = `{ id, from, from_name, to, subject, received_at, read_at, size_bytes, has_html, attachments }`.
- `get { id(uuid) }` → full message incl. `body_text, body_html, message_id, auth_results`.
- `attachment { id, index }` → **binary bytes** (not JSON).

## Lead Finder — `lead-finder`

Newer envelope. 60/min per key. Uses `contacts:read`/`contacts:write`. Paid-plan + lead
credits apply.

| action | scope | params → success |
|---|---|---|
| `search` | `contacts:read` | `source:"scraper"|"database"`, `filters` (incl. `nl_query`), `page?`, `want?` → hits, or 202 `{run_id,status}` (async) |
| `reveal` | `contacts:write` | `result_ids[]` (≤100) → `{ revealed, credits_spent, credits_left, stopped }` |
| `reveal_search` | `contacts:write` | `filters`, `limit` → `{ revealed_count, result_ids, credits_spent, credits_left }` |
| `import` | `contacts:write` | `result_ids[]` (≤5000), `list_id?`, `include_eu?`, `attestation`(req) → imports (EU excluded by default) |
| `save_query` | `contacts:write` | `name`, `filters?` → `{ id }` |
| `list_queries` | `contacts:read` | → `{ searches }` |
| `entitlement` | — | credit/plan snapshot |

---

## Agent-gated extras (need workspace `agents.enabled` for API keys)

Same call style; included for completeness. Enable agent access in the workspace, then:
- **`manage-rss`** — auto-email new RSS posts: `preview, list, get, create, update, delete,
  pause, activate, request_activation`. Reads `campaigns:read`, writes `campaigns:write`.
- **`manage-templates`** — reusable templates: `list, get, create, update, delete`
  (`templates:read/write`).
- **`manage-brand`** — brand kits: `list, get, create, update, delete` (`brand:read/write`).
- **`manage-package`** — bundle brand+template+rss+sequence+campaign as one draft set:
  `create { spec, idempotency_key? }` (needs `campaigns:write`+`templates:write`+`brand:write`).
- **`manage-approvals`** — `list` (opted-in key); `resolve` is human-only (JWT).

## Draper (AI agent) — `draper-chat`, `draper-manage`

Any API-key access needs scope `ai:write`. Read/write Draper state and run `send`/`act`
(paid tiers); admin actions (consent, knowledge add/archive, ICP, prospecting, approvals)
are JWT-human-only. This is the agent surface — use only if the task targets Draper.

## Not available to API keys (dashboard-only)

`manage-domain` (domain verify/list), `manage-automation`, `manage-api-keys` (key CRUD),
`shopify-manage`, `editor-ai`. Domain verification and key creation happen in the
dashboard. The internal `send-transactional-email` (named-template system) is service-role
only, not for `ut_live_` keys.
