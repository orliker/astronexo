# -*- coding: utf-8 -*-
"""Convert live Instagram profile validation into a grounded send queue."""

from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

import instagram_bridge as ig
from instagram_research import build_evidence, build_instagram_dm, derive_lead_clue
from local_paths import AURA_SERVER
from service_intelligence import diagnose_offer
import message_strategy


HERE = Path(__file__).resolve().parent
SERVER = AURA_SERVER
AUDIT = SERVER / f"live_profile_audit_{date.today().isoformat()}.json"
SOURCE_REPORT = HERE / "data" / f"instagram_batch_report_{date.today().isoformat()}.json"
FINAL_REPORT = HERE / "data" / f"instagram_live_final_{date.today().isoformat()}.json"
RESERVE = SERVER / "dm_reserve.json"


def main() -> int:
    source = json.loads(SOURCE_REPORT.read_text(encoding="utf-8"))["approved"]
    live = {x["username"]: x for x in json.loads(AUDIT.read_text(encoding="utf-8"))}
    finalized = []
    for original in source:
        username = original["username"]
        profile = live.get(username) or {}
        if not profile.get("canMessage"):
            continue
        research = build_evidence({"u": username, **profile})
        lead = {
            "nombre": original.get("business_name") or username,
            "instagram": username,
            "nicho": original.get("niche") or "",
            "ciudad": original.get("city") or "",
            "idioma": "Portugues" if str(original.get("city") or "").lower() in {
                "coimbra", "lisboa", "porto", "braga", "aveiro", "faro", "cascais", "funchal"
            } else "Espanol",
            "web_status": "good" if profile.get("hasExternalLink") else "unknown",
            "evidence": list(dict.fromkeys((original.get("observed_evidence") or []) + research["observed_evidence"])),
        }
        clue_text = research.get("profile_clue") or ""
        if clue_text.lower().strip("@ ") in {username.lower(), "presença ativa no instagram"}:
            fallback = derive_lead_clue(lead)
            clue_text, clue_source = fallback["text"], fallback["source"]
        else:
            clue_source = "perfil_instagram_en_vivo"
        lead["profile_clue"] = clue_text
        lead["clue_source"] = "perfil_instagram" if clue_source == "perfil_instagram_en_vivo" else clue_source
        # Conservar el diagnóstico comercial del expediente verificado. El scrape
        # en vivo actualiza la observación del perfil, no borra la auditoría previa.
        diagnosis = original.get("diagnosis") or diagnose_offer(lead)
        generated = message_strategy.generate_with_gemini(lead, "instagram")
        if not generated.get("ok"):
            continue
        message = generated["text"].strip()
        finalized.append({
            "username": username,
            "message": message,
            "message_engine": message_strategy.engine_label(generated),
            "business_name": lead["nombre"],
            "profile_clue": clue_text,
            "live_meta": profile.get("meta", ""),
            "live_header": profile.get("header", ""),
            "evidence": lead["evidence"],
            "diagnosis": diagnosis,
            "validated_at": datetime.now().astimezone().isoformat(),
        })

    primary, reserve = finalized[:50], finalized[50:]
    ig.write_queue([{"username": x["username"], "message": x["message"]} for x in primary])
    RESERVE.write_text(json.dumps([{"username": x["username"], "message": x["message"]} for x in reserve], ensure_ascii=False, indent=2), encoding="utf-8")
    FINAL_REPORT.write_text(json.dumps({
        "created_at": datetime.now().astimezone().isoformat(),
        "live_validated": len(finalized),
        "primary_count": len(primary),
        "reserve_count": len(reserve),
        "primary": primary,
        "reserve": reserve,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"LIVE_VALIDATED={len(finalized)} PRIMARY={len(primary)} RESERVE={len(reserve)}")
    return 0 if len(primary) == 50 else 2


if __name__ == "__main__":
    raise SystemExit(main())
