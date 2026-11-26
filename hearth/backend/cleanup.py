from __future__ import annotations

import json
import re
from collections import defaultdict
from typing import Any

from backend.inventory import load_haos_inventory

# System/add-on devices that intentionally do not belong to a physical room area
SYSTEM_DEVICES = {
    "Sun",
    "Home",
    "Backup",
    "Home Assistant Core",
    "Home Assistant Supervisor",
    "Home Assistant Operating System",
    "Matter Server",
    "Mosquitto broker",
    "File editor",
    "Tailscale",
    "Get HACS",
    "Solis Cloud Control Integration",
    "Helios",
    "Tesla style solar power card",
    "Mushroom",
    "Dwains Dashboard",
    "Music Assistant",
    "Simple NAS",
    "Xiaomi Home",
    "Google Translate en com",
    "Sagemcom F5685LGB",
    "Galaxy S24 Ultra",
    "SM-S928B",
    "iPad",
}

NOISE_SUFFIXES = (
    "_cloud_connection",
    "_overheated",
    "_overloaded",
    "_auto_off_enabled",
    "_auto_update_enabled",
    "_led",
    "_smooth_transitions",
    "_smooth_on",
    "_smooth_off",
    "_signal_level",
    "_light_preset",
    "_auto_off_at",
    "_turn_off_in",
)


def _suggest_area(device: str, entity_ids: list[str]) -> tuple[str, str]:
    """Return (suggested_area, category_tag) for an unassigned physical device."""
    blob = f"{device} {' '.join(entity_ids)}".lower()
    if "heat_alarm" in blob:
        return "Kitchen", "Life Safety"
    if "smoke_alarm" in blob:
        return "Hallway", "Life Safety"
    if "energy_site" in blob or "wall_connector" in blob or "solis" in blob:
        return "Side Access", "Energy"
    if "front_deco" in blob or "front_motion" in blob:
        return "Front Yard", "Exterior"
    if "studio" in blob:
        return "Backyard", "Lighting"
    if "lg_webos_tv_oled" in blob or "car_motion" in blob:
        return "Living Room", "Media"
    if "lg_webos_tv_uq" in blob or "jmgo" in blob or "mi_tv_stick" in blob:
        return "Bedroom", "Media"
    if "ecodeebot" in blob:
        return "Hallway", "Appliance"
    if "climate.upstairs" in blob or "climate.downstairs" in blob:
        return "Hallway", "Climate"
    if "climate.hot_water" in blob or "pump" in blob:
        return "Hot press", "Utility"
    if "smart_plug" in blob or "p100" in blob or "p110" in blob:
        return "Living Room", "Power Plug"
    if "tapo_camera" in blob:
        return "Porch", "Security"
    if "h60a4" in blob or "tapo_smart_bulb" in blob:
        return "Living Room", "Lighting"
    return "Living Room", "General"


