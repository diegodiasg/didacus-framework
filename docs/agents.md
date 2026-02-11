# Agents

Agents implement the `BaseAgent` interface and return `AgentResult` actions.

Included agents:
- `EchoAgent`: replies with a short echo of the incoming text.
- `OpenAIAgentStub`: placeholder implementation, disabled unless `OPENAI_API_KEY` is set.

Agent dispatch can be configured by policy:
- tenant default (`scope=tenant`)
- phone-level override (`scope=phone`)
- fallback to `DEFAULT_AGENT` environment variable.

Public endpoints:
- `GET /v1/agents/available?tenant_id=...`
- `GET /v1/agents/config?tenant_id=...&phone_number_id=...`
- `PUT /v1/agents/config`

CLI examples:
```bash
didacus agent available
didacus agent set --scope tenant --agent-name echo
didacus agent show
didacus agent disable --scope tenant
```

Example extension:
- Create a new class in `packages/wa_runtime/wa_runtime/agents/` and add it to the registry in `services/agent_dispatch.py`.
