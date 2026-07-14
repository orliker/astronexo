# -*- coding: utf-8 -*-
"""
Genera un GUION PERSONALIZADO por cada empresa de la lista de llamadas.

Por cada lead, la IA analiza el negocio real (nombre, tipo, ciudad, estado de su
web, redes) y devuelve: analisis, flaquezas detectadas, a quien preguntar, y el
guion completo de la llamada (saludo, valor, pregunta, micro-cierre, objeciones).

Salida: LLAMADAS_HOY.xlsx con 1 fila por empresa + columnas de guion, y una hoja
con cada guion en formato legible.

Honesto: el nombre del dueno NO esta en los datos publicos. La IA indica por quien
preguntar de forma realista (ej. "el responsable/gerente"), nunca inventa nombres.
"""
import csv
import json
import os
import time
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

import ia
import ofertas
import core_idioma as ci
import secreto
from core_log import log
from core_throttle import pausa_humana

AQUI = Path(__file__).parent
CSV = AQUI / "LISTA_LLAMADAS_HOY.csv"
SALIDA = AQUI / "LLAMADAS_HOY.xlsx"


def _datos_reales():
    """Indexa los leads scrapeados por telefono (tienen web, estado, etc.)."""
    raw = []
    if (AQUI / "leads_raw.json").exists():
        raw += json.loads((AQUI / "leads_raw.json").read_text(encoding="utf-8"))
    for f in os.listdir(AQUI):
        if f.startswith("cola_leads"):
            try:
                d = json.loads((AQUI / f).read_text(encoding="utf-8"))
                raw += d.get("leads", []) if isinstance(d, dict) else []
            except Exception:
                pass
    return {l.get("telefono"): l for l in raw}


SYSTEM = (
    "Eres un experto en ventas consultivas B2B y en marketing/SEO, que prepara a un "
    "comercial (Alex, de AstroNexo, estudio de desarrollo web y automatizaciones) para "
    "una LLAMADA EN FRIO por WhatsApp a un negocio. Analizas el negocio y entregas un "
    "guion ACCIONABLE y PERSONALIZADO. Reglas: nunca hablar de precio en la primera "
    "llamada; tono profesional pero cercano; ofrecer valor primero; objetivo = conseguir "
    "un 'si, mandame eso' (demo/idea), no cerrar la venta. JAMAS menciones que usas IA. "
    "Si no sabes el nombre del dueno, di por quien preguntar de forma generica (el "
    "responsable/gerente); NUNCA inventes un nombre propio."
)


def _prompt(lead, idioma_nombre, of):
    señales = (
        f"Empresa: {lead.get('nombre','')}\n"
        f"Tipo de negocio: {lead.get('nicho','').replace('_',' ')}\n"
        f"Ciudad: {lead.get('ciudad','')} ({idioma_nombre})\n"
        f"Tiene web: {'si' if lead.get('tiene_web') else 'NO'}\n"
        f"Estado de su web: {lead.get('web_estado','desconocido')}"
        f"{' (no carga/da error)' if lead.get('web_estado')=='caida' else ''}"
        f"{' (lenta o no responsive en movil)' if lead.get('web_estado')=='mejorable' else ''}\n"
        f"Titulo de su web (si hay): {lead.get('web_titulo','') or 'n/d'}\n"
        f"Redes sociales: {'tiene' if lead.get('tiene_social') else 'no detectadas'}\n"
        f"Servicio que le encaja de AstroNexo: {of.get('nombre','')} (gancho: {of.get('gancho','')})\n"
    )
    return (
        f"Idioma de la llamada: {idioma_nombre}. ESCRIBE EL GUION EN ESE IDIOMA.\n\n"
        f"Datos reales del negocio a llamar:\n{señales}\n"
        "Analiza ESTE negocio en concreto y devuelve SOLO este JSON (sin texto fuera):\n"
        "{\n"
        '  "a_quien_preguntar": "<por quien preguntar al descolgar; si el nombre del negocio es de persona usalo, si no, generico tipo el responsable/gerente>",\n'
        '  "analisis": "<2-3 frases: que hace este negocio y como capta clientes probablemente>",\n'
        '  "flaquezas": "<2-3 debilidades digitales concretas y reales segun los datos (web caida, sin web, no aparece en Google, etc.)>",\n'
        '  "saludo": "<la PRIMERA frase exacta que dice Alex al descolgar, natural y en el idioma; incluye Hola/Boa tarde + por quien pregunta>",\n'
        '  "valor": "<lo que dice tras el saludo: la observacion concreta sobre SU negocio que aporta valor, sin vender>",\n'
        '  "pregunta": "<una pregunta abierta sobre como captan clientes hoy, para que hablen ellos>",\n'
        '  "propuesta": "<el micro-cierre: ofrecer preparar una demo/idea gratis y mandarla por WhatsApp, sin precio>",\n'
        '  "objecion_precio": "<que responder EXACTO si preguntan cuanto cuesta, sin dar cifra>",\n'
        '  "objecion_notiempo": "<que responder si dicen que no tienen tiempo>",\n'
        '  "cierre": "<frase para cerrar con clase si dicen que no>"\n'
        "}"
    )


