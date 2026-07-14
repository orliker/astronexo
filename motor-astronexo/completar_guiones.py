# -*- coding: utf-8 -*-
"""
Rellena SOLO los guiones que faltan en LLAMADAS_HOY.xlsx (los que se quedaron
vacios porque la IA se bloqueo a mitad). No toca los que ya estan hechos.
Reejecutable: corre las veces que haga falta hasta tener los 30.
"""
import json
import os
import time
from pathlib import Path

from openpyxl import load_workbook

import generar_guiones_personalizados as gen
import secreto
from core_log import log
from core_throttle import pausa_humana

AQUI = Path(__file__).parent
SALIDA = AQUI / "LLAMADAS_HOY.xlsx"

# Columnas del guion en la hoja "Llamadas" (1-indexed): de "A quien preguntar"(9)
# a "Cierre con clase"(18). La col 12 es SALUDO (la que miramos para saber si falta).
COL_SALUDO = 12
MAP = {  # columna Excel -> clave del JSON de la IA
    9: "a_quien_preguntar", 10: "analisis", 11: "flaquezas", 12: "saludo",
    13: "valor", 14: "pregunta", 15: "propuesta", 16: "objecion_precio",
    17: "objecion_notiempo", 18: "cierre",
}


def datos_por_tel():
    return gen._datos_reales()


def main():
    if not secreto.tiene_ia(secreto.cargar()):
        log.info("Sin IA disponible. Aborto.")
        return
    wb = load_workbook(SALIDA)
    ws = wb["Llamadas"]
    datos = datos_por_tel()

    faltan = [r for r in range(2, ws.max_row + 1) if not ws.cell(r, COL_SALUDO).value]
    log.info("Guiones que faltan: %d", len(faltan))
    if not faltan:
        log.info("Ya estan los 30 completos. Nada que hacer.")
        return

    hechos = 0
    for r in faltan:
        empresa = ws.cell(r, 3).value
        tel = str(ws.cell(r, 4).value or "").replace("+", "")
        nicho = str(ws.cell(r, 7).value or "").replace(" ", "_")
        ciudad = ws.cell(r, 5).value
        lead = datos.get(tel, {})
        lead.setdefault("nombre", empresa)
        lead.setdefault("nicho", nicho)
        lead.setdefault("ciudad", ciudad)
        lead["telefono"] = tel
        log.info("Completando %s...", str(empresa)[:35])
        try:
            g = gen.guion_de_lead(lead)
        except Exception as e:
            log.warning("   IA fallo en %s: %s", str(empresa)[:30], e)
            g = None
        if g:
            for col, clave in MAP.items():
                ws.cell(r, col, g.get(clave, ""))
            ws.cell(r, COL_SALUDO).fill = gen.AMAR
            hechos += 1
            wb.save(SALIDA)  # guardar tras cada uno (no perder progreso)
        pausa_humana(media=8.0, sigma=1.5, minimo=6.0)

    # Reconstruir la hoja 2 (lectura) con todo lo que haya ahora.
    _rehacer_hoja_lectura(wb, ws)
    wb.save(SALIDA)
    restantes = sum(1 for rr in range(2, ws.max_row + 1) if not ws.cell(rr, COL_SALUDO).value)
    log.info("Completados ahora: %d | aun faltan: %d", hechos, restantes)
    if restantes:
        log.info("La IA volvio a bloquear. Ejecuta otra vez completar_guiones.py en unos minutos.")
    else:
        log.info("LISTO: los 30 guiones completos en %s", SALIDA.name)


def _rehacer_hoja_lectura(wb, ws):
    from openpyxl.styles import Font, Alignment
    if "Guiones (lectura)" in wb.sheetnames:
        del wb["Guiones (lectura)"]
    ws2 = wb.create_sheet("Guiones (lectura)")
    ws2.column_dimensions["A"].width = 130
    WRAP = Alignment(wrap_text=True, vertical="top")
    f = 1
    etiquetas = [("Preguntar por", 9), ("Analisis", 10), ("Flaquezas (su problema)", 11),
                 (">> SALUDO (di esto)", 12), ("Luego (valor)", 13), ("Pregunta", 14),
                 ("Propuesta / cierre", 15), ("Si preguntan precio", 16),
                 ("Si no tienen tiempo", 17), ("Si dicen que no", 18)]
    for r in range(2, ws.max_row + 1):
        cab = f"#{ws.cell(r,1).value}  ·  {ws.cell(r,3).value}  ·  {ws.cell(r,4).value}  ·  {ws.cell(r,2).value}  ·  {ws.cell(r,5).value} ({ws.cell(r,6).value})"
        ws2.cell(f, 1, cab).font = Font(bold=True, size=12, color="1F4E78"); f += 1
        for et, col in etiquetas:
            c = ws2.cell(f, 1, f"{et}: {ws.cell(r, col).value or ''}")
            c.alignment = WRAP
            if "SALUDO" in et:
                c.fill = gen.AMAR; c.font = Font(bold=True)
            f += 1
        f += 1


if __name__ == "__main__":
    main()
