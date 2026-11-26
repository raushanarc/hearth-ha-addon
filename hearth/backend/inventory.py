from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

BASE_DIR = Path(__file__).resolve().parent.parent
INVENTORY_PATHS = [
    BASE_DIR / "data" / "ha_entities_summary.json",
    Path("/home/antigravity/ha_entities_summary.json"),
]


def load_haos_inventory() -> list[dict[str, Any]]:
    for path in INVENTORY_PATHS:
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    return data
            except Exception:
                continue
    return []


def summarize_inventory(items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    entries = items if items is not None else load_haos_inventory()
    domains = Counter(e["entity_id"].split(".")[0] for e in entries)
    areas = Counter((e.get("area") or "Unassigned").strip() for e in entries)

    # Detect likely duplicate entities (e.g. Tapo + Matter dual registration)
    by_device_domain: dict[tuple[str, str], list[str]] = defaultdict(list)
    for e in entries:
        dev = (e.get("device") or "").strip()
        dom = e["entity_id"].split(".")[0]
        if dev and dom in ("light", "switch", "media_player", "binary_sensor"):
            if not any(
                e["entity_id"].endswith(s)
                for s in (
                    "_cloud_connection",
                    "_overheated",
                    "_overloaded",
                    "_auto_off_enabled",
                    "_auto_update_enabled",
                    "_led",
                    "_smooth_transitions",
                    "_motion_detection",
                    "_person_detection",
                    "_tamper_detection",
                    "_baby_cry_detection",
                    "_child_lock",
                )
            ):
                by_device_domain[(dev, dom)].append(e["entity_id"])

    duplicate_groups = [
        {"device": dev, "domain": dom, "entities": sorted(eids)}
        for (dev, dom), eids in sorted(by_device_domain.items())
        if len(eids) > 1
    ]

    unassigned_safety = [
        e["entity_id"]
        for e in entries
        if not e.get("area")
        and any(k in e["entity_id"] for k in ("smoke_alarm", "heat_alarm", "wall_connector", "energy_site"))
    ]

    return {
        "total_entities": len(entries),
        "domains": dict(domains.most_common()),
        "areas": dict(areas.most_common()),
        "duplicate_groups": duplicate_groups[:25],
        "unassigned_safety_and_energy": unassigned_safety,
        "entities": entries,
    }
