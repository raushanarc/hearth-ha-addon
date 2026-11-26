from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from backend.models import AutomationRule, ConnectionSettings, SettingsUpdate

BASE_DIR = Path(__file__).resolve().parent.parent
SUPERVISOR_DATA_DIR = Path("/data")
SUPERVISOR_OPTIONS_FILE = SUPERVISOR_DATA_DIR / "options.json"

# Inside a HAOS Add-on container, /data is the persistent volume managed by Supervisor
DATA_DIR = SUPERVISOR_DATA_DIR if (SUPERVISOR_DATA_DIR.exists() and os.environ.get("SUPERVISOR_TOKEN")) else (BASE_DIR / "data")
CONFIG_FILE = DATA_DIR / "config.json"
RULES_FILE = DATA_DIR / "rules.json"


def is_haos_addon() -> bool:
    return bool(os.environ.get("SUPERVISOR_TOKEN", "").strip())


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def _load_dotenv_into_env() -> None:
    env_path = BASE_DIR / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv_into_env()


def load_addon_options() -> dict[str, Any]:
    if SUPERVISOR_OPTIONS_FILE.exists():
        try:
            return json.loads(SUPERVISOR_OPTIONS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def get_mcp_settings() -> dict[str, Any]:
    opts = load_addon_options()
    enabled = opts.get("enable_mcp", os.environ.get("HEARTH_ENABLE_MCP", "true").lower() != "false")
    token = str(opts.get("mcp_bearer_token") or os.environ.get("HEARTH_MCP_TOKEN", "")).strip()
    return {"enabled": bool(enabled), "bearer_token": token}


def load_settings() -> ConnectionSettings:
    _ensure_data_dir()
    opts = load_addon_options()
    sup_token = os.environ.get("SUPERVISOR_TOKEN", "").strip()

    if sup_token:
        # Running natively inside Home Assistant OS Add-on — auto-wire Supervisor proxy
        env_url = os.environ.get("HA_URL", "http://supervisor/core").strip().rstrip("/")
        env_token = sup_token
        env_mode = "live"
    else:
        env_url = os.environ.get("HA_URL", "").strip().rstrip("/")
        env_token = os.environ.get("HA_TOKEN", "").strip()
        env_mode = "live" if (env_url and env_token) else "sandbox"

    llm_key = str(opts.get("llm_api_key") or os.environ.get("LLM_API_KEY", "")).strip()
    llm_provider = str(
        opts.get("llm_provider")
        or ("openai_compatible" if llm_key else "local")
    )

    defaults = ConnectionSettings(
        ha_url=env_url,
        ha_token=env_token,
        mode=os.environ.get("HEARTH_MODE", env_mode),  # type: ignore[arg-type]
        verify_ssl=os.environ.get("HA_VERIFY_SSL", "true").lower() != "false",
        llm_provider=llm_provider,  # type: ignore[arg-type]
        llm_base_url=str(opts.get("llm_base_url") or os.environ.get("LLM_BASE_URL", "https://api.openai.com/v1")),
        llm_api_key=llm_key,
        llm_model=str(opts.get("llm_model") or os.environ.get("LLM_MODEL", "gpt-4o-mini")),
    )

    if CONFIG_FILE.exists():
        try:
            stored = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            merged = defaults.model_dump()
            merged.update({k: v for k, v in stored.items() if v is not None})
            # Always keep fresh SUPERVISOR_TOKEN when running as HAOS Add-on in supervisor mode
            if sup_token and merged.get("ha_url", "").startswith("http://supervisor"):
                merged["ha_token"] = sup_token
            return ConnectionSettings(**merged)
        except Exception:
            return defaults
    return defaults


def save_settings(update: SettingsUpdate) -> ConnectionSettings:
    _ensure_data_dir()
    current = load_settings()
    data = current.model_dump()
    patch = update.model_dump(exclude_none=True)

    if patch.get("ha_token") in ("", "••••••••", None) and "ha_token" in patch:
        if patch["ha_token"] == "••••••••":
            patch.pop("ha_token")
    if patch.get("llm_api_key") == "••••••••":
        patch.pop("llm_api_key")

    if "ha_url" in patch:
        patch["ha_url"] = patch["ha_url"].strip().rstrip("/")

    data.update(patch)
    updated = ConnectionSettings(**data)
    CONFIG_FILE.write_text(json.dumps(updated.model_dump(), indent=2), encoding="utf-8")
    return updated


def mask_settings(settings: ConnectionSettings) -> dict[str, Any]:
    raw = settings.model_dump()
    raw["is_haos_addon"] = is_haos_addon()
    raw["has_ha_token"] = bool(settings.ha_token)
    raw["ha_token"] = "••••••••" if settings.ha_token else ""
    raw["has_llm_api_key"] = bool(settings.llm_api_key)
    raw["llm_api_key"] = "••••••••" if settings.llm_api_key else ""
    return raw


def load_saved_rules() -> list[AutomationRule]:
    _ensure_data_dir()
    if not RULES_FILE.exists():
        return []
    try:
        raw = json.loads(RULES_FILE.read_text(encoding="utf-8"))
        return [AutomationRule(**item) for item in raw]
    except Exception:
        return []


def save_rules(rules: list[AutomationRule]) -> None:
    _ensure_data_dir()
    payload = [r.model_dump() for r in rules]
    RULES_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
