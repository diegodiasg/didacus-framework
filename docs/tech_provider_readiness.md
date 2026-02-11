# Tech Provider Readiness (M6)

Este documento e um checklist pratico para preparar o framework (e a sua operacao) para:
- App Review (Meta)
- Business Verification
- Permissoes e acessos avancados para WhatsApp Business Platform (Cloud API)
- Webhooks e demo repetivel de review

O objetivo e que um terceiro consiga executar um "review demo" sem SQL manual e sem segredos no repo.

## Checklist Meta (Conta + App)
- Business Verification concluida na Business Manager da sua organizacao.
- App configurado com o produto WhatsApp.
- Permissoes solicitadas (advanced access quando aplicavel):
  - `whatsapp_business_messaging`
  - `whatsapp_business_management`
- System User e token operacional (recomendado para operacao):
  - Documentar e operar rotacao (ver `docs/runbooks/token_rotation.md`).
- App Review:
  - Preparar screencast e roteiro com o fluxo real de mensagem.
  - Garantir que os endpoints de webhook estejam acessiveis publicamente (ngrok, infra).

## Checklist Webhook (Entrega + Seguranca)
- `WEBHOOK_VERIFY_TOKEN` configurado.
- Se for validar assinatura:
  - `META_APP_SECRET` configurado.
  - Confirmar que a Meta esta enviando o header `X-Hub-Signature-256`.
- Endpoint de verificacao (Meta):
  - `GET /webhooks/meta` precisa responder o `hub.challenge`.
- Endpoint de ingestao:
  - `POST /webhooks/meta` armazena em `webhook_events` e enfileira processamento.
- Confirmar dedupe:
  - enviar o mesmo payload duas vezes nao pode duplicar side effects (mensagens/contatos).

## Endpoints Relevantes do Framework
- Publico:
  - `GET /healthz`
  - `POST /webhooks/meta` e `GET /webhooks/meta`
  - `POST /v1/messages/send_template`
  - `POST /v1/messages/send_any`
  - `POST /v1/media/upload`
  - `GET /v1/assets/status?tenant_id=...&meta_waba_id=...`
- Interno (requer `X-Internal-Token`):
  - `GET /internal/meta/health`
  - `GET /internal/metrics`
  - `GET /internal/dlq`
  - `POST /internal/dlq/{event_id}/replay`

## Roteiro "Review Demo" (Passo a Passo)
1. Subir o stack:
```bash
docker compose up --build
docker compose exec api alembic -c /app/packages/wa_runtime/wa_runtime/db/migrations/alembic.ini upgrade head
```
2. Criar um tenant de teste:
```bash
docker compose exec api python scripts/dev_seed.py
```
3. Configurar assets reais (WABA/Phone/Token) no tenant:
```bash
docker compose exec api python scripts/configure_meta_test.py \
  --tenant-id <TENANT_ID> \
  --meta-waba-id <META_WABA_ID> \
  --meta-phone-number-id <META_PHONE_NUMBER_ID> \
  --display-phone-number <E164_DISPLAY>
```
4. Expor o webhook com ngrok:
```bash
ngrok http 8000
```
5. Configurar Webhook URL na Meta para apontar para:
- `<NGROK_URL>/webhooks/meta`
6. Validar recebimento:
- Enviar mensagem do seu WhatsApp para o numero business.
- Confirmar:
  - `webhook_events` recebeu e foi processado (`processed_at` preenchido).
  - `conversations.window_expires_at` foi atualizado.
7. Demonstrar outbound:
- Fora da janela: `send_template` funciona.
- Dentro da janela: `send_any` funciona.
8. Demonstrar operacao:
- `GET /internal/meta/health` (status do token).
- `GET /v1/assets/status` (assets por tenant/WABA).
- `GET /internal/metrics` (Prometheus).
- DLQ/replay (ver `docs/runbooks/webhook_incidents.md`).

## Notas de Seguranca
- Nao colocar tokens em logs.
- Para ambientes nao-locais, habilitar criptografia em repouso:
  - `CREDENTIALS_ENC_KEY` (ou keyring com `CREDENTIALS_ENC_KEYS`).
  - Rodar `python scripts/encrypt_existing_tokens.py`.