def guion_de_lead(lead):
    idi_cod = ci.codigo_idioma(lead.get("ubicacion") or lead.get("ciudad", ""), lead.get("telefono", ""))
    idi_nom = {"pt": "portugues de Portugal", "es": "espanol"}.get(idi_cod, "espanol")
    _, of = ofertas.mejor_oferta(lead.get("nicho", ""), lead.get("tiene_web", False))
    out = ia.generar_json(_prompt(lead, idi_nom, of), SYSTEM, temperature=0.6)
    return out


# ----------------------------- Excel -----------------------------
AZUL = PatternFill("solid", fgColor="1F4E78")
VERDE = PatternFill("solid", fgColor="C6EFCE")
AMAR = PatternFill("solid", fgColor="FFF2CC")
BLANCO_BOLD = Font(bold=True, color="FFFFFF")
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center")
BORDE = Border(*[Side(style="thin", color="BFBFBF")] * 4)


def construir_excel(items):
    wb = Workbook()
    # --- Hoja 1: tabla resumen + guion en columnas ---
    ws = wb.active
    ws.title = "Llamadas"
    cols = ["#", "Hora", "Empresa", "WhatsApp", "Ciudad", "Idioma", "Tipo", "Ticket",
            "A quien preguntar", "Analisis", "Flaquezas", "SALUDO (di esto)",
            "Valor (luego esto)", "Pregunta", "Propuesta (cierre)",
            "Si preguntan precio", "Si no tienen tiempo", "Cierre con clase",
            "Resultado", "Notas"]
    ws.append(cols)
    for c in range(1, len(cols) + 1):
        cell = ws.cell(1, c)
        cell.fill = AZUL; cell.font = BLANCO_BOLD; cell.alignment = CENTER; cell.border = BORDE
    for it in items:
        g = it["guion"] or {}
        ws.append([
            it["orden"], it["hora"], it["empresa"], it["whatsapp"], it["ciudad"],
            it["idioma"], it["tipo"], it["ticket"],
            g.get("a_quien_preguntar", ""), g.get("analisis", ""), g.get("flaquezas", ""),
            g.get("saludo", ""), g.get("valor", ""), g.get("pregunta", ""),
            g.get("propuesta", ""), g.get("objecion_precio", ""),
            g.get("objecion_notiempo", ""), g.get("cierre", ""), "", "",
        ])
    anchos = [4, 7, 26, 15, 12, 10, 16, 14, 22, 40, 40, 44, 44, 38, 40, 38, 34, 32, 16, 24]
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.border = BORDE; cell.alignment = WRAP
        row[11].fill = AMAR   # SALUDO resaltado
        row[18].fill = VERDE  # Resultado para anotar
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions

    # --- Hoja 2: guion legible, uno debajo de otro (para leer en la llamada) ---
    ws2 = wb.create_sheet("Guiones (lectura)")
    ws2.column_dimensions["A"].width = 130
    f = 1
    for it in items:
        g = it["guion"] or {}
        ws2.cell(f, 1, f"#{it['orden']}  ·  {it['empresa']}  ·  {it['whatsapp']}  ·  {it['hora']}  ·  {it['ciudad']} ({it['idioma']})").font = Font(bold=True, size=12, color="1F4E78"); f += 1
        for etiqueta, clave in [
            ("Preguntar por", "a_quien_preguntar"), ("Analisis", "analisis"),
            ("Flaquezas (su problema)", "flaquezas"), (">> SALUDO (di esto al descolgar)", "saludo"),
            ("Luego (valor)", "valor"), ("Pregunta", "pregunta"),
            ("Propuesta / cierre", "propuesta"), ("Si preguntan precio", "objecion_precio"),
            ("Si no tienen tiempo", "objecion_notiempo"), ("Si dicen que no", "cierre"),
        ]:
            celda = ws2.cell(f, 1, f"{etiqueta}: {g.get(clave,'')}")
            celda.alignment = WRAP
            if "SALUDO" in etiqueta:
                celda.fill = AMAR; celda.font = Font(bold=True)
            f += 1
        f += 1  # linea en blanco entre empresas
    wb.save(SALIDA)


