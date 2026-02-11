# Flows

Flows are stored as JSON definitions in `flow_definitions` and tracked via `flow_runs`.

Flow endpoints require `X-API-Key` and `X-Actor-Id` headers (operator/admin).

- `GET /v1/flows?tenant_id=...`
- `POST /v1/flows/{flow_id}/start`

## Example Definition

```json
{
  "version": 1,
  "start": "node1",
  "nodes": {
    "node1": {"type": "send_message", "text": "Welcome!"},
    "node2": {"type": "wait_for_reply"},
    "node3": {"type": "set_attribute", "key": "replied", "value": true}
  },
  "edges": [
    {"from": "node1", "to": "node2"},
    {"from": "node2", "to": "node3"}
  ]
}
```

## Supported Node Types
- `send_message`: send text to the user.
- `wait_for_reply`: pauses until next inbound message.
- `set_attribute`: stores state on the run.
- `call_agent`: placeholder for agent invocation.

## Routing
The engine uses:
- `node.next` when present.
- Otherwise, the first matching `edges` entry (`from` == current node).

The engine is intentionally minimal and can be extended with more node types.
