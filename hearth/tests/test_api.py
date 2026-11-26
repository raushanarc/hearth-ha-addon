from __future__ import annotations

import json
import socket
import threading
import time
import unittest
import urllib.request

import uvicorn

from backend.app import app


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class TestApiIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.port = _free_port()
        cls.base = f"http://127.0.0.1:{cls.port}"
        config = uvicorn.Config(app, host="127.0.0.1", port=cls.port, log_level="error")
        cls.server = uvicorn.Server(config)
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()
        for _ in range(40):
            try:
                urllib.request.urlopen(f"{cls.base}/api/health", timeout=0.5)
                break
            except Exception:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.should_exit = True
        cls.thread.join(timeout=3)

    def _json(self, method: str, path: str, body: dict | None = None) -> dict:
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(
            f"{self.base}{path}",
            data=data,
            headers={"Content-Type": "application/json"},
            method=method,
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def test_health_inventory_states_rules_and_ai_endpoints(self) -> None:
        health = self._json("GET", "/api/health")
        self.assertEqual(health["status"], "ok")

        inv = self._json("GET", "/api/inventory")
        self.assertEqual(inv["total_entities"], 813)
        self.assertIn("Side Access", inv["areas"])

        states = self._json("GET", "/api/states")
        self.assertGreater(states["count"], 35)

        energy = self._json("GET", "/api/energy")
        self.assertGreater(energy["solis_soc_pct"], 0)

        anomalies = self._json("GET", "/api/anomalies")
        self.assertGreaterEqual(anomalies["count"], 3)

        compiled = self._json(
            "POST",
            "/api/ai/compile",
            {"prompt": "When Smoke Alarm 1 triggers, sound Hallway and Kitchen sirens and send a critical alert to Galaxy S24 Ultra"},
        )
        self.assertIn("siren.turn_on", compiled["yaml"])
        self.assertIn("notify.galaxy_s24_ultra", compiled["yaml"])

        saved = self._json("POST", "/api/rules", compiled["rule"])
        self.assertTrue(saved["saved"])

        dry = self._json("POST", "/api/rules/dry-run", compiled["rule"])
        self.assertIn("yaml_preview", dry)

        deleted = self._json("DELETE", f"/api/rules/{compiled['rule']['id']}")
        self.assertTrue(deleted["deleted"])


if __name__ == "__main__":
    unittest.main()
