# -*- coding: utf-8 -*-
"""Promote verified reserve profiles until today's Instagram target is covered."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import instagram_bridge as ig
from local_paths import AURA_SERVER


SERVER = AURA_SERVER


def main(target: int = 50) -> int:
    registry = json.loads((SERVER / "sent_dms.json").read_text(encoding="utf-8")).get("enviados", {})
    today = date.today().isoformat()
    sent_today = sum(1 for item in registry.values() if str(item.get("fecha", "")).startswith(today))
    needed = max(0, target - sent_today)
    already = {str(handle).lower() for handle in registry}
    reserve = json.loads((SERVER / "dm_reserve.json").read_text(encoding="utf-8"))
    selected = [item for item in reserve if str(item.get("username", "")).lower() not in already][:needed]
    ig.write_queue(selected)
    print(f"SENT_TODAY={sent_today} NEEDED={needed} PROMOTED={len(selected)}")
    return 0 if len(selected) == needed else 2


if __name__ == "__main__":
    raise SystemExit(main())