def analyze_haos_hygiene(items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    entries = items if items is not None else load_haos_inventory()
    known_areas = sorted({(e.get("area") or "").strip() for e in entries if e.get("area")})

    # Group entities by stripped device name and area
    by_dev_area: dict[str, dict[str, list[dict[str, Any]]]] = defaultdict(lambda: defaultdict(list))
    for e in entries:
        dev = (e.get("device") or "").strip()
        if not dev:
            continue
        area = (e.get("area") or "Unassigned").strip()
        by_dev_area[dev][area].append(e)

    duplicates: list[dict[str, Any]] = []
    flagged_duplicate_ids: set[str] = set()

    # 1. Tapo Native vs. Matter / Dual-Integration Splits (same device in an assigned area AND Unassigned)
    for dev, area_map in sorted(by_dev_area.items()):
        if "Unassigned" in area_map and len(area_map) > 1:
            assigned_areas = [a for a in area_map if a != "Unassigned"]
            assigned_area = assigned_areas[0]
            assigned_ents = area_map[assigned_area]
            unassigned_ents = area_map["Unassigned"]

            # Skip Smart Hub / Smart Button / Camera where the unassigned entity is actually a unique sensor/event not present in assigned
            assigned_domains = {e["entity_id"].split(".")[0] for e in assigned_ents}
            primary_keep = [
                e["entity_id"]
                for e in assigned_ents
                if not any(e["entity_id"].endswith(s) for s in NOISE_SUFFIXES)
            ]

            for u in unassigned_ents:
                u_id = u["entity_id"]
                u_dom = u_id.split(".")[0]
                # Only classify as duplicate if it overlaps domain (light/switch/binary_sensor) or ends with _2
                is_overlap = (
                    u_dom in assigned_domains
                    and (u_dom in ("light", "switch") or u_id.endswith("_2"))
                )
                if not is_overlap:
                    continue
                keep_candidates = [eid for eid in primary_keep if eid.startswith(f"{u_dom}.")]
                keep_id = keep_candidates[0] if keep_candidates else (primary_keep[0] if primary_keep else assigned_ents[0]["entity_id"])
                flagged_duplicate_ids.add(u_id)
                duplicates.append(
                    {
                        "id": f"dup_{u_id}",
                        "kind": "tapo_matter_split",
                        "kind_label": "Tapo + Matter Split",
                        "device": dev,
                        "area": assigned_area,
                        "keep_entity_id": keep_id,
                        "disable_entity_id": u_id,
                        "reason": f"'{dev}' is already assigned to {assigned_area} ({len(assigned_ents)} native entities); {u_id} is a bare unassigned duplicate.",
                    }
                )

    # 2. Multi-registered same-device media players, phones, and Wall Connector overlap
    all_eids = {e["entity_id"] for e in entries}
    for dev, area_map in sorted(by_dev_area.items()):
        flat = [e for ents in area_map.values() for e in ents]
        media = sorted(e["entity_id"] for e in flat if e["entity_id"].startswith("media_player."))
        if len(media) > 1:
            keep = media[0]
            for extra in media[1:]:
                if extra not in flagged_duplicate_ids:
                    flagged_duplicate_ids.add(extra)
                    duplicates.append(
                        {
                            "id": f"dup_{extra}",
                            "kind": "multi_registration",
                            "kind_label": "Duplicate Media Entity",
                            "device": dev,
                            "area": "Unassigned",
                            "keep_entity_id": keep,
                            "disable_entity_id": extra,
                            "reason": f"{dev} created {len(media)} media_player entities; keep {keep} and disable stale duplicate.",
                        }
                    )

    # Specific known cross-integration duplicates detected in this HAOS inventory
    cross_pairs = [
        (
            "Galaxy S24 Ultra / SM-S928B",
            "Unassigned",
            "device_tracker.galaxy_s24_ultra",
            "device_tracker.s24_ultra",
            "Duplicate Mobile App registration for the same Galaxy S24 Ultra (SM-S928B).",
        ),
        (
            "Galaxy S24 Ultra / SM-S928B",
            "Unassigned",
            "notify.galaxy_s24_ultra",
            "notify.sm_s928b",
            "Duplicate Mobile App notification target for the same Galaxy S24 Ultra (SM-S928B).",
        ),
        (
            "Tesla Wall Connector",
            "Side Access",
            "sensor.tesla_wall_connector_total_power",
            "sensor.wall_connector_power",
            "Local Tesla Wall Connector integration in Side Access already exposes 17 rich sensors; disable redundant cloud power entity.",
        ),
    ]
    for dev_label, area_label, keep_id, dup_id, reason in cross_pairs:
        if keep_id in all_eids and dup_id in all_eids and dup_id not in flagged_duplicate_ids:
            flagged_duplicate_ids.add(dup_id)
            duplicates.append(
                {
                    "id": f"dup_{dup_id}",
                    "kind": "cross_integration",
                    "kind_label": "Cross-Integration Overlap",
                    "device": dev_label,
                    "area": area_label,
                    "keep_entity_id": keep_id,
                    "disable_entity_id": dup_id,
                    "reason": reason,
                }
            )

    # 3. Unassigned Physical Devices (excluding system add-ons and pure duplicate shells)
    unassigned_by_dev: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in entries:
        if e.get("area") is not None:
            continue
        eid = e["entity_id"]
        if eid in flagged_duplicate_ids:
            continue
        dev = (e.get("device") or "").strip()
        if dev in SYSTEM_DEVICES:
            continue
        if eid.startswith(("update.", "person.", "todo.", "tts.", "weather.", "event.backup")):
            continue
        if not dev:
            # Keep standalone unassigned climates like climate.upstairs / downstairs / hot_water
            if eid.startswith("climate."):
                unassigned_by_dev[eid].append(e)
            continue
        # If device exists in another area and this is a leftover single entity, still show it if not flagged duplicate
        unassigned_by_dev[dev].append(e)

    unassigned_devices: list[dict[str, Any]] = []
    priority_rank = {"Life Safety": 0, "Energy": 1, "Climate": 2, "Security": 3, "Utility": 4, "Media": 5, "Power Plug": 6, "Exterior": 7, "Lighting": 8, "Appliance": 9, "General": 10}
    for dev, ents in unassigned_by_dev.items():
        eids = [e["entity_id"] for e in ents]
        suggested_area, category = _suggest_area(dev, eids)
        # If device already has an assigned area elsewhere, suggest THAT area!
        other_areas = [a for a in by_dev_area.get(dev, {}) if a != "Unassigned"]
        if other_areas:
            suggested_area = other_areas[0]
        unassigned_devices.append(
            {
                "id": f"unassigned_{re.sub(r'[^a-z0-9]+', '_', dev.lower()).strip('_')}",
                "device": dev,
                "category": category,
                "entity_count": len(eids),
                "entity_ids": eids,
                "suggested_area": suggested_area,
            }
        )
    unassigned_devices.sort(key=lambda d: (priority_rank.get(d["category"], 99), d["device"].lower()))

    # 4. Naming & Whitespace Hygiene Issues
    naming_issues: list[dict[str, Any]] = []
    seen_ws: set[str] = set()
    for e in entries:
        raw_dev = e.get("device")
        if raw_dev and raw_dev != raw_dev.strip() and raw_dev not in seen_ws:
            seen_ws.add(raw_dev)
            dev_ents = [x["entity_id"] for x in entries if x.get("device") == raw_dev]
            naming_issues.append(
                {
                    "id": f"ws_{re.sub(r'[^a-z0-9]+', '_', raw_dev.lower()).strip('_')}",
                    "issue_type": "trailing_whitespace",
                    "current_name": raw_dev,
                    "suggested_name": raw_dev.strip(),
                    "area": e.get("area") or "Unassigned",
                    "entity_count": len(dev_ents),
                    "sample_entity": dev_ents[0],
                    "reason": "Trailing space in device name can cause mismatched voice commands and inconsistent template filters.",
                }
            )

    generic_suggestions = {
        "Unnamed P304M": "Bedroom Power Strip (P304M)",
        "Unnamed P304M Printer": "Bedroom Strip — Printer",
        "Unnamed P304M Projector ": "Bedroom Strip — Projector",
        "Unnamed P304M Smart Plug 1": "Bedroom Strip — Outlet 1",
        "Unnamed P304M WiFi Extender ": "Bedroom Strip — WiFi Extender",
        "Ikeal floor lamp": "Bedroom IKEA Floor Lamp",
    }
    for raw_name, clean_name in generic_suggestions.items():
        matching = [x for x in entries if x.get("device") == raw_name]
        if matching and not any(n["current_name"] == raw_name for n in naming_issues):
            naming_issues.append(
                {
                    "id": f"name_{re.sub(r'[^a-z0-9]+', '_', raw_name.lower()).strip('_')}",
                    "issue_type": "generic_or_typo",
                    "current_name": raw_name,
                    "suggested_name": clean_name,
                    "area": matching[0].get("area") or "Unassigned",
                    "entity_count": len(matching),
                    "sample_entity": matching[0]["entity_id"],
                    "reason": "Default/generic hardware name or typo — renaming clarifies dashboards and voice/AI control.",
                }
            )

    # Hygiene Score (0-100)
    penalty = min(40, len(duplicates) * 1.1) + min(30, len(unassigned_devices) * 0.9) + min(15, len(naming_issues) * 1.5)
    score = max(15, round(100 - penalty))

    return {
        "total_entities": len(entries),
        "hygiene_score": score,
        "known_areas": known_areas,
        "counts": {
            "duplicates": len(duplicates),
            "unassigned_devices": len(unassigned_devices),
            "naming_issues": len(naming_issues),
            "total_issues": len(duplicates) + len(unassigned_devices) + len(naming_issues),
        },
        "duplicates": duplicates,
        "unassigned_devices": unassigned_devices,
        "naming_issues": naming_issues,
    }


def generate_cleanup_script(
    disable_entities: list[str],
    area_assignments: list[dict[str, Any]],
    renames: list[dict[str, str]],
) -> str:
    """Generate a self-contained, dry-run-safe Python WebSocket script for Home Assistant OS."""
    plan_json = json.dumps(
        {
            "disable_entities": disable_entities,
            "area_assignments": area_assignments,
            "renames": renames,
        },
        indent=2,
    )
    return f'''#!/usr/bin/env python3
"""
Hearth HAOS Device & Entity Registry Cleanup Script
---------------------------------------------------
Safely disables duplicate Tapo/Matter entities, assigns areas to unassigned devices,
and trims whitespace / cleans device names via Home Assistant's official WebSocket API.

Usage:
  1. Dry-run (default, makes NO changes):
     HA_URL=http://homeassistant.local:8123 HA_TOKEN=your_token python3 ha_cleanup.py

  2. Apply changes to HAOS:
     HA_URL=http://homeassistant.local:8123 HA_TOKEN=your_token python3 ha_cleanup.py --apply

Requires: pip install websocket-client
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import websocket

CLEANUP_PLAN = {plan_json}


def ws_url(ha_url: str) -> str:
    base = ha_url.rstrip("/")
    if base.startswith("https://"):
        return "wss://" + base[len("https://"):] + "/api/websocket"
    if base.startswith("http://"):
        return "ws://" + base[len("http://"):] + "/api/websocket"
    return f"ws://{{base}}/api/websocket"


class HAWS:
    def __init__(self, url: str, token: str):
        self.ws = websocket.create_connection(ws_url(url), timeout=15)
        self.seq = 1
        hello = json.loads(self.ws.recv())
        if hello.get("type") != "auth_required":
            raise RuntimeError(f"Unexpected handshake: {{hello}}")
        self.ws.send(json.dumps({{"type": "auth", "access_token": token}}))
        auth = json.loads(self.ws.recv())
        if auth.get("type") != "auth_ok":
            raise RuntimeError(f"Authentication failed: {{auth}}")

    def call(self, msg_type: str, **kwargs):
        req_id = self.seq
        self.seq += 1
        self.ws.send(json.dumps({{"id": req_id, "type": msg_type, **kwargs}}))
        while True:
            resp = json.loads(self.ws.recv())
            if resp.get("id") == req_id:
                if not resp.get("success", False):
                    raise RuntimeError(resp.get("error", {{}}).get("message", str(resp)))
                return resp.get("result")

    def close(self):
        self.ws.close()


def main() -> int:
    parser = argparse.ArgumentParser(description="Apply Hearth HAOS Cleanup Plan")
    parser.add_argument("--apply", action="store_true", help="Actually apply changes to HAOS (default is dry-run)")
    parser.add_argument("--url", default=os.environ.get("HA_URL", ""), help="Home Assistant URL")
    parser.add_argument("--token", default=os.environ.get("HA_TOKEN", ""), help="Long-Lived Access Token")
    args = parser.parse_args()

    disable_list = CLEANUP_PLAN["disable_entities"]
    area_list = CLEANUP_PLAN["area_assignments"]
    rename_list = CLEANUP_PLAN["renames"]

    print(f"Plan summary: {{len(disable_list)}} disable, {{len(area_list)}} area assignments, {{len(rename_list)}} device renames")
    if not args.apply:
        print("\\n[DRY-RUN MODE] No changes will be sent. Re-run with --apply to execute.\\n")
        for eid in disable_list:
            print(f"  WOULD DISABLE entity: {{eid}}")
        for item in area_list:
            print(f"  WOULD ASSIGN  device: {{item['device']}} -> area '{{item['area']}}' ({{len(item.get('entity_ids', []))}} entities)")
        for r in rename_list:
            print(f"  WOULD RENAME  device: {{r['current_name']!r}} -> {{r['suggested_name']!r}}")
        return 0

    if not args.url or not args.token:
        print("ERROR: Set HA_URL and HA_TOKEN env vars (or pass --url and --token).", file=sys.stderr)
        return 1

    ha = HAWS(args.url, args.token)
    try:
        areas = {{a["name"].strip().lower(): a["area_id"] for a in ha.call("config/area_registry/list")}}
        devices = ha.call("config/device_registry/list")

        for eid in disable_list:
            try:
                ha.call("config/entity_registry/update", entity_id=eid, disabled_by="user")
                print(f"  [OK] Disabled {{eid}}")
            except Exception as exc:
                print(f"  [SKIP] {{eid}}: {{exc}}")

        for item in area_list:
            area_id = areas.get(item["area"].strip().lower())
            if not area_id:
                print(f"  [SKIP] Area '{{item['area']}}' not found in HAOS")
                continue
            matched_dev = next((d for d in devices if (d.get("name_by_user") or d.get("name") or "").strip() == item["device"].strip()), None)
            if matched_dev:
                ha.call("config/device_registry/update", device_id=matched_dev["id"], area_id=area_id)
                print(f"  [OK] Assigned device '{{item['device']}}' -> {{item['area']}}")
            else:
                for eid in item.get("entity_ids", []):
                    try:
                        ha.call("config/entity_registry/update", entity_id=eid, area_id=area_id)
                        print(f"  [OK] Assigned entity {{eid}} -> {{item['area']}}")
                    except Exception as exc:
                        print(f"  [SKIP] {{eid}}: {{exc}}")

        for r in rename_list:
            matched_dev = next((d for d in devices if (d.get("name_by_user") or d.get("name") or "") == r["current_name"]), None)
            if matched_dev:
                ha.call("config/device_registry/update", device_id=matched_dev["id"], name_by_user=r["suggested_name"])
                print(f"  [OK] Renamed {{r['current_name']!r}} -> {{r['suggested_name']!r}}")
            else:
                print(f"  [SKIP] Device {{r['current_name']!r}} not found")
    finally:
        ha.close()
    print("\\nDone! Reload your Home Assistant UI to see the cleaned registry.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
'''
