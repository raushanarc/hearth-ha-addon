from __future__ import annotations

import json
from typing import Any, Callable

from backend.ai_engine import compile_natural_language
from backend.anomaly_detector import detect_anomalies
from backend.cleanup import analyze_haos_hygiene
from backend.config import save_rules
from backend.ha_client import HAAPIError
from backend.inventory import summarize_inventory
from backend.models import AutomationRule
from backend.yaml_compiler import dry_run_rule, rule_to_yaml, rules_to_yaml_bundle

MCP_PROTOCOL_VERSION = "2025-03-26"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "hearth_get_anomalies",
        "description": "Scan Home Assistant states for anomalies (Solis battery vs. Tesla Wall Connector overload, Vitodens/TRV thermal loss with open doors, X-Sense smoke/heat alarm health, Tapo P304M overloads, low batteries).",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "hearth_cleanup_audit",
        "description": "Audit the HAOS entity/device registry for Tapo + Matter duplicate splits, unassigned physical devices, and trailing whitespace or generic device names.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "hearth_list_rules",
        "description": "List all saved automation rules and blueprints currently managed in Hearth Studio.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "hearth_compile_rule",
        "description": "Compile a natural-language Home Assistant automation request into a structured rule + valid automations.yaml grounded in your HAOS entities. Optionally saves it into Hearth Studio.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "Plain-English automation request"},
                "save": {"type": "boolean", "description": "If true, save compiled rule to Hearth Studio", "default": False},
            },
            "required": ["prompt"],
        },
    },
    {
        "name": "hearth_dry_run_rule",
        "description": "Safely evaluate a saved Hearth rule's triggers and conditions against live Home Assistant entity states without executing any services.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "rule_id": {"type": "string", "description": "ID of a saved Hearth automation rule"},
            },
            "required": ["rule_id"],
        },
    },
    {
        "name": "hearth_deploy_rule",
        "description": "Deploy a saved Hearth automation rule directly to Home Assistant (/api/config/automation/config/{id}) and reload automations.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "rule_id": {"type": "string", "description": "ID of a saved Hearth automation rule"},
            },
            "required": ["rule_id"],
        },
    },
    {
        "name": "hearth_call_service",
        "description": "Call a Home Assistant service (e.g., light.turn_on, climate.set_temperature, switch.turn_off, number.set_value, siren.turn_on, notify.galaxy_s24_ultra).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "domain": {"type": "string", "description": "HA domain (e.g., light, switch, climate, notify)"},
                "service": {"type": "string", "description": "HA service name (e.g., turn_on, set_temperature)"},
                "entity_id": {"type": "string", "description": "Optional target entity_id"},
                "data": {"type": "object", "description": "Optional service data payload"},
            },
            "required": ["domain", "service"],
        },
    },
]

MCP_RESOURCES: list[dict[str, Any]] = [
    {
        "uri": "hearth://automations.yaml",
        "name": "Hearth Automations YAML Bundle",
        "description": "Complete Home Assistant automations.yaml compiled from all saved Hearth rules.",
        "mimeType": "text/yaml",
    },
    {
        "uri": "hearth://anomalies",
        "name": "Current Anomaly Radar Report",
        "description": "JSON report of active energy, heating, safety, and sensor anomalies.",
        "mimeType": "application/json",
    },
    {
        "uri": "hearth://cleanup-audit",
        "name": "HAOS Device Cleanup & Hygiene Audit",
        "description": "JSON hygiene report covering Tapo/Matter duplicates, unassigned devices, and naming issues.",
        "mimeType": "application/json",
    },
]


