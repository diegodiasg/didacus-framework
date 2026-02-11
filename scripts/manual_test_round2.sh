#!/usr/bin/env bash
set -euo pipefail

# Manual test script for:
# - send_any: audio, contacts, reaction, interactive location request
# - media upload
# - DB verification helpers
#
# Requirements:
# - docker compose services up
# - migrations applied
# - Meta assets configured for the tenant (scripts/configure_meta_test.py)
# - an open 24h window for TO_WA_ID (send an inbound message from your phone)
#
# Environment variables:
# - TO_WA_ID (required): recipient wa_id / E.164 digits (e.g. 5511966491157)
# - META_PHONE_NUMBER_ID (required): Meta "phone_number_id" (e.g. 718350048017290)
# - API_BASE (optional): default http://localhost:8000
# - API_KEY (optional): default dev-api-key
# - AUDIO_FILE (optional): path to an audio file to upload and send (e.g. ./voice.ogg)
# - AUDIO_MIME (optional): MIME type for AUDIO_FILE (e.g. audio/ogg, audio/mpeg)

API_BASE="${API_BASE:-http://localhost:8000}"
API_KEY="${API_KEY:-dev-api-key}"

if [[ -z "${TO_WA_ID:-}" ]]; then
  echo "Missing TO_WA_ID. Example: export TO_WA_ID=5511966491157" >&2
  exit 2
fi

if [[ -z "${META_PHONE_NUMBER_ID:-}" ]]; then
  echo "Missing META_PHONE_NUMBER_ID. Example: export META_PHONE_NUMBER_ID=718350048017290" >&2
  exit 2
fi

TENANT_ID="$(
  docker compose exec -T postgres psql -U postgres -d wa_provider -tA -c \
    "SELECT tenant_id FROM phone_numbers WHERE meta_phone_number_id='${META_PHONE_NUMBER_ID}' LIMIT 1;"
)"
if [[ -z "$TENANT_ID" ]]; then
  echo "Could not find tenant for META_PHONE_NUMBER_ID=$META_PHONE_NUMBER_ID." >&2
  echo "Run scripts/configure_meta_test.py first." >&2
  exit 2
fi

PHONE_NUMBER_ID="$(
  docker compose exec -T postgres psql -U postgres -d wa_provider -tA -c \
    "SELECT id FROM phone_numbers WHERE tenant_id='${TENANT_ID}' AND meta_phone_number_id='${META_PHONE_NUMBER_ID}' LIMIT 1;"
)"
if [[ -z "$PHONE_NUMBER_ID" ]]; then
  echo "Could not find internal phone_numbers.id for META_PHONE_NUMBER_ID=$META_PHONE_NUMBER_ID." >&2
  exit 2
fi

ACTOR_ID="$(
  docker compose exec -T postgres psql -U postgres -d wa_provider -tA -c \
    "SELECT id FROM tenant_users WHERE tenant_id='${TENANT_ID}' ORDER BY email LIMIT 1;"
)"
if [[ -z "$ACTOR_ID" ]]; then
  echo "No tenant_users found for tenant_id=$TENANT_ID. Run scripts/dev_seed.py." >&2
  exit 2
fi

export TENANT_ID PHONE_NUMBER_ID TO_WA_ID

echo "Resolved IDs:"
echo "  TENANT_ID=$TENANT_ID"
echo "  ACTOR_ID=$ACTOR_ID"
echo "  PHONE_NUMBER_ID=$PHONE_NUMBER_ID"
echo "  META_PHONE_NUMBER_ID=$META_PHONE_NUMBER_ID"
echo "  TO_WA_ID=$TO_WA_ID"

echo
echo "Check conversation window:"
docker compose exec -T postgres psql -U postgres -d wa_provider -c \
  "SELECT c.id, c.last_inbound_at, c.window_expires_at
   FROM conversations c
   JOIN contacts ct ON ct.id = c.contact_id
   WHERE c.tenant_id='${TENANT_ID}' AND c.phone_number_id='${PHONE_NUMBER_ID}' AND ct.wa_id='${TO_WA_ID}'
   ORDER BY c.last_inbound_at DESC NULLS LAST
   LIMIT 1;"

echo
echo "Health check:"
curl -fsS "$API_BASE/healthz" >/dev/null
echo "  ok"

