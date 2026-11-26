from __future__ import annotations

import json
import re
import urllib.error
import urllib.request
import uuid
from typing import Any

from backend.models import (
    ActionBlock,
    AutomationRule,
    ConditionBlock,
    ConnectionSettings,
    TriggerBlock,
)
from backend.yaml_compiler import rule_to_yaml


def _find_best_entity(
    prompt_lower: str,
    states: list[dict[str, Any]],
    domains: tuple[str, ...],
    fallback: str,
    exclude: set[str] | None = None,
) -> str:
    exclude = exclude or set()
    candidates = [s for s in states if s["entity_id"].split(".")[0] in domains and s["entity_id"] not in exclude]
    if not candidates:
        return fallback

    best_score = -1
    best_id = candidates[0]["entity_id"]
    prompt_tokens = set(re.findall(r"[a-z0-9]+", prompt_lower))

    keywords = (
        "living", "kitchen", "hallway", "corridor", "bedroom", "master", "attic", "ensuite",
        "studio", "porch", "driveway", "backyard", "front", "hut", "parking", "tommy", "ikeal",
        "solis", "inverter", "battery", "energy", "tesla", "model", "wall", "connector", "charge",
        "vitodens", "boiler", "thermostat", "hot", "water", "pump", "dehumidifier", "hood",
        "smoke", "heat", "alarm", "siren", "door", "motion", "sentry", "lock", "raushanarc", "ipad", "s24",
    )

    for ent in candidates:
        eid = ent["entity_id"]
        attrs = ent.get("attributes") or {}
        fname = str(attrs.get("friendly_name") or ent.get("name") or "").lower()
        area = str(attrs.get("area") or ent.get("area") or "").lower()
        device = str(attrs.get("device") or ent.get("device") or "").lower()
        blob = f"{eid} {fname} {area} {device}"
        ent_tokens = set(re.findall(r"[a-z0-9]+", blob))
        overlap = len(prompt_tokens & ent_tokens)
        for kw in keywords:
            if kw in prompt_lower and kw in blob:
                overlap += 3
        if overlap > best_score:
            best_score = overlap
            best_id = eid

    return best_id


def _extract_duration(prompt_lower: str) -> str | None:
    m = re.search(r"(?:for|after)\s+(\d+)\s*(minute|min|m|second|sec|s|hour|hr|h)\b", prompt_lower)
    if not m:
        return None
    val = int(m.group(1))
    unit = m.group(2)
    if unit.startswith("h"):
        return f"{val:02d}:00:00"
    if unit.startswith("s"):
        return f"00:00:{val:02d}"
    return f"00:{val:02d}:00"


def _extract_delay(prompt_lower: str) -> str | None:
    m = re.search(r"(?:turn off after|off after|wait|delay)\s+(\d+)\s*(minute|min|second|sec|hour|hr)s?\b", prompt_lower)
    if not m:
        return None
    val = int(m.group(1))
    unit = m.group(2)
    if unit.startswith("h"):
        return f"{val:02d}:00:00"
    if unit.startswith("s"):
        return f"00:00:{val:02d}"
    return f"00:{val:02d}:00"


