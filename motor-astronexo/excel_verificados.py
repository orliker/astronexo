# -*- coding: utf-8 -*-
"""
Toma los numeros VERIFICADOS con WhatsApp real (_verificados.json), coge los 30
mejores por ticket, y genera LLAMADAS_VERIFICADAS.xlsx con guion personalizado por
cada uno (IA; si bloquea, plantilla). Todos los numeros tienen WhatsApp confirmado.
"""
import json
import datetime as _dt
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
import generar_guiones_personalizados as gen  # reusa SYSTEM, _prompt, guion_de_lead

AQUI = Path(__file__).parent
VERIF = AQUI / "_verificados.json"
SALIDA = AQUI / "LLAMADAS_VERIFICADAS.xlsx"
N = 30

PRIO = {"empresa_software": 10, "startup_tecnologica": 10, "agencia_marketing": 10,
        "consultora_negocio": 9, "inmobiliaria_premium": 9, "ecommerce_tienda": 9,
        "clinica_medica": 7, "hotel_alojamiento": 7, "gimnasio_academia": 6,
        "estetica_belleza": 5, "barberia_peluqueria": 4, "tatuaje": 4, "restaurante": 3}
TICKET = {"empresa_software": "Alto (500€+)", "startup_tecnologica": "Alto (500€+)",
          "agencia_marketing": "Alto (500€+)", "consultora_negocio": "Alto (500€+)",
          "inmobiliaria_premium": "Alto (500€+)", "ecommerce_tienda": "Alto (390€+)",
          "clinica_medica": "Medio (169-300€)", "hotel_alojamiento": "Medio (169€+)",
          "gimnasio_academia": "Medio (149€+)", "estetica_belleza": "Medio (149€)",
          "barberia_peluqueria": "Medio (149€)", "tatuaje": "Medio (149€)",
          "restaurante": "Bajo (79-149€)"}

AZUL = PatternFill("solid", fgColor="1F4E78"); AMAR = PatternFill("solid", fgColor="FFF2CC")
VERDE = PatternFill("solid", fgColor="C6EFCE")
BLANCO_BOLD = Font(bold=True, color="FFFFFF"); WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center"); BORDE = Border(*[Side(style="thin", color="BFBFBF")] * 4)


def main():
    verif = json.loads(VERIF.read_text(encoding="utf-8"))
    con_wa = [v for v in verif if v.get("tiene_whatsapp")]
    con_wa.sort(key=lambda l: (-PRIO.get(l.get("nicho", ""), 1), -l.get("score", 0)))
    sel = con_wa[:N]
    log.info("Verificados con WhatsApp: %d | uso los %d mejores", len(con_wa), len(sel))

    # horas: 11:00-13:00 (15) y 16:00-18:00 (15), ~8 min/llamada
    horas = []
    for i in range(len(sel)):
        base = _dt.datetime.now().replace(hour=11, minute=0, second=0, microsecond=0) if i < 15 else \
               _dt.datetime.now().replace(hour=16, minute=0, second=0, microsecond=0)
        horas.append((base + _dt.timedelta(minutes=8 * (i % 15))).strftime("%H:%M"))

    items = []
    usar_ia = secreto.tiene_ia(secreto.cargar())
    for i, l in enumerate(sel):
        l.setdefault("telefono", l.get("telefono", ""))
        g = None
        if usar_ia:
            try:
                g = gen.guion_de_lead(l)
            except Exception as e:
                log.warning("   IA fallo en %s (plantilla): %s", l.get("nombre", "?")[:30], e)
        items.append({"orden": i + 1, "hora": horas[i], "lead": l, "guion": g})
        if usar_ia and g:
            pausa_humana(media=3.0, sigma=0.8, minimo=2.0)
        if (i + 1) % 5 == 0:
            log.info("   guiones %d/%d...", i + 1, len(sel))

    _excel(items)
    con_g = sum(1 for it in items if it["guion"])
    log.info("LISTO: %s | %d llamadas, %d con guion IA (resto plantilla)", SALIDA.name, len(items), con_g)


