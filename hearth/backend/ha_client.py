from __future__ import annotations

import json
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

import websocket

from backend.models import AutomationRule, ConnectionSettings
from backend.yaml_compiler import ha_dict_to_rule, rule_to_ha_dict


class HAAPIError(RuntimeError):
    def __init__(self, message: str, status_code: int = 502):
        super().__init__(message)
        self.status_code = status_code


class HomeAssistantClient:
    """Real Home Assistant REST + WebSocket API client."""

    def __init__(self, settings: ConnectionSettings, on_event: Callable[[dict[str, Any]], None] | None = None):
        self.settings = settings
        self._on_event = on_event
        self._ws_thread: threading.Thread | None = None
        self._ws_stop = threading.Event()
        self._ws_connected = False
        self._ws_last_error: str | None = None
        self._ws_app: websocket.WebSocketApp | None = None
        self._state_cache: dict[str, dict[str, Any]] = {}
        self._cache_lock = threading.Lock()

    @property
    def ws_connected(self) -> bool:
        return self._ws_connected

    @property
    def ws_last_error(self) -> str | None:
        return self._ws_last_error

    def _ssl_context(self) -> ssl.SSLContext | None:
        if not self.settings.ha_url.startswith("https://"):
            return None
        if self.settings.verify_ssl:
            return ssl.create_default_context()
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    def _request(
        self,
        method: str,
        path: str,
        payload: dict[str, Any] | list[Any] | None = None,
        timeout: float = 10.0,
    ) -> Any:
        if not self.settings.ha_url or not self.settings.ha_token:
            raise HAAPIError("Home Assistant URL and Long-Lived Access Token must be configured.", 400)

        url = f"{self.settings.ha_url.rstrip('/')}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {
            "Authorization": f"Bearer {self.settings.ha_token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=self._ssl_context()) as resp:
                body = resp.read().decode("utf-8")
                if not body:
                    return {}
                return json.loads(body)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            if exc.code == 401:
                raise HAAPIError("Authentication failed (401). Check your Long-Lived Access Token.", 401) from exc
            if exc.code == 404:
                raise HAAPIError(f"Home Assistant endpoint not found: {path}", 404) from exc
            raise HAAPIError(f"Home Assistant HTTP {exc.code}: {detail[:240]}", exc.code) from exc
        except urllib.error.URLError as exc:
            raise HAAPIError(f"Cannot reach Home Assistant at {self.settings.ha_url}: {exc.reason}", 502) from exc
        except TimeoutError as exc:
            raise HAAPIError(f"Timed out connecting to Home Assistant at {self.settings.ha_url}", 504) from exc

    def test_connection(self) -> dict[str, Any]:
        started = time.perf_counter()
        api_info = self._request("GET", "/api/", timeout=6.0)
        config = self._request("GET", "/api/config", timeout=6.0)
        latency_ms = round((time.perf_counter() - started) * 1000, 1)
        return {
            "ok": True,
            "message": api_info.get("message", "API running."),
            "location_name": config.get("location_name", "Home Assistant"),
            "version": config.get("version", "unknown"),
            "time_zone": config.get("time_zone", "UTC"),
            "unit_system": config.get("unit_system", {}),
            "latency_ms": latency_ms,
        }

    def get_config(self) -> dict[str, Any]:
        return self._request("GET", "/api/config")

    def get_states(self) -> list[dict[str, Any]]:
        states = self._request("GET", "/api/states")
        with self._cache_lock:
            self._state_cache = {item["entity_id"]: item for item in states}
        return states

    def get_cached_states(self) -> list[dict[str, Any]]:
        with self._cache_lock:
            if self._state_cache:
                return list(self._state_cache.values())
        return self.get_states()

    def get_services(self) -> list[dict[str, Any]]:
        return self._request("GET", "/api/services")

    def call_service(self, domain: str, service: str, entity_id: str | None = None, data: dict[str, Any] | None = None) -> Any:
        body: dict[str, Any] = dict(data or {})
        if entity_id:
            body["entity_id"] = entity_id
        return self._request("POST", f"/api/services/{domain}/{service}", payload=body)

    def get_history(self, entity_ids: list[str], hours: int = 24) -> list[list[dict[str, Any]]]:
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        qs = urllib.parse.urlencode(
            {
                "filter_entity_id": ",".join(entity_ids),
                "minimal_response": "true",
                "no_attributes": "true",
            }
        )
        return self._request("GET", f"/api/history/period/{urllib.parse.quote(since)}?{qs}")

    def get_logbook(self, hours: int = 6) -> list[dict[str, Any]]:
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()
        return self._request("GET", f"/api/logbook/{urllib.parse.quote(since)}")

    def deploy_automation(self, rule: AutomationRule) -> dict[str, Any]:
        """Create or update an automation directly in Home Assistant and reload automations."""
        payload = rule_to_ha_dict(rule)
        safe_id = urllib.parse.quote(rule.id, safe="")
        result = self._request("POST", f"/api/config/automation/config/{safe_id}", payload=payload)
        try:
            self.call_service("automation", "reload")
        except HAAPIError:
            pass
        return {"deployed": True, "ha_response": result, "id": rule.id}

    def delete_automation(self, rule_id: str) -> dict[str, Any]:
        safe_id = urllib.parse.quote(rule_id, safe="")
        result = self._request("DELETE", f"/api/config/automation/config/{safe_id}")
        try:
            self.call_service("automation", "reload")
        except HAAPIError:
            pass
        return {"deleted": True, "ha_response": result}

    def fetch_ha_automations(self) -> list[AutomationRule]:
        """Inspect automation.* entities and pull editable configs from HA when available."""
        states = self.get_states()
        rules: list[AutomationRule] = []
        for st in states:
            if not st["entity_id"].startswith("automation."):
                continue
            attrs = st.get("attributes") or {}
            auto_id = attrs.get("id")
            if auto_id:
                try:
                    raw = self._request("GET", f"/api/config/automation/config/{urllib.parse.quote(str(auto_id), safe='')}", timeout=4.0)
                    rule = ha_dict_to_rule(raw)
                    rule.enabled = st.get("state") == "on"
                    rule.last_triggered = attrs.get("last_triggered")
                    rules.append(rule)
                    continue
                except HAAPIError:
                    pass
            # Fallback read-only summary for YAML-defined automations without UI config ID
            rules.append(
                AutomationRule(
                    id=str(auto_id or st["entity_id"].replace("automation.", "")),
                    alias=str(attrs.get("friendly_name") or st["entity_id"]),
                    description="Imported from Home Assistant instance.",
                    category="lighting",
                    enabled=st.get("state") == "on",
                    deployed_to_ha=True,
                    last_triggered=attrs.get("last_triggered"),
                    source="home_assistant",
                )
            )
        return rules

    def start_websocket(self) -> None:
        """Start background WebSocket subscription to Home Assistant /api/websocket."""
        self.stop_websocket()
        if not self.settings.ha_url or not self.settings.ha_token:
            return
        self._ws_stop.clear()
        self._ws_thread = threading.Thread(target=self._ws_loop, name="ha-websocket", daemon=True)
        self._ws_thread.start()

    def stop_websocket(self) -> None:
        self._ws_stop.set()
        if self._ws_app:
            try:
                self._ws_app.close()
            except Exception:
                pass
        self._ws_connected = False

    def _ws_url(self) -> str:
        base = self.settings.ha_url.rstrip("/")
        # Inside HAOS Add-on, Supervisor proxies Core WebSocket at ws://supervisor/core/websocket
        if base in ("http://supervisor/core", "http://hassio/homeassistant"):
            return base.replace("http://", "ws://", 1) + "/websocket"
        if base.startswith("https://"):
            return "wss://" + base[len("https://") :] + "/api/websocket"
        if base.startswith("http://"):
            return "ws://" + base[len("http://") :] + "/api/websocket"
        return f"ws://{base}/api/websocket"

    def _ws_loop(self) -> None:
        backoff = 2
        while not self._ws_stop.is_set():
            try:
                ws_url = self._ws_url()

                def on_message(ws: Any, message: str) -> None:
                    data = json.loads(message)
                    msg_type = data.get("type")
                    if msg_type == "auth_required":
                        ws.send(json.dumps({"type": "auth", "access_token": self.settings.ha_token}))
                    elif msg_type == "auth_ok":
                        self._ws_connected = True
                        self._ws_last_error = None
                        ws.send(json.dumps({"id": 1, "type": "subscribe_events", "event_type": "state_changed"}))
                        if self._on_event:
                            self._on_event({"type": "ws_status", "connected": True})
                    elif msg_type == "auth_invalid":
                        self._ws_last_error = data.get("message", "Invalid access token")
                        self._ws_stop.set()
                        ws.close()
                    elif msg_type == "event":
                        event = data.get("event", {})
                        ev_data = event.get("data", {})
                        new_state = ev_data.get("new_state")
                        if new_state and "entity_id" in new_state:
                            with self._cache_lock:
                                self._state_cache[new_state["entity_id"]] = new_state
                            if self._on_event:
                                self._on_event(
                                    {
                                        "type": "state_changed",
                                        "entity_id": new_state["entity_id"],
                                        "old_state": (ev_data.get("old_state") or {}).get("state"),
                                        "new_state": new_state,
                                        "timestamp": event.get("time_fired", datetime.now(timezone.utc).isoformat()),
                                    }
                                )

                def on_error(_ws: Any, err: Any) -> None:
                    self._ws_last_error = str(err)
                    self._ws_connected = False

                def on_close(_ws: Any, _code: Any, _msg: Any) -> None:
                    self._ws_connected = False
                    if self._on_event:
                        self._on_event({"type": "ws_status", "connected": False})

                sslopt = {"cert_reqs": ssl.CERT_NONE} if not self.settings.verify_ssl else None
                self._ws_app = websocket.WebSocketApp(
                    ws_url,
                    on_message=on_message,
                    on_error=on_error,
                    on_close=on_close,
                )
                self._ws_app.run_forever(sslopt=sslopt, ping_interval=30, ping_timeout=10)
            except Exception as exc:
                self._ws_last_error = str(exc)
                self._ws_connected = False

            if self._ws_stop.wait(backoff):
                break
            backoff = min(backoff * 2, 30)

    def apply_registry_cleanup(
        self,
        disable_entities: list[str],
        area_assignments: list[dict[str, Any]],
        renames: list[dict[str, str]],
    ) -> dict[str, Any]:
        """Execute entity disable, device area assignment, and device rename operations via HA WebSocket Registry API."""
        if not self.settings.ha_url or not self.settings.ha_token:
            raise HAAPIError("Home Assistant URL and token must be configured.", 400)

        sslopt = {"cert_reqs": ssl.CERT_NONE} if not self.settings.verify_ssl else None
        try:
            ws = websocket.create_connection(self._ws_url(), timeout=15, sslopt=sslopt)
        except Exception as exc:
            raise HAAPIError(f"WebSocket connection failed: {exc}", 502) from exc

        seq = 1

        def ws_call(msg_type: str, **kwargs: Any) -> Any:
            nonlocal seq
            req_id = seq
            seq += 1
            ws.send(json.dumps({"id": req_id, "type": msg_type, **kwargs}))
            while True:
                resp = json.loads(ws.recv())
                if resp.get("id") == req_id:
                    if not resp.get("success", False):
                        raise HAAPIError(resp.get("error", {}).get("message", "Registry update failed"), 400)
                    return resp.get("result")

        results: dict[str, Any] = {"applied": [], "skipped": []}
        try:
            hello = json.loads(ws.recv())
            if hello.get("type") != "auth_required":
                raise HAAPIError("Unexpected Home Assistant WebSocket handshake.", 502)
            ws.send(json.dumps({"type": "auth", "access_token": self.settings.ha_token}))
            auth = json.loads(ws.recv())
            if auth.get("type") != "auth_ok":
                raise HAAPIError("Home Assistant WebSocket authentication failed.", 401)

            areas = {a["name"].strip().lower(): a["area_id"] for a in (ws_call("config/area_registry/list") or [])}
            devices = ws_call("config/device_registry/list") or []

            for eid in disable_entities:
                try:
                    ws_call("config/entity_registry/update", entity_id=eid, disabled_by="user")
                    results["applied"].append(f"Disabled {eid}")
                except Exception as exc:
                    results["skipped"].append(f"{eid}: {exc}")

            for item in area_assignments:
                area_name = str(item.get("area", "")).strip()
                area_id = areas.get(area_name.lower())
                if not area_id:
                    results["skipped"].append(f"{item.get('device')}: Area '{area_name}' not found")
                    continue
                dev_name = str(item.get("device", "")).strip()
                matched_dev = next((d for d in devices if (d.get("name_by_user") or d.get("name") or "").strip() == dev_name), None)
                if matched_dev:
                    try:
                        ws_call("config/device_registry/update", device_id=matched_dev["id"], area_id=area_id)
                        results["applied"].append(f"Assigned device '{dev_name}' -> {area_name}")
                    except Exception as exc:
                        results["skipped"].append(f"{dev_name}: {exc}")
                else:
                    for eid in item.get("entity_ids", []):
                        try:
                            ws_call("config/entity_registry/update", entity_id=eid, area_id=area_id)
                            results["applied"].append(f"Assigned {eid} -> {area_name}")
                        except Exception as exc:
                            results["skipped"].append(f"{eid}: {exc}")

            for r in renames:
                cur = r.get("current_name", "")
                nxt = r.get("suggested_name", "").strip()
                matched_dev = next((d for d in devices if (d.get("name_by_user") or d.get("name") or "") == cur), None)
                if matched_dev and nxt:
                    try:
                        ws_call("config/device_registry/update", device_id=matched_dev["id"], name_by_user=nxt)
                        results["applied"].append(f"Renamed '{cur}' -> '{nxt}'")
                    except Exception as exc:
                        results["skipped"].append(f"{cur}: {exc}")
                else:
                    results["skipped"].append(f"Device '{cur}' not found")
        finally:
            ws.close()

        return results

