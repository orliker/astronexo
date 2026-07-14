# -*- coding: utf-8 -*-
"""Rewrite an approved WhatsApp batch jointly so messages are structurally distinct."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path

import ai_team
import message_guard


HERE = Path(__file__).resolve().parent


def main() -> int:
    path = HERE / "tandas" / f"tanda_whatsapp_{date.today().isoformat()}.json"
    batch = json.loads(path.read_text(encoding="utf-8"))
    leads = batch.get("leads", [])
    briefs = [
        {
            "id": index,
            "business": lead.get("nombre"),
            "language": lead.get("idioma"),
            "city": lead.get("ciudad"),
            "niche": lead.get("nicho"),
            "evidence": lead.get("evidence", []),
            "title": next(
                (x.split(":", 1)[1] for x in lead.get("evidence", []) if x.startswith("titulo:")),
                "",
            ),
        }
        for index, lead in enumerate(leads)
    ]
    prompt = f"""
Redacta un primer WhatsApp unico para cada negocio de este JSON:
{json.dumps(briefs, ensure_ascii=False, indent=2)}

Devuelve SOLO un array JSON de objetos con id y text.
Reglas obligatorias:
- Entre 220 y 290 caracteres por mensaje y una sola pregunta final.
- Presentate como Alex de AstroNexo Studio, integrado con naturalidad.
- Usa solo evidencia observada. Sin_reserva_online_visible permite decir unicamente
  que no viste una reserva online visible. Cualquier gestion manual debe ser hipotesis.
- Cada mensaje debe mencionar una actividad, servicio o contexto exclusivo del negocio.
- Ofrece una muestra concreta y gratuita relacionada con ese negocio.
- Los mensajes deben diferir en apertura, ritmo, orden, dolor, muestra y cierre.
- Prohibido repetir frases completas, mini mapa, puede costar tiempo y oportunidades,
  hemos preparado, sin compromiso y la misma estructura cambiando el nombre.
- No mezcles idiomas, no uses horario ni ficha publica, no inventes resultados.
"""
    result = ai_team.gemini_generate(
        prompt,
        system="Eres un redactor comercial humano, preciso y creativo. Priorizas evidencia y diversidad real.",
        temperature=0.75,
        max_output_tokens=5000,
        response_mime_type="application/json",
    )
    if not result.ok:
        print(f"BLOQUEADO:{result.error}")
        return 2
    try:
        rows = json.loads(result.text)
    except Exception:
        print("BLOQUEADO:json_invalido")
        return 2
    by_id = {int(row["id"]): str(row["text"]).strip() for row in rows}
    if len(by_id) != len(leads):
        print("BLOQUEADO:cantidad_incorrecta")
        return 2
    errors = {}
    for index, lead in enumerate(leads):
        message_errors = message_guard.validate_message(by_id[index], lead)
        if message_errors:
            errors[index] = message_errors
    if errors:
        print("BLOQUEADO:" + json.dumps(errors, ensure_ascii=False))
        return 2
    for index, lead in enumerate(leads):
        text = message_guard.normalize_message(by_id[index])
        lead["mensaje"] = text
        lead["message_engine"] = f"gemini:{result.model}:batch_diverse"
        lead["message_fingerprint"] = message_guard.message_fingerprint(
            text, lead.get("nombre", "")
        )
    temp = path.with_suffix(".json.tmp")
    temp.write_text(json.dumps(batch, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)
    print(f"DIVERSIFICADOS={len(leads)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
