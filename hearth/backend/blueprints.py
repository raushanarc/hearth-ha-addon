from __future__ import annotations

from backend.models import ActionBlock, AutomationRule, ConditionBlock, TriggerBlock


def get_builtin_blueprints() -> list[AutomationRule]:
    """Curated Home Assistant automation blueprints wired directly to the user's real HAOS entities."""
    return [
        AutomationRule(
            id="bp_solis_tesla_surplus_charge",
            alias="Solis Battery Full → Tesla Model 3 Solar Charge",
            description="When Tesla Wall Connector is plugged in and Solis home battery exceeds 85% SOC, start Model 3 charging at 16A and notify Galaxy S24 Ultra.",
            category="climate_energy",
            enabled=True,
            mode="single",
            source="blueprint",
            triggers=[
                TriggerBlock(
                    id="tr_1",
                    platform="numeric_state",
                    entity_id="sensor.energy_site_percentage_charged",
                    above=85,
                    for_duration="00:05:00",
                ),
            ],
            conditions=[
                ConditionBlock(
                    id="cd_1",
                    condition="state",
                    entity_id="binary_sensor.tesla_wall_connector_vehicle_connected",
                    state="on",
                ),
            ],
            actions=[
                ActionBlock(
                    id="ac_1",
                    action_type="service",
                    service="number.set_value",
                    entity_id="number.model_3_charge_current",
                    data={"value": 16},
                ),
                ActionBlock(
                    id="ac_2",
                    action_type="service",
                    service="switch.turn_on",
                    entity_id="switch.model_3_charge",
                ),
                ActionBlock(
                    id="ac_3",
                    action_type="notify",
                    service="notify.galaxy_s24_ultra",
                    data={
                        "title": "Solar Surplus EV Charging",
                        "message": "Solis battery > 85% — started Model 3 charging at 16 A.",
                    },
                ),
            ],
        ),
        AutomationRule(
            id="bp_peak_shaving_ev_throttle",
            alias="Peak Shaving & Low-SOC EV Charge Throttle",
            description="Enable Solis Grid Peak Shaving and throttle Model 3 charging to 10 A when Wall Connector exceeds 6.5 kW while Solis battery is below 35%.",
            category="climate_energy",
            enabled=True,
            mode="single",
            source="blueprint",
            triggers=[
                TriggerBlock(
                    id="tr_1",
                    platform="numeric_state",
                    entity_id="sensor.tesla_wall_connector_total_power",
                    above=6500,
                    for_duration="00:02:00",
                ),
            ],
            conditions=[
                ConditionBlock(
                    id="cd_1",
                    condition="numeric_state",
                    entity_id="sensor.energy_site_percentage_charged",
                    below=35,
                ),
            ],
            actions=[
                ActionBlock(
                    id="ac_1",
                    action_type="service",
                    service="switch.turn_on",
                    entity_id="switch.side_access_inverter_control_6031042244290069_grid_peak_shaving",
                ),
                ActionBlock(
                    id="ac_2",
                    action_type="service",
                    service="number.set_value",
                    entity_id="number.model_3_charge_current",
                    data={"value": 10},
                ),
                ActionBlock(
                    id="ac_3",
                    action_type="notify",
                    service="notify.galaxy_s24_ultra",
                    data={
                        "title": "Solis Peak Shaving Enabled",
                        "message": "Throttled Model 3 charge current to 10 A to protect home battery (<35%).",
                    },
                ),
            ],
        ),
        AutomationRule(
            id="bp_porch_door_heating_cutoff",
            alias="Porch Door Open → Pause Living Room Heating",
            description="Pause Living Room Thermostat if Porch Door stays open for 3 minutes while heating is active.",
            category="climate_energy",
            enabled=True,
            mode="single",
            source="blueprint",
            triggers=[
                TriggerBlock(
                    id="tr_1",
                    platform="state",
                    entity_id="binary_sensor.door_sensor_door",
                    to="on",
                    for_duration="00:03:00",
                ),
            ],
            conditions=[
                ConditionBlock(
                    id="cd_1",
                    condition="state",
                    entity_id="climate.living_room_thermostat",
                    state="heat",
                ),
            ],
            actions=[
                ActionBlock(
                    id="ac_1",
                    action_type="service",
                    service="climate.set_hvac_mode",
                    entity_id="climate.living_room_thermostat",
                    data={"hvac_mode": "off"},
                ),
                ActionBlock(
                    id="ac_2",
                    action_type="notify",
                    service="notify.galaxy_s24_ultra",
                    data={
                        "title": "Heating Paused — Porch Door Open",
                        "message": "Porch door left open for 3m. Living Room thermostat turned off to save gas.",
                    },
                ),
            ],
        ),
        AutomationRule(
            id="bp_sunset_driveway_deco",
            alias="Sunset Driveway & Backyard Deco Lighting",
            description="Turn on Driveway 1 & 2, Front Deco, and Backyard Hut/Studio Deco lights 15 minutes before sunset.",
            category="lighting",
            enabled=True,
            mode="single",
            source="blueprint",
            triggers=[
                TriggerBlock(id="tr_1", platform="sun", event="sunset", offset="-00:15:00"),
            ],
            conditions=[],
            actions=[
                ActionBlock(
                    id="ac_1",
                    action_type="service",
                    service="light.turn_on",
                    entity_id="light.driveway_1",
                    data={"brightness_pct": 75, "color_temp_kelvin": 2900},
                ),
                ActionBlock(
                    id="ac_2",
                    action_type="service",
                    service="light.turn_on",
                    entity_id="light.driveway_2",
                    data={"brightness_pct": 75, "color_temp_kelvin": 2900},
                ),
                ActionBlock(
                    id="ac_3",
                    action_type="service",
                    service="switch.turn_on",
                    entity_id="switch.front_deco_light",
                ),
                ActionBlock(
                    id="ac_4",
                    action_type="service",
                    service="switch.turn_on",
                    entity_id="switch.hut_deco_light",
                ),
            ],
        ),
        AutomationRule(
            id="bp_kitchen_night_motion",
            alias="Nighttime Low-Glare Kitchen Motion Path",
            description="When Kitchen Motion Sensor triggers after 22:30, illuminate Smart Bulb 3 at 20% warm 2400K for 3 minutes.",
            category="lighting",
            enabled=True,
            mode="restart",
            source="blueprint",
            triggers=[
                TriggerBlock(id="tr_1", platform="state", entity_id="binary_sensor.motion_sensor_motion", to="on"),
            ],
            conditions=[
                ConditionBlock(id="cd_1", condition="time", after="22:30:00", before="06:30:00"),
            ],
            actions=[
                ActionBlock(
                    id="ac_1",
                    action_type="service",
                    service="light.turn_on",
                    entity_id="light.smart_bulb_3",
                    data={"brightness_pct": 20, "color_temp_kelvin": 2400, "transition": 2},
                ),
                ActionBlock(id="ac_2", action_type="delay", delay="00:03:00"),
                ActionBlock(
                    id="ac_3",
                    action_type="service",
                    service="light.turn_off",
                    entity_id="light.smart_bulb_3",
                    data={"transition": 4},
                ),
            ],
        ),
        AutomationRule(
            id="bp_smoke_heat_emergency",
            alias="Smoke & Heat Alarm Full-House Escalation",
            description="If any X-Sense Smoke or Kitchen Heat Alarm triggers, sound both Smart Hub sirens, turn on escape lights at 100%, and alert Galaxy S24 Ultra & iPad.",
            category="security",
            enabled=True,
            mode="single",
            source="blueprint",
            triggers=[
                TriggerBlock(id="tr_1", platform="state", entity_id="binary_sensor.smoke_alarm_sbs501459a3f8_00000001_smoke_status", to="on"),
                TriggerBlock(id="tr_2", platform="state", entity_id="binary_sensor.smoke_alarm_sbs501459a3f8_00000002_smoke_status", to="on"),
                TriggerBlock(id="tr_3", platform="state", entity_id="binary_sensor.smoke_alarm_sbs501459a3f8_00000003_smoke_status", to="on"),
                TriggerBlock(id="tr_4", platform="state", entity_id="binary_sensor.heat_alarm_sbs501459a3f8_00000004_heat_status", to="on"),
            ],
            conditions=[],
            actions=[
                ActionBlock(id="ac_1", action_type="service", service="siren.turn_on", entity_id="siren.smart_hub"),
                ActionBlock(id="ac_2", action_type="service", service="siren.turn_on", entity_id="siren.smart_hub_2"),
                ActionBlock(
                    id="ac_3",
                    action_type="service",
                    service="light.turn_on",
                    entity_id="light.k_17",
                    data={"brightness_pct": 100},
                ),
                ActionBlock(
                    id="ac_4",
                    action_type="notify",
                    service="notify.galaxy_s24_ultra",
                    data={
                        "title": "EMERGENCY: Smoke or Heat Alarm Triggered",
                        "message": "X-Sense safety alarm active! Smart Hub sirens engaged and pathway lighting at 100%.",
                        "data": {"priority": "high", "ttl": 0},
                    },
                ),
            ],
        ),
        AutomationRule(
            id="bp_away_porch_intrusion",
            alias="Away-Mode Porch & Driveway Intrusion Guard",
            description="When raushanarc is away and Porch Door opens, enable Model 3 Sentry Mode, flash Driveway lights, sound Hallway siren, and send critical alert.",
            category="security",
            enabled=True,
            mode="single",
            source="blueprint",
            triggers=[
                TriggerBlock(id="tr_1", platform="state", entity_id="binary_sensor.door_sensor_door", to="on"),
            ],
            conditions=[
                ConditionBlock(id="cd_1", condition="state", entity_id="person.raushanarc", state="not_home"),
            ],
            actions=[
                ActionBlock(id="ac_1", action_type="service", service="switch.turn_on", entity_id="switch.model_3_sentry_mode"),
                ActionBlock(
                    id="ac_2",
                    action_type="service",
                    service="light.turn_on",
                    entity_id="light.driveway_1",
                    data={"brightness_pct": 100},
                ),
                ActionBlock(id="ac_3", action_type="service", service="siren.turn_on", entity_id="siren.smart_hub"),
                ActionBlock(
                    id="ac_4",
                    action_type="notify",
                    service="notify.galaxy_s24_ultra",
                    data={
                        "title": "Security Alert: Porch Door Opened While Away",
                        "message": "Porch door contact triggered while raushanarc is away. Hallway siren & Model 3 Sentry enabled.",
                        "data": {"priority": "high", "ttl": 0},
                    },
                ),
            ],
        ),
        AutomationRule(
            id="bp_dehumidifier_2h_timer",
            alias="Master & Ensuite Dehumidifier 2-Hour Cycle",
            description="Automatically turn off Master Bedroom Dehumidifier after 2 hours of continuous runtime to conserve electricity.",
            category="climate_energy",
            enabled=True,
            mode="restart",
            source="blueprint",
            triggers=[
                TriggerBlock(id="tr_1", platform="state", entity_id="switch.dehumidifier", to="on", for_duration="02:00:00"),
            ],
            conditions=[],
            actions=[
                ActionBlock(id="ac_1", action_type="service", service="switch.turn_off", entity_id="switch.dehumidifier"),
                ActionBlock(
                    id="ac_2",
                    action_type="notify",
                    service="notify.galaxy_s24_ultra",
                    data={
                        "title": "Dehumidifier Cycle Complete",
                        "message": "Master Bedroom dehumidifier turned off automatically after 2 hours.",
                    },
                ),
            ],
        ),
    ]
