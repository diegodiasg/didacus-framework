# CLI `didacus`

CLI em PT-BR para operar o framework local/remoto por perfil.

## Instalação

No ambiente virtual do projeto:

```bash
pip install -e packages/wa_cli[dev]
```

Comando disponível:

```bash
didacus --help
```

## Conceitos

- Perfil salvo em `~/.didacus/config.toml` (permissão `0600`)
- Precedência de contexto:
  - flags
  - variáveis `DIDACUS_*`
  - perfil ativo

Variáveis suportadas:

- `DIDACUS_PROFILE`
- `DIDACUS_BASE_URL`
- `DIDACUS_TENANT_ID`
- `DIDACUS_API_KEY`
- `DIDACUS_ACTOR_ID`
- `DIDACUS_INTERNAL_TOKEN`
- `DIDACUS_CONFIG_PATH` (override do caminho de config)

## Primeiros passos

```bash
didacus init
didacus health
didacus waba list
```

## Comandos principais

### Perfis

```bash
didacus profile list
didacus profile show
didacus profile set default --base-url http://localhost:8000 --make-active
```

### WABAs e onboarding

```bash
didacus waba bind --meta-waba-id <WABA_ID> --meta-phone-number-id <PHONE_ID>
didacus onboarding start --scope whatsapp_business_management --scope whatsapp_business_messaging
didacus onboarding sync --meta-waba-id <WABA_ID> --sync-templates
didacus assets status --meta-waba-id <WABA_ID>
```

### Agents

```bash
didacus agent available
didacus agent set --scope tenant --agent-name echo
didacus agent show
didacus agent disable --scope tenant
```

### Mensageria

```bash
didacus msg send-text --phone-number-id <PHONE_UUID> --to-wa-id 5511999999999 --text "oi"
didacus msg send-template --phone-number-id <PHONE_UUID> --to-wa-id 5511999999999 --template-name hello_world
didacus msg send-any --phone-number-id <PHONE_UUID> --to-wa-id 5511999999999 --payload-file ./payload.json
```

### Escuta (tail)

```bash
didacus msg listen --follow --interval 2
didacus msg listen --type reaction --direction inbound
didacus msg listen --raw
```

Por padrão, a saída mascara identificadores sensíveis (`wa_id_last4` + hash).

### Interno (DLQ/Audit)

```bash
didacus dlq list
didacus dlq replay --event-id <EVENT_ID>
didacus audit list --tenant-id <TENANT_ID>
```

### Atalhos locais

```bash
didacus local up --detach
didacus local migrate
didacus local seed
didacus local configure-meta --tenant-id <TENANT_ID> --meta-waba-id <WABA_ID> --meta-phone-number-id <PHONE_ID>
```