def _jsonrpc_ok(req_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def _jsonrpc_err(req_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_mcp_request(payload: dict[str, Any], studio: Any) -> tuple[int, dict[str, Any] | None]:
    """Process a single MCP JSON-RPC 2.0 message and return (http_status, response_body_or_None)."""
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        return 400, _jsonrpc_err(None, -32600, "Invalid JSON-RPC 2.0 request")

    req_id = payload.get("id")
    method = payload.get("method", "")
    params = payload.get("params") or {}

    # Notifications have no id and expect HTTP 202 with empty body
    if method.startswith("notifications/"):
        return 202, None

    if method == "initialize":
        return 200, _jsonrpc_ok(
            req_id,
            {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "serverInfo": {"name": "hearth-ha", "version": "1.0.0"},
                "capabilities": {
                    "tools": {"listChanged": False},
                    "resources": {"listChanged": False},
                },
            },
        )

    if method == "ping":
        return 200, _jsonrpc_ok(req_id, {})

    if method == "tools/list":
        return 200, _jsonrpc_ok(req_id, {"tools": MCP_TOOLS})

    if method == "resources/list":
        return 200, _jsonrpc_ok(req_id, {"resources": MCP_RESOURCES})

    if method == "resources/read":
        uri = params.get("uri", "")
        if uri == "hearth://automations.yaml":
            text = rules_to_yaml_bundle(studio.rules)
            mime = "text/yaml"
        elif uri == "hearth://anomalies":
            states, _ = studio.get_states()
            text = json.dumps([a.model_dump() for a in detect_anomalies(states)], indent=2)
            mime = "application/json"
        elif uri == "hearth://cleanup-audit":
            text = json.dumps(analyze_haos_hygiene(), indent=2)
            mime = "application/json"
        else:
            return 200, _jsonrpc_err(req_id, -32602, f"Unknown resource URI: {uri}")
        return 200, _jsonrpc_ok(req_id, {"contents": [{"uri": uri, "mimeType": mime, "text": text}]})

    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        try:
            result_obj = _dispatch_tool(name, args, studio)
            return 200, _jsonrpc_ok(
                req_id,
                {
                    "content": [{"type": "text", "text": json.dumps(result_obj, indent=2)}],
                    "isError": False,
                },
            )
        except Exception as exc:
            return 200, _jsonrpc_ok(
                req_id,
                {
                    "content": [{"type": "text", "text": f"Error executing {name}: {exc}"}],
                    "isError": True,
                },
            )

    return 200, _jsonrpc_err(req_id, -32601, f"Method not found: {method}")


def _dispatch_tool(name: str, args: dict[str, Any], studio: Any) -> Any:
    if name == "hearth_get_anomalies":
        states, err = studio.get_states()
        items = detect_anomalies(states)
        return {"mode": studio.settings.mode, "error": err, "count": len(items), "anomalies": [a.model_dump() for a in items]}

    if name == "hearth_cleanup_audit":
        audit = analyze_haos_hygiene()
        return {
            "hygiene_score": audit["hygiene_score"],
            "counts": audit["counts"],
            "duplicates": audit["duplicates"],
            "unassigned_devices": audit["unassigned_devices"],
            "naming_issues": audit["naming_issues"],
        }

    if name == "hearth_list_rules":
        return {
            "count": len(studio.rules),
            "rules": [
                {
                    "id": r.id,
                    "alias": r.alias,
                    "category": r.category,
                    "deployed_to_ha": r.deployed_to_ha,
                    "triggers": len(r.triggers),
                    "conditions": len(r.conditions),
                    "actions": len(r.actions),
                }
                for r in studio.rules
            ],
        }

    if name == "hearth_compile_rule":
        prompt = str(args.get("prompt", "")).strip()
        if not prompt:
            raise ValueError("Missing required argument: prompt")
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
        compiled = compile_natural_language(prompt, merged, studio.settings)
        if args.get("save"):
            rule = AutomationRule(**compiled["rule"])
            studio.rules.insert(0, rule)
            save_rules(studio.rules)
            compiled["saved"] = True
        return compiled

    if name == "hearth_dry_run_rule":
        rule_id = str(args.get("rule_id", "")).strip()
        rule = next((r for r in studio.rules if r.id == rule_id), None)
        if not rule:
            raise ValueError(f"Rule '{rule_id}' not found")
        states, _ = studio.get_states()
        return dry_run_rule(rule, states).model_dump()

    if name == "hearth_deploy_rule":
        rule_id = str(args.get("rule_id", "")).strip()
        rule = next((r for r in studio.rules if r.id == rule_id), None)
        if not rule:
            raise ValueError(f"Rule '{rule_id}' not found")
        if studio.is_live():
            res = studio.ha_client.deploy_automation(rule)
            rule.deployed_to_ha = True
            save_rules(studio.rules)
            return {"mode": "live", **res, "yaml": rule_to_yaml(rule)}
        rule.deployed_to_ha = True
        save_rules(studio.rules)
        return {
            "mode": "sandbox",
            "deployed": True,
            "id": rule.id,
            "note": "Marked deployed in Preview Sandbox. Run inside HAOS Add-on or live mode to push directly to HA.",
            "yaml": rule_to_yaml(rule),
        }

    if name == "hearth_call_service":
        domain = str(args.get("domain", "")).strip()
        service = str(args.get("service", "")).strip()
        if not domain or not service:
            raise ValueError("Both 'domain' and 'service' are required")
        entity_id = args.get("entity_id")
        data = args.get("data") or {}
        if studio.is_live():
            try:
                res = studio.ha_client.call_service(domain, service, entity_id, data)
                return {"ok": True, "mode": "live", "result": res}
            except HAAPIError as exc:
                raise RuntimeError(str(exc)) from exc
        return studio.sandbox.call_service(domain, service, entity_id, data)

    raise ValueError(f"Unknown tool: {name}")
