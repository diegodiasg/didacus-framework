# Quickstart

## Requirements
- Docker + Docker Compose

## Steps
1. Copy `.env.example` to `.env` and update values.
2. Start services:

```bash
docker compose up --build
```

3. Run migrations:

```bash
docker compose exec api alembic -c /app/packages/wa_runtime/wa_runtime/db/migrations/alembic.ini upgrade head
```

4. Seed sample data:

```bash
docker compose exec api python scripts/dev_seed.py
```

The seed script prints a `tenant_id` and an admin `actor_id` for RBAC-protected calls.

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

6.1 (Optional) Install CLI:

```bash
pip install -e packages/wa_cli[dev]
didacus init
didacus health
```

7. Verify health:

```bash
curl http://localhost:8000/healthz
```

8. Test webhook:

```bash
curl -X POST http://localhost:8000/webhooks/meta \
  -H 'Content-Type: application/json' \
  -d '{"entry": [{"id": "demo_waba", "changes": [{"value": {"metadata": {"phone_number_id": "demo_phone_number"}, "messages": [{"id": "msg1", "from": "5511999999999", "type": "text", "text": {"body": "hello"}}]}, "field": "messages"}]}]}'
```

9. Send an outbound template (works outside the 24h window):

```bash
curl -X POST http://localhost:8000/v1/messages/send_template \
  -H 'Content-Type: application/json' \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -d '{"tenant_id": "<TENANT_ID>", "phone_number_id": "<PHONE_NUMBER_ID>", "to_wa_id": "5511999999999", "template_name": "hello_world", "language_code": "en_US"}'
```

10. Upload media (for image/document/video/sticker by `id`):

```bash
curl -X POST http://localhost:8000/v1/media/upload \
  -H 'X-API-Key: dev-api-key' \
  -H 'X-Actor-Id: <ACTOR_ID>' \
  -F "tenant_id=<TENANT_ID>" \
  -F "phone_number_id=<PHONE_NUMBER_ID>" \
  -F "file=@./path/to/image.jpg" \
  -F "mime_type=image/jpeg"
```

11. Send `send_any` (free-form, requires an open 24h window):

Audio:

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

Contacts:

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

Reaction:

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

Interactive location request:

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

More interactive message examples (CTA URL, list, reply buttons, product carousel) and typing indicator:

```bash
export META_PHONE_NUMBER_ID="<META_PHONE_NUMBER_ID>"
export TO_WA_ID="5511999999999"
./scripts/manual_test_round3_interactive.sh
```

12. Internal token health check:

```bash
curl -H 'X-Internal-Token: <INTERNAL_API_TOKEN>' \
  'http://localhost:8000/internal/meta/health'
```

13. Prometheus metrics:

```bash
curl -H 'X-Internal-Token: <INTERNAL_API_TOKEN>' \
  'http://localhost:8000/internal/metrics'
```

Note: docker-compose runs Celery beat in the worker container. If running without Docker, start beat manually:

```bash
celery -A apps.worker.worker:celery_app beat
```

## Novos endpoints operacionais (v1)

- `GET /v1/wabas?tenant_id=...`
- `POST /v1/wabas/bind`
- `GET /v1/agents/available?tenant_id=...`
- `GET /v1/agents/config?tenant_id=...&phone_number_id=...`
- `PUT /v1/agents/config`
- `GET /v1/messages/events?...`
- `GET /v1/flows?tenant_id=...`
