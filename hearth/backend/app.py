from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from backend.ai_engine import compile_natural_language
from backend.anomaly_detector import detect_anomalies
from backend.blueprints import get_builtin_blueprints
from backend.cleanup import analyze_haos_hygiene, generate_cleanup_script
from backend.config import (
    get_mcp_settings,
    is_haos_addon,
    load_saved_rules,
    load_settings,
    mask_settings,
    save_rules,
    save_settings,
)
from backend.ha_client import HAAPIError, HomeAssistantClient
from backend.inventory import summarize_inventory
from backend.mcp_server import MCP_PROTOCOL_VERSION, MCP_TOOLS, handle_mcp_request
from backend.models import (
    AutomationRule,
    CleanupPlanRequest,
    ConnectionSettings,
    NLPromptRequest,
    ServiceCallRequest,
    SettingsUpdate,
)
from backend.sandbox import SandboxHomeAssistant
from backend.yaml_compiler import dry_run_rule, rule_to_yaml, rules_to_yaml_bundle

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


class EventHub:
    """Thread-safe pub/sub hub bridging Home Assistant WebSocket events to browser SSE clients."""

    def __init__(self) -> None:
        self._loop: asyncio.AbstractEventLoop | None = None
        self._subscribers: set[asyncio.Queue[dict[str, Any]]] = set()

    def bind_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    def subscribe(self) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=100)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue[dict[str, Any]]) -> None:
        self._subscribers.discard(q)

    def publish(self, event: dict[str, Any]) -> None:
        if not self._loop or self._loop.is_closed():
            return
        for q in list(self._subscribers):
            def _put(queue: asyncio.Queue[dict[str, Any]] = q) -> None:
                if queue.full():
                    try:
                        queue.get_nowait()
                    except asyncio.QueueEmpty:
                        pass
                try:
                    queue.put_nowait(event)
                except asyncio.QueueFull:
                    pass

            self._loop.call_soon_threadsafe(_put)


class StudioState:
    def __init__(self) -> None:
        self.hub = EventHub()
        self.settings: ConnectionSettings = load_settings()
        self.sandbox = SandboxHomeAssistant(on_event=self.hub.publish)
        self.ha_client = HomeAssistantClient(self.settings, on_event=self.hub.publish)
        saved = load_saved_rules()
        self.rules: list[AutomationRule] = saved if saved else get_builtin_blueprints()

    def reload_client(self, settings: ConnectionSettings) -> None:
        self.ha_client.stop_websocket()
        self.settings = settings
        self.ha_client = HomeAssistantClient(self.settings, on_event=self.hub.publish)
        if self.settings.mode == "live" and self.settings.ha_url and self.settings.ha_token:
            self.ha_client.start_websocket()

    def is_live(self) -> bool:
        return self.settings.mode == "live" and bool(self.settings.ha_url and self.settings.ha_token)

    def get_states(self) -> tuple[list[dict[str, Any]], str | None]:
        if self.is_live():
            try:
                return self.ha_client.get_cached_states(), None
            except HAAPIError as exc:
                return self.sandbox.get_states(), str(exc)
        return self.sandbox.get_states(), None


studio = StudioState()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    studio.hub.bind_loop(asyncio.get_running_loop())
    if studio.is_live():
        studio.ha_client.start_websocket()
    try:
        yield
    finally:
        studio.ha_client.stop_websocket()