def _plantilla(l):
    """Guion basico por datos reales si la IA no esta (siempre util)."""
    idi = ci.codigo_idioma(l.get("ubicacion") or l.get("ciudad", ""), l.get("telefono", ""))
    nombre = l.get("nombre", "")
    est = l.get("web_estado", "")
    flaq = {"sin_web": "No tiene web propia detectada.", "caida": "Su web no carga / da error.",
            "mejorable": "Su web carga lenta o no se ve bien en movil."}.get(est, "Mejorar su captacion online.")
    if idi == "es":
        return {"a_quien_preguntar": "el responsable / gerente",
                "analisis": f"{nombre}: negocio del sector {l.get('nicho','').replace('_',' ')} en {l.get('ciudad','')}.",
                "flaquezas": flaq,
                "saludo": f"Hola, muy buenas, ¿hablo con el responsable de {nombre}?",
                "valor": f"Le llamo porque vi su negocio y noté un detalle: {flaq.lower()} Eso puede estar costándole clientes.",
                "pregunta": "¿Cómo suelen captar clientes nuevos ahora mismo, más por internet o boca a boca?",
                "propuesta": "Le puedo preparar una pequeña idea sin compromiso y se la mando por WhatsApp. ¿Le parece?",
                "objecion_precio": "Depende de lo que necesiten; prefiero enseñarle algo concreto primero y ya hablamos de números con sentido.",
                "objecion_notiempo": "Le entiendo, por eso son 30 segundos. Si no le encaja, lo dejamos y ya está.",
                "cierre": "Sin problema, gracias por atenderme. Que vaya muy bien."}
    return {"a_quien_preguntar": "o responsável",
            "analisis": f"{nombre}: negocio de {l.get('nicho','').replace('_',' ')} em {l.get('ciudad','')}.",
            "flaquezas": flaq, "saludo": f"Boa tarde, estou à procura do responsável da {nombre}?",
            "valor": f"Liguei porque vi o vosso negócio e notei um detalhe: {flaq.lower()}",
            "pregunta": "Como costumam atrair clientes novos, mais pela internet ou boca a boca?",
            "propuesta": "Posso preparar-vos uma ideia sem compromisso e enviar por WhatsApp. Faz sentido?",
            "objecion_precio": "Depende do que precisam; prefiro mostrar-vos algo concreto primeiro.",
            "objecion_notiempo": "Compreendo, por isso são 30 segundos. Se não encaixar, ficamos por aqui.",
            "cierre": "Sem problema, obrigado pela atenção. Bom trabalho."}


def _excel(items):
    wb = Workbook(); ws = wb.active; ws.title = "Llamadas verificadas"
    cols = ["#", "Hora", "Empresa", "WhatsApp (VERIFICADO)", "Ciudad", "Idioma", "Tipo", "Ticket",
            "A quien preguntar", "Analisis", "Flaquezas", "SALUDO (di esto)", "Valor",
            "Pregunta", "Propuesta", "Si preguntan precio", "Si no tienen tiempo", "Si dicen no",
            "Resultado", "Notas"]
    ws.append(cols)
    for c in range(1, len(cols) + 1):
        cell = ws.cell(1, c); cell.fill = AZUL; cell.font = BLANCO_BOLD; cell.alignment = CENTER; cell.border = BORDE
    for it in items:
        l = it["lead"]; g = it["guion"] or _plantilla(l)
        idi = ci.codigo_idioma(l.get("ubicacion") or l.get("ciudad", ""), l.get("telefono", ""))
        ws.append([it["orden"], it["hora"], l.get("nombre", ""), "+" + l.get("telefono", ""),
                   l.get("ciudad", ""), {"es": "Espanol", "pt": "Portugues"}.get(idi, idi),
                   l.get("nicho", "").replace("_", " "), TICKET.get(l.get("nicho", ""), "Medio"),
                   g.get("a_quien_preguntar", ""), g.get("analisis", ""), g.get("flaquezas", ""),
                   g.get("saludo", ""), g.get("valor", ""), g.get("pregunta", ""), g.get("propuesta", ""),
                   g.get("objecion_precio", ""), g.get("objecion_notiempo", ""), g.get("cierre", ""), "", ""])
    anchos = [4, 7, 26, 18, 12, 10, 16, 14, 22, 38, 38, 44, 44, 36, 40, 36, 32, 30, 16, 22]
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.border = BORDE; cell.alignment = WRAP
        row[11].fill = AMAR; row[18].fill = VERDE
    ws.freeze_panes = "C2"; ws.auto_filter.ref = ws.dimensions
    wb.save(SALIDA)


if __name__ == "__main__":
    main()