MEDIA_ID=""
if [[ -n "${AUDIO_FILE:-}" ]]; then
  if [[ ! -f "$AUDIO_FILE" ]]; then
    echo "AUDIO_FILE does not exist: $AUDIO_FILE" >&2
    echo "Either set AUDIO_FILE to a real audio file path, or run:" >&2
    echo "  unset AUDIO_FILE AUDIO_MIME" >&2
    exit 2
  fi

  AUDIO_MIME="${AUDIO_MIME:-}"
  if [[ -z "$AUDIO_MIME" ]]; then
    echo "Missing AUDIO_MIME. Example: export AUDIO_MIME=audio/ogg" >&2
    exit 2
  fi

  echo
  echo "Uploading audio: $AUDIO_FILE ($AUDIO_MIME)"
  UPLOAD_RESP="$(
    curl -fsS -X POST "$API_BASE/v1/media/upload" \
      -H "X-API-Key: $API_KEY" \
      -H "X-Actor-Id: $ACTOR_ID" \
      -F "tenant_id=$TENANT_ID" \
      -F "phone_number_id=$PHONE_NUMBER_ID" \
      -F "file=@${AUDIO_FILE}" \
      -F "mime_type=$AUDIO_MIME"
  )"
  echo "$UPLOAD_RESP" | python -m json.tool
  MEDIA_ID="$(echo "$UPLOAD_RESP" | python -c 'import sys,json; print(json.load(sys.stdin)["media_id"])')"
  echo "  MEDIA_ID=$MEDIA_ID"

  echo
  echo "send_any audio (requires open 24h window):"
  python - <<'PY' | curl -sS -X POST "$API_BASE/v1/messages/send_any" \
    -H 'Content-Type: application/json' \
    -H "X-API-Key: $API_KEY" \
    -H "X-Actor-Id: $ACTOR_ID" \
    --data-binary @- | python -m json.tool
import json, os
print(json.dumps({
  "tenant_id": os.environ["TENANT_ID"],
  "phone_number_id": os.environ["PHONE_NUMBER_ID"],
  "to_wa_id": os.environ["TO_WA_ID"],
  "type": "audio",
  "audio": {"id": os.environ["MEDIA_ID"], "voice": False},
}))
PY
fi

echo
echo "send_any contacts (requires open 24h window):"
python - <<'PY' | curl -sS -X POST "$API_BASE/v1/messages/send_any" \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $API_KEY" \
  -H "X-Actor-Id: $ACTOR_ID" \
  --data-binary @- | python -m json.tool
import json, os
print(json.dumps({
  "tenant_id": os.environ["TENANT_ID"],
  "phone_number_id": os.environ["PHONE_NUMBER_ID"],
  "to_wa_id": os.environ["TO_WA_ID"],
  "type": "contacts",
  "contacts": [
    {"name": {"formatted_name": "Barbara", "first_name": "Barbara"}, "phones": [{"phone": "+5511999999999", "type": "Mobile"}]}
  ]
}))
PY

echo
echo "send_any interactive location request (requires open 24h window):"
python - <<'PY' | curl -sS -X POST "$API_BASE/v1/messages/send_any" \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $API_KEY" \
  -H "X-Actor-Id: $ACTOR_ID" \
  --data-binary @- | python -m json.tool
import json, os
print(json.dumps({
  "tenant_id": os.environ["TENANT_ID"],
  "phone_number_id": os.environ["PHONE_NUMBER_ID"],
  "to_wa_id": os.environ["TO_WA_ID"],
  "type": "interactive",
  "interactive": {
    "type": "location_request_message",
    "body": {"text": "Please send your location"},
    "action": {"name": "send_location"},
  }
}))
PY

echo
echo "Attempting to send a reaction to last inbound message (requires a recent inbound):"
LAST_INBOUND_WAMID="$(
  docker compose exec -T postgres psql -U postgres -d wa_provider -tA -c \
    "SELECT meta_message_id
     FROM messages
     WHERE tenant_id='${TENANT_ID}' AND direction='inbound' AND meta_message_id IS NOT NULL
     ORDER BY created_at DESC
     LIMIT 1;"
)"
if [[ -z "$LAST_INBOUND_WAMID" ]]; then
  echo "  No inbound messages found in DB. Send a message from your phone to open the window."
else
  export LAST_INBOUND_WAMID
  python - <<'PY' | curl -sS -X POST "$API_BASE/v1/messages/send_any" \
    -H 'Content-Type: application/json' \
    -H "X-API-Key: $API_KEY" \
    -H "X-Actor-Id: $ACTOR_ID" \
    --data-binary @- | python -m json.tool
import json, os
print(json.dumps({
  "tenant_id": os.environ["TENANT_ID"],
  "phone_number_id": os.environ["PHONE_NUMBER_ID"],
  "to_wa_id": os.environ["TO_WA_ID"],
  "type": "reaction",
  "reaction": {"message_id": os.environ["LAST_INBOUND_WAMID"], "emoji": "😀"},
}))
PY
fi

echo
echo "DB verification (last 10 messages):"
docker compose exec -T postgres psql -U postgres -d wa_provider -c \
  "SELECT created_at, direction, type, meta_message_id
   FROM messages
   WHERE tenant_id='${TENANT_ID}'
   ORDER BY created_at DESC
   LIMIT 10;"
