from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from backend.models import AnomalyItem


def _safe_float(val: Any) -> float | None:
    try:
        return float(val)
    except (TypeError, ValueError):
        return None


def detect_anomalies(states: list[dict[str, Any]]) -> list[AnomalyItem]:
    """Real-time anomaly detection tailored to Solis Inverter, Tesla Model 3/Wall Connector, Viessmann Boiler, Tapo P304M, X-Sense Smoke/Heat Alarms, and Zone Heating."""
    now_iso = datetime.now(timezone.utc).isoformat()
    anomalies: list[AnomalyItem] = []
    by_id = {s["entity_id"]: s for s in states}

    # 1. Active Fire / Smoke / Heat Alarm (Highest Priority)
    for s in states:
        eid = s["entity_id"]
        if not eid.startswith("binary_sensor."):
            continue
        attrs = s.get("attributes") or {}
        fname = attrs.get("friendly_name", eid)

        if (eid.endswith("_smoke_status") or eid.endswith("_heat_status")) and s.get("state") == "on":
            anomalies.append(
                AnomalyItem(
                    id=f"anom_fire_{eid}",
                    severity="critical",
                    category="security",
                    title=f"EMERGENCY: {fname} Triggered",
                    summary=f"Safety sensor {eid} is active! Engage Smart Hub sirens and verify immediately.",
                    entity_id=eid,
                    metric="ALARM ACTIVE",
                    detected_at=now_iso,
                    quick_fix={
                        "label": "Sound Hallway Siren",
                        "domain": "siren",
                        "service": "turn_on",
                        "entity_id": "siren.smart_hub",
                        "data": {},
                    },
                    suggested_rule_prompt=f"When {fname} triggers, sound Hallway and Kitchen Smart Hub sirens, turn on Kitchen lights to 100%, and send critical alert to Galaxy S24 Ultra",
                )
            )
        elif (eid.endswith("_smoke_fault_status") or eid.endswith("_heat_fault_status") or eid.endswith("_end_of_life")) and s.get("state") == "on":
            anomalies.append(
                AnomalyItem(
                    id=f"anom_safety_fault_{eid}",
                    severity="critical",
                    category="security",
                    title=f"Life-Safety Hardware Fault: {fname}",
                    summary=f"{eid} is reporting a hardware fault or end-of-life warning. Inspect and replace the unit promptly.",
                    entity_id=eid,
                    metric="FAULT / EOL",
                    detected_at=now_iso,
                    suggested_rule_prompt=f"When {fname} reports a fault, send a critical notification to Galaxy S24 Ultra",
                )
            )
        elif ("smoke_alarm" in eid or "heat_alarm" in eid) and eid.endswith("_online_status") and s.get("state") == "off":
            anomalies.append(
                AnomalyItem(
                    id=f"anom_safety_offline_{eid}",
                    severity="warning",
                    category="security",
                    title=f"Safety Alarm Offline: {fname}",
                    summary=f"{eid} lost connection to the SBS50 base station. Check battery and RF signal.",
                    entity_id=eid,
                    metric="OFFLINE",
                    detected_at=now_iso,
                    suggested_rule_prompt=f"When {fname} goes offline for 15 minutes, notify Galaxy S24 Ultra",
                )
            )

    # 2. Tesla Wall Connector High Draw vs. Low Solis Battery SOC / Peak Shaving Disabled
    wc_power_ent = by_id.get("sensor.tesla_wall_connector_total_power") or by_id.get("sensor.wall_connector_power")
    solis_soc_ent = by_id.get("sensor.energy_site_percentage_charged")
    peak_shaving_ent = by_id.get("switch.side_access_inverter_control_6031042244290069_grid_peak_shaving")
    wc_watts = _safe_float(wc_power_ent.get("state")) if wc_power_ent else None
    solis_soc = _safe_float(solis_soc_ent.get("state")) if solis_soc_ent else None

    if wc_watts is not None and wc_watts >= 4500.0:
        low_soc = solis_soc is not None and solis_soc < 40.0
        peak_off = peak_shaving_ent is not None and peak_shaving_ent.get("state") != "on"
        if low_soc or peak_off:
            anomalies.append(
                AnomalyItem(
                    id="anom_ev_solis_drain",
                    severity="critical" if low_soc else "warning",
                    category="climate_energy",
                    title="High EV Charge Draw with Low Solis Battery SOC",
                    summary=(
                        f"Tesla Wall Connector is pulling {int(wc_watts):,} W while Solis home battery is at "
                        f"{int(solis_soc) if solis_soc is not None else '?'}%"
                        + (" and Grid Peak Shaving is OFF." if peak_off else ".")
                    ),
                    entity_id=wc_power_ent["entity_id"],
                    metric=f"{wc_watts / 1000:.2f} kW · Solis {int(solis_soc) if solis_soc is not None else '--'}%",
                    detected_at=now_iso,
                    quick_fix={
                        "label": "Throttle Model 3 to 10 A",
                        "domain": "number",
                        "service": "set_value",
                        "entity_id": "number.model_3_charge_current",
                        "data": {"value": 10},
                    }
                    if "number.model_3_charge_current" in by_id
                    else {
                        "label": "Pause Model 3 Charging",
                        "domain": "switch",
                        "service": "turn_off",
                        "entity_id": "switch.model_3_charge",
                        "data": {},
                    },
                    suggested_rule_prompt="When Tesla Wall Connector exceeds 6500W while Solis battery is below 35%, enable Solis peak shaving, throttle Model 3 charge current to 10A, and notify Galaxy S24 Ultra",
                )
            )

    # 3. Thermal Loss: Vitodens / Room Thermostats Heating while Porch Door Open
    active_hvac = [
        s for s in states
        if s["entity_id"].startswith("climate.")
        and s["entity_id"] != "climate.model_3_climate"
        and s.get("state") in ("heat", "cool", "heat_cool")
    ]
    open_doors = [
        s for s in states
        if s["entity_id"].startswith("binary_sensor.")
        and s.get("state") == "on"
        and (
            s.get("attributes", {}).get("device_class") in ("door", "window", "opening", "garage_door")
            or "door_sensor" in s["entity_id"]
        )
    ]
    if active_hvac and open_doors:
        # Prefer room thermostat for quick-fix over whole boiler if available
        target_hvac = next((h for h in active_hvac if "living_room" in h["entity_id"]), active_hvac[0])
        door = open_doors[0]
        hvac_name = target_hvac.get("attributes", {}).get("friendly_name", target_hvac["entity_id"])
        door_name = door.get("attributes", {}).get("friendly_name", door["entity_id"])
        anomalies.append(
            AnomalyItem(
                id=f"anom_hvac_open_{door['entity_id']}",
                severity="critical",
                category="climate_energy",
                title="Thermal Loss: Heating Active with Open Porch Door",
                summary=f"{hvac_name} is actively in {target_hvac['state']} mode while {door_name} is open. Pausing heating saves Vitodens gas consumption.",
                entity_id=target_hvac["entity_id"],
                metric=f"{target_hvac['state'].upper()} + {door_name} OPEN",
                detected_at=now_iso,
                quick_fix={
                    "label": f"Pause {hvac_name}",
                    "domain": "climate",
                    "service": "set_hvac_mode",
                    "entity_id": target_hvac["entity_id"],
                    "data": {"hvac_mode": "off"},
                },
                suggested_rule_prompt=f"When {door_name} stays open for 3 minutes, pause {hvac_name} and notify Galaxy S24 Ultra",
            )
        )

    # 4. Tapo P304M / Smart Plug Overload or Overheated Alert
    for s in states:
        eid = s["entity_id"]
        if eid.startswith("binary_sensor.") and (eid.endswith("_overloaded") or eid.endswith("_overheated")) and s.get("state") == "on":
            fname = s.get("attributes", {}).get("friendly_name", eid)
            sw_guess = "switch." + eid.removeprefix("binary_sensor.").removesuffix("_overloaded").removesuffix("_overheated")
            anomalies.append(
                AnomalyItem(
                    id=f"anom_plug_safety_{eid}",
                    severity="critical",
                    category="climate_energy",
                    title=f"Electrical Safety Alert: {fname}",
                    summary=f"{eid} triggered an overload or overheat protection flag. Cut power and inspect the connected appliance.",
                    entity_id=eid,
                    metric="OVERLOAD / HEAT",
                    detected_at=now_iso,
                    quick_fix=(
                        {
                            "label": "Cut Outlet Power",
                            "domain": "switch",
                            "service": "turn_off",
                            "entity_id": sw_guess,
                            "data": {},
                        }
                        if sw_guess in by_id
                        else None
                    ),
                    suggested_rule_prompt=f"When {fname} overheats or overloads, turn off the switch and send critical alert to Galaxy S24 Ultra",
                )
            )

    # 5. Model 3 Left Unlocked
    m3_lock = by_id.get("lock.model_3_lock")
    if m3_lock and m3_lock.get("state") == "unlocked":
        anomalies.append(
            AnomalyItem(
                id="anom_model3_unlocked",
                severity="warning",
                category="security",
                title="Tesla Model 3 Left Unlocked in Parking",
                summary="Model 3 door lock is currently unlocked while parked at home.",
                entity_id="lock.model_3_lock",
                metric="UNLOCKED",
                detected_at=now_iso,
                quick_fix={
                    "label": "Lock Model 3",
                    "domain": "lock",
                    "service": "lock",
                    "entity_id": "lock.model_3_lock",
                    "data": {},
                },
                suggested_rule_prompt="When Model 3 remains unlocked for 5 minutes while parked at home, lock Model 3 and enable Sentry Mode",
            )
        )

    # 6. Kitchen Hood Grease Filter & HP Printer Ink Maintenance
    hood_filter = by_id.get("sensor.hood_grease_filter_max_saturation_nearly_reached") or by_id.get("sensor.hood_grease_filter_max_saturation_reached")
    if hood_filter and str(hood_filter.get("state", "")).lower() in ("on", "true", "present", "confirmed"):
        anomalies.append(
            AnomalyItem(
                id="anom_hood_filter",
                severity="info",
                category="climate_energy",
                title="Kitchen Hood Grease Filter Maintenance Due",
                summary="Home Connect Kitchen Hood reports the grease filter is near maximum saturation. Clean filters to preserve extraction efficiency.",
                entity_id=hood_filter["entity_id"],
                metric="FILTER DUE",
                detected_at=now_iso,
                suggested_rule_prompt="When Kitchen Hood grease filter reaches saturation, send a maintenance reminder to Galaxy S24 Ultra",
            )
        )

    # 7. Away-Mode Unattended Lights
    people = [s for s in states if s["entity_id"].startswith("person.") and s["entity_id"] != "person.mqtt_user"]
    nobody_home = bool(people) and all(p.get("state") != "home" for p in people)
    lights_on = [s for s in states if s["entity_id"].startswith("light.") and s.get("state") == "on"]
    if nobody_home and lights_on:
        first_light = lights_on[0]
        anomalies.append(
            AnomalyItem(
                id="anom_away_lights",
                severity="warning",
                category="lighting",
                title=f"{len(lights_on)} Light(s) Left On While Away",
                summary=f"raushanarc is marked away, yet {len(lights_on)} light(s) including {first_light.get('attributes', {}).get('friendly_name', first_light['entity_id'])} remain illuminated.",
                entity_id=first_light["entity_id"],
                metric=f"{len(lights_on)} lights ON",
                detected_at=now_iso,
                quick_fix={
                    "label": "Turn Off Light",
                    "domain": "light",
                    "service": "turn_off",
                    "entity_id": first_light["entity_id"],
                    "data": {},
                },
                suggested_rule_prompt="When raushanarc leaves home, turn off Kitchen lights and enable Model 3 Sentry Mode",
            )
        )

    # 8. Low Thermostat / Device Batteries, Low Ink, and Unavailable Entities
    for s in states:
        eid = s["entity_id"]
        attrs = s.get("attributes") or {}
        fname = attrs.get("friendly_name", eid)

        if s.get("state") in ("unavailable", "unknown") and not eid.startswith(("scene.", "automation.", "update.")):
            anomalies.append(
                AnomalyItem(
                    id=f"anom_unavail_{eid}",
                    severity="warning",
                    category="security",
                    title=f"Offline / Unreachable Entity: {fname}",
                    summary=f"{eid} is reporting {s.get('state')}. Check Wi-Fi, Matter/MQTT bridge, or battery.",
                    entity_id=eid,
                    metric=str(s.get("state")).upper(),
                    detected_at=now_iso,
                    suggested_rule_prompt=f"When {fname} becomes unavailable for 15 minutes, notify Galaxy S24 Ultra",
                )
            )
        elif (attrs.get("device_class") == "battery" or eid.endswith("_battery")) and "energy_site" not in eid and "model_3" not in eid:
            pct = _safe_float(s.get("state"))
            if pct is not None and pct <= 20.0:
                anomalies.append(
                    AnomalyItem(
                        id=f"anom_battery_{eid}",
                        severity="info" if pct > 10 else "warning",
                        category="climate_energy" if "thermostat" in eid else "security",
                        title=f"Low Sensor Battery: {fname}",
                        summary=f"Battery level has dropped to {int(pct)}%. Replace battery soon to avoid loss of control.",
                        entity_id=eid,
                        metric=f"{int(pct)}% battery",
                        detected_at=now_iso,
                        suggested_rule_prompt=f"When {fname} drops below 15%, send a low battery reminder to Galaxy S24 Ultra",
                    )
                )
        elif "hp_deskjet" in eid and eid.endswith("_ink"):
            pct = _safe_float(s.get("state"))
            if pct is not None and pct <= 15.0:
                anomalies.append(
                    AnomalyItem(
                        id=f"anom_ink_{eid}",
                        severity="info",
                        category="ai_other",
                        title=f"Low Printer Ink: {fname}",
                        summary=f"{fname} is down to {int(pct)}%. Add replacement cartridge to Shopping List.",
                        entity_id=eid,
                        metric=f"{int(pct)}% ink",
                        detected_at=now_iso,
                        suggested_rule_prompt=f"When {fname} drops below 15%, notify Galaxy S24 Ultra",
                    )
                )

    severity_rank = {"critical": 0, "warning": 1, "info": 2}
    anomalies.sort(key=lambda item: (severity_rank.get(item.severity, 9), item.title))
    return anomalies
