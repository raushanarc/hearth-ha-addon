# Hearth — Visual Automation Studio & Control Deck for Home Assistant

[![Add-on Repository](https://img.shields.io/badge/HAOS-Add--on%20Repository-41BDF5?logo=home-assistant)](https://github.com/raushanarc/hearth-ha-addon)

Hearth is a self-hosted Home Assistant OS Add-on (with **Ingress sidebar integration**, automatic `SUPERVISOR_TOKEN` auth, and a built-in **Streamable HTTP MCP server** at `/mcp`) featuring:

- **Control Deck & Domain Workspaces** — Lighting & Circadian Kelvin schedules, Solis Inverter + Tesla Model 3 / Wall Connector + Viessmann Vitodens Boiler & Zone Thermostats, and Smart Hub Sirens + Tapo Cameras + X-Sense Smoke/Heat Alarms.
- **Visual Rule Builder & Live `automations.yaml`** — Visual `WHEN` → `IF` → `THEN` pipeline with live entity autocomplete, safe state-based **Dry-Run**, 1-click `.yaml` export, and direct deployment to HA with automatic `automation.reload`.
- **AI Studio & Anomaly Radar** — Natural-language automation compiler (local entity-aware parser + optional OpenAI-compatible/Ollama LLM) and real-time anomaly detection with 1-click Quick Fix actions.
- **Device Cleanup & Hygiene Inspector** — Audits Tapo + Matter duplicates, unassigned physical devices, and trailing-whitespace device names, with dry-run-safe `ha_cleanup.py` export and direct WebSocket registry apply.
- **Built-in MCP Server (`/mcp`)** — Exposes 7 Hearth automation, dry-run, anomaly, and registry hygiene tools over Streamable HTTP JSON-RPC 2.0.

## Install on Home Assistant OS (Recommended)

1. In Home Assistant, go to **Settings → Add-ons → Add-on Store**.
2. Click the **⋮** menu (top right) → **Repositories**.
3. Add this repository URL:
   ```text
   https://github.com/raushanarc/hearth-ha-addon
   ```
4. Close the dialog, refresh the Add-on Store, and open **Hearth — Visual Automation Studio**.
5. Click **Install**, enable **Show in sidebar**, and click **Start**.
6. Click **Open Web UI** (or **Hearth** in your sidebar) — authentication against HA Core (`http://supervisor/core`) happens automatically via `SUPERVISOR_TOKEN`.

## Standalone Local Run (Python or Docker)

```bash
cd hearth
cp .env.example .env
pip install -r requirements.txt
python3 run.py
```

Or run tests:

```bash
cd hearth
python3 -m unittest discover -s tests -v
```
