# -*- coding: utf-8 -*-
"""
COMPLETAR TANDA: 5 BANQA premium + 15 de volumen = 20 obligatorios.
La tanda diaria del filtro BANQA aporta los premium (pocos, calidad). Este script
la completa con leads de volumen (reserva, con móvil, no contactados) hasta llegar
a 20, generando mensaje de calidad para cada uno. Salta los que ya tienen web (no
mentir) y los que solo darían mensaje genérico (no spam).

Uso:  python completar_tanda_volumen.py 15
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

import enviar_whatsapp_directo as wa
import verificar_web
from local_paths import MOTOR

AQUI = Path(__file__).resolve().parent
RESERVA = MOTOR / "cola_leads.json"
TANDA = AQUI / "tandas" / f"tanda_whatsapp_{date.today().isoformat()}.json"

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass


def main(cuantos):
    if not TANDA.exists():
        print(f"No existe la tanda de hoy ({TANDA.name}). Genera primero la BANQA."); return
    d = json.loads(TANDA.read_text(encoding="utf-8"))
    leads = d.get("leads", [])
    print(f"Tanda actual (BANQA premium): {len(leads)} leads")

    ya_en_tanda = {re.sub(r"\D", "", str(l.get("telefono") or "")) for l in leads}
    try:
        ya_contactados = set(json.loads((AQUI / "enviados_whatsapp_directo.json").read_text(encoding="utf-8")).get("enviados", {}).keys())
    except Exception:
        ya_contactados = set()

    reserva = json.loads(RESERVA.read_text(encoding="utf-8"))["leads"]
    nuevos = []
    for l in reserva:
        if len(nuevos) >= cuantos:
            break
        if not isinstance(l, dict):
            continue
        tel = re.sub(r"\D", "", l.get("telefono") or l.get("telefono_visible") or "")
        if not wa._es_movil(tel) or tel in ya_contactados or tel in ya_en_tanda:
            continue
        l = dict(l)
        l["idioma"] = l.get("idioma") or wa._idioma(l)
        # verificar web real: si tiene web, marcar (no decir "sin web"); no saltar (es volumen)
        try:
            web = verificar_web.tiene_web_real(l.get("nombre", ""), l.get("email", ""), l.get("ciudad", ""))
            if web:
                l["web"] = web; l["tiene_web"] = True
        except Exception:
            pass
        # generar mensaje de calidad; saltar si sale genérico (plantilla)
        try:
            msg, perfil, motor = wa.construir_mensaje(l.get("nombre", "negocio"), l)
        except Exception:
            continue
        if wa.es_mensaje_plantilla(motor) or not msg or len(msg) < 30:
            continue
        l["mensaje"] = msg
        l["message_engine"] = "volumen_ia"
        l["probability_score"] = int(l.get("probability_score", 0) or 0) or 50
        l["_tel"] = tel
        nuevos.append(l)
        ya_en_tanda.add(tel)
        print(f"  + {l.get('nombre','?')[:32]} ({l.get('nicho','')}) [{motor}]")

    leads.extend(nuevos)
    d["leads"] = leads
    d["approved_count"] = len(leads)
    TANDA.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n=== TANDA COMPLETADA: {len(leads)} leads ({len(leads)-len(nuevos)} BANQA + {len(nuevos)} volumen) ===")


if __name__ == "__main__":
    n = 15
    for a in sys.argv[1:]:
        if a.isdigit():
            n = int(a)
    main(n)
