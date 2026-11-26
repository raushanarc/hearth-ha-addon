from __future__ import annotations

import json
import os
import socket
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path

import uvicorn

from backend.app import app
from backend.ha_client import HomeAssistantClient
from backend.models import ConnectionSettings

ROOT_DIR = Path(__file__).resolve().parent.parent


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


class TestMcpAndHaosAddon(unittest.TestCase):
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

    def _mcp(self, payload: dict, headers: dict | None = None) -> tuple[int, dict | None]:
        req = urllib.request.Request(
            f"{self.base}/mcp",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", **(headers or {})},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, (json.loads(raw) if raw else None)

    def test_supervisor_and_standard_ws_urls(self) -> None:
        sup_client = HomeAssistantClient(ConnectionSettings(ha_url="http://supervisor/core", ha_token="tok"))
        self.assertEqual(sup_client._ws_url(), "ws://supervisor/core/websocket")

        lan_client = HomeAssistantClient(ConnectionSettings(ha_url="http://homeassistant.local:8123", ha_token="tok"))
        self.assertEqual(lan_client._ws_url(), "ws://homeassistant.local:8123/api/websocket")

        tls_client = HomeAssistantClient(ConnectionSettings(ha_url="https://ha.tailnet.ts.net/", ha_token="tok"))
        self.assertEqual(tls_client._ws_url(), "wss://ha.tailnet.ts.net/api/websocket")

    def test_mcp_jsonrpc_lifecycle_tools_and_resources(self) -> None:
        with urllib.request.urlopen(f"{self.base}/mcp", timeout=5) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(info["name"], "hearth-ha")
        self.assertIn("hearth_get_anomalies", info["tools"])

        st, init_res = self._mcp({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
        self.assertEqual(st, 200)
        self.assertEqual(init_res["result"]["serverInfo"]["name"], "hearth-ha")

        st_notif, notif_body = self._mcp({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self.assertEqual(st_notif, 202)
        self.assertIsNone(notif_body)

        _, tools_res = self._mcp({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        self.assertEqual(len(tools_res["result"]["tools"]), 7)

        _, anom_res = self._mcp(
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "hearth_get_anomalies", "arguments": {}}}
        )
        self.assertFalse(anom_res["result"]["isError"])
        anom_data = json.loads(anom_res["result"]["content"][0]["text"])
        self.assertGreaterEqual(anom_data["count"], 3)

        _, cleanup_res = self._mcp(
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "hearth_cleanup_audit", "arguments": {}}}
        )
        cleanup_data = json.loads(cleanup_res["result"]["content"][0]["text"])
        self.assertGreaterEqual(cleanup_data["counts"]["duplicates"], 25)

        _, yaml_res = self._mcp(
            {"jsonrpc": "2.0", "id": 5, "method": "resources/read", "params": {"uri": "hearth://automations.yaml"}}
        )
        self.assertIn("bp_solis_tesla_surplus_charge", yaml_res["result"]["contents"][0]["text"])

    def test_mcp_bearer_token_protection(self) -> None:
        prev = os.environ.get("HEARTH_MCP_TOKEN")
        os.environ["HEARTH_MCP_TOKEN"] = "secret-test-token"
        try:
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._mcp({"jsonrpc": "2.0", "id": 1, "method": "ping"})
            self.assertEqual(ctx.exception.code, 401)

            st, res = self._mcp(
                {"jsonrpc": "2.0", "id": 1, "method": "ping"},
                headers={"Authorization": "Bearer secret-test-token"},
            )
            self.assertEqual(st, 200)
            self.assertEqual(res["result"], {})
        finally:
            if prev is None:
                os.environ.pop("HEARTH_MCP_TOKEN", None)
            else:
                os.environ["HEARTH_MCP_TOKEN"] = prev

    def test_addon_manifest_and_ingress_relative_paths(self) -> None:
        cfg_text = (ROOT_DIR / "config.yaml").read_text(encoding="utf-8")
        self.assertIn("ingress: true", cfg_text)
        self.assertIn("ingress_stream: true", cfg_text)
        self.assertIn("homeassistant_api: true", cfg_text)

        index_html = (ROOT_DIR / "frontend" / "index.html").read_text(encoding="utf-8")
        self.assertNotIn('href="/css/', index_html)
        self.assertNotIn('src="/js/', index_html)
        self.assertNotIn('href="/api/', index_html)

        api_js = (ROOT_DIR / "frontend" / "js" / "api.js").read_text(encoding="utf-8")
        self.assertNotIn('"/api/', api_js)
        self.assertNotIn("`/api/", api_js)


if __name__ == "__main__":
    unittest.main()
