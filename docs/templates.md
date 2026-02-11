# Templates

Template messages are required outside the 24h window.

## API

All endpoints require `X-API-Key` and `X-Actor-Id` headers (RBAC).

- `GET /v1/templates?tenant_id=...&status=...`
- `GET /v1/templates/{template_id}?tenant_id=...`
- `POST /v1/templates`
- `PATCH /v1/templates/{template_id}?tenant_id=...`
- `DELETE /v1/templates/{template_id}?tenant_id=...`
- `GET /v1/templates/sync?tenant_id=...&meta_waba_id=...`

The create endpoint stores the template in the database with `status=pending` by default.
If `sync_meta=true`, it will attempt to create the template in Meta and persist the
returned `id`/`status` (requires `meta_waba_id` and a tenant token).

The sync endpoint fetches templates from Meta and upserts them locally.

Example payload used by `POST /v1/templates`:

```json
{
  "tenant_id": "<TENANT_ID>",
  "name": "hello_world",
  "language": "en_US",
  "category": "MARKETING",
  "components": [],
  "meta_waba_id": "<WABA_ID>",
  "sync_meta": false
}
```

Example payload used by `/v1/messages/send_template`:

```json
{
  "tenant_id": "<TENANT_ID>",
  "phone_number_id": "<PHONE_NUMBER_ID>",
  "to_wa_id": "5511999999999",
  "template_name": "hello_world",
  "language_code": "en_US",
  "components": []
}
```

The runtime stores templates in the `templates` table, including category and components JSON.
