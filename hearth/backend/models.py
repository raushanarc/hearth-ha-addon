from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


DomainCategory = Literal["lighting", "climate_energy", "security", "ai_other"]
RuleMode = Literal["single", "restart", "queued", "parallel"]


class TriggerBlock(BaseModel):
    id: str = Field(default="")
    platform: str = Field(default="state", description="HA trigger platform: state, numeric_state, sun, time, zone, event")
    entity_id: str | None = None
    to: str | None = None
    from_state: str | None = None
    above: float | None = None
    below: float | None = None
    for_duration: str | None = None  # e.g., "00:05:00"
    at: str | None = None            # for time trigger, e.g., "22:30:00"
    event: str | None = None         # for sun trigger ("sunrise" / "sunset") or event_type
    offset: str | None = None        # for sun trigger, e.g., "-00:30:00"
    zone: str | None = None          # for zone trigger


class ConditionBlock(BaseModel):
    id: str = Field(default="")
    condition: str = Field(default="state", description="HA condition: state, numeric_state, time, sun, zone, template")
    entity_id: str | None = None
    state: str | None = None
    above: float | None = None
    below: float | None = None
    after: str | None = None         # time or sun ("sunset" / "22:00:00")
    before: str | None = None        # time or sun ("sunrise" / "07:00:00")
    weekday: list[str] | None = None
    value_template: str | None = None


class ActionBlock(BaseModel):
    id: str = Field(default="")
    action_type: str = Field(default="service", description="service, delay, notify")
    service: str | None = None       # e.g., "light.turn_on", "climate.set_temperature"
    entity_id: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    delay: str | None = None         # e.g., "00:03:00"


class AutomationRule(BaseModel):
    id: str
    alias: str
    description: str = ""
    category: DomainCategory = "lighting"
    enabled: bool = True
    mode: RuleMode = "single"
    triggers: list[TriggerBlock] = Field(default_factory=list)
    conditions: list[ConditionBlock] = Field(default_factory=list)
    actions: list[ActionBlock] = Field(default_factory=list)
    deployed_to_ha: bool = False
    last_triggered: str | None = None
    source: str = "studio"  # "studio", "home_assistant", "ai", "blueprint"


class ConnectionSettings(BaseModel):
    ha_url: str = ""
    ha_token: str = ""
    mode: Literal["live", "sandbox"] = "sandbox"
    verify_ssl: bool = True
    llm_provider: Literal["local", "openai_compatible"] = "local"
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"


class SettingsUpdate(BaseModel):
    ha_url: str | None = None
    ha_token: str | None = None
    mode: Literal["live", "sandbox"] | None = None
    verify_ssl: bool | None = None
    llm_provider: Literal["local", "openai_compatible"] | None = None
    llm_base_url: str | None = None
    llm_api_key: str | None = None
    llm_model: str | None = None


class ServiceCallRequest(BaseModel):
    domain: str
    service: str
    entity_id: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)


class NLPromptRequest(BaseModel):
    prompt: str


class DryRunResponse(BaseModel):
    rule_id: str
    triggers_matched: list[dict[str, Any]]
    conditions_evaluated: list[dict[str, Any]]
    would_execute: bool
    planned_actions: list[dict[str, Any]]
    yaml_preview: str


class AnomalyItem(BaseModel):
    id: str
    severity: Literal["critical", "warning", "info"]
    category: DomainCategory
    title: str
    summary: str
    entity_id: str
    metric: str
    detected_at: str
    quick_fix: dict[str, Any] | None = None
    suggested_rule_prompt: str | None = None


class CleanupPlanRequest(BaseModel):
    disable_entities: list[str] = Field(default_factory=list)
    area_assignments: list[dict[str, Any]] = Field(default_factory=list)
    renames: list[dict[str, str]] = Field(default_factory=list)

