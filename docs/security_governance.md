# Security & Governance (Scaffold)

## Token rotation strategy

- Store tokens per tenant in `meta_credentials`.
- On rotation:
  - insert new token as active
  - mark old token inactive
  - run health check to validate
- Track:
  - `token_status` (`valid`, `invalid`, `error`, `unknown`)
  - `last_validated_at`
  - `token_expires_at` (if available via `/debug_token`)

## Health checks

- Internal endpoint: `GET /internal/meta/health`
- Periodic Celery task: `meta_health_check`
- Optional webhook alert (`ALERT_WEBHOOK_URL`) if failures detected.

## Tenant guard & RBAC

- Per-request tenant check using `tenant_id` + API key.
- Optional `X-Actor-Id` header to link actions to a `tenant_users` record.
- Roles: `viewer`, `operator`, `admin`.
- Endpoints that mutate state require `X-Actor-Id` and role checks:
  - `viewer`: read-only
  - `operator`: messaging + templates + flows
  - `admin`: onboarding + tenant user management

### Tenant users API

- `GET /v1/tenant-users?tenant_id=...`
- `POST /v1/tenant-users`
- `GET /v1/tenant-users/{user_id}?tenant_id=...`
- `PATCH /v1/tenant-users/{user_id}?tenant_id=...`
- `DELETE /v1/tenant-users/{user_id}?tenant_id=...`

## Audit log

Track who did what, when, on which number/template:
- `audit_logs` table with actor/action/resource metadata.
- Internal endpoint: `GET /internal/audit?tenant_id=...`
- Recorded actions:
  - `message.send`
  - `message.send_template`
  - `template.create`
  - `template.update`
  - `template.delete`
  - `tenant_user.create`
  - `tenant_user.update`
  - `tenant_user.delete`
  - `onboarding.start`
  - `onboarding.callback`
  - `onboarding.sync_assets`
  - `flow.start`

Additional fields:
- `ip_address`, `user_agent`, `payload_hash`, `correlation_id`

Note: payloads are hashed (SHA-256) before being stored in audit logs.

## Credential encryption at rest

For any non-local environment, encrypt Meta access tokens in Postgres.

Env options:
- Single key:
  - `CREDENTIALS_ENC_KEY=<fernet-key>`
  - `CREDENTIALS_ENC_PRIMARY_KEY_ID=default` (optional)
- Rotation keyring:
  - `CREDENTIALS_ENC_KEYS=key-2026-01:<fernet-key>,key-2025-12:<fernet-key>`
  - `CREDENTIALS_ENC_PRIMARY_KEY_ID=key-2026-01`

Generate a Fernet key:
```bash
python -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())'
```

Encrypt existing plaintext rows:
```bash
docker compose exec api python scripts/encrypt_existing_tokens.py
```

## Data retention

Retention is enforced by a periodic worker task:
- `retention_purge` runs daily via Celery beat.
- Defaults:
  - `DATA_RETENTION_DAYS=90` for `messages`, `message_status_events`, `webhook_events`
  - `AUDIT_RETENTION_DAYS=365` for `audit_logs`

Manual run:
- `python scripts/retention_purge.py`

## Export (masked)

Export audit logs and messages for a tenant, with masking (no raw webhook payloads, no credentials):
```bash
docker compose exec api python scripts/export_tenant_data.py --tenant-id <TENANT_ID>
```