def main():
    cred = secreto.cargar()
    if not secreto.tiene_ia(cred):
        log.info("No hay IA disponible; no puedo personalizar. Revisa la API key.")
        return
    with open(CSV, encoding="utf-8-sig") as fh:
        filas = list(csv.DictReader(fh, delimiter=";"))
    datos = _datos_reales()

    items = []
    for i, fila in enumerate(filas, 1):
        tel = fila["WhatsApp"].replace("+", "")
        lead = datos.get(tel, {})
        # completar lead con lo del CSV por si no esta en datos
        lead.setdefault("nombre", fila["Empresa"])
        lead.setdefault("nicho", fila["Tipo de negocio"].replace(" ", "_"))
        lead.setdefault("ciudad", fila["Ciudad"])
        lead["telefono"] = tel
        log.info("[%d/%d] Analizando %s...", i, len(filas), fila["Empresa"][:35])
        g = None
        try:
            g = guion_de_lead(lead)
        except Exception as e:
            log.warning("   IA fallo en %s: %s", fila["Empresa"][:30], e)
        items.append({
            "orden": fila["Orden"], "hora": fila["Hora sugerida"], "empresa": fila["Empresa"],
            "whatsapp": fila["WhatsApp"], "ciudad": fila["Ciudad"], "idioma": fila["Idioma"],
            "tipo": fila["Tipo de negocio"], "ticket": fila["Ticket estimado"], "guion": g,
        })
        # Guardado incremental cada 5 (por si Cloudflare bloquea a mitad).
        if i % 5 == 0:
            construir_excel(items + [{**{k: fila2[k2] for k, k2 in [
                ("orden","Orden"),("hora","Hora sugerida"),("empresa","Empresa"),
                ("whatsapp","WhatsApp"),("ciudad","Ciudad"),("idioma","Idioma"),
                ("tipo","Tipo de negocio"),("ticket","Ticket estimado")]}, "guion": None}
                for fila2 in filas[i:]])
            log.info("   ...guardado parcial (%d/%d)", i, len(filas))
        pausa_humana(media=7.0, sigma=1.5, minimo=5.0)  # ritmo lento anti-bloqueo

    construir_excel(items)
    con_guion = sum(1 for it in items if it["guion"])
    log.info("LISTO: %s | guiones IA: %d/%d (resto sin guion por bloqueo IA)",
             SALIDA.name, con_guion, len(items))


if __name__ == "__main__":
    main()
