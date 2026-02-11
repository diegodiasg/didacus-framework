#!/usr/bin/env bash
set -euo pipefail

# Manual test script for interactive messages + typing indicator.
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
#
# Optional (product carousel):
# - CATALOG_ID (required for product carousel)
# - PRODUCT_RETAILER_IDS (required for product carousel): comma-separated ids (min 2)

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
echo "Check conversation window (must be open for send_any):"
docker compose exec -T postgres psql -U postgres -d wa_provider -c \
  "SELECT c.id, c.last_inbound_at, c.window_expires_at
   FROM conversations c
   JOIN contacts ct ON ct.id = c.contact_id
   WHERE c.tenant_id='${TENANT_ID}' AND c.phone_number_id='${PHONE_NUMBER_ID}' AND ct.wa_id='${TO_WA_ID}'
   ORDER BY c.last_inbound_at DESC NULLS LAST
   LIMIT 1;"

echo
echo "CTA URL:"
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
    "type": "cta_url",
    "header": {"type": "text", "text": "New dates"},
    "body": {"text": "Tap the button below to see available dates."},
    "action": {"name": "cta_url", "parameters": {"display_text": "See Dates", "url": "https://example.com"}},
    "footer": {"text": "Dates subject to change."},
  }
}))
PY

echo
echo "List:"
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
    "type": "list",
    "header": {"type": "text", "text": "Choose Shipping Option"},
    "body": {"text": "Which shipping option do you prefer?"},
    "footer": {"text": "Lucky Shrub"},
    "action": {
      "button": "Shipping Options",
      "sections": [
        {
          "title": "I want it ASAP!",
          "rows": [
            {"id": "priority_express", "title": "Priority Mail Express", "description": "Next Day to 2 Days"},
            {"id": "priority_mail", "title": "Priority Mail", "description": "1-3 Days"},
          ],
        },
        {
          "title": "I can wait a bit",
          "rows": [
            {"id": "ground", "title": "Ground", "description": "2-5 Days"},
            {"id": "slow", "title": "Slow", "description": "2-8 Days"},
          ],
        },
      ],
    },
  },
}))
PY

echo
echo "Reply buttons:"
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
    "type": "button",
    "body": {"text": "Use the buttons if you need to reschedule."},
    "action": {
      "buttons": [
        {"type": "reply", "reply": {"id": "change-button", "title": "Change"}},
        {"type": "reply", "reply": {"id": "cancel-button", "title": "Cancel"}},
      ],
    },
  },
}))
PY

echo
echo "Location request:"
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
    "body": {"text": "Please share your location"},
    "action": {"name": "send_location"},
  },
}))
PY

echo
echo "Product carousel (optional):"
if [[ -z "${CATALOG_ID:-}" || -z "${PRODUCT_RETAILER_IDS:-}" ]]; then
  echo "  Skipping (set CATALOG_ID and PRODUCT_RETAILER_IDS to enable)."
else
  export CATALOG_ID PRODUCT_RETAILER_IDS
  python - <<'PY' | curl -sS -X POST "$API_BASE/v1/messages/send_any" \
    -H 'Content-Type: application/json' \
    -H "X-API-Key: $API_KEY" \
    -H "X-Actor-Id: $ACTOR_ID" \
    --data-binary @- | python -m json.tool
import json, os
ids = [p.strip() for p in os.environ["PRODUCT_RETAILER_IDS"].split(",") if p.strip()]
if len(ids) < 2:
  raise SystemExit("Need at least 2 PRODUCT_RETAILER_IDS")
cards = []
for i, pid in enumerate(ids[:10]):
  cards.append({
    "card_index": i,
    "type": "product",
    "action": {"product_retailer_id": pid, "catalog_id": os.environ["CATALOG_ID"]},
  })
print(json.dumps({
  "tenant_id": os.environ["TENANT_ID"],
  "phone_number_id": os.environ["PHONE_NUMBER_ID"],
  "to_wa_id": os.environ["TO_WA_ID"],
  "type": "interactive",
  "interactive": {"type": "carousel", "body": {"text": "Featured products"}, "action": {"cards": cards}},
}))
PY
fi

echo
echo "Typing indicator (uses last inbound message):"
LAST_INBOUND_WAMID="$(
  docker compose exec -T postgres psql -U postgres -d wa_provider -tA -c \
    "SELECT meta_message_id
     FROM messages
     WHERE tenant_id='${TENANT_ID}' AND direction='inbound' AND meta_message_id IS NOT NULL
     ORDER BY created_at DESC
     LIMIT 1;"
)"
if [[ -z "$LAST_INBOUND_WAMID" ]]; then
  echo "  No inbound messages found in DB. Send a message from your phone first."
else
  export LAST_INBOUND_WAMID
  python - <<'PY' | curl -sS -X POST "$API_BASE/v1/messages/mark_read" \
    -H 'Content-Type: application/json' \
    -H "X-API-Key: $API_KEY" \
    -H "X-Actor-Id: $ACTOR_ID" \
    --data-binary @- | python -m json.tool
import json, os
print(json.dumps({
  "tenant_id": os.environ["TENANT_ID"],
  "phone_number_id": os.environ["PHONE_NUMBER_ID"],
  "message_id": os.environ["LAST_INBOUND_WAMID"],
  "typing_indicator_type": "text",
}))
PY
fi
