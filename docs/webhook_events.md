# Webhook Events

## Topics
- `messages`: inbound messages and delivery status updates.
- `message_templates` (scaffold): template status updates.

## Payload Example (Inbound Message)

```json
{
  "entry": [
    {
      "id": "WABA_ID",
      "changes": [
        {
          "field": "messages",
          "value": {
            "metadata": {
              "phone_number_id": "PHONE_NUMBER_ID",
              "display_phone_number": "+15551234567"
            },
            "contacts": [
              {"wa_id": "5511999999999"}
            ],
            "messages": [
              {
                "id": "wamid.HBgLM...",
                "from": "5511999999999",
                "timestamp": "1700000000",
                "type": "text",
                "text": {"body": "hello"}
              }
            ]
          }
        }
      ]
    }
  ]
}
```

## Payload Examples (Inbound Message Types)

Audio (voice):

```json
{
  "entry": [
    {
      "changes": [
        {
          "field": "messages",
          "value": {
            "metadata": { "phone_number_id": "PHONE_NUMBER_ID" },
            "messages": [
              {
                "id": "wamid.HBgLM...",
                "from": "5511999999999",
                "timestamp": "1700000000",
                "type": "audio",
                "audio": { "id": "MEDIA_ID", "voice": true }
              }
            ]
          }
        }
      ]
    }
  ]
}
```

Contacts:

```json
{
  "entry": [
    {
      "changes": [
        {
          "field": "messages",
          "value": {
            "metadata": { "phone_number_id": "PHONE_NUMBER_ID" },
            "messages": [
              {
                "id": "wamid.HBgLM...",
                "from": "5511999999999",
                "timestamp": "1700000000",
                "type": "contacts",
                "contacts": [
                  { "name": { "formatted_name": "Barbara" }, "phones": [ { "phone": "+5511999999999" } ] }
                ]
              }
            ]
          }
        }
      ]
    }
  ]
}
```

Reaction:

```json
{
  "entry": [
    {
      "changes": [
        {
          "field": "messages",
          "value": {
            "metadata": { "phone_number_id": "PHONE_NUMBER_ID" },
            "messages": [
              {
                "id": "wamid.HBgLM...",
                "from": "5511999999999",
                "timestamp": "1700000000",
                "type": "reaction",
                "reaction": { "message_id": "wamid.TARGET", "emoji": "😀" }
              }
            ]
          }
        }
      ]
    }
  ]
}
```

Interactive reply (button):

```json
{
  "entry": [
    {
      "changes": [
        {
          "field": "messages",
          "value": {
            "metadata": { "phone_number_id": "PHONE_NUMBER_ID" },
            "messages": [
              {
                "id": "wamid.HBgLM...",
                "from": "5511999999999",
                "timestamp": "1700000000",
                "type": "interactive",
                "interactive": {
                  "type": "button_reply",
                  "button_reply": { "id": "change-button", "title": "Change" }
                }
              }
            ]
          }
        }
      ]
    }
  ]
}
```

Interactive reply (list):

```json
{
  "entry": [
    {
      "changes": [
        {
          "field": "messages",
          "value": {
            "metadata": { "phone_number_id": "PHONE_NUMBER_ID" },
            "messages": [
              {
                "id": "wamid.HBgLM...",
                "from": "5511999999999",
                "timestamp": "1700000000",
                "type": "interactive",
                "interactive": {
                  "type": "list_reply",
                  "list_reply": {
                    "id": "priority_express",
                    "title": "Priority Mail Express",
                    "description": "Next Day to 2 Days"
                  }
                }
              }
            ]
          }
        }
      ]
    }
  ]
}
```

## Payload Example (Status)

```json
{
  "entry": [
    {
      "id": "WABA_ID",
      "changes": [
        {
          "field": "messages",
          "value": {
            "metadata": {"phone_number_id": "PHONE_NUMBER_ID"},
            "statuses": [
              {
                "id": "wamid.HBgLM...",
                "status": "delivered",
                "timestamp": "1700000001",
                "recipient_id": "5511999999999"
              }
            ]
          }
        }
      ]
    }
  ]
}
```

## Payload Example (Template Status Update — scaffold)

```json
{
  "entry": [
    {
      "id": "WABA_ID",
      "changes": [
        {
          "field": "message_templates",
          "value": {
            "message_templates": [
              {
                "id": "template_id",
                "name": "hello_world",
                "language": "en_US",
                "status": "APPROVED",
                "category": "MARKETING",
                "components": []
              }
            ]
          }
        }
      ]
    }
  ]
}
```
