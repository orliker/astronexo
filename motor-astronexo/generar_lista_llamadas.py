# -*- coding: utf-8 -*-
"""
Genera la LISTA DE LLAMADAS EN FRIO (WhatsApp) del dia: 30 mejores leads de
Portugal y Espana con numero apto para WhatsApp, priorizando ticket medio-alto
(negocios donde se habla con el dueno directo). Salida: Excel (CSV) + guion.
"""
import csv
import json
import os
import datetime as _dt
from pathlib import Path

import core_validacion as cv
import core_idioma as ci
import ofertas
import mensajes
import personalizar
import secreto
from core_log import log

AQUI = Path(__file__).parent
N_LLAMADAS = 30

# Solo PT y ES (lo que pidio el usuario; BR si aparece, bienvenido).
PAISES_OK = ("portugal", "espana", "españa", "spain", "brasil", "brazil")
CIUDADES_PT_ES = ("lisboa", "porto", "madrid", "barcelona", "valencia", "braga",
                  "gaia", "matosinhos", "sevilla", "malaga", "bilbao", "coimbra",
                  "faro", "cascais", "zaragoza", "murcia", "alicante", "vigo")

# Nichos por ticket: medio-alto primero (donde mas dinero y se habla con el jefe).
TICKET = {
    "empresa_software": "Alto (500€+)", "startup_tecnologica": "Alto (500€+)",
    "agencia_marketing": "Alto (500€+)", "consultora_negocio": "Alto (500€+)",
    "inmobiliaria_premium": "Alto (500€+)", "ecommerce_tienda": "Alto (390€+)",
    "clinica_medica": "Medio (169-300€)", "hotel_alojamiento": "Medio (169€+)",
    "gimnasio_academia": "Medio (149€+)",
    "estetica_belleza": "Medio-bajo (149€)", "barberia_peluqueria": "Medio-bajo (149€)",
    "tatuaje": "Medio-bajo (149€)", "restaurante": "Bajo (79-149€)",
}
PRIORIDAD_TICKET = {  # cuanto mas alto, antes en la lista
    "empresa_software": 10, "startup_tecnologica": 10, "agencia_marketing": 10,
    "consultora_negocio": 9, "inmobiliaria_premium": 9, "ecommerce_tienda": 9,
    "clinica_medica": 7, "hotel_alojamiento": 7, "gimnasio_academia": 6,
    "estetica_belleza": 5, "barberia_peluqueria": 4, "tatuaje": 4, "restaurante": 3,
}


def es_pt_es(lead):
    ciudad = (lead.get("ciudad", "") + " " + lead.get("ubicacion", "")).lower()
    tel = lead.get("telefono", "")
    if tel.startswith("351") or tel.startswith("34") or tel.startswith("55"):
        return True
    return any(c in ciudad for c in CIUDADES_PT_ES)


def cargar_todo():
    leads = []
    raw = AQUI / "leads_raw.json"
    if raw.exists():
        leads += json.loads(raw.read_text(encoding="utf-8"))
    # cola(s) archivadas o activa
    for f in os.listdir(AQUI):
        if f.startswith("cola_leads"):
            try:
                data = json.loads((AQUI / f).read_text(encoding="utf-8"))
                leads += data.get("leads", []) if isinstance(data, dict) else []
            except Exception:
                pass
    return leads


def main():
    cred = secreto.cargar()
    leads = cargar_todo()
    log.info("Leads en bruto (raw + cola): %d", len(leads))

    # Filtro: PT/ES + WhatsApp valido + nombre + no repetido por telefono.
    vistos, candidatos = set(), []
    for l in leads:
        t = l.get("telefono", "")
        if not cv.tiene_whatsapp_probable(t):
            continue
        if not es_pt_es(l) or not l.get("nombre"):
            continue
        if t in vistos:
            continue
        vistos.add(t)
        candidatos.append(l)

    log.info("Candidatos PT/ES con WhatsApp: %d", len(candidatos))

    # Ordenar: ticket alto primero, luego score, luego sin web (mas facil de cerrar).
    def clave(l):
        return (
            -PRIORIDAD_TICKET.get(l.get("nicho", ""), 1),
            -l.get("score", 0),
            0 if l.get("web_estado") in ("sin_web", "caida") else 1,
        )
    candidatos.sort(key=clave)
    seleccion = candidatos[:N_LLAMADAS]

    # Hora sugerida para llamar (repartir 30 llamadas en franjas buenas).
    # Manana 10:00-13:00 (mejor para B2B), tarde 16:00-19:00.
    horas = []
    base_m = _dt.datetime.now().replace(hour=10, minute=0, second=0, microsecond=0)
    for i in range(len(seleccion)):
        # ~10 min por llamada; 15 por la manana, 15 por la tarde.
        if i < 15:
            t = base_m + _dt.timedelta(minutes=12 * i)
        else:
            base_t = _dt.datetime.now().replace(hour=16, minute=0, second=0, microsecond=0)
            t = base_t + _dt.timedelta(minutes=12 * (i - 15))
        horas.append(t.strftime("%H:%M"))

    # Personalizar un gancho por lead con IA (si responde), si no, gancho por nicho.
    usar_ia = secreto.tiene_ia(cred)
    filas = []
    for i, l in enumerate(seleccion):
        clave_of, of = ofertas.mejor_oferta(l["nicho"], l.get("tiene_web", False))
        idi = ci.codigo_idioma(l.get("ubicacion") or l.get("ciudad", ""), l.get("telefono", ""))
        gancho = _gancho(l, of)
        filas.append({
            "Orden": i + 1,
            "Hora sugerida": horas[i],
            "Empresa": l.get("nombre", ""),
            "WhatsApp": "+" + l.get("telefono", ""),
            "Ciudad": l.get("ciudad", ""),
            "Idioma": {"pt": "Portugues", "es": "Espanol"}.get(idi, idi),
            "Tipo de negocio": l.get("nicho", "").replace("_", " "),
            "Ticket estimado": TICKET.get(l.get("nicho", ""), "Medio"),
            "Estado web": l.get("web_estado", "?"),
            "Que ofrecer": of["nombre"],
            "Gancho (su problema)": gancho,
            "Score": l.get("score", 0),
        })

    # Guardar CSV (Excel lo abre directo). Separador ; para que Excel ES/PT lo lea bien.
    salida = AQUI / "LISTA_LLAMADAS_HOY.csv"
    with open(salida, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(filas)

    log.info("Lista generada: %s (%d llamadas)", salida.name, len(filas))
    log.info("Idiomas: %s", {k: sum(1 for x in filas if x['Idioma'] == k) for k in set(x['Idioma'] for x in filas)})
    return filas


def _gancho(lead, of):
    est = lead.get("web_estado", "")
    nicho = lead.get("nicho", "")
    if est == "sin_web":
        return "No tiene web propia: oportunidad de presencia digital desde cero."
    if est == "caida":
        return "Su web NO carga / da error (verificado): urgencia real."
    if est == "mejorable":
        return "Su web carga lenta o no se ve bien en movil (verificado)."
    if nicho in ("empresa_software", "startup_tecnologica", "agencia_marketing", "consultora_negocio"):
        return "Equipo tecnico externo para acelerar su desarrollo/automatizaciones."
    return f"Mejorar su captacion online: {of.get('gancho', 'presencia digital')}."


if __name__ == "__main__":
    main()
