# -*- coding: utf-8 -*-
"""Send exactly one real WhatsApp and report a target-1 structured result."""

from __future__ import annotations

import enviar_whatsapp_directo as sender
from run_result import RunResult


def select_canary_phone(leads):
    def rank(lead):
        strong_web = (
            lead.get("web_status") in {"needs_refresh", "none", "broken"}
            and float(lead.get("web_confidence", 0) or 0) >= 0.9
        )
        niche = str(lead.get("nicho") or "")
        preferred_niche = niche in {
            "clinica_medica",
            "hotel_alojamiento",
            "inmobiliaria_premium",
        }
        return (
            int(strong_web),
            int(lead.get("ticket") == "alto"),
            int(preferred_niche),
            int(niche == "clinica_medica"),
            int(lead.get("commercial_priority_score", 0) or 0),
        )

    eligible = [
        lead for lead in leads
        if str(lead.get("telefono") or "").strip() and str(lead.get("mensaje") or "").strip()
    ]
    if not eligible:
        return ""
    return str(max(eligible, key=rank).get("telefono") or "")


def main() -> int:
    before = sender._enviados_hoy(sender._registro())
    # Sin tanda aprobada el canary NO se rinde: el sender tiene top-up del pool
    # fresco y sus propios guards de calidad. El cupo diario no es negociable.
    try:
        preferred_phone = select_canary_phone(sender.load_prepared_batch())
    except Exception:
        preferred_phone = ""
    sender.enviar_tanda("enviar", 1, preferred_phone=preferred_phone)
    after = sender._enviados_hoy(sender._registro())
    confirmed = max(0, after - before)
    result = RunResult(
        status="completed" if confirmed >= 1 else "partial",
        target=1,
        minimum=1,
        confirmed=confirmed,
        terminal=confirmed,
        remaining=0 if confirmed else 1,
        reason_code="canary_confirmed" if confirmed else "canary_not_confirmed",
        attempted=1,
    )
    print(result.output_line())
    return 0 if result.is_complete() else 2


if __name__ == "__main__":
    raise SystemExit(main())