def _compile_local(prompt: str, states: list[dict[str, Any]]) -> tuple[AutomationRule, list[str]]:
    text = prompt.strip()
    lower = text.lower()
    notes: list[str] = []

    triggers: list[TriggerBlock] = []
    conditions: list[ConditionBlock] = []
    actions: list[ActionBlock] = []

    category = "lighting"
    if any(k in lower for k in ("solis", "inverter", "battery", "tesla", "model 3", "wall connector", "vitodens", "boiler", "thermostat", "hvac", "heat", "heating", "tariff", "solar", "power", "watt", "kw", "dehumidifier", "pump", "peak shaving")):
        category = "climate_energy"
    if any(k in lower for k in ("smoke", "heat alarm", "fire", "siren", "sentry", "intrusion", "breach", "door", "armed", "lock", "offline")):
        if not any(k in lower for k in ("thermostat", "heating", "boiler")):
            category = "security"

    duration = _extract_duration(lower)
    notify_target = "notify.ipad" if "ipad" in lower and "s24" not in lower else "notify.galaxy_s24_ultra"

    # --- 1. TRIGGERS ---
    num_above = re.search(r"(?:exceeds?|above|over|greater than|>)\s*(\d+(?:\.\d+)?)\s*(w|kw|%|°c|c|a\b)?", lower)
    num_below = re.search(r"(?:drops?\s+below|below|under|less than|<)\s*(\d+(?:\.\d+)?)\s*(w|kw|%|°c|c|a\b)?", lower)

    if any(k in lower for k in ("smoke", "heat alarm", "fire")):
        sensor = _find_best_entity(lower, states, ("binary_sensor",), "binary_sensor.smoke_alarm_sbs501459a3f8_00000001_smoke_status")
        triggers.append(TriggerBlock(id="tr_1", platform="state", entity_id=sensor, to="on"))
        notes.append(f"Mapped life-safety alarm trigger to {sensor}")
    elif any(k in lower for k in ("motion", "movement", "someone walks")):
        sensor = _find_best_entity(lower, states, ("binary_sensor",), "binary_sensor.motion_sensor_motion")
        triggers.append(TriggerBlock(id="tr_1", platform="state", entity_id=sensor, to="on"))
        notes.append(f"Mapped motion trigger to {sensor}")
    elif any(k in lower for k in ("porch door", "door", "window")) and any(k in lower for k in ("open", "left open", "opened")):
        sensor = _find_best_entity(lower, states, ("binary_sensor",), "binary_sensor.door_sensor_door")
        triggers.append(TriggerBlock(id="tr_1", platform="state", entity_id=sensor, to="on", for_duration=duration))
        notes.append(f"Mapped door contact trigger to {sensor}")
    elif "unlocked" in lower and "model 3" in lower:
        triggers.append(TriggerBlock(id="tr_1", platform="state", entity_id="lock.model_3_lock", to="unlocked", for_duration=duration or "00:05:00"))
        notes.append("Mapped Model 3 unlocked trigger to lock.model_3_lock")
    elif "solis" in lower and ("battery" in lower or "soc" in lower) and (num_above or num_below):
        above_val = float(num_above.group(1)) if num_above else None
        below_val = float(num_below.group(1)) if num_below else None
        triggers.append(
            TriggerBlock(
                id="tr_1",
                platform="numeric_state",
                entity_id="sensor.energy_site_percentage_charged",
                above=above_val,
                below=below_val,
                for_duration=duration,
            )
        )
        notes.append("Mapped Solis battery SOC trigger to sensor.energy_site_percentage_charged")
    elif num_above or num_below:
        sensor = _find_best_entity(lower, states, ("sensor",), "sensor.tesla_wall_connector_total_power")
        above_val = None
        below_val = None
        if num_above:
            above_val = float(num_above.group(1))
            if (num_above.group(2) or "") == "kw":
                above_val *= 1000
        if num_below:
            below_val = float(num_below.group(1))
            if (num_below.group(2) or "") == "kw":
                below_val *= 1000
        triggers.append(
            TriggerBlock(
                id="tr_1",
                platform="numeric_state",
                entity_id=sensor,
                above=above_val,
                below=below_val,
                for_duration=duration,
            )
        )
        notes.append(f"Mapped numeric threshold trigger to {sensor}")
    elif "sunset" in lower and not any(k in lower for k in ("after sunset", "when motion", "when porch", "if ")):
        triggers.append(TriggerBlock(id="tr_1", platform="sun", event="sunset", offset="-00:15:00"))
        notes.append("Added sunset astronomical trigger")
    elif "sunrise" in lower and "after sunrise" not in lower:
        triggers.append(TriggerBlock(id="tr_1", platform="sun", event="sunrise"))
        notes.append("Added sunrise astronomical trigger")
    elif m_at := re.search(r"at\s+(\d{1,2}:\d{2})", lower):
        t_val = m_at.group(1)
        if len(t_val) == 4:
            t_val = "0" + t_val
        triggers.append(TriggerBlock(id="tr_1", platform="time", at=f"{t_val}:00"))
        notes.append(f"Scheduled daily time trigger at {t_val}:00")
    elif any(k in lower for k in ("arrive", "comes home", "gets home", "leaves home", "away", "raushanarc")):
        to_state = "not_home" if any(k in lower for k in ("leaves", "away")) else "home"
        triggers.append(TriggerBlock(id="tr_1", platform="state", entity_id="person.raushanarc", to=to_state))
        notes.append(f"Mapped presence trigger on person.raushanarc -> {to_state}")
    else:
        default_ent = _find_best_entity(lower, states, ("binary_sensor", "sensor", "switch", "person"), "binary_sensor.motion_sensor_motion")
        triggers.append(TriggerBlock(id="tr_1", platform="state", entity_id=default_ent, to="on"))
        notes.append(f"Inferred primary trigger entity {default_ent}")

    # --- 2. CONDITIONS ---
    if "after sunset" in lower or "at night" in lower or "dark" in lower:
        conditions.append(ConditionBlock(id="cd_1", condition="sun", after="sunset"))
        notes.append("Added condition: sun after sunset")
    elif m_win := re.search(r"between\s+(\d{1,2}:\d{2})\s+and\s+(\d{1,2}:\d{2})", lower):
        a, b = m_win.group(1), m_win.group(2)
        a = ("0" + a if len(a) == 4 else a) + ":00"
        b = ("0" + b if len(b) == 4 else b) + ":00"
        conditions.append(ConditionBlock(id="cd_1", condition="time", after=a, before=b))
        notes.append(f"Added time window condition {a}–{b}")
    elif m_after := re.search(r"after\s+(\d{1,2}:\d{2})", lower):
        a = m_after.group(1)
        a = ("0" + a if len(a) == 4 else a) + ":00"
        conditions.append(ConditionBlock(id="cd_1", condition="time", after=a, before="06:30:00"))
        notes.append(f"Added night window condition after {a}")

    if "while solis battery is below" in lower or ("solis" in lower and "below" in lower and triggers[0].entity_id != "sensor.energy_site_percentage_charged"):
        m_soc = re.search(r"below\s+(\d{1,3})\s*%?", lower)
        soc_val = float(m_soc.group(1)) if m_soc else 35.0
        conditions.append(ConditionBlock(id=f"cd_{len(conditions)+1}", condition="numeric_state", entity_id="sensor.energy_site_percentage_charged", below=soc_val))
        notes.append(f"Added Solis SOC guard < {int(soc_val)}%")

    if any(k in lower for k in ("plugged in", "vehicle connected", "wall connector is connected")):
        conditions.append(ConditionBlock(id=f"cd_{len(conditions)+1}", condition="state", entity_id="binary_sensor.tesla_wall_connector_vehicle_connected", state="on"))
        notes.append("Added Wall Connector vehicle connected guard")

    if "while away" in lower or "nobody is home" in lower or "raushanarc is away" in lower:
        conditions.append(ConditionBlock(id=f"cd_{len(conditions)+1}", condition="state", entity_id="person.raushanarc", state="not_home"))
        notes.append("Added away presence guard on person.raushanarc")
    elif "someone is home" in lower or "when home" in lower:
        conditions.append(ConditionBlock(id=f"cd_{len(conditions)+1}", condition="state", entity_id="person.raushanarc", state="home"))
        notes.append("Added home presence guard on person.raushanarc")

    # --- 3. ACTIONS ---
    bri_match = re.search(r"(\d{1,3})\s*%", lower)
    kelvin_match = re.search(r"(\d{4})\s*k\b", lower)
    amps_match = re.search(r"(\d{1,2})\s*(?:a|amp|amps)\b", lower)
    temp_match = re.search(r"(?:to|setpoint|temperature)\s+(\d{2}(?:\.\d)?)\s*(?:°|deg|c\b)?", lower)

    if any(k in lower for k in ("peak shaving", "solis peak")):
        actions.append(
            ActionBlock(
                id=f"ac_{len(actions)+1}",
                action_type="service",
                service="switch.turn_on",
                entity_id="switch.side_access_inverter_control_6031042244290069_grid_peak_shaving",
            )
        )
        notes.append("Added Solis Grid Peak Shaving enable action")

    if any(k in lower for k in ("throttle", "charge current", "amps")) and ("model 3" in lower or "ev" in lower or "charge" in lower):
        amps = int(amps_match.group(1)) if amps_match else 10
        actions.append(
            ActionBlock(
                id=f"ac_{len(actions)+1}",
                action_type="service",
                service="number.set_value",
                entity_id="number.model_3_charge_current",
                data={"value": max(5, min(32, amps))},
            )
        )
        notes.append(f"Set number.model_3_charge_current to {amps} A")

    if ("model 3" in lower or "ev" in lower) and any(k in lower for k in ("start charging", "enable charging", "pause charging", "stop charging", "charge model 3")):
        svc = "switch.turn_off" if any(k in lower for k in ("pause", "stop", "turn off")) else "switch.turn_on"
        actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service=svc, entity_id="switch.model_3_charge"))
        notes.append(f"Added {svc} on switch.model_3_charge")

    if "sentry" in lower:
        actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service="switch.turn_on", entity_id="switch.model_3_sentry_mode"))
        notes.append("Enabled switch.model_3_sentry_mode")

    if "lock model 3" in lower or "lock the car" in lower:
        actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service="lock.lock", entity_id="lock.model_3_lock"))
        notes.append("Added lock.lock on lock.model_3_lock")

    if "siren" in lower:
        actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service="siren.turn_on", entity_id="siren.smart_hub"))
        if "kitchen" in lower or "both" in lower or "sirens" in lower:
            actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service="siren.turn_on", entity_id="siren.smart_hub_2"))
        notes.append("Activated Smart Hub siren(s)")

    if any(k in lower for k in ("light", "lamp", "bulb", "driveway", "tommy", "ikeal", "dim", "warm white")):
        light_ent = _find_best_entity(lower, states, ("light",), "light.smart_bulb_3")
        turn_off_only = ("turn off" in lower or "switch off" in lower) and "turn on" not in lower
        if turn_off_only:
            actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service="light.turn_off", entity_id=light_ent))
        else:
            data: dict[str, Any] = {}
            if bri_match:
                data["brightness_pct"] = max(1, min(100, int(bri_match.group(1))))
            elif "dim" in lower or "low" in lower:
                data["brightness_pct"] = 20
            if kelvin_match:
                data["color_temp_kelvin"] = int(kelvin_match.group(1))
            elif "warm" in lower:
                data["color_temp_kelvin"] = 2400
            elif "cool" in lower or "daylight" in lower:
                data["color_temp_kelvin"] = 4500
            actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service="light.turn_on", entity_id=light_ent, data=data))
            notes.append(f"Added lighting action on {light_ent}")

            auto_off = _extract_delay(lower) or (duration if ("motion" in lower and "turn off" in lower) else None)
            if auto_off:
                actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="delay", delay=auto_off))
                actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service="light.turn_off", entity_id=light_ent, data={"transition": 3}))
                notes.append(f"Added automatic shutoff after {auto_off}")

    if any(k in lower for k in ("thermostat", "vitodens", "boiler", "heating", "hvac")):
        climate_ent = _find_best_entity(lower, states, ("climate",), "climate.living_room_thermostat")
        if any(k in lower for k in ("pause", "turn off", "shut off", "stop heating", "cutoff")):
            actions.append(
                ActionBlock(
                    id=f"ac_{len(actions)+1}",
                    action_type="service",
                    service="climate.set_hvac_mode",
                    entity_id=climate_ent,
                    data={"hvac_mode": "off"},
                )
            )
            notes.append(f"Added heating pause on {climate_ent}")
        else:
            target_temp = float(temp_match.group(1)) if temp_match else 20.5
            actions.append(
                ActionBlock(
                    id=f"ac_{len(actions)+1}",
                    action_type="service",
                    service="climate.set_temperature",
                    entity_id=climate_ent,
                    data={"temperature": target_temp},
                )
            )
            notes.append(f"Added setpoint {target_temp}°C on {climate_ent}")

    if any(k in lower for k in ("dehumidifier", "pump", "deco", "plug", "p304m", "p110")):
        sw_ent = _find_best_entity(lower, states, ("switch",), "switch.dehumidifier")
        svc = "switch.turn_off" if any(k in lower for k in ("pause", "off", "stop", "cut", "shut")) else "switch.turn_on"
        actions.append(ActionBlock(id=f"ac_{len(actions)+1}", action_type="service", service=svc, entity_id=sw_ent))
        notes.append(f"Added {svc} on {sw_ent}")

    if any(k in lower for k in ("notify", "alert", "notification", "phone", "s24", "ipad", "warn", "reminder")) or not actions:
        priority = "high" if any(k in lower for k in ("critical", "high", "urgent", "breach", "smoke", "fire", "siren", "emergency")) else "normal"
        notify_data: dict[str, Any] = {
            "title": "Hearth HAOS Alert",
            "message": text[:160],
        }
        if priority == "high":
            notify_data["data"] = {"priority": "high", "ttl": 0}
        actions.append(
            ActionBlock(
                id=f"ac_{len(actions)+1}",
                action_type="notify",
                service=notify_target,
                data=notify_data,
            )
        )
        notes.append(f"Added mobile alert via {notify_target}")

    words = [w for w in re.findall(r"[A-Za-z0-9°%-]+", text) if w.lower() not in {"when", "if", "please", "the", "a", "an"}]
    alias = " ".join(words[:7]).strip().capitalize() or "AI Generated Automation"
    if len(alias) > 56:
        alias = alias[:53].rstrip() + "..."

    rule = AutomationRule(
        id=f"ai_{uuid.uuid4().hex[:8]}",
        alias=alias,
        description=f"Compiled from natural language: \"{text}\"",
        category=category,  # type: ignore[arg-type]
        enabled=True,
        mode="restart" if "motion" in lower else "single",
        triggers=triggers,
        conditions=conditions,
        actions=actions,
        source="ai",
    )
    return rule, notes


