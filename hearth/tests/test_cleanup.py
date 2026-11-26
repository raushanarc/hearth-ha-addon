from __future__ import annotations

import unittest

from backend.cleanup import analyze_haos_hygiene, generate_cleanup_script


class TestCleanupInspector(unittest.TestCase):
    def test_detects_tapo_matter_splits_unassigned_and_whitespace(self) -> None:
        audit = analyze_haos_hygiene()
        self.assertEqual(audit["total_entities"], 813)
        self.assertGreaterEqual(audit["counts"]["duplicates"], 25)
        self.assertGreaterEqual(audit["counts"]["unassigned_devices"], 10)
        self.assertGreaterEqual(audit["counts"]["naming_issues"], 7)

        dup_targets = {d["disable_entity_id"] for d in audit["duplicates"]}
        self.assertIn("light.tommy_2", dup_targets)
        self.assertIn("binary_sensor.door_sensor_door_2", dup_targets)
        self.assertIn("switch.pump_2", dup_targets)
        self.assertIn("notify.sm_s928b", dup_targets)
        self.assertIn("sensor.wall_connector_power", dup_targets)
        self.assertIn("media_player.lg_webos_tv_oled55g46ls_2", dup_targets)

        unassigned_names = {u["device"] for u in audit["unassigned_devices"]}
        self.assertIn("Energy Site", unassigned_names)
        self.assertIn("Heat Alarm(SBS501459A3F8_00000004)", unassigned_names)

        ws_names = {n["current_name"] for n in audit["naming_issues"]}
        self.assertIn("Tommy ", ws_names)
        self.assertIn("Dehumidifier ", ws_names)

    def test_generated_cleanup_script_is_valid_python(self) -> None:
        script = generate_cleanup_script(
            disable_entities=["light.tommy_2", "switch.pump_2"],
            area_assignments=[{"device": "Energy Site", "area": "Side Access", "entity_ids": ["sensor.energy_site_percentage_charged"]}],
            renames=[{"current_name": "Tommy ", "suggested_name": "Tommy"}],
        )
        # Ensure generated Python script compiles with zero syntax errors
        compile(script, "ha_cleanup.py", "exec")
        self.assertIn("config/entity_registry/update", script)
        self.assertIn("config/device_registry/update", script)
        self.assertIn("--apply", script)


if __name__ == "__main__":
    unittest.main()