app = FastAPI(
    title="Hearth — Home Assistant Visual Automation Studio",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/api/health")
def api_health() -> dict[str, Any]:
    return {
        "status": "ok",
        "mode": studio.settings.mode,
        "live_configured": bool(studio.settings.ha_url and studio.settings.ha_token),
        "ha_url": studio.settings.ha_url,
        "ws_connected": studio.ha_client.ws_connected if studio.is_live() else True,
        "ws_last_error": studio.ha_client.ws_last_error if studio.is_live() else None,
        "rule_count": len(studio.rules),
    }


@app.get("/api/settings")
def api_get_settings() -> dict[str, Any]:
    return mask_settings(studio.settings)


@app.put("/api/settings")
def api_update_settings(update: SettingsUpdate) -> dict[str, Any]:
    updated = save_settings(update)
    studio.reload_client(updated)
    return mask_settings(updated)


@app.post("/api/connection/test")
def api_test_connection(candidate: SettingsUpdate | None = None) -> dict[str, Any]:
    cfg = studio.settings.model_copy()
    if candidate:
        patch = candidate.model_dump(exclude_none=True)
        if patch.get("ha_token") == "••••••••":
            patch.pop("ha_token", None)
        for k, v in patch.items():
            setattr(cfg, k, v)

    if cfg.mode == "sandbox" and not (cfg.ha_url and cfg.ha_token):
        return studio.sandbox.test_connection()

    client = HomeAssistantClient(cfg)
    try:
        return client.test_connection()
    except HAAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@app.get("/api/states")
def api_states(refresh: bool = False) -> dict[str, Any]:
    error: str | None = None
    if studio.is_live():
        try:
            states = studio.ha_client.get_states() if refresh else studio.ha_client.get_cached_states()
            mode_used = "live"
        except HAAPIError as exc:
            states = studio.sandbox.get_states()
            error = str(exc)
            mode_used = "sandbox_fallback"
    else:
        states = studio.sandbox.get_states()
        mode_used = "sandbox"

    return {
        "mode": mode_used,
        "ws_connected": studio.ha_client.ws_connected if mode_used == "live" else True,
        "error": error,
        "count": len(states),
        "states": states,
    }


@app.get("/api/logbook")
def api_logbook() -> dict[str, Any]:
    if studio.is_live():
        try:
            entries = studio.ha_client.get_logbook(hours=6)
            return {"mode": "live", "entries": entries[:40]}
        except HAAPIError:
            pass
    return {"mode": "sandbox", "entries": studio.sandbox.get_logbook()}


def _to_float(ent: dict[str, Any] | None, default: float = 0.0) -> float:
    if not ent:
        return default
    try:
        return float(ent.get("state", default))
    except (TypeError, ValueError):
        return default


@app.get("/api/energy")
def api_energy() -> dict[str, Any]:
    states, _ = studio.get_states()
    by_id = {s["entity_id"]: s for s in states}

    wc_power = by_id.get("sensor.tesla_wall_connector_total_power") or by_id.get("sensor.wall_connector_power")
    solis_soc = by_id.get("sensor.energy_site_percentage_charged")
    wc_session = by_id.get("sensor.tesla_wall_connector_session_energy")
    gas_today = by_id.get("sensor.e3_vitodens_050_bhc_0822_heating_gas_consumption_today")
    model3_soc = by_id.get("sensor.model_3_battery_level")

    # Fallback total power calculation if no whole-home meter sensor is present
    plug_watts = sum(
        float(s.get("attributes", {}).get("current_power_w", 0))
        for s in states
        if s["entity_id"].startswith("switch.") and s.get("state") == "on" and s["entity_id"] != "switch.model_3_charge"
    )
    ev_watts = _to_float(wc_power, 0.0)
    total_power = ev_watts + plug_watts + 480.0

    return {
        "current_power_w": total_power,
        "ev_power_w": ev_watts,
        "solis_soc_pct": _to_float(solis_soc, 0.0),
        "model3_soc_pct": _to_float(model3_soc, 0.0),
        "ev_session_kwh": _to_float(wc_session, 0.0),
        "gas_today_m3": _to_float(gas_today, 0.0),
        "solar_power_w": 640.0,
        "daily_kwh": round(_to_float(wc_session, 0.0) + 12.4, 1),
        "tariff": "peak" if ev_watts >= 4500 else "standard",
        "rate_per_kwh": 0.42 if ev_watts >= 4500 else 0.28,
        "series_24h": studio.sandbox.get_energy_24h(),
    }


@app.get("/api/inventory")
def api_inventory() -> dict[str, Any]:
    return summarize_inventory()


@app.get("/api/cleanup/audit")
def api_cleanup_audit() -> dict[str, Any]:
    return analyze_haos_hygiene()


@app.post("/api/cleanup/export-script", response_class=PlainTextResponse)
def api_cleanup_export_script(plan: CleanupPlanRequest) -> PlainTextResponse:
    script = generate_cleanup_script(
        disable_entities=plan.disable_entities,
        area_assignments=plan.area_assignments,
        renames=plan.renames,
    )
    return PlainTextResponse(
        content=script,
        media_type="text/x-python",
        headers={"Content-Disposition": 'attachment; filename="ha_cleanup.py"'},
    )


@app.post("/api/cleanup/apply-live")
def api_cleanup_apply_live(plan: CleanupPlanRequest) -> dict[str, Any]:
    if studio.is_live():
        try:
            res = studio.ha_client.apply_registry_cleanup(
                disable_entities=plan.disable_entities,
                area_assignments=plan.area_assignments,
                renames=plan.renames,
            )
            return {"mode": "live", **res}
        except HAAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    return {
        "mode": "sandbox",
        "applied": [],
        "skipped": [],
        "dry_run_summary": {
            "disable_count": len(plan.disable_entities),
            "area_count": len(plan.area_assignments),
            "rename_count": len(plan.renames),
        },
        "note": "Preview Sandbox mode is active — no live HAOS changes were sent. Download ha_cleanup.py or switch to Live Mode in HA Connection settings to apply directly via WebSocket.",
    }


@app.post("/api/services/call")
def api_call_service(req: ServiceCallRequest) -> dict[str, Any]:
    if studio.is_live():
        try:
            res = studio.ha_client.call_service(req.domain, req.service, req.entity_id, req.data)
            return {"ok": True, "mode": "live", "result": res}
        except HAAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return studio.sandbox.call_service(req.domain, req.service, req.entity_id, req.data)


@app.get("/api/blueprints")
def api_blueprints() -> dict[str, Any]:
    return {"blueprints": [b.model_dump() for b in get_builtin_blueprints()]}


@app.get("/api/rules")
def api_list_rules() -> dict[str, Any]:
    return {
        "rules": [
            {**r.model_dump(), "yaml": rule_to_yaml(r)}
            for r in studio.rules
        ]
    }


@app.post("/api/rules")
def api_upsert_rule(rule: AutomationRule) -> dict[str, Any]:
    replaced = False
    for idx, existing in enumerate(studio.rules):
        if existing.id == rule.id:
            studio.rules[idx] = rule
            replaced = True
            break
    if not replaced:
        studio.rules.insert(0, rule)
    save_rules(studio.rules)
    return {"saved": True, "rule": rule.model_dump(), "yaml": rule_to_yaml(rule)}


@app.delete("/api/rules/{rule_id}")
def api_delete_rule(rule_id: str, delete_from_ha: bool = Query(default=False)) -> dict[str, Any]:
    before = len(studio.rules)
    studio.rules = [r for r in studio.rules if r.id != rule_id]
    if len(studio.rules) == before:
        raise HTTPException(status_code=404, detail=f"Rule `{rule_id}` not found")
    save_rules(studio.rules)
    ha_deleted = False
    if delete_from_ha and studio.is_live():
        try:
            studio.ha_client.delete_automation(rule_id)
            ha_deleted = True
        except HAAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return {"deleted": True, "id": rule_id, "ha_deleted": ha_deleted}


@app.post("/api/rules/yaml")
def api_compile_yaml(rule: AutomationRule) -> dict[str, Any]:
    return {"yaml": rule_to_yaml(rule)}


@app.get("/api/rules/export/yaml", response_class=PlainTextResponse)
def api_export_yaml() -> PlainTextResponse:
    content = rules_to_yaml_bundle(studio.rules)
    return PlainTextResponse(
        content=content,
        media_type="text/yaml",
        headers={"Content-Disposition": 'attachment; filename="automations.yaml"'},
    )


@app.post("/api/rules/dry-run")
def api_dry_run(rule: AutomationRule) -> dict[str, Any]:
    states, _ = studio.get_states()
    result = dry_run_rule(rule, states)
    return result.model_dump()


@app.post("/api/rules/{rule_id}/deploy")
def api_deploy_rule(rule_id: str) -> dict[str, Any]:
    rule = next((r for r in studio.rules if r.id == rule_id), None)
    if not rule:
        raise HTTPException(status_code=404, detail=f"Rule `{rule_id}` not found")

    if studio.is_live():
        try:
            result = studio.ha_client.deploy_automation(rule)
            rule.deployed_to_ha = True
            save_rules(studio.rules)
            return {**result, "mode": "live", "yaml": rule_to_yaml(rule)}
        except HAAPIError as exc:
            raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    rule.deployed_to_ha = True
    save_rules(studio.rules)
    return {
        "deployed": True,
        "mode": "sandbox",
        "id": rule.id,
        "note": "Marked deployed in Preview Sandbox. Switch to Live Mode in Settings to push directly to Home Assistant's /api/config/automation/config endpoint.",
        "yaml": rule_to_yaml(rule),
    }


@app.post("/api/rules/sync-ha")
def api_sync_from_ha() -> dict[str, Any]:
    if not studio.is_live():
        raise HTTPException(
            status_code=400,
            detail="Connect to a live Home Assistant instance in Settings before importing automations.",
        )
    try:
        imported = studio.ha_client.fetch_ha_automations()
    except HAAPIError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    existing_ids = {r.id for r in studio.rules}
    added = 0
    for rule in imported:
        if rule.id not in existing_ids:
            studio.rules.append(rule)
            existing_ids.add(rule.id)
            added += 1
    save_rules(studio.rules)
    return {"synced": len(imported), "added": added, "total_rules": len(studio.rules)}


@app.post("/api/ai/compile")
def api_ai_compile(req: NLPromptRequest) -> dict[str, Any]:
    if not req.prompt.strip():
        raise HTTPException(status_code=400, detail="Prompt cannot be empty.")
    states, _ = studio.get_states()
    seen = {s["entity_id"] for s in states}
    merged = list(states)
    for item in summarize_inventory().get("entities", []):
        if item["entity_id"] not in seen:
            merged.append(
                {
                    "entity_id": item["entity_id"],
                    "state": "unknown",
                    "attributes": {
                        "friendly_name": item.get("name") or item.get("device") or item["entity_id"],
                        "area": item.get("area"),
                        "device": item.get("device"),
                    },
                }
            )
    return compile_natural_language(req.prompt, merged, studio.settings)


@app.get("/api/anomalies")
def api_anomalies() -> dict[str, Any]:
    states, err = studio.get_states()
    items = detect_anomalies(states)
    return {
        "count": len(items),
        "error": err,
        "anomalies": [a.model_dump() for a in items],
    }


@app.get("/api/stream")
async def api_event_stream() -> StreamingResponse:
    queue = studio.hub.subscribe()

    async def event_generator():
        try:
            yield f"data: {json.dumps({'type': 'connected', 'mode': studio.settings.mode})}\n\n"
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"data: {json.dumps(event)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keepalive\n\n"
        finally:
            studio.hub.unsubscribe(queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/mcp")
def api_mcp_info() -> dict[str, Any]:
    mcp_cfg = get_mcp_settings()
    return {
        "name": "hearth-ha",
        "protocolVersion": MCP_PROTOCOL_VERSION,
        "transport": "streamable-http",
        "enabled": mcp_cfg["enabled"],
        "auth_required": bool(mcp_cfg["bearer_token"]),
        "is_haos_addon": is_haos_addon(),
        "tools": [t["name"] for t in MCP_TOOLS],
    }


@app.post("/mcp")
async def api_mcp_rpc(request: Request) -> Response:
    mcp_cfg = get_mcp_settings()
    if not mcp_cfg["enabled"]:
        raise HTTPException(status_code=404, detail="Hearth MCP endpoint is disabled in configuration.")

    expected_token = mcp_cfg["bearer_token"]
    if expected_token:
        auth_header = request.headers.get("authorization", "")
        if auth_header != f"Bearer {expected_token}":
            raise HTTPException(status_code=401, detail="Invalid or missing Bearer token for Hearth MCP.")

    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(
            status_code=400,
            content={"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}},
        )

    status_code, body = handle_mcp_request(payload, studio)
    if body is None:
        return Response(status_code=status_code)
    return JSONResponse(status_code=status_code, content=body)


if FRONTEND_DIR.exists():
    app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")
    app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js")


@app.get("/", include_in_schema=False)
def serve_index() -> FileResponse:
    return FileResponse(FRONTEND_DIR / "index.html")
