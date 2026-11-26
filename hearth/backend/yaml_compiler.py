from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from backend.models import ActionBlock, AutomationRule, ConditionBlock, DryRunResponse, TriggerBlock


def rule_to_ha_dict(rule: AutomationRule) -> dict[str, Any]:
    """Convert an AutomationRule into Home Assistant's modern automation config schema."""
    triggers: list[dict[str, Any]] = []
    for t in rule.triggers:
        item: dict[str, Any] = {"trigger": t.platform}
        if t.entity_id:
            item["entity_id"] = t.entity_id
        if t.platform == "state":
            if t.from_state:
                item["from"] = t.from_state
            if t.to:
                item["to"] = t.to
            if t.for_duration:
                item["for"] = t.for_duration
        elif t.platform == "numeric_state":
            if t.above is not None:
                item["above"] = t.above
            if t.below is not None:
                item["below"] = t.below
            if t.for_duration:
                item["for"] = t.for_duration
        elif t.platform == "sun":
            item["event"] = t.event or "sunset"
            if t.offset:
                item["offset"] = t.offset
        elif t.platform == "time":
            item["at"] = t.at or "22:00:00"
        elif t.platform == "zone":
            if t.zone:
                item["zone"] = t.zone
            item["event"] = t.event or "enter"
        elif t.platform == "event":
            item["event_type"] = t.event or "state_changed"
        triggers.append(item)

    conditions: list[dict[str, Any]] = []
    for c in rule.conditions:
        item = {"condition": c.condition}
        if c.condition == "state":
            if c.entity_id:
                item["entity_id"] = c.entity_id
            if c.state is not None:
                item["state"] = c.state
        elif c.condition == "numeric_state":
            if c.entity_id:
                item["entity_id"] = c.entity_id
            if c.above is not None:
                item["above"] = c.above
            if c.below is not None:
                item["below"] = c.below
        elif c.condition == "time":
            if c.after:
                item["after"] = c.after
            if c.before:
                item["before"] = c.before
            if c.weekday:
                item["weekday"] = c.weekday
        elif c.condition == "sun":
            if c.after:
                item["after"] = c.after
            if c.before:
                item["before"] = c.before
        elif c.condition == "zone":
            if c.entity_id:
                item["entity_id"] = c.entity_id
            if c.state:
                item["zone"] = c.state
        elif c.condition == "template":
            item["value_template"] = c.value_template or "{{ true }}"
        conditions.append(item)

    actions: list[dict[str, Any]] = []
    for a in rule.actions:
        if a.action_type == "delay":
            actions.append({"delay": a.delay or "00:01:00"})
        else:
            service_name = a.service or ("notify.persistent_notification" if a.action_type == "notify" else "homeassistant.turn_on")
            item = {"action": service_name}
            if a.entity_id:
                item["target"] = {"entity_id": a.entity_id}
            if a.data:
                item["data"] = a.data
            actions.append(item)

    return {
        "id": rule.id,
        "alias": rule.alias,
        "description": rule.description,
        "triggers": triggers,
        "conditions": conditions,
        "actions": actions,
        "mode": rule.mode,
    }


