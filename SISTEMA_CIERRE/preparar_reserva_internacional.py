# -*- coding: utf-8 -*-
"""Construye una reserva internacional aislada a partir del inventario existente."""

from __future__ import annotations

import json
from pathlib import Path

import market_strategy
from local_paths import MOTOR


SOURCES = (
    MOTOR / "cola_leads.json",
    MOTOR / "leads_candidates_fresh.json",
)
OUTPUT = MOTOR / "leads_candidates_fresh_international.json"


def load_items(path: Path) -> list[dict]:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    items = raw.get("leads", raw) if isinstance(raw, dict) else raw
    return [item for item in items if isinstance(item, dict)] if isinstance(items, list) else []


def build_reserve(items: list[dict]) -> list[dict]:
    unique: dict[str, dict] = {}
    for item in items:
        lead = market_strategy.enrich_lead(item)
        if lead.get("market_group") != "international":
            continue
        email = str(lead.get("email") or "").strip().lower()
        if not email or "@" not in email:
            continue
        current = unique.get(email)
        score = int(lead.get("commercial_priority_score") or lead.get("probability_score") or 0)
        current_score = int((current or {}).get("commercial_priority_score") or (current or {}).get("probability_score") or 0)
        if current is None or score > current_score:
            unique[email] = lead
    result = list(unique.values())
    result.sort(key=market_strategy.market_rank, reverse=True)
    return result


def write_atomic(path: Path, data: list[dict]) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def main() -> int:
    reserve = build_reserve([item for source in SOURCES for item in load_items(source)])
    write_atomic(OUTPUT, reserve)
    counts = {
        country: sum(1 for lead in reserve if lead.get("country") == country)
        for country in sorted(market_strategy.SUPPORTED_INTERNATIONAL)
    }
    counts = {country: count for country, count in counts.items() if count}
    print(json.dumps({"total": len(reserve), "countries": counts}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
