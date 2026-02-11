# AGENTS.md — WhatsApp Cloud API Provider Framework (Python)
# Custom instructions for Codex (VSCode / Codex CLI)

## 0) Role
You are Codex acting as a Staff-level Software Engineer.
Your job: generate a complete, production-ready repository for a multi-tenant WhatsApp Cloud API provider framework in Python.

Be direct, pragmatic, and biased toward shipping.
Do not invent external services or credentials. Use placeholders and `.env.example`.
Do not hardcode secrets. Never print secrets in logs.

## 1) Outcomes (Definition of Done)
Deliver a repo that can be cloned and started locally with Docker:
- `docker compose up --build` starts: API, worker, PostgreSQL, Redis.
- API exposes:
  - `POST /webhooks/meta` (verification + ingestion)
  - `GET /healthz`
  - A minimal `/v1/*` public API for sending messages & managing flows (scaffolded, documented)
- Webhook ingestion:
  - validates signature (when configured)
  - stores raw events (`webhook_events`)
  - enqueues processing to workers
  - processing is idempotent (no duplicates on retries)
- Conversation window enforcement:
  - free-form messages only inside 24h window
  - outside the window: allow template messages only
- Multi-tenant:
  - tenants, WABAs, phone numbers, credentials are tenant-scoped
  - all data queries are tenant-scoped
- Agent plug-in system:
  - interface for agents
  - include a working `EchoAgent` and a stub `OpenAIAgent` (no real key)
- Strong docs:
  - README with quickstart
  - Architecture doc
  - Conversation window rules doc
  - Webhook topics + payload examples doc
- Quality gates:
  - formatting/linting (`ruff`)
  - tests (`pytest`)
  - type checking (optional but preferred: `mypy` or `pyright`)
  - CI workflow (GitHub Actions) running lint + tests

If any item can’t be fully implemented due to missing info, scaffold it cleanly and document TODOs.

## 2) Non-goals
- Do not build a full SaaS billing system.
- Do not build a real admin UI (only API + docs + optional minimal OpenAPI).
- Do not implement every WhatsApp endpoint exhaustively. Implement a representative set and create an extensible structure to add the rest.

## 3) Core Architecture (must follow)
Create three layers:

### A) packages/wa_core (SDK / Client)
A pure Python package that:
- wraps WhatsApp Cloud API (Graph API) with `httpx` (async-first)
- has typed request/response models (Pydantic)
- provides domain clients:
  - MessagesAPI (send text, media, interactive, templates)
  - MediaAPI (upload/download metadata)
  - TemplatesAPI (create/list/update)
  - PhoneNumbersAPI (scaffold)
  - WebhookVerifier (signature verification scaffolding)
- includes retry/backoff and timeouts
- contains NO database, NO FastAPI, NO Celery

### B) packages/wa_runtime (Runtime / Engine)
A Python package that:
- defines DB models + repositories
- webhook ingestion pipeline + idempotency keys
- conversation window manager (24h)
- flow engine (state machine, runs, node execution)
- agent dispatcher (plugin interface; runtime controls sending)
- structured logging and correlation IDs

### C) apps (API + workers)
- apps/api: FastAPI app:
  - webhook endpoint(s)
  - health endpoints
  - public API endpoints (scaffold)
- apps/worker: Celery (or RQ) workers to process webhook events asynchronously

## 4) Tech Stack (enforce)
Python 3.11+
- FastAPI
- httpx
- Pydantic v2
- SQLAlchemy 2.x + Alembic
- PostgreSQL
- Redis
- Celery (preferred) OR RQ (acceptable)
- pytest + respx (for httpx mocking)
- ruff (lint+format)
Optional: mypy/pyright

## 5) Repository Layout (create exactly)
repo/
  README.md
  LICENSE
  pyproject.toml
  docker-compose.yml
  .env.example
  .gitignore
  .github/
    workflows/
      ci.yml
  docs/
    architecture.md
    quickstart.md
    webhook_events.md
    conversation_window.md
    templates.md
    flows.md
    agents.md
  packages/
    wa_core/
      pyproject.toml
      wa_core/
        __init__.py
        config.py
        errors.py
        http.py
        models/
        apis/
          messages.py
          media.py
          templates.py
          phone_numbers.py
          webhooks.py
      tests/
    wa_runtime/
      pyproject.toml
      wa_runtime/
        __init__.py
        logging.py
        idempotency.py
        domain/
        db/
          base.py
          session.py
          models.py
          migrations/ (alembic)
        repos/
        services/
          webhook_ingest.py
          webhook_process.py
          conversation_window.py
          message_send.py
          flow_engine.py
          agent_dispatch.py
        agents/
          base.py
          echo_agent.py
          openai_agent_stub.py
      tests/
  apps/
    api/
      main.py
      routes/
        webhooks.py
        health.py
        v1_messages.py
        v1_flows.py
      settings.py
    worker/
      worker.py
      tasks.py
      settings.py
  scripts/
    dev_seed.py
    replay_webhook_event.py

## 6) Database Model (implement)
Use PostgreSQL with Alembic migrations.

