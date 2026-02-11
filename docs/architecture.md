# Architecture

The repository is split into three layers:

## packages/wa_core (SDK)
- Async-first HTTP client using `httpx`.
- Typed Pydantic models.
- Domain API clients: Messages, Media, Templates, PhoneNumbers, Webhooks.
- No database or web framework dependencies.

## packages/wa_runtime (Runtime/Engine)
- SQLAlchemy models + Alembic migrations.
- Webhook ingestion and idempotent processing.
- Conversation window enforcement (24h).
- Flow engine (minimal JSON state machine).
- Agent dispatcher for pluggable agents.
- `meta_credentials.access_token_ciphertext` is a placeholder for encryption-at-rest.
- Embedded Signup sessions stored in `embedded_signup_sessions`.

## apps (API + Worker)
- FastAPI app for webhooks and public `/v1` endpoints.
- Celery worker for webhook processing.
- Embedded Signup onboarding endpoints and session tracking.

## packages/wa_cli (Operator CLI)
- Command `didacus` for local/remote operations.
- Profile-driven auth/context (`~/.didacus/config.toml`, mode `0600`).
- Supports onboarding, WABA bind/list, agent policy config, message send, and event listen.

## Data Flow
1. Meta webhook hits `POST /webhooks/meta`.
2. Signature verification (if configured) and idempotency key derived.
3. Raw webhook event stored in `webhook_events`.
4. Celery task processes event, upserts contacts/conversations/messages.
5. Conversation window updated on inbound messages.
6. Optional agent/flow actions are dispatched.
7. CLI polls `GET /v1/messages/events` for safe, masked tail output.

## Agent Policy Resolution
Agent dispatch precedence:
1. `conversation.current_agent_session_id`
2. `agent_policies` scoped by `phone_number_id`
3. `agent_policies` scoped by tenant default (`phone_number_id = null`)
4. `DEFAULT_AGENT` env var fallback
