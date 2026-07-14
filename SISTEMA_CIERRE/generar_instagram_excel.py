# -*- coding: utf-8 -*-
"""
GENERADOR DE EXCEL PARA INSTAGRAM — AstroNexo
=============================================
Crea un Excel listo para el móvil con, por cada negocio: su Instagram (@handle),
un link directo para abrir el perfil, y un mensaje personalizado de DM listo para
copiar/pegar. Usa los negocios con Instagram de la base del motor.

Calidad: limpia los handles (muchos vienen como URL), verifica si el negocio ya
tiene web (para no decirle 'sin web' a quien la tiene), cualifica el ticket y
redacta cada mensaje con IA. Salta los que no tengan handle válido.

Uso:  python generar_instagram_excel.py 40
"""
import json
import re
import sys
from datetime import date
from pathlib import Path

import cerebro_ia
import cualificador
import verificar_web
from local_paths import MOTOR

AQUI = Path(__file__).resolve().parent
RESERVA = MOTOR / "cola_leads.json"
SALIDA = AQUI / f"instagram_mensajes_{date.today().isoformat()}.xlsx"

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass


def _handle(raw):
    """Extrae el @usuario limpio de cualquier formato (URL, @x, x)."""
    s = (raw or "").strip()
    if not s:
        return ""
    m = re.search(r"instagram\.com/([^/?#\s]+)", s, re.I)
    if m:
        s = m.group(1)
    s = s.lstrip("@").strip("/").strip()
    # handle válido de Instagram: letras, números, punto y guion bajo
    if re.fullmatch(r"[A-Za-z0-9._]{2,30}", s) and "instagram" not in s.lower():
        return s
    return ""


def _idioma(ld):
    c = (ld.get("ciudad") or "").lower()
    if any(x in c for x in ("lisboa", "porto", "braga", "coimbra", "faro", "aveiro")):
        return "Portugues"
    return "Espanol"


def cargar():
    res = json.loads(RESERVA.read_text(encoding="utf-8"))["leads"]
    vistos, out = set(), []
    for l in res:
        if not isinstance(l, dict):
            continue
        h = _handle(l.get("instagram"))
        if not h or h.lower() in vistos:
            continue
        vistos.add(h.lower())
        l = dict(l); l["_handle"] = h; l["idioma"] = _idioma(l)
        out.append(l)
    return out


def mensaje(nombre, ld):
    # verificar web real: si la tiene, gancho 'mejora' (no decir 'sin web')
    if not (ld.get("web") or "").strip():
        web = verificar_web.tiene_web_real(nombre, ld.get("email", ""), ld.get("ciudad", ""))
        if web:
            ld["web"] = web; ld["tiene_web"] = True
    perfil = cualificador.cualificar(nombre, ld)
    ld_ia = dict(ld)
    ld_ia["gancho"] = {"web_caida": "caida", "sin_web": "sin_web"}.get(perfil["gancho"], perfil["gancho"])
    ld_ia["sector"] = perfil["nicho"]
    ctx = {"servicio_label": perfil["servicio_label"], "ticket": perfil["ticket"],
           "guia_trato": cualificador.GUIA_TICKET[perfil["ticket"]], "valores": perfil["valores"]}
    r = cerebro_ia.mensaje_whatsapp(nombre, ld_ia, ctx=ctx)
    return r["texto"], perfil, r["motor"]


def main(n):
    from openpyxl import Workbook
    from openpyxl.styles import Font, Alignment, PatternFill
    leads = cargar()
    print(f"Negocios con Instagram válido: {len(leads)}. Generando {min(n, len(leads))} mensajes...")

    wb = Workbook(); ws = wb.active; ws.title = "Instagram - Hoy"
    cabecera = ["#", "Negocio", "Instagram", "Abrir perfil (toca)", "Ciudad", "Nicho", "Mensaje (copia y pega)"]
    ws.append(cabecera)
    azul = PatternFill("solid", fgColor="1F3864")
    for c in range(1, len(cabecera) + 1):
        cel = ws.cell(row=1, column=c)
        cel.font = Font(bold=True, color="FFFFFF"); cel.fill = azul
        cel.alignment = Alignment(vertical="center")
    anchos = [4, 26, 22, 40, 14, 16, 90]
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[chr(64 + i)].width = w

    hechos = 0
    for ld in leads:
        if hechos >= n:
            break
        nombre = ld.get("nombre", "negocio")
        h = ld["_handle"]
        try:
            msg, perfil, motor = mensaje(nombre, ld)
        except Exception as e:
            print(f"  [skip] {nombre}: {str(e)[:50]}"); continue
        if not msg or len(msg) < 20:
            continue
        hechos += 1
        fila = [hechos, nombre, "@" + h, f"https://instagram.com/{h}",
                ld.get("ciudad", ""), perfil["nicho"], msg]
        ws.append(fila)
        ws.cell(row=hechos + 1, column=7).alignment = Alignment(wrap_text=True, vertical="top")
        print(f"  {hechos}. @{h} ({perfil['nicho']}) [{motor}]")

    wb.save(SALIDA)
    print(f"\n=== EXCEL CREADO: {SALIDA} ===")
    print(f"    {hechos} negocios con mensaje personalizado, listos para enviar por Instagram.")


if __name__ == "__main__":
    n = 40
    for a in sys.argv[1:]:
        if a.isdigit():
            n = int(a)
    main(n)
