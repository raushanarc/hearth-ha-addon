from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone
from typing import Any, Callable


def _iso_ago(minutes: int = 0) -> str:
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes)).isoformat()


class SandboxHomeAssistant:
    """In-memory Home Assistant state engine pre-seeded with the user's real HAOS entity IDs."""

    def __init__(self, on_event: Callable[[dict[str, Any]], None] | None = None):
        self._on_event = on_event
        self._states: dict[str, dict[str, Any]] = {}
        self._logbook: list[dict[str, Any]] = []
        self._seed_entities()

    def _seed_entities(self) -> None:
        initial = [
            # Sun & Weather
            {
                "entity_id": "sun.sun",
                "state": "below_horizon",
                "attributes": {
                    "friendly_name": "Sun",
                    "elevation": -9.6,
                    "azimuth": 261.4,
                    "next_rising": _iso_ago(-440),
                    "next_setting": _iso_ago(-1080),
                },
                "last_changed": _iso_ago(48),
                "last_updated": _iso_ago(4),
            },
            {
                "entity_id": "weather.forecast_home",
                "state": "partlycloudy",
                "attributes": {
                    "friendly_name": "Home Weather",
                    "temperature": 9.4,
                    "humidity": 78,
                    "wind_speed": 14.2,
                },
                "last_changed": _iso_ago(30),
                "last_updated": _iso_ago(10),
            },
            # Lighting (Real HAOS areas: Kitchen, Living Room, Porch, Master Bedroom, Bedroom, Studio)
            {
                "entity_id": "light.k_17",
                "state": "on",
                "attributes": {
                    "friendly_name": "Kitchen Ceiling C 1",
                    "area": "Kitchen",
                    "brightness": 184,
                    "color_temp_kelvin": 2900,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5500,
                },
                "last_changed": _iso_ago(36),
                "last_updated": _iso_ago(8),
            },
            {
                "entity_id": "light.k_18",
                "state": "on",
                "attributes": {
                    "friendly_name": "Kitchen Ceiling C 3",
                    "area": "Kitchen",
                    "brightness": 165,
                    "color_temp_kelvin": 2900,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5500,
                },
                "last_changed": _iso_ago(36),
                "last_updated": _iso_ago(8),
            },
            {
                "entity_id": "light.smart_bulb_3",
                "state": "on",
                "attributes": {
                    "friendly_name": "Smart Bulb 3 (Kitchen)",
                    "area": "Kitchen",
                    "brightness": 140,
                    "color_temp_kelvin": 2700,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5500,
                },
                "last_changed": _iso_ago(24),
                "last_updated": _iso_ago(24),
            },
            {
                "entity_id": "light.smart_bulb_1",
                "state": "on",
                "attributes": {
                    "friendly_name": "Smart Bulb 1 (Living Room)",
                    "area": "Living Room",
                    "brightness": 168,
                    "color_temp_kelvin": 2650,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5500,
                },
                "last_changed": _iso_ago(52),
                "last_updated": _iso_ago(15),
            },
            {
                "entity_id": "light.smart_bulb_4",
                "state": "off",
                "attributes": {
                    "friendly_name": "Smart Bulb 4 (Living Room)",
                    "area": "Living Room",
                    "brightness": 0,
                    "color_temp_kelvin": 2700,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5500,
                },
                "last_changed": _iso_ago(95),
                "last_updated": _iso_ago(95),
            },
            {
                "entity_id": "light.driveway_1",
                "state": "on",
                "attributes": {
                    "friendly_name": "Driveway 1 (Porch)",
                    "area": "Porch",
                    "brightness": 195,
                    "color_temp_kelvin": 3000,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5000,
                },
                "last_changed": _iso_ago(48),
                "last_updated": _iso_ago(48),
            },
            {
                "entity_id": "light.driveway_2",
                "state": "on",
                "attributes": {
                    "friendly_name": "Driveway 2 (Porch)",
                    "area": "Porch",
                    "brightness": 195,
                    "color_temp_kelvin": 3000,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5000,
                },
                "last_changed": _iso_ago(48),
                "last_updated": _iso_ago(48),
            },
            {
                "entity_id": "light.smart_bulb_2",
                "state": "off",
                "attributes": {
                    "friendly_name": "Smart Bulb 2 (Porch)",
                    "area": "Porch",
                    "brightness": 0,
                    "color_temp_kelvin": 2700,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5000,
                },
                "last_changed": _iso_ago(110),
                "last_updated": _iso_ago(110),
            },
            {
                "entity_id": "light.tommy",
                "state": "off",
                "attributes": {
                    "friendly_name": "Tommy (Master Bedroom)",
                    "area": "Master Bedroom",
                    "brightness": 0,
                    "color_temp_kelvin": 2400,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5000,
                },
                "last_changed": _iso_ago(130),
                "last_updated": _iso_ago(130),
            },
            {
                "entity_id": "light.ikeal_floor_lamp",
                "state": "off",
                "attributes": {
                    "friendly_name": "Ikea Floor Lamp (Bedroom)",
                    "area": "Bedroom",
                    "brightness": 0,
                    "color_temp_kelvin": 2500,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 5000,
                },
                "last_changed": _iso_ago(160),
                "last_updated": _iso_ago(160),
            },
            {
                "entity_id": "light.studio_light",
                "state": "on",
                "attributes": {
                    "friendly_name": "Studio Light",
                    "area": "Backyard",
                    "brightness": 210,
                    "color_temp_kelvin": 4200,
                    "min_color_temp_kelvin": 2200,
                    "max_color_temp_kelvin": 6000,
                },
                "last_changed": _iso_ago(64),
                "last_updated": _iso_ago(12),
            },
            {
                "entity_id": "light.kitchen_hood_functional_light",
                "state": "off",
                "attributes": {
                    "friendly_name": "Kitchen Hood Light",
                    "area": "Kitchen",
                    "brightness": 0,
                    "color_temp_kelvin": 4000,
                },
                "last_changed": _iso_ago(80),
                "last_updated": _iso_ago(80),
            },
            # Scenes
            {
                "entity_id": "scene.kitchen_cooking",
                "state": "scening",
                "attributes": {"friendly_name": "Kitchen Cooking Bright"},
                "last_changed": _iso_ago(90),
                "last_updated": _iso_ago(90),
            },
            {
                "entity_id": "scene.evening_exterior_deco",
                "state": "scening",
                "attributes": {"friendly_name": "Evening Driveway & Deco"},
                "last_changed": _iso_ago(48),
                "last_updated": _iso_ago(48),
            },
            {
                "entity_id": "scene.goodnight_lockdown",
                "state": "scening",
                "attributes": {"friendly_name": "Goodnight All Off + Lock Model 3"},
                "last_changed": _iso_ago(600),
                "last_updated": _iso_ago(600),
            },
            # Presence & Trackers
            {
                "entity_id": "person.raushanarc",
                "state": "home",
                "attributes": {"friendly_name": "raushanarc", "source": "device_tracker.galaxy_s24_ultra"},
                "last_changed": _iso_ago(125),
                "last_updated": _iso_ago(3),
            },
            {
                "entity_id": "device_tracker.galaxy_s24_ultra",
                "state": "home",
                "attributes": {"friendly_name": "Galaxy S24 Ultra", "battery_level": 76},
                "last_changed": _iso_ago(125),
                "last_updated": _iso_ago(3),
            },
            {
                "entity_id": "device_tracker.ipad",
                "state": "home",
                "attributes": {"friendly_name": "iPad", "battery_level": 88},
                "last_changed": _iso_ago(300),
                "last_updated": _iso_ago(10),
            },
            {
                "entity_id": "device_tracker.model_3_location",
                "state": "home",
                "attributes": {"friendly_name": "Model 3 Location", "area": "Parking"},
                "last_changed": _iso_ago(125),
                "last_updated": _iso_ago(5),
            },
            # Viessmann E3 Vitodens 050 Boiler + Zone Thermostats
            {
                "entity_id": "climate.e3_vitodens_050_bhc_0822_heating",
                "state": "heat",
                "attributes": {
                    "friendly_name": "Vitodens 050-W Boiler Heating",
                    "area": "Kitchen",
                    "current_temperature": 20.4,
                    "temperature": 21.5,
                    "min_temp": 14.0,
                    "max_temp": 26.0,
                    "hvac_modes": ["off", "heat", "auto"],
                    "hvac_action": "heating",
                    "current_humidity": 48,
                },
                "last_changed": _iso_ago(40),
                "last_updated": _iso_ago(2),
            },
            {
                "entity_id": "water_heater.e3_vitodens_050_bhc_0822_domestic_hot_water",
                "state": "on",
                "attributes": {
                    "friendly_name": "Vitodens Domestic Hot Water",
                    "area": "Kitchen",
                    "current_temperature": 51.0,
                    "temperature": 55.0,
                },
                "last_changed": _iso_ago(90),
                "last_updated": _iso_ago(5),
            },
            {
                "entity_id": "binary_sensor.e3_vitodens_050_bhc_0822_burner",
                "state": "on",
                "attributes": {"friendly_name": "Vitodens Burner", "area": "Kitchen"},
                "last_changed": _iso_ago(18),
                "last_updated": _iso_ago(2),
            },
            {
                "entity_id": "sensor.e3_vitodens_050_bhc_0822_heating_gas_consumption_today",
                "state": "3.8",
                "attributes": {"friendly_name": "Heating Gas Today", "unit_of_measurement": "m³", "area": "Kitchen"},
                "last_changed": _iso_ago(10),
                "last_updated": _iso_ago(2),
            },
            {
                "entity_id": "sensor.e3_vitodens_050_bhc_0822_boiler_supply_temperature",
                "state": "56.2",
                "attributes": {"friendly_name": "Boiler Supply Temp", "unit_of_measurement": "°C", "area": "Kitchen"},
                "last_changed": _iso_ago(6),
                "last_updated": _iso_ago(2),
            },
            {
                "entity_id": "climate.living_room_thermostat",
                "state": "heat",
                "attributes": {
                    "friendly_name": "Living Room Thermostat",
                    "area": "Living Room",
                    "current_temperature": 20.6,
                    "temperature": 21.5,
                    "hvac_modes": ["off", "heat", "auto"],
                    "hvac_action": "heating",
                },
                "last_changed": _iso_ago(35),
                "last_updated": _iso_ago(3),
            },
            {
                "entity_id": "climate.kitchen_thermostat",
                "state": "heat",
                "attributes": {
                    "friendly_name": "Kitchen Thermostat",
                    "area": "Kitchen",
                    "current_temperature": 20.1,
                    "temperature": 20.5,
                    "hvac_modes": ["off", "heat", "auto"],
                    "hvac_action": "idle",
                },
                "last_changed": _iso_ago(60),
                "last_updated": _iso_ago(5),
            },
            {
                "entity_id": "climate.corridor_thermostat",
                "state": "auto",
                "attributes": {
                    "friendly_name": "Corridor Thermostat",
                    "area": "Hallway",
                    "current_temperature": 18.9,
                    "temperature": 19.0,
                    "hvac_modes": ["off", "heat", "auto"],
                    "hvac_action": "idle",
                },
                "last_changed": _iso_ago(95),
                "last_updated": _iso_ago(5),
            },
            {
                "entity_id": "climate.attic_thermostat",
                "state": "off",
                "attributes": {
                    "friendly_name": "Attic Thermostat",
                    "area": "Attic",
                    "current_temperature": 16.4,
                    "temperature": 18.0,
                    "hvac_modes": ["off", "heat", "auto"],
                    "hvac_action": "idle",
                },
                "last_changed": _iso_ago(240),
                "last_updated": _iso_ago(15),
            },
            {
                "entity_id": "sensor.attic_thermostat_battery",
                "state": "16",
                "attributes": {
                    "friendly_name": "Attic Thermostat Battery",
                    "area": "Attic",
                    "device_class": "battery",
                    "unit_of_measurement": "%",
                },
                "last_changed": _iso_ago(240),
                "last_updated": _iso_ago(20),
            },
            # Solis Hybrid Inverter & Battery (Side Access)
            {
                "entity_id": "sensor.energy_site_percentage_charged",
                "state": "31",
                "attributes": {
                    "friendly_name": "Solis Home Battery SOC",
                    "area": "Side Access",
                    "device_class": "battery",
                    "unit_of_measurement": "%",
                },
                "last_changed": _iso_ago(6),
                "last_updated": _iso_ago(1),
            },
            {
                "entity_id": "select.inverter_control_6031042244290069_storage_mode",
                "state": "Self-Use",
                "attributes": {
                    "friendly_name": "Solis Storage Mode",
                    "area": "Side Access",
                    "options": ["Self-Use", "Feed-in Priority", "Backup Mode", "Off-Grid"],
                },
                "last_changed": _iso_ago(180),
                "last_updated": _iso_ago(10),
            },
            {
                "entity_id": "switch.side_access_inverter_control_6031042244290069_grid_peak_shaving",
                "state": "off",
                "attributes": {"friendly_name": "Solis Grid Peak Shaving", "area": "Side Access"},
                "last_changed": _iso_ago(300),
                "last_updated": _iso_ago(300),
            },
            {
                "entity_id": "switch.inverter_control_6031042244290069_allow_grid_charging",
                "state": "on",
                "attributes": {"friendly_name": "Solis Allow Grid Charging", "area": "Side Access"},
                "last_changed": _iso_ago(300),
                "last_updated": _iso_ago(300),
            },
            {
                "entity_id": "switch.inverter_control_6031042244290069_allow_export",
                "state": "on",
                "attributes": {"friendly_name": "Solis Allow Export", "area": "Side Access"},
                "last_changed": _iso_ago(600),
                "last_updated": _iso_ago(600),
            },
            {
                "entity_id": "number.inverter_control_6031042244290069_battery_reserve_soc",
                "state": "20",
                "attributes": {"friendly_name": "Solis Battery Reserve SOC", "unit_of_measurement": "%", "min": 10, "max": 80},
                "last_changed": _iso_ago(600),
                "last_updated": _iso_ago(600),
            },
            # Tesla Wall Connector + Tesla Model 3
            {
                "entity_id": "binary_sensor.tesla_wall_connector_vehicle_connected",
                "state": "on",
                "attributes": {"friendly_name": "Wall Connector Vehicle Connected", "area": "Side Access", "device_class": "plug"},
                "last_changed": _iso_ago(35),
                "last_updated": _iso_ago(1),
            },
            {
                "entity_id": "sensor.tesla_wall_connector_total_power",
                "state": "7240",
                "attributes": {
                    "friendly_name": "Tesla Wall Connector Power",
                    "area": "Side Access",
                    "unit_of_measurement": "W",
                    "device_class": "power",
                },
                "last_changed": _iso_ago(4),
                "last_updated": _iso_ago(1),
            },
            {
                "entity_id": "sensor.tesla_wall_connector_session_energy",
                "state": "11.6",
                "attributes": {
                    "friendly_name": "Wall Connector Session Energy",
                    "area": "Side Access",
                    "unit_of_measurement": "kWh",
                    "device_class": "energy",
                },
                "last_changed": _iso_ago(4),
                "last_updated": _iso_ago(1),
            },
            {
                "entity_id": "sensor.model_3_battery_level",
                "state": "64",
                "attributes": {"friendly_name": "Model 3 Battery Level", "area": "Parking", "unit_of_measurement": "%"},
                "last_changed": _iso_ago(8),
                "last_updated": _iso_ago(1),
            },
            {
                "entity_id": "switch.model_3_charge",
                "state": "on",
                "attributes": {"friendly_name": "Model 3 Charging", "area": "Parking", "current_power_w": 7240, "sheddable": True},
                "last_changed": _iso_ago(35),
                "last_updated": _iso_ago(1),
            },
            {
                "entity_id": "number.model_3_charge_current",
                "state": "32",
                "attributes": {"friendly_name": "Model 3 Charge Current", "area": "Parking", "unit_of_measurement": "A", "min": 5, "max": 32},
                "last_changed": _iso_ago(35),
                "last_updated": _iso_ago(1),
            },
            {
                "entity_id": "number.model_3_charge_limit",
                "state": "80",
                "attributes": {"friendly_name": "Model 3 Charge Limit", "area": "Parking", "unit_of_measurement": "%", "min": 50, "max": 100},
                "last_changed": _iso_ago(180),
                "last_updated": _iso_ago(180),
            },
            {
                "entity_id": "lock.model_3_lock",
                "state": "locked",
                "attributes": {"friendly_name": "Model 3 Doors Lock", "area": "Parking"},
                "last_changed": _iso_ago(120),
                "last_updated": _iso_ago(120),
            },
            {
                "entity_id": "switch.model_3_sentry_mode",
                "state": "on",
                "attributes": {"friendly_name": "Model 3 Sentry Mode", "area": "Parking"},
                "last_changed": _iso_ago(120),
                "last_updated": _iso_ago(120),
            },
            {
                "entity_id": "climate.model_3_climate",
                "state": "off",
                "attributes": {
                    "friendly_name": "Model 3 Cabin Climate",
                    "area": "Parking",
                    "current_temperature": 11.0,
                    "temperature": 21.0,
                    "hvac_modes": ["off", "heat_cool"],
                },
                "last_changed": _iso_ago(125),
                "last_updated": _iso_ago(125),
            },
            # Dehumidifiers, Hot Press Pump, Deco Switches, Tapo P304M & P110
            {
                "entity_id": "switch.dehumidifier",
                "state": "on",
                "attributes": {"friendly_name": "Dehumidifier (Master Bedroom)", "area": "Master Bedroom", "current_power_w": 240, "sheddable": True},
                "last_changed": _iso_ago(55),
                "last_updated": _iso_ago(5),
            },
            {
                "entity_id": "switch.mini_dehumidifier",
                "state": "off",
                "attributes": {"friendly_name": "Mini Dehumidifier (Ensuite)", "area": "Ensuite", "current_power_w": 0, "sheddable": True},
                "last_changed": _iso_ago(140),
                "last_updated": _iso_ago(140),
            },
            {
                "entity_id": "switch.pump",
                "state": "off",
                "attributes": {"friendly_name": "Hot Press Pump", "area": "Hot press", "current_power_w": 0},
                "last_changed": _iso_ago(200),
                "last_updated": _iso_ago(200),
            },
            {
                "entity_id": "switch.front_deco_light",
                "state": "on",
                "attributes": {"friendly_name": "Front Deco Light", "current_power_w": 35},
                "last_changed": _iso_ago(48),
                "last_updated": _iso_ago(48),
            },
            {
                "entity_id": "switch.hut_deco_light",
                "state": "on",
                "attributes": {"friendly_name": "Hut Deco Light (Backyard)", "area": "Backyard", "current_power_w": 42},
                "last_changed": _iso_ago(48),
                "last_updated": _iso_ago(48),
            },
            {
                "entity_id": "switch.studio_deco_light",
                "state": "off",
                "attributes": {"friendly_name": "Studio Deco Light (Backyard)", "area": "Backyard", "current_power_w": 0},
                "last_changed": _iso_ago(180),
                "last_updated": _iso_ago(180),
            },
            {
                "entity_id": "switch.bedroom_unnamed_p304m_projector",
                "state": "off",
                "attributes": {"friendly_name": "Bedroom P304M Projector", "area": "Bedroom", "current_power_w": 0},
                "last_changed": _iso_ago(220),
                "last_updated": _iso_ago(220),
            },
            {
                "entity_id": "switch.bedroom_unnamed_p304m_printer",
                "state": "on",
                "attributes": {"friendly_name": "Bedroom P304M Printer", "area": "Bedroom", "current_power_w": 18},
                "last_changed": _iso_ago(400),
                "last_updated": _iso_ago(20),
            },
            {
                "entity_id": "switch.tp_link_p110_uk",
                "state": "on",
                "attributes": {"friendly_name": "TP-Link P110 (UK)", "current_power_w": 145, "sheddable": True},
                "last_changed": _iso_ago(110),
                "last_updated": _iso_ago(10),
            },
            # Security: Smart Hub Sirens, Contact/Motion, Cameras, Smoke & Heat Alarms
            {
                "entity_id": "siren.smart_hub",
                "state": "off",
                "attributes": {"friendly_name": "Hallway Smart Hub Siren", "area": "Hallway"},
                "last_changed": _iso_ago(1440),
                "last_updated": _iso_ago(60),
            },
            {
                "entity_id": "siren.smart_hub_2",
                "state": "off",
                "attributes": {"friendly_name": "Kitchen Smart Hub Siren", "area": "Kitchen"},
                "last_changed": _iso_ago(1440),
                "last_updated": _iso_ago(60),
            },
            {
                "entity_id": "binary_sensor.door_sensor_door",
                "state": "on",
                "attributes": {"friendly_name": "Porch Door Sensor", "area": "Porch", "device_class": "door"},
                "last_changed": _iso_ago(9),
                "last_updated": _iso_ago(9),
            },
            {
                "entity_id": "binary_sensor.motion_sensor_motion",
                "state": "off",
                "attributes": {"friendly_name": "Kitchen Motion Sensor", "area": "Kitchen", "device_class": "motion"},
                "last_changed": _iso_ago(16),
                "last_updated": _iso_ago(16),
            },
            {
                "entity_id": "binary_sensor.front_motion",
                "state": "off",
                "attributes": {"friendly_name": "Front Yard Camera Motion", "area": "Front Yard", "device_class": "motion"},
                "last_changed": _iso_ago(32),
                "last_updated": _iso_ago(32),
            },
            {
                "entity_id": "binary_sensor.car_motion",
                "state": "off",
                "attributes": {"friendly_name": "Car Camera Motion", "area": "Living Room", "device_class": "motion"},
                "last_changed": _iso_ago(55),
                "last_updated": _iso_ago(55),
            },
            {
                "entity_id": "switch.door_person_detection",
                "state": "on",
                "attributes": {"friendly_name": "Porch Door Camera Person Detection", "area": "Porch"},
                "last_changed": _iso_ago(1440),
                "last_updated": _iso_ago(60),
            },
            {
                "entity_id": "switch.front_yard_front_person_detection",
                "state": "on",
                "attributes": {"friendly_name": "Front Yard Camera Person Detection", "area": "Front Yard"},
                "last_changed": _iso_ago(1440),
                "last_updated": _iso_ago(60),
            },
            {
                "entity_id": "switch.back_person_detection",
                "state": "on",
                "attributes": {"friendly_name": "Backyard Camera Person Detection", "area": "Backyard"},
                "last_changed": _iso_ago(1440),
                "last_updated": _iso_ago(60),
            },
            {
                "entity_id": "switch.hallway_person_detection",
                "state": "off",
                "attributes": {"friendly_name": "Hallway Camera Person Detection", "area": "Hallway"},
                "last_changed": _iso_ago(125),
                "last_updated": _iso_ago(125),
            },
            # X-Sense Smoke & Heat Alarms (SBS501459A3F8)
            {
                "entity_id": "binary_sensor.smoke_alarm_sbs501459a3f8_00000001_smoke_status",
                "state": "off",
                "attributes": {"friendly_name": "Smoke Alarm #1", "device_class": "smoke"},
                "last_changed": _iso_ago(4320),
                "last_updated": _iso_ago(15),
            },
            {
                "entity_id": "binary_sensor.smoke_alarm_sbs501459a3f8_00000002_smoke_status",
                "state": "off",
                "attributes": {"friendly_name": "Smoke Alarm #2", "device_class": "smoke"},
                "last_changed": _iso_ago(4320),
                "last_updated": _iso_ago(15),
            },
            {
                "entity_id": "binary_sensor.smoke_alarm_sbs501459a3f8_00000003_smoke_status",
                "state": "off",
                "attributes": {"friendly_name": "Smoke Alarm #3", "device_class": "smoke"},
                "last_changed": _iso_ago(4320),
                "last_updated": _iso_ago(15),
            },
            {
                "entity_id": "binary_sensor.heat_alarm_sbs501459a3f8_00000004_heat_status",
                "state": "off",
                "attributes": {"friendly_name": "Kitchen Heat Alarm #4", "device_class": "heat"},
                "last_changed": _iso_ago(4320),
                "last_updated": _iso_ago(15),
            },
            {
                "entity_id": "binary_sensor.smoke_alarm_sbs501459a3f8_00000003_online_status",
                "state": "off",
                "attributes": {"friendly_name": "Smoke Alarm #3 Online Status", "device_class": "connectivity"},
                "last_changed": _iso_ago(140),
                "last_updated": _iso_ago(140),
            },
            # Appliances, Consumables & Router
            {
                "entity_id": "sensor.hood_grease_filter_max_saturation_nearly_reached",
                "state": "on",
                "attributes": {"friendly_name": "Kitchen Hood Grease Filter Near Max", "area": "Kitchen"},
                "last_changed": _iso_ago(420),
                "last_updated": _iso_ago(30),
            },
            {
                "entity_id": "sensor.hp_deskjet_2600_series_black_ink",
                "state": "12",
                "attributes": {"friendly_name": "HP DeskJet 2600 Black Ink", "area": "Bedroom", "unit_of_measurement": "%"},
                "last_changed": _iso_ago(720),
                "last_updated": _iso_ago(60),
            },
            {
                "entity_id": "vacuum.ecodeebot",
                "state": "docked",
                "attributes": {"friendly_name": "Ecovacs Deebot", "battery_level": 100},
                "last_changed": _iso_ago(360),
                "last_updated": _iso_ago(20),
            },
            {
                "entity_id": "media_player.lg_webos_tv_oled55g46ls",
                "state": "off",
                "attributes": {"friendly_name": "LG OLED55G46LS TV"},
                "last_changed": _iso_ago(180),
                "last_updated": _iso_ago(30),
            },
            {
                "entity_id": "binary_sensor.sagemcom_f5685lgb_wan_status",
                "state": "on",
                "attributes": {"friendly_name": "Sagemcom Router WAN", "device_class": "connectivity"},
                "last_changed": _iso_ago(2880),
                "last_updated": _iso_ago(5),
            },
        ]
        for item in initial:
            self._states[item["entity_id"]] = item

        self._logbook = [
            {"when": _iso_ago(4), "entity_id": "sensor.tesla_wall_connector_total_power", "name": "Tesla Wall Connector", "state": "7240 W", "message": "charging Model 3 at 32 A while Solis battery at 31%"},
            {"when": _iso_ago(9), "entity_id": "binary_sensor.door_sensor_door", "name": "Porch Door Sensor", "state": "open", "message": "opened while Vitodens / Living Room heating active"},
            {"when": _iso_ago(18), "entity_id": "binary_sensor.e3_vitodens_050_bhc_0822_burner", "name": "Vitodens 050-W Burner", "state": "on", "message": "ignited (supply 56.2°C, 3.8 m³ gas today)"},
            {"when": _iso_ago(48), "entity_id": "light.driveway_1", "name": "Driveway 1 & 2", "state": "on", "message": "sunset exterior lighting routine activated"},
            {"when": _iso_ago(125), "entity_id": "person.raushanarc", "name": "raushanarc", "state": "home", "message": "arrived home via Galaxy S24 Ultra"},
        ]

    def test_connection(self) -> dict[str, Any]:
        return {
            "ok": True,
            "message": "Preview Sandbox seeded with your 813-entity HAOS inventory (configure HA URL + Token to go live).",
            "location_name": "raushanarc HAOS Home",
            "version": "HAOS Preview (813 entities)",
            "time_zone": "Europe/Dublin",
            "unit_system": {"temperature": "°C", "energy": "kWh", "power": "W"},
            "latency_ms": 1.1,
        }

    def get_states(self) -> list[dict[str, Any]]:
        return list(self._states.values())

    def get_logbook(self) -> list[dict[str, Any]]:
        return list(self._logbook[:40])

    def get_energy_24h(self) -> list[dict[str, Any]]:
        """24-hour household + Tesla Wall Connector + Solis solar generation profile."""
        points: list[dict[str, Any]] = []
        ev_on = self._states.get("switch.model_3_charge", {}).get("state") == "on"
        ev_amps = float(self._states.get("number.model_3_charge_current", {}).get("state", "32"))
        ev_kw = round((ev_amps * 230.0) / 1000.0, 2) if ev_on else 0.0

        for hour in range(24):
            if 17 <= hour <= 19:
                tariff = "peak"
                rate = 0.42
            elif 8 <= hour < 17 or 20 <= hour <= 22:
                tariff = "mid"
                rate = 0.28
            else:
                tariff = "off_peak"
                rate = 0.12

            base_kw = 0.65 + 0.35 * math.sin((hour - 6) * math.pi / 12) ** 2
            if 7 <= hour <= 9:
                base_kw += 1.05
            elif 17 <= hour <= 19:
                base_kw += 1.8 + (ev_kw * 0.55 if hour == 18 else 0.0)
            elif 2 <= hour <= 5:
                base_kw += 2.6  # Night-rate Solis battery / EV window

            solar_kw = 0.0
            if 8 <= hour <= 17:
                solar_kw = round(max(0.0, 4.6 * math.sin((hour - 7.5) * math.pi / 10.5)), 2)

            points.append(
                {
                    "hour": f"{hour:02d}:00",
                    "load_kw": round(base_kw, 2),
                    "solar_kw": solar_kw,
                    "tariff": tariff,
                    "rate": rate,
                }
            )
        return points

    def _emit_change(self, entity: dict[str, Any], old_state: str | None, note: str = "") -> None:
        now = datetime.now(timezone.utc).isoformat()
        entity["last_updated"] = now
        if old_state != entity["state"]:
            entity["last_changed"] = now
        self._logbook.insert(
            0,
            {
                "when": now,
                "entity_id": entity["entity_id"],
                "name": entity.get("attributes", {}).get("friendly_name", entity["entity_id"]),
                "state": entity["state"],
                "message": note or f"changed to {entity['state']}",
            },
        )
        self._logbook = self._logbook[:60]
        if self._on_event:
            self._on_event(
                {
                    "type": "state_changed",
                    "entity_id": entity["entity_id"],
                    "old_state": old_state,
                    "new_state": entity,
                    "timestamp": now,
                }
            )

    def _recompute_wall_connector(self) -> None:
        ev_sw = self._states.get("switch.model_3_charge")
        ev_cur = self._states.get("number.model_3_charge_current")
        wc = self._states.get("sensor.tesla_wall_connector_total_power")
        if not (ev_sw and ev_cur and wc):
            return
        old = wc["state"]
        if ev_sw["state"] == "on":
            amps = max(5, min(32, int(float(ev_cur["state"]))))
            watts = amps * 226
            ev_sw["attributes"]["current_power_w"] = watts
            wc["state"] = str(watts)
        else:
            ev_sw["attributes"]["current_power_w"] = 0
            wc["state"] = "0"
        if old != wc["state"]:
            self._emit_change(wc, old, f"wall connector power -> {wc['state']} W")

    def call_service(
        self,
        domain: str,
        service: str,
        entity_id: str | None = None,
        data: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload = dict(data or {})
        if domain == "notify":
            now = datetime.now(timezone.utc).isoformat()
            msg = payload.get("message", "Test notification")
            title = payload.get("title", "Home Assistant")
            self._logbook.insert(
                0,
                {
                    "when": now,
                    "entity_id": f"{domain}.{service}",
                    "name": title,
                    "state": "sent",
                    "message": f"[{service}] {msg}",
                },
            )
            return {"ok": True, "sandbox": True, "notified": {"target": f"{domain}.{service}", "title": title, "message": msg}}

        if domain == "scene" and service == "turn_on" and entity_id:
            if entity_id == "scene.kitchen_cooking":
                for eid in ("light.k_17", "light.k_18", "light.smart_bulb_3", "light.kitchen_hood_functional_light"):
                    self.call_service("light", "turn_on", eid, {"brightness_pct": 95, "color_temp_kelvin": 4200})
            elif entity_id == "scene.evening_exterior_deco":
                self.call_service("light", "turn_on", "light.driveway_1", {"brightness_pct": 75, "color_temp_kelvin": 2900})
                self.call_service("light", "turn_on", "light.driveway_2", {"brightness_pct": 75, "color_temp_kelvin": 2900})
                self.call_service("switch", "turn_on", "switch.front_deco_light")
                self.call_service("switch", "turn_on", "switch.hut_deco_light")
                self.call_service("switch", "turn_on", "switch.studio_deco_light")
            elif entity_id == "scene.goodnight_lockdown":
                for eid in list(self._states):
                    if eid.startswith("light."):
                        self.call_service("light", "turn_off", eid)
                self.call_service("lock", "lock", "lock.model_3_lock")
                self.call_service("switch", "turn_on", "switch.model_3_sentry_mode")
            return {"ok": True, "sandbox": True, "scene": entity_id}

        if not entity_id or entity_id not in self._states:
            return {"ok": True, "sandbox": True, "note": f"Simulated {domain}.{service}"}

        ent = self._states[entity_id]
        old = ent["state"]

        if domain in ("light", "switch", "siren", "homeassistant"):
            if service == "turn_on":
                ent["state"] = "on"
                if domain == "light":
                    attrs = ent.setdefault("attributes", {})
                    if "brightness_pct" in payload:
                        attrs["brightness"] = max(1, min(255, round(float(payload["brightness_pct"]) * 2.55)))
                    elif "brightness" in payload:
                        attrs["brightness"] = int(payload["brightness"])
                    elif not attrs.get("brightness"):
                        attrs["brightness"] = 180
                    if "color_temp_kelvin" in payload:
                        attrs["color_temp_kelvin"] = int(payload["color_temp_kelvin"])
                self._emit_change(ent, old, "turned on")
            elif service == "turn_off":
                ent["state"] = "off"
                if domain == "light":
                    ent.setdefault("attributes", {})["brightness"] = 0
                self._emit_change(ent, old, "turned off")
            elif service == "toggle":
                return self.call_service(domain, "turn_off" if old == "on" else "turn_on", entity_id, payload)
            if entity_id == "switch.model_3_charge":
                self._recompute_wall_connector()
        elif domain == "climate":
            attrs = ent.setdefault("attributes", {})
            if service == "set_temperature" and "temperature" in payload:
                attrs["temperature"] = round(float(payload["temperature"]), 1)
                if ent["state"] == "off":
                    ent["state"] = "heat"
                self._emit_change(ent, old, f"setpoint -> {attrs['temperature']}°C")
            elif service == "set_hvac_mode" and "hvac_mode" in payload:
                ent["state"] = str(payload["hvac_mode"])
                attrs["hvac_action"] = "heating" if ent["state"] == "heat" else "idle"
                self._emit_change(ent, old, f"HVAC mode -> {ent['state']}")
        elif domain == "water_heater":
            attrs = ent.setdefault("attributes", {})
            if service == "set_temperature" and "temperature" in payload:
                attrs["temperature"] = round(float(payload["temperature"]), 1)
                self._emit_change(ent, old, f"hot water target -> {attrs['temperature']}°C")
            elif service in ("turn_on", "turn_off"):
                ent["state"] = "on" if service == "turn_on" else "off"
                self._emit_change(ent, old, f"hot water -> {ent['state']}")
        elif domain == "number" and service == "set_value" and "value" in payload:
            ent["state"] = str(int(float(payload["value"])))
            self._emit_change(ent, old, f"set to {ent['state']}")
            if entity_id == "number.model_3_charge_current":
                self._recompute_wall_connector()
        elif domain == "select" and service == "select_option" and "option" in payload:
            ent["state"] = str(payload["option"])
            self._emit_change(ent, old, f"selected {ent['state']}")
        elif domain == "lock":
            if service == "lock":
                ent["state"] = "locked"
                self._emit_change(ent, old, "locked")
            elif service == "unlock":
                ent["state"] = "unlocked"
                self._emit_change(ent, old, "unlocked")
        elif domain == "vacuum":
            if service == "start":
                ent["state"] = "cleaning"
                self._emit_change(ent, old, "started cleaning")
            elif service in ("return_to_base", "stop"):
                ent["state"] = "docked"
                self._emit_change(ent, old, "returning to dock")
        elif domain == "binary_sensor" and service == "simulate_state":
            ent["state"] = str(payload.get("state", "off" if old == "on" else "on"))
            self._emit_change(ent, old, f"sensor simulated -> {ent['state']}")

        return {"ok": True, "sandbox": True, "entity": ent}