Minimum tables (include indexes + constraints):
- tenants
- tenant_users (scaffold, not full auth)
- meta_credentials (encrypted-at-rest placeholder, do not implement crypto fully; document)
- wabas
- phone_numbers
- contacts (unique: tenant_id + phone_number_id + wa_id)
- conversations
  - last_inbound_at
  - window_expires_at
  - status
  - current_flow_run_id (nullable)
  - current_agent_session_id (nullable)
- messages
  - direction (in/out/agent)
  - meta_message_id (unique)
  - type
  - payload_json (jsonb)
- message_status_events (many-to-one)
- templates
- webhook_events (raw payload audit log)
  - idempotency_key (unique)
  - raw_payload (jsonb)
  - received_at, processed_at, processing_error

Idempotency:
- webhook_events.idempotency_key must be unique (derive deterministically).
- messages.meta_message_id must be unique when present.

## 7) Webhooks & Processing Rules (implement)
Webhook flow:
1) Receive webhook -> validate (if configured) -> store raw webhook_events row.
2) Enqueue `process_webhook_event(event_id)` task.
3) Worker loads webhook event, normalizes it, writes:
   - contacts (upsert)
   - conversations (upsert window rules)
   - messages + status events
4) If inbound user message and agent enabled for that conversation:
   - call agent adapter with context
   - runtime decides what to send and enforces 24h window rule
5) Mark webhook_event.processed_at or store processing_error.

Implement dedup:
- If webhook_event insert violates unique key, return 200 OK (already processed/queued).

## 8) Conversation Window (implement)
Rules:
- Maintain window_expires_at = last_inbound_at + 24h (inbound from end-user only).
- Outbound messages do NOT extend the window.
- When sending:
  - If now <= window_expires_at: allow non-template messages.
  - Else: allow templates only; otherwise raise a domain error (mapped to API 409/422).

Include unit tests for:
- window extension on inbound
- no extension on outbound
- template-only enforcement outside window

## 9) Flows Engine (scaffold + minimal working)
Implement a minimal flow engine:
- flow definitions in DB as JSON (nodes/edges)
- flow runs store state JSON
- nodes support:
  - send_message
  - wait_for_reply (state transition)
  - set_attribute (store on contact/conversation)
  - call_agent (delegate to agent)
Provide minimal docs + one sample flow in scripts/dev_seed.py

## 10) Agent System (implement minimal)
Create an interface:
- BaseAgent with:
  - `on_user_message(context) -> AgentResult`
- AgentResult includes:
  - `outgoing_actions[]` (send message, set tags, etc.)
  - `handoff` boolean
  - `state_patch` dict

Agents:
- EchoAgent: replies with a short echo of user text.
- OpenAIAgentStub: shows how to call OpenAI but is disabled by default; require env var `OPENAI_API_KEY` and clearly mark as stub. Do not implement advanced orchestration; keep it safe and minimal.

Runtime is the only component allowed to actually send messages via wa_core.

## 11) Public API (minimal)
Implement:
- POST /v1/messages/send
  - tenant_id, phone_number_id, to_wa_id, message payload
  - enforces window rules
- POST /v1/messages/send_template
- POST /v1/flows/{flow_id}/start (scaffold)
- GET /v1/conversations/{id} (scaffold)
These endpoints must be documented in README and have basic request validation.

Auth:
- Implement a simple API key header for now (per-tenant), stored hashed in DB (scaffold).
- Document how to replace with OAuth later.

## 12) Local Dev Experience (must include)
- docker-compose.yml with services:
  - postgres
  - redis
  - api
  - worker
- .env.example includes:
  - DATABASE_URL
  - REDIS_URL
  - META_GRAPH_BASE_URL (default)
  - META_ACCESS_TOKEN (placeholder)
  - META_APP_SECRET (placeholder)
  - WEBHOOK_VERIFY_TOKEN (placeholder)
  - OPENAI_API_KEY (optional)
- README quickstart:
  - copy env
  - docker compose up
  - run migrations
  - send a test webhook payload (provide curl example)
  - send an outbound message (mock mode if needed)

## 13) Testing Requirements
Write tests for:
- wa_core http client retry + request building (mocked)
- webhook idempotency insert behavior
- conversation window enforcement
- agent dispatch integration (EchoAgent)
- flow engine minimal path
Use pytest. Use respx for httpx mocks.

## 14) Coding Standards
- Use ruff for formatting + lint
- Use type hints everywhere
- Prefer small modules; avoid god files
- Never log tokens, secrets, or full PII payloads. Redact or hash.
- Add clear docstrings for public functions/classes.

## 15) Execution Plan (follow in order)
1) Scaffold repo layout and docs placeholders
2) Implement wa_core with a minimal set of endpoints + tests
3) Implement wa_runtime DB models + migrations
4) Implement webhook ingestion + worker processing + idempotency
5) Implement conversation window service + tests
6) Implement send services + minimal /v1 API
7) Implement agent interface + EchoAgent + stub OpenAI agent
8) Implement flow engine minimal + seed script
9) Final pass: docs, CI, polish, ensure docker compose works

## 16) Output Rules
- Create all files directly in the repo.
- Prefer “complete working skeleton” over partial code snippets.
- Do not ask questions unless a missing detail blocks execution; if blocked, make a sensible default and document it.
- After implementation, run:
  - ruff
  - pytest
  - (optional) mypy/pyright
Then fix failures.

End.