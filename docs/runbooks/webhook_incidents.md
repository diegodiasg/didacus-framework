# Runbook: Webhook Incidents (Duplicatas, DLQ, Replay, Assinatura)

Objetivo: diagnosticar e recuperar falhas de processamento de webhook sem duplicar side effects.

## Sintomas Comuns
- Conversas nao abrem janela 24h (envio free-form retorna 409).
- Backlog de webhooks (worker atrasado).
- Eventos em DLQ (erro repetido).
- Webhook verification falhando na Meta (403 no GET).
- Assinatura invalida (401 no POST).

## Checagens Rapidas
1. Saude do API:
```bash
curl -sS http://localhost:8000/healthz
```
2. Worker ativo e consumindo fila:
- conferir `docker compose ps` e logs do worker.
3. Assinatura:
- se `META_APP_SECRET` estiver configurado, o framework valida `X-Hub-Signature-256`.
- se estiver faltando/errado, o POST retorna 401.
4. Token:
```bash
curl -sS -H "X-Internal-Token: $INTERNAL_API_TOKEN" \
  "http://localhost:8000/internal/meta/health?tenant_id=<TENANT_ID>"
```

## Duplicatas (Idempotencia)
- Webhooks sao "at least once".
- O framework dedupa em `webhook_events.idempotency_key`.
- Se voce reenviar o mesmo payload, o endpoint retorna 200 e nao duplica mensagens.

## DLQ (Dead Letter Queue)
O worker tenta processar `process_webhook_event_dlq` ate 5 vezes.
Ao exceder:
- `webhook_events.processing_error` recebe prefixo `DLQ:`
- `webhook_events.dlq_at` e preenchido
- `webhook_events.retry_count` registra tentativas

### Listar DLQ (operacao primaria)
```bash
curl -sS -H "X-Internal-Token: $INTERNAL_API_TOKEN" \
  "http://localhost:8000/internal/dlq?tenant_id=<TENANT_ID>&limit=50"
```

### Replay (operacao primaria)
```bash
curl -sS -X POST -H "X-Internal-Token: $INTERNAL_API_TOKEN" \
  "http://localhost:8000/internal/dlq/<EVENT_ID>/replay"
```
O replay limpa `processed_at/processing_error/dlq_at` e reenfileira.

## Replay via Script (fallback/dev)
- Replay de 1 evento:
```bash
docker compose exec api python scripts/replay_webhook_event.py <EVENT_ID>
```
- Re-enfileirar N eventos DLQ:
```bash
docker compose exec api python scripts/dlq_replay.py 10
```

## Webhook Verification (GET /webhooks/meta)
- Confirmar `WEBHOOK_VERIFY_TOKEN` igual ao configurado na Meta.
- O endpoint precisa responder `hub.challenge`.

