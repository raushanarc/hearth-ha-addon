#!/usr/bin/env python3
"""Entrypoint for Hearth — Visual Automation Studio for Home Assistant."""
from __future__ import annotations

import os
import uvicorn


def main() -> None:
    host = os.environ.get("HEARTH_HOST", "0.0.0.0")
    port = int(os.environ.get("HEARTH_PORT", "8124"))
    reload_flag = os.environ.get("HEARTH_RELOAD", "false").lower() == "true"
    uvicorn.run("backend.app:app", host=host, port=port, reload=reload_flag)


if __name__ == "__main__":
    main()
