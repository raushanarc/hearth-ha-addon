from __future__ import annotations

import unittest

from backend.ai_engine import compile_natural_language
from backend.anomaly_detector import detect_anomalies
from backend.models import ConnectionSettings
from backend.sandbox import SandboxHomeAssistant


class TestAiAndAnomalies(unittest.TestCase):
    def setUp(self) -> None:
        self.sandbox = SandboxHomeAssistant()
        self.settings = ConnectionSettings(mode="sandbox", llm_provider="local")

    def test_nl_kitchen_motion_with_auto_off(self) -> None:
        res = compile_natural_language(
            "When motion is detected in the Kitchen after sunset, turn on Kitchen Smart Bulb 3 to 20% warm white and turn off after 3 minutes",
            self.sandbox.get_states(),
            self.settings,
        )
        rule = res["rule"]
        self.assertEqual(rule["category"], "lighting")
        self.assertEqual(rule["triggers"][0]["entity_id"], "binary_sensor.motion_sensor_motion")
        self.assertEqual(rule["conditions"][0]["condition"], "sun")
        self.assertEqual(rule["actions"][0]["entity_id"], "light.smart_bulb_3")
        self.assertEqual(rule["actions"][0]["data"]["brightness_pct"], 20)
        self.assertEqual(rule["actions"][1]["action_type"], "delay")
        self.assertEqual(rule["actions"][1]["delay"], "00:03:00")

    def test_nl_solis_and_tesla_model3(self) -> None:
        res = compile_natural_language(
            "When Solis battery exceeds 85% and Tesla Wall Connector is connected, set Model 3 charge current to 16A, start charging Model 3, and notify Galaxy S24 Ultra",
            self.sandbox.get_states(),
            self.settings,
        )
        rule = res["rule"]
        self.assertEqual(rule["category"], "climate_energy")
        self.assertEqual(rule["triggers"][0]["entity_id"], "sensor.energy_site_percentage_charged")
        self.assertEqual(rule["triggers"][0]["above"], 85.0)
        services = [a["service"] for a in rule["actions"]]
        self.assertIn("number.set_value", services)
        self.assertIn("switch.turn_on", services)
        self.assertIn("notify.galaxy_s24_ultra", services)

    def test_anomaly_detector_flags_and_resolves_haos_devices(self) -> None:
        anomalies = detect_anomalies(self.sandbox.get_states())
        titles = [a.title for a in anomalies]
        self.assertTrue(any("High EV Charge Draw" in t for t in titles))
        self.assertTrue(any("Thermal Loss" in t for t in titles))
        self.assertTrue(any("Safety Alarm Offline" in t for t in titles))
        self.assertTrue(any("Grease Filter" in t for t in titles))
        self.assertTrue(any("Low Sensor Battery" in t for t in titles))

        # Apply quick fixes: throttle Model 3 to 10A and pause heating
        self.sandbox.call_service("number", "set_value", "number.model_3_charge_current", {"value": 10})
        self.sandbox.call_service("climate", "set_hvac_mode", "climate.living_room_thermostat", {"hvac_mode": "off"})
        self.sandbox.call_service("climate", "set_hvac_mode", "climate.e3_vitodens_050_bhc_0822_heating", {"hvac_mode": "off"})
        self.sandbox.call_service("climate", "set_hvac_mode", "climate.kitchen_thermostat", {"hvac_mode": "off"})
        after = detect_anomalies(self.sandbox.get_states())
        after_titles = [a.title for a in after]
        self.assertFalse(any("High EV Charge Draw" in t for t in after_titles))
        self.assertFalse(any("Thermal Loss" in t for t in after_titles))


if __name__ == "__main__":
    unittest.main()
