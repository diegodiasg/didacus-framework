# Embedded Signup (Scaffold)

## Endpoints

- `POST /v1/onboarding/embedded-signup/start`
- `POST /v1/onboarding/embedded-signup/callback`
- `POST /v1/onboarding/embedded-signup/sync-assets`

All endpoints require `X-API-Key` and `X-Actor-Id` headers (admin role).

Related WABA management endpoints:
- `GET /v1/wabas?tenant_id=...`
- `POST /v1/wabas/bind` (manual bind of WABA + phone + optional token)

## Start

Request:

```json
{
  "tenant_id": "<TENANT_ID>",
  "redirect_uri": "<REDIRECT_URI>",
  "config_id": "<CONFIG_ID>",
  "scopes": ["whatsapp_business_management", "whatsapp_business_messaging"]
}
```

Response:

```json
{
  "state": "<STATE_TOKEN>",
  "authorization_url": "https://www.facebook.com/v19.0/dialog/oauth?...",
  "missing": [],
  "params": {"client_id": "...", "redirect_uri": "...", "state": "..."}
}
```

## Callback

Request:

```json
{
  "tenant_id": "<TENANT_ID>",
  "state": "<STATE_TOKEN>",
  "code": "<AUTH_CODE>",
  "waba_id": "<WABA_ID>",
  "phone_numbers": [{"id": "<PHONE_ID>", "display_phone_number": "+5511999999999"}],
  "raw_payload": {}
}
```

The callback stores the payload and upserts WABA/phone numbers when provided.
If `code` is present and OAuth env vars are set, it exchanges the code and stores the token.

## Sync Assets

Request:

```json
{
  "tenant_id": "<TENANT_ID>",
  "meta_waba_id": "<WABA_ID>",
  "sync_templates": false
}
```

The sync endpoint fetches phone numbers from Meta and upserts them locally.
Token must be stored for the tenant.

If `sync_templates=true`, it also lists templates from Meta and upserts them.

Useful status endpoint:
- `GET /v1/assets/status?tenant_id=...&meta_waba_id=...`

CLI equivalents:
- `didacus onboarding start ...`
- `didacus onboarding callback ...`
- `didacus onboarding sync --meta-waba-id ...`
- `didacus waba bind --meta-waba-id ... --meta-phone-number-id ...`