def ha_dict_to_rule(raw: dict[str, Any], category: str = "lighting") -> AutomationRule:
    """Parse a Home Assistant automation dictionary (modern or legacy syntax) into an AutomationRule."""
    raw_triggers = raw.get("triggers") or raw.get("trigger") or []
    if isinstance(raw_triggers, dict):
        raw_triggers = [raw_triggers]

    triggers: list[TriggerBlock] = []
    for idx, t in enumerate(raw_triggers):
        platform = t.get("trigger") or t.get("platform") or "state"
        entity = t.get("entity_id")
        if isinstance(entity, list):
            entity = entity[0] if entity else None
        for_val = t.get("for")
        if isinstance(for_val, dict):
            h = int(for_val.get("hours", 0))
            m = int(for_val.get("minutes", 0))
            s = int(for_val.get("seconds", 0))
            for_val = f"{h:02d}:{m:02d}:{s:02d}"
        triggers.append(
            TriggerBlock(
                id=f"tr_{idx+1}",
                platform=platform,
                entity_id=entity,
                to=str(t["to"]) if t.get("to") is not None else None,
                from_state=str(t["from"]) if t.get("from") is not None else None,
                above=float(t["above"]) if t.get("above") is not None else None,
                below=float(t["below"]) if t.get("below") is not None else None,
                for_duration=str(for_val) if for_val else None,
                at=str(t["at"]) if t.get("at") else None,
                event=t.get("event") or t.get("event_type"),
                offset=t.get("offset"),
                zone=t.get("zone"),
            )
        )

    raw_conditions = raw.get("conditions") or raw.get("condition") or []
    if isinstance(raw_conditions, dict):
        raw_conditions = [raw_conditions]
    conditions: list[ConditionBlock] = []
    for idx, c in enumerate(raw_conditions):
        entity = c.get("entity_id")
        if isinstance(entity, list):
            entity = entity[0] if entity else None
        conditions.append(
            ConditionBlock(
                id=f"cd_{idx+1}",
                condition=c.get("condition", "state"),
                entity_id=entity,
                state=str(c["state"]) if c.get("state") is not None else c.get("zone"),
                above=float(c["above"]) if c.get("above") is not None else None,
                below=float(c["below"]) if c.get("below") is not None else None,
                after=c.get("after"),
                before=c.get("before"),
                weekday=c.get("weekday"),
                value_template=c.get("value_template"),
            )
        )

    raw_actions = raw.get("actions") or raw.get("action") or []
    if isinstance(raw_actions, dict):
        raw_actions = [raw_actions]
    actions: list[ActionBlock] = []
    for idx, a in enumerate(raw_actions):
        if "delay" in a:
            actions.append(ActionBlock(id=f"ac_{idx+1}", action_type="delay", delay=str(a["delay"])))
            continue
        svc = a.get("action") or a.get("service") or "homeassistant.turn_on"
        target = a.get("target") or {}
        entity = target.get("entity_id") or a.get("entity_id")
        if isinstance(entity, list):
            entity = entity[0] if entity else None
        action_type = "notify" if str(svc).startswith("notify.") else "service"
        actions.append(
            ActionBlock(
                id=f"ac_{idx+1}",
                action_type=action_type,
                service=svc,
                entity_id=entity,
                data=dict(a.get("data") or {}),
            )
        )

    return AutomationRule(
        id=str(raw.get("id") or f"ha_{abs(hash(raw.get('alias', 'rule'))) % 100000}"),
        alias=str(raw.get("alias") or "Untitled Home Assistant Automation"),
        description=str(raw.get("description") or ""),
        category=category,  # type: ignore[arg-type]
        enabled=True,
        mode=raw.get("mode", "single"),
        triggers=triggers,
        conditions=conditions,
        actions=actions,
        deployed_to_ha=True,
        source="home_assistant",
    )


def _format_yaml_scalar(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    text = str(value)
    if text == "":
        return '""'
    # Quote strings that look like YAML booleans, numbers, timestamps, templates, or contain special chars
    needs_quote = (
        text.lower() in {"true", "false", "yes", "no", "on", "off", "null", "~"}
        or bool(re.match(r"^[-+]?\d+(\.\d+)?$", text))
        or bool(re.search(r"[:#\[\]{}&*!|>?'\"%@`]", text))
        or text.startswith((" ", "-", "?"))
        or text.endswith(" ")
        or "\n" in text
    )
    if needs_quote:
        escaped = text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        return f'"{escaped}"'
    return text


def _dump_yaml(obj: Any, indent: int = 0) -> list[str]:
    prefix = " " * indent
    lines: list[str] = []
    if isinstance(obj, dict):
        for key, val in obj.items():
            if isinstance(val, dict):
                if not val:
                    lines.append(f"{prefix}{key}: {{}}")
                else:
                    lines.append(f"{prefix}{key}:")
                    lines.extend(_dump_yaml(val, indent + 2))
            elif isinstance(val, list):
                if not val:
                    lines.append(f"{prefix}{key}: []")
                else:
                    lines.append(f"{prefix}{key}:")
                    lines.extend(_dump_yaml(val, indent + 2))
            else:
                lines.append(f"{prefix}{key}: {_format_yaml_scalar(val)}")
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict):
                items = list(item.items())
                if not items:
                    lines.append(f"{prefix}- {{}}")
                    continue
                first_k, first_v = items[0]
                if isinstance(first_v, (dict, list)) and first_v:
                    lines.append(f"{prefix}- {first_k}:")
                    lines.extend(_dump_yaml(first_v, indent + 4))
                else:
                    val_str = "{}" if first_v == {} else ("[]" if first_v == [] else _format_yaml_scalar(first_v))
                    lines.append(f"{prefix}- {first_k}: {val_str}")
                for k, v in items[1:]:
                    if isinstance(v, (dict, list)) and v:
                        lines.append(f"{prefix}  {k}:")
                        lines.extend(_dump_yaml(v, indent + 4))
                    else:
                        val_str = "{}" if v == {} else ("[]" if v == [] else _format_yaml_scalar(v))
                        lines.append(f"{prefix}  {k}: {val_str}")
            else:
                lines.append(f"{prefix}- {_format_yaml_scalar(item)}")
    else:
        lines.append(f"{prefix}{_format_yaml_scalar(obj)}")
    return lines


def rule_to_yaml(rule: AutomationRule) -> str:
    """Render a single AutomationRule as a valid Home Assistant automations.yaml entry."""
    ha_dict = rule_to_ha_dict(rule)
    lines = _dump_yaml([ha_dict], indent=0)
    return "\n".join(lines) + "\n"


