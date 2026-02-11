# Roadmap — WhatsApp Business Platform Provider Framework (Python)

> Goal: Build a reusable, multi-tenant framework + platform to integrate with the WhatsApp Business Platform (Cloud API + management surfaces), support Embedded Signup onboarding, template lifecycle, conversation-window enforcement, flows, and pluggable AI agents — with a clear path to becoming a Tech Provider and later a Tech Partner.

---

## Guiding principles

1) **Separation of concerns**
- `wa_core` = pure SDK/client (no DB, no server)
- `wa_runtime` = engine (DB, idempotency, window rules, flows, agents)
- `apps/api` + `apps/worker` = delivery/runtime surfaces

2) **Idempotency-first**
- Webhooks are “at least once”. You must handle duplicates safely.
- All side effects require deterministic idempotency keys.

3) **Policy & compliance are product features**
- Template-only enforcement outside the 24h customer care window.
- Opt-in governance, content restrictions, and quality monitoring are not “nice to have”.

4) **Provider mindset**
- Everything is multi-tenant.
- Credentials, WABAs, phone numbers, templates, quotas are tenant-scoped and auditable.

---

## Milestones overview

- **M0 — Repo bootstrap & DX**
- **M1 — Core messaging + webhook ingestion (idempotent)**
- **M2 — Multi-tenant assets + credential model + minimal public API**
- **M3 — Conversation window enforcement + template lifecycle**
- **M4 — Flows engine + agent plugins**
- **M5 — Embedded Signup onboarding (self-serve)**
- **M6 — Tech Provider readiness (permissions, app review, verification)**
- **M7 — Scale & reliability (limits, quality, throughput, observability)**
- **M8 — Security & governance (RBAC, encryption, retention, audit)**
- **M9 — Productization (console UI, billing hooks, support tooling)**

---

## M0 — Repo bootstrap & developer experience

### Deliverables
- Monorepo layout (`packages/`, `apps/`, `docs/`)
- Docker Compose: API + worker + Postgres + Redis
- CI: ruff + pytest (+ optional mypy/pyright)
- `docs/quickstart.md` with end-to-end local run

### Acceptance criteria
- `docker compose up --build` boots all services
- `GET /healthz` returns ok
- `alembic upgrade head` runs clean

---

## M1 — Core messaging + webhook ingestion (idempotent)

### Implement
- `wa_core`:
  - httpx async client, retries, timeouts
  - `MessagesAPI`: send text + template (minimum)
  - `WebhookVerifier` scaffold (signature verification + verify token)
- `wa_runtime`:
  - `webhook_events` raw capture table (JSONB)
  - enqueue worker processing task
  - dedup on insert: if idempotency_key exists -> return 200 OK

### Acceptance criteria
- A sample webhook payload can be POSTed to `/webhooks/meta`
- The raw event is stored
- Worker marks it processed
- Posting the same payload again does not duplicate messages/events

### Notes (official concepts to align with)
- WhatsApp webhooks: message payloads + status callbacks.
- Template messages are required outside the 24-hour customer care window.

---

## M2 — Multi-tenant assets + credentials + minimal public API

### Implement DB entities
- `tenants`, `tenant_users` (scaffold)
- `meta_credentials` (token store, rotation metadata; encryption placeholder)
- `wabas`, `phone_numbers`
- `contacts` unique `(tenant_id, phone_number_id, wa_id)`
- `conversations`, `messages`, `message_status_events`, `templates`

### Public API (minimal)
- `POST /v1/messages/send` (free-form, window-enforced)
- `POST /v1/messages/send_template` (allowed anytime)
- `GET /v1/conversations/{id}` (scaffold)
- Simple per-tenant API key auth (hashed storage), documented replacement path

### Acceptance criteria
- You can send outbound template message via API in “mock mode”
- Tenant scoping is enforced at the repository layer

---

## M3 — Conversation window enforcement + template lifecycle

### Conversation window rules
- Maintain `window_expires_at = last_inbound_at + 24h` for inbound end-user messages.
- Outbound messages DO NOT extend the window.
- Sending:
  - if `now <= window_expires_at`: allow non-template types
  - else: allow templates only (otherwise domain error -> API 409/422)

### Templates lifecycle
- DB store:
  - template name, language, category, components_json
  - status: pending / approved / rejected / paused
- Webhooks handling:
  - ingest template status updates (if/when provided by your setup)
- Create/list endpoints: scaffold in `/v1/templates/*`

### Acceptance criteria
- Unit tests cover:
  - inbound extends window
  - outbound does not extend window
  - outside window blocks free-form, allows templates

---

## M4 — Flows engine + agent plugins

### Flows (minimum viable)
- Store flow definitions in DB as JSON:
  - nodes + edges + version
- Flow runs:
  - `flow_run.state_json`, `current_node_id`, timestamps
- Node types:
  - `send_message`
  - `wait_for_reply`
  - `set_attribute`
  - `call_agent`

### Agents
- `BaseAgent` interface:
  - `on_user_message(context) -> AgentResult`
- `EchoAgent` working example
- `OpenAIAgentStub` (disabled unless `OPENAI_API_KEY` is set; keep safe/minimal)
- Runtime is the only component allowed to actually send messages (agents request actions)

### Acceptance criteria
- A seeded flow can be started and advances on user reply
- EchoAgent responds inside window rules

---

## M5 — Embedded Signup onboarding (self-serve)

### Why
To become a provider-like platform, your customers must onboard with minimal manual steps:
- create/connect WABA
- register phone number
- configure webhooks and permissions
- obtain correct tokens/IDs

### Implement
- `/v1/onboarding/embedded-signup/start` (returns the URL / parameters to initiate)
- `/v1/onboarding/embedded-signup/callback` (captures returned assets)
- `/v1/onboarding/embedded-signup/sync-assets` (sync WABA assets)
- Store:
  - WABA ID(s)
  - Phone number ID(s)
  - Business/account metadata returned by the flow
- Operational tooling:
  - “re-sync assets” script
  - “token health check” job

### Acceptance criteria
- A developer can follow documented steps to onboard a test business
- Assets appear correctly tenant-scoped

---

## M6 — Tech Provider readiness (permissions, review, verification)

### Core checklist
- Meta app configured for WhatsApp business messaging
- Business verification (your org) completed
- Request advanced access permissions:
  - `whatsapp_business_messaging`
  - `whatsapp_business_management`
- App Review: prepare the required screencasts + sample submission requirements
- Operational readiness:
  - support processes (incident playbooks)
  - monitoring and audit logs
  - acceptable use / customer policy alignment

### Acceptance criteria
- App can pass review requirements in a controlled demo environment
- Permission set and token strategy supports long-lived operation
  - system user tokens / rotation plan documented

---

## M7 — Scale & reliability (limits, quality, throughput, observability)

### Focus
- Rate limiting
- Queue backpressure
- DLQ for failed webhooks
- Structured event logging & trace correlation IDs
- Metrics (latency, errors, throughput)

---

## M8 — Security & governance (RBAC, encryption, retention, audit)

### Focus
- Encrypted credentials (KMS)
- RBAC & role-based scoping
- Audit logs
- Data retention and export

---

## M9 — Productization (console UI, billing hooks, support tooling)

### Focus
- Admin console (separate UI)
- Billing hooks
- Support tooling and customer management

---

## Current status (tracked)

- M0 ✅
- M1 ✅
- M2 ✅
- M3 ✅
- M4 ✅
- M5 ✅
- M6 ✅
- M7 ✅
- M8 ✅
- M9 ⏳
