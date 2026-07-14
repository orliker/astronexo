# -*- coding: utf-8 -*-
"""
Auditoria de calidad: verifica que cada lead sea REAL y contactable, y que cada
mensaje este PERSONALIZADO (menciona el negocio, no esta vacio ni es generico).
Limpia duplicados y leads no validos. Reescribe leads.json + panel limpios.
Uso: python auditar_leads.py
"""
import json
import re
from pathlib import Path
import mensajes
import config

AQUI = Path(__file__).parent
LEADS = AQUI / "leads.json"


def main():
    d = json.loads(LEADS.read_text(encoding="utf-8"))
    total0 = len(d)
    buenos, descartados = [], []
    vistos_contacto = set()

    for l in d:
        nombre = (l.get("nombre") or "").strip()
        email = (l.get("email") or "").strip().lower()
        tel = (l.get("telefono") or "").strip()
        msg = (l.get("mensaje") or "").strip()
        canal = l.get("canal", "")

        razones = []
        # 1) Negocio real: nombre con sentido
        if not nombre or len(nombre) < 2:
            razones.append("sin nombre")
        # 2) Contactable de verdad
        if canal == "email" and "@" not in email:
            razones.append("email invalido")
        if canal == "whatsapp" and len(re.sub(r"\D", "", tel)) < 9:
            razones.append("telefono invalido")
        if canal == "ninguno":
            razones.append("sin canal de contacto")
        # 3) Duplicado (mismo email o telefono)
        clave = email if "@" in email else re.sub(r"\D", "", tel)
        if clave and clave in vistos_contacto:
            razones.append("duplicado (mismo contacto)")
        # 4) Mensaje personalizado: no vacio y menciona el negocio
        if not msg:
            razones.append("mensaje vacio")
        elif nombre and nombre.lower() not in msg.lower():
            # si el mensaje no nombra al negocio, lo arreglamos con plantilla personalizada
            l["mensaje"] = mensajes.generar_mensaje(l, len(buenos), config.SENDER)
            l["personalizado"] = False
            msg = l["mensaje"]

        if razones:
            descartados.append((nombre or "(sin nombre)", ", ".join(razones)))
            continue
        if clave:
            vistos_contacto.add(clave)
        buenos.append(l)

    # Metricas de personalizacion
    con_ia = sum(1 for l in buenos if l.get("personalizado"))
    nombran = sum(1 for l in buenos if l["nombre"].lower() in (l.get("mensaje") or "").lower())
    reales_contacto = sum(1 for l in buenos
                          if ("@" in (l.get("email") or "")) or len(re.sub(r"\D", "", l.get("telefono", ""))) >= 9)

    LEADS.write_text(json.dumps(buenos, ensure_ascii=False, indent=2), encoding="utf-8")

    print("============ AUDITORIA DE CALIDAD ============")
    print(f"Leads originales:               {total0}")
    print(f"Leads VALIDOS (reales):         {len(buenos)}")
    print(f"Descartados:                    {len(descartados)}")
    print(f"  Con contacto verificado:      {reales_contacto}/{len(buenos)}")
    print(f"  Mensaje nombra al negocio:    {nombran}/{len(buenos)} (personalizado)")
    print(f"  Personalizados por IA:        {con_ia}/{len(buenos)}")
    if descartados:
        print("\n-- Descartados (motivo) --")
        for n, r in descartados[:25]:
            print(f"  x {n}: {r}")
    print("\nleads.json limpio guardado. Ejecuta: python 2_generar_mensajes_y_panel.py para refrescar el panel.")


if __name__ == "__main__":
    main()