def rules_to_yaml_bundle(rules: list[AutomationRule]) -> str:
    """Render multiple rules into a complete automations.yaml file."""
    header = "# Generated by Hearth — Visual Automation Studio for Home Assistant\n"
    if not rules:
        return header + "[]\n"
    entries = [rule_to_ha_dict(r) for r in rules]
    return header + "\n".join(_dump_yaml(entries, indent=0)) + "\n"


def _parse_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _time_in_window(now_str: str, after: str | None, before: str | None) -> bool:
    if not after and not before:
        return True
    after_t = after[:5] if after else "00:00"
    before_t = before[:5] if before else "23:59"
    if after_t <= before_t:
        return after_t <= now_str <= before_t
    # Overnight wrap (e.g. after 22:00, before 06:30)
    return now_str >= after_t or now_str <= before_t


def dry_run_rule(rule: AutomationRule, states: list[dict[str, Any]]) -> DryRunResponse:
    """Evaluate a rule against current entity states without firing any live Home Assistant services."""
    state_map = {s["entity_id"]: s for s in states}
    now_hhmm = datetime.now().strftime("%H:%M")
    sun_state = state_map.get("sun.sun", {}).get("state", "below_horizon")

    triggers_eval: list[dict[str, Any]] = []
    for t in rule.triggers:
        ent = state_map.get(t.entity_id or "")
        current = ent.get("state") if ent else None
        matched = False
        reason = ""

        if t.platform == "state":
            if current is None:
                reason = f"Entity {t.entity_id} not found in current state snapshot"
            elif t.to is None or str(current).lower() == str(t.to).lower():
                matched = True
                reason = f"Current state '{current}' matches target '{t.to or 'any'}'"
            else:
                reason = f"Current state is '{current}' (waiting for '{t.to}')"
        elif t.platform == "numeric_state":
            val = _parse_float(current)
            if val is None:
                reason = f"Entity {t.entity_id} has non-numeric state '{current}'"
            else:
                above_ok = t.above is None or val > t.above
                below_ok = t.below is None or val < t.below
                matched = above_ok and below_ok
                reason = f"Current value {val} (threshold above={t.above}, below={t.below})"
        elif t.platform == "sun":
            want_below = (t.event or "sunset") == "sunset"
            matched = (sun_state == "below_horizon") if want_below else (sun_state == "above_horizon")
            reason = f"Sun is currently {sun_state} (trigger: {t.event or 'sunset'})"
        elif t.platform == "time":
            target_t = (t.at or "00:00")[:5]
            matched = now_hhmm == target_t
            reason = f"Current local time {now_hhmm} vs scheduled {target_t}"
        else:
            matched = True
            reason = f"Event/zone trigger ({t.platform}) simulated as fired"

        triggers_eval.append(
            {
                "platform": t.platform,
                "entity_id": t.entity_id,
                "current_state": current,
                "matched": matched,
                "reason": reason,
            }
        )

    conditions_eval: list[dict[str, Any]] = []
    all_conditions_pass = True
    for c in rule.conditions:
        ent = state_map.get(c.entity_id or "")
        current = ent.get("state") if ent else None
        passed = False
        reason = ""

        if c.condition == "state":
            passed = current is not None and str(current).lower() == str(c.state or "").lower()
            reason = f"{c.entity_id} is '{current}' (required '{c.state}')"
        elif c.condition == "numeric_state":
            val = _parse_float(current)
            if val is not None:
                passed = (c.above is None or val > c.above) and (c.below is None or val < c.below)
            reason = f"{c.entity_id} = {current} (above={c.above}, below={c.below})"
        elif c.condition == "sun":
            if c.after == "sunset" or c.before == "sunrise":
                passed = sun_state == "below_horizon"
            else:
                passed = sun_state == "above_horizon"
            reason = f"Sun state is {sun_state} (after={c.after}, before={c.before})"
        elif c.condition == "time":
            passed = _time_in_window(now_hhmm, c.after, c.before)
            reason = f"Local time {now_hhmm} in window {c.after or '00:00'}–{c.before or '23:59'}"
        else:
            passed = True
            reason = f"Condition {c.condition} evaluated true in dry-run"

        if not passed:
            all_conditions_pass = False
        conditions_eval.append(
            {
                "condition": c.condition,
                "entity_id": c.entity_id,
                "current_state": current,
                "passed": passed,
                "reason": reason,
            }
        )

    planned_actions = [
        {
            "action_type": a.action_type,
            "service": a.service,
            "entity_id": a.entity_id,
            "data": a.data,
            "delay": a.delay,
        }
        for a in rule.actions
    ]

    any_trigger = any(t["matched"] for t in triggers_eval) if triggers_eval else True
    would_execute = all_conditions_pass and (any_trigger or len(triggers_eval) > 0)

    return DryRunResponse(
        rule_id=rule.id,
        triggers_matched=triggers_eval,
        conditions_evaluated=conditions_eval,
        would_execute=all_conditions_pass,
        planned_actions=planned_actions if all_conditions_pass else [],
        yaml_preview=rule_to_yaml(rule),
    )
