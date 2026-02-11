# WhatsApp Cloud API Provider Framework

Multi-tenant WhatsApp Cloud API provider framework with webhook ingestion, idempotent processing, conversation window enforcement, agents, and a minimal flow engine.

## Quickstart

1. Copy env file:

```bash
cp .env.example .env
```

2. Start services:

```bash
docker compose up --build
```

3. Run migrations:

```bash
docker compose exec api alembic -c /app/packages/wa_runtime/wa_runtime/db/migrations/alembic.ini upgrade head
```

4. Seed dev data (optional, also creates an admin `tenant_user`):

```bash
docker compose exec api python scripts/dev_seed.py
```

5. Configure Meta assets (optional, for real delivery):

```bash
docker compose exec api python scripts/configure_meta_test.py \
  --tenant-id <TENANT_ID> \
  --meta-waba-id <META_WABA_ID> \
  --meta-phone-number-id <META_PHONE_NUMBER_ID> \
  --display-phone-number <E.164>
```

6. (Optional) Enable EchoAgent:

Set `DEFAULT_AGENT=echo` in `.env`.

Note: most endpoints require `X-Actor-Id` for RBAC enforcement.

## CLI `didacus`

O projeto inclui um CLI em PT-BR para operar tenant, WABAs, agents, mensagens e observabilidade.

Instalação:

```bash
pip install -e packages/wa_cli[dev]
```

Exemplos:

```bash
didacus init
didacus health
didacus waba list
didacus agent set --scope tenant --agent-name echo
didacus msg listen --follow
```

Referência completa: `docs/cli.md`.

7. Send a test webhook payload:

```bash
curl -X POST http://localhost:8000/webhooks/meta \
  -H 'Content-Type: application/json' \
  -d '{"entry": [{"id": "demo_waba", "changes": [{"value": {"metadata": {"phone_number_id": "demo_phone_number"}, "messages": [{"id": "msg1", "from": "5511999999999", "type": "text", "text": {"body": "hello"}}]}, "field": "messages"}]}]}'
```

8. Send an outbound message (requires a valid API key + Meta access token + actor id):

```bash
curl -X POST http://localhost:8000/v1/messages/send \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{"tenant_id": "<TENANT_ID>", "phone_number_id": "<PHONE_NUMBER_ID>", "to_wa_id": "5511999999999", "text": "hello"}'
```

9. Send a multi-type message (free-form, requires an open 24h window):

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "location",
    "location": { "latitude": -23.55052, "longitude": -46.633308, "name": "SP" }
  }'
```

Audio (by `media_id`):

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "audio",
    "audio": { "id": "<MEDIA_ID>", "voice": false }
  }'
```

Contacts (minimal):

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "contacts",
    "contacts": [
      { "name": { "formatted_name": "Barbara", "first_name": "Barbara" }, "phones": [ { "phone": "+5511999999999", "type": "Mobile" } ] }
    ]
  }'
```

Reaction (react to a previously received message):

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "reaction",
    "reaction": { "message_id": "<WAMID_TO_REACT>", "emoji": "😀" }
  }'
```

Interactive location request (user will share a `location` message after tapping "Send location"):

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "interactive",
    "interactive": {
      "type": "location_request_message",
      "body": { "text": "Please send your location" },
      "action": { "name": "send_location" }
    }
  }'
```

Interactive CTA URL:

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "interactive",
    "interactive": {
      "type": "cta_url",
      "header": { "type": "text", "text": "New dates" },
      "body": { "text": "Tap the button below to see available dates." },
      "action": {
        "name": "cta_url",
        "parameters": { "display_text": "See Dates", "url": "https://example.com" }
      },
      "footer": { "text": "Dates subject to change." }
    }
  }'
```

Interactive list:

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "interactive",
    "interactive": {
      "type": "list",
      "body": { "text": "Which option do you prefer?" },
      "action": {
        "button": "Options",
        "sections": [
          {
            "title": "Section",
            "rows": [
              { "id": "opt1", "title": "Option 1" },
              { "id": "opt2", "title": "Option 2" }
            ]
          }
        ]
      }
    }
  }'
```

Interactive reply buttons:

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "interactive",
    "interactive": {
      "type": "button",
      "body": { "text": "Pick one:" },
      "action": {
        "buttons": [
          { "type": "reply", "reply": { "id": "b1", "title": "B1" } },
          { "type": "reply", "reply": { "id": "b2", "title": "B2" } }
        ]
      }
    }
  }'
```

Interactive product carousel (requires catalog setup in your Meta account):

```bash
curl -X POST http://localhost:8000/v1/messages/send_any \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{
    "tenant_id": "<TENANT_ID>",
    "phone_number_id": "<PHONE_NUMBER_ID>",
    "to_wa_id": "5511999999999",
    "type": "interactive",
    "interactive": {
      "type": "carousel",
      "body": { "text": "Featured products" },
      "action": {
        "cards": [
          { "card_index": 0, "type": "product", "action": { "product_retailer_id": "abc123", "catalog_id": "123456789" } },
          { "card_index": 1, "type": "product", "action": { "product_retailer_id": "def456", "catalog_id": "123456789" } }
        ]
      }
    }
  }'
```

10. Upload media (returns a `media_id` you can send in `send_any` for image/document/video/sticker):

```bash
curl -X POST http://localhost:8000/v1/media/upload \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -F "tenant_id=<TENANT_ID>" \
  -F "phone_number_id=<PHONE_NUMBER_ID>" \
  -F "file=@./path/to/image.jpg" \
  -F "mime_type=image/jpeg"
```

11. Mark a message as read:

```bash
curl -X POST http://localhost:8000/v1/messages/mark_read \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{"tenant_id": "<TENANT_ID>", "phone_number_id": "<PHONE_NUMBER_ID>", "message_id": "<WAMID>", "typing_indicator_type": "text"}'
```

12. Internal token health check:

```bash
curl -H 'X-Internal-Token: <INTERNAL_API_TOKEN>' \
  'http://localhost:8000/internal/meta/health'
```

## Features

- Multi-tenant data model and repositories
- Webhook ingestion with signature verification and idempotency
- 24-hour conversation window enforcement
- Agent plugin system with EchoAgent and OpenAIAgent stub
- Minimal flow engine with JSON definitions
- Template lifecycle scaffold (`/v1/templates`)
- Embedded Signup onboarding scaffold (`/v1/onboarding/embedded-signup/*`)
- Internal Meta token health (`/internal/meta/health`)
- Prometheus metrics (`/internal/metrics`)
- RBAC + audit logs + retention purge task
- Dockerized dev environment with PostgreSQL and Redis

## Docs

- `docs/architecture.md`
- `docs/quickstart.md`
- `docs/webhook_events.md`
- `docs/conversation_window.md`
- `docs/templates.md`
- `docs/flows.md`
- `docs/agents.md`
- `docs/onboarding.md`
- `docs/security_governance.md`
- `docs/observability.md`
- `docs/dlq_replay.md`

## Development

Run lint + tests:

```bash
ruff check .
pytest
mypy packages/wa_core packages/wa_runtime apps
```