def _try_llm_compile(prompt: str, states: list[dict[str, Any]], settings: ConnectionSettings) -> tuple[AutomationRule, list[str]] | None:
    if settings.llm_provider != "openai_compatible" or not settings.llm_base_url or not settings.llm_api_key:
        return None

    entity_summary = [
        {"entity_id": s["entity_id"], "state": s["state"], "name": s.get("attributes", {}).get("friendly_name", "")}
        for s in states[:80]
    ]
    system_prompt = (
        "You convert natural-language smart home requests into a strict JSON object matching this schema:\n"
        '{"alias": str, "description": str, "category": "lighting"|"climate_energy"|"security"|"ai_other", '
        '"mode": "single"|"restart"|"queued"|"parallel", '
        '"triggers": [{"platform": "state"|"numeric_state"|"sun"|"time", "entity_id": str|null, "to": str|null, "above": float|null, "below": float|null, "for_duration": str|null, "at": str|null, "event": str|null, "offset": str|null}], '
        '"conditions": [{"condition": "state"|"numeric_state"|"time"|"sun", "entity_id": str|null, "state": str|null, "above": float|null, "below": float|null, "after": str|null, "before": str|null}], '
        '"actions": [{"action_type": "service"|"delay"|"notify", "service": str|null, "entity_id": str|null, "data": {}, "delay": str|null}]}\n'
        "Use ONLY entity_ids from the provided Home Assistant entity list when available. Prefer notify.galaxy_s24_ultra for phone notifications. Return JSON only."
    )
    body = {
        "model": settings.llm_model or "gpt-4o-mini",
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"Entities: {json.dumps(entity_summary)}\n\nRequest: {prompt}"},
        ],
    }
    url = settings.llm_base_url.rstrip("/") + "/chat/completions"
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15.0) as resp:
            parsed = json.loads(resp.read().decode("utf-8"))
        content = parsed["choices"][0]["message"]["content"]
        data = json.loads(content)
        rule = AutomationRule(
            id=f"ai_{uuid.uuid4().hex[:8]}",
            alias=data.get("alias", "AI Automation"),
            description=data.get("description", prompt),
            category=data.get("category", "ai_other"),
            mode=data.get("mode", "single"),
            triggers=[TriggerBlock(id=f"tr_{i+1}", **t) for i, t in enumerate(data.get("triggers", []))],
            conditions=[ConditionBlock(id=f"cd_{i+1}", **c) for i, c in enumerate(data.get("conditions", []))],
            actions=[ActionBlock(id=f"ac_{i+1}", **a) for i, a in enumerate(data.get("actions", []))],
            source="ai",
        )
        return rule, [f"Compiled using configured LLM ({settings.llm_model}) with live entity context"]
    except Exception:
        return None


def compile_natural_language(
    prompt: str,
    states: list[dict[str, Any]],
    settings: ConnectionSettings,
) -> dict[str, Any]:
    engine = "local_entity_parser"
    llm_result = _try_llm_compile(prompt, states, settings)
    if llm_result:
        rule, notes = llm_result
        engine = f"llm:{settings.llm_model}"
    else:
        rule, notes = _compile_local(prompt, states)

    return {
        "engine": engine,
        "rule": rule.model_dump(),
        "yaml": rule_to_yaml(rule),
        "notes": notes,
    }
