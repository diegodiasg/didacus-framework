# Runbook: Token Rotation

Objetivo: rotacionar tokens Meta com o menor risco possivel, com validacao e rollback.

## Premissas
- Tokens ficam no banco em `meta_credentials` por tenant.
- O framework expõe health-check interno:
  - `GET /internal/meta/health` (requer `X-Internal-Token`)
- O worker executa health periodico:
  - task `meta_health_check` via Celery beat
- Se configurado, alertas sao enviados:
  - `ALERT_WEBHOOK_URL`

## Preparacao
- Garantir `INTERNAL_API_TOKEN` configurado.
- Se for usar expiracao via debug token:
  - configurar `META_APP_ID` e `META_APP_SECRET`
- Se ambiente nao-local:
  - configurar criptografia em repouso (`CREDENTIALS_ENC_*`)
  - rodar `python scripts/encrypt_existing_tokens.py`

## Passo a Passo (Rotacao)
1. Obter novo access token Meta (fora do framework).
2. Subir o token para o tenant:
- Via Embedded Signup callback (quando aplicavel), ou:
```bash
docker compose exec api python scripts/configure_meta_test.py \
  --tenant-id <TENANT_ID> \
  --meta-waba-id <META_WABA_ID> \
  --meta-phone-number-id <META_PHONE_NUMBER_ID> \
  --access-token "<NEW_TOKEN>"
```
3. Validar imediatamente:
```bash
curl -sS -H "X-Internal-Token: $INTERNAL_API_TOKEN" \
  "http://localhost:8000/internal/meta/health?tenant_id=<TENANT_ID>"
```
4. Se `status != valid`:
- Reverter para o token anterior (repetir o passo 2 com o token antigo).
- Verificar logs (sem tokens) e permissões/escopos no app Meta.

## Rollback
- Use o token anterior para sobrescrever o ativo (o repo marca o anterior como inativo e cria/ativa o novo).
- Re-rodar health-check.

## Sinais de Alerta
- `token_status=invalid` ou `token_status=error` em `/internal/meta/health`.
- Aumento em `meta_api_errors_total`.
- Erros 401/403 em envios (mensagens, media upload, templates sync).

