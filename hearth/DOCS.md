# Hearth — Home Assistant OS Add-on

Hearth runs directly inside Home Assistant OS with **Ingress sidebar integration**, automatic **Supervisor authentication** (no Long-Lived Access Token required), and an optional **Streamable HTTP MCP server** at `/mcp`.

## Installation as a HAOS Local Add-on

1. Copy the entire `hearth-ha/` folder onto your HAOS host as `/addons/hearth` (using the **Samba Share** add-on, **SSH & Web Terminal**, or `scp`):
   ```bash
   scp -r hearth-ha/ root@homeassistant.local:/addons/hearth
   ```
2. In Home Assistant, go to **Settings → Add-ons → Add-on Store**.
3. Click the **⋮** menu (top right) → **Check for updates** (or refresh).
4. Scroll to **Local add-ons** and select **Hearth — Visual Automation Studio**.
5. Click **Install**, enable **Show in sidebar**, and click **Start**.
6. Click **Open Web UI** (or **Hearth** in the sidebar) — Hearth automatically connects via `http://supervisor/core` and `ws://supervisor/core/websocket` using `SUPERVISOR_TOKEN`.

## Add-on Configuration Options

| Option | Default | Description |
| :--- | :--- | :--- |
| `enable_mcp` | `true` | Exposes Hearth's MCP server at `http://homeassistant.local:8124/mcp`. |
| `mcp_bearer_token` | `""` | Optional Bearer token required in `Authorization: Bearer <token>` header for `/mcp`. Recommended if port `8124` is reachable beyond localhost. |
| `llm_provider` | `local` | `local` uses Hearth's built-in entity-aware parser (no API key). Switch to `openai_compatible` to use OpenAI or a local Ollama server. |
| `llm_base_url` | `https://api.openai.com/v1` | Base URL for OpenAI-compatible or Ollama (`/v1`) API. |
| `llm_api_key` | `""` | API key for the configured LLM provider. |
| `llm_model` | `gpt-4o-mini` | Model identifier (e.g., `gpt-4o-mini`, `llama3.1`). |

## Connecting an MCP Client to Hearth + HAOS

You can connect your AI client to **both** Home Assistant's built-in MCP server (for general device control) and Hearth's MCP server (for anomaly radar, registry hygiene audits, natural-language YAML compilation, safe dry-runs, and automation deployment):

```json
{
  "mcpServers": {
    "home-assistant": {
      "serverUrl": "http://homeassistant.local:8123/mcp_server/sse",
      "headers": {
        "Authorization": "Bearer YOUR_HA_LONG_LIVED_ACCESS_TOKEN"
      }
    },
    "hearth-studio": {
      "serverUrl": "http://homeassistant.local:8124/mcp",
      "headers": {
        "Authorization": "Bearer YOUR_HEARTH_MCP_TOKEN"
      }
    }
  }
}
```

### Tools Exposed by Hearth MCP (`/mcp`)
- `hearth_get_anomalies` — Real-time anomaly radar (Solis/EV load balance, Vitodens thermal loss, X-Sense alarms, P304M overloads, batteries).
- `hearth_cleanup_audit` — Full Tapo/Matter duplicate, unassigned device, and naming audit.
- `hearth_list_rules` — List all Studio automations and blueprints.
- `hearth_compile_rule` — Compile plain English to structured rule + valid Home Assistant `automations.yaml`.
- `hearth_dry_run_rule` — Evaluate triggers/conditions against live states without firing services.
- `hearth_deploy_rule` — Push rule directly to HA and call `automation.reload`.
- `hearth_call_service` — Execute a Home Assistant service call.
