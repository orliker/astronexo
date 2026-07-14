# -*- coding: utf-8 -*-
"""
CATALOGO DE SERVICIOS HIGH-TICKET + AUTO-MATCH.

Cada servicio es un producto vendible de ticket alto, con: a quien encaja, el
problema que cura, el rango de precio, y el "prompt-maestro" para que Claude Code
lo CONSTRUYA cuando el cliente cierre (coste de APIs = lo paga el cliente).

elegir_servicio(lead, aud, perfil) decide el servicio que MEJOR cura el dolor de
ESE negocio, combinando: el angulo del auditor (speed_to_lead / automatizacion),
el nicho, y senales del perfil (volumen de llamadas, reservas manuales, etc.).

No inventa: si el encaje no es claro, cae al servicio base (que siempre aplica).
"""

# Cada servicio: clave -> definicion.
SERVICIOS = {
    # ----- AGENTE DE VOZ IA (el del video de Santiago) -----
    "agente_voz": {
        "nombre": "Agente de voz IA 24/7 (recibe y hace llamadas)",
        "para": ("negocios con VOLUMEN de llamadas o leads telefonicos: inmobiliarias, "
                 "clinicas, concesionarios, alojamiento, servicios con cita previa"),
        "cura": ("nadie contesta el telefono fuera de horario y se pierden clientes; "
                 "el equipo gasta horas cualificando y agendando a mano"),
        "entrega": ("agente de voz que contesta y hace llamadas, cualifica, consulta el "
                    "inventario/CRM, agenda en calendario y deja resumen + score de cada "
                    "lead; mas un panel donde el cliente lo ve y administra"),
        "precio": "2.500-6.000€ setup + 400-900€/mes",
        "stack_cliente_paga": "Vapi (voz), Twilio (numero), Notion/CRM, cal.com, IA de resumen",
        "nichos": {"inmobiliaria_premium", "clinica_medica", "hotel_alojamiento",
                   "gimnasio_academia", "estetica_belleza", "veterinaria",
                   "taller_mecanico", "despacho_legal", "funeraria"},
    },
    # ----- SPEED-TO-LEAD (respuesta inmediata web/WhatsApp/email) -----
    "speed_to_lead": {
        "nombre": "Sistema Speed-to-Lead (respuesta en <5 min, 24/7)",
        "para": "cualquier negocio que recibe consultas por web/WhatsApp/email y responde tarde",
        "cura": "el 78% del negocio se lo lleva quien responde primero; cada lead que espera se va",
        "entrega": ("captura toda consulta entrante, responde y cualifica al instante con IA, "
                    "agenda la llamada y registra el lead con su estado y proxima accion"),
        "precio": "1.500-3.500€ setup + 250-500€/mes",
        "stack_cliente_paga": "n8n, webhook web, WhatsApp/Email, Google Calendar, Sheets",
        "nichos": set(),  # aplica a casi todos
    },
    # ----- AUTOMATIZACION DE PROCESO MANUAL -----
    "automatizacion": {
        "nombre": "Automatizacion a medida del proceso manual clave",
        "para": "negocios con tareas repetitivas a mano: reservas, presupuestos, seguimiento",
        "cura": "horas perdidas en tareas manuales y leads que se enfrian por el camino",
        "entrega": ("flujo n8n que automatiza el proceso que mas duele (captura, respuesta, "
                    "agenda, recordatorios, recuperacion de no-shows) con panel y logs"),
        "precio": "900-2.500€ setup + 250-450€/mes",
        "stack_cliente_paga": "n8n, Google Sheets/CRM, WhatsApp/Email del cliente",
        "nichos": {"clinica_medica", "estetica_belleza", "gimnasio_academia",
                   "barberia_peluqueria", "hotel_alojamiento"},
    },
    # ----- REPUTACION / RESENAS EN PILOTO AUTOMATICO (ROI mas visible) -----
    "resenas": {
        "nombre": "Reputacion en piloto automatico (mas resenas + respuestas)",
        "para": ("negocios locales cuya venta depende de las estrellas de Google: "
                 "clinicas, estetica, restaurantes, talleres, gimnasios, hoteles, opticas"),
        "cura": ("pierden clientes frente al competidor con mas estrellas; los clientes "
                 "contentos no dejan resena porque nadie se lo pide, y las criticas "
                 "negativas se quedan sin responder y hunden el ranking"),
        "entrega": ("tras cada servicio pide la resena por WhatsApp con link directo a "
                    "Google (filtra: contento->Google, descontento->formulario privado); "
                    "la IA propone respuesta a cada resena para aprobar en 1 clic; panel "
                    "con evolucion de nota, resenas/mes y comparativa con el competidor"),
        "precio": "1.500-2.500€ setup + 250-400€/mes",
        "stack_cliente_paga": "n8n, WhatsApp/Twilio, Google Business Profile API, IA, dashboard",
        "nichos": {"clinica_medica", "estetica_belleza", "hotel_alojamiento",
                   "gimnasio_academia", "barberia_peluqueria", "restaurante",
                   "optica", "taller_mecanico", "veterinaria"},
    },
    # ----- RESCATE DE NO-SHOWS Y CITAS PERDIDAS (venta = matematica pura) -----
    "no_shows": {
        "nombre": "Rescate de no-shows y huecos de cita perdidos",
        "para": "negocios con cita previa de valor: clinicas, estetica, fisio, dentistas, talleres",
        "cura": ("sillas vacias por no-shows y cancelaciones de ultima hora que no se "
                 "rellenan = miles de euros/mes perdidos"),
        "entrega": ("recordatorios multicanal con confirmar/reagendar en 1 clic; lista de "
                    "espera que rellena el hueco cancelado al instante; recuperacion de "
                    "cancelados; panel con € recuperados y no-show rate antes/despues"),
        "precio": "1.500-3.000€ setup + 250-450€/mes",
        "stack_cliente_paga": "n8n, WhatsApp/Twilio, su sistema de citas (cal.com/Calendar/API)",
        "nichos": {"clinica_medica", "estetica_belleza", "gimnasio_academia"},
    },
    # ----- RECEPCIONISTA WHATSAPP IA QUE RESERVA (no solo responde) -----
    "recepcionista_wa": {
        "nombre": "Recepcionista WhatsApp IA que reserva sola 24/7",
        "para": "negocios de cita que viven en WhatsApp: barberias, estetica, unas, masajes",
        "cura": ("el dueno no puede contestar el WhatsApp con las manos ocupadas; los "
                 "mensajes se acumulan y el cliente reserva en otro sitio"),
        "entrega": ("agente WhatsApp que responde 24/7, entiende lo que pide, consulta "
                    "huecos reales y RESERVA directamente en la agenda; confirma y recuerda; "
                    "panel para editar precios/servicios/horarios sin tocar la IA"),
        "precio": "2.000-3.500€ setup + 300-500€/mes",
        "stack_cliente_paga": "WhatsApp Business API/n8n, IA conversacional, cal.com/Calendar, Notion",
        "nichos": {"barberia_peluqueria", "estetica_belleza"},
    },
    # ----- PIPELINE DE PROSPECCION B2B (lo que tu mismo usas, vendido) -----
    "prospeccion_b2b": {
        "nombre": "Maquina de captacion B2B (prospeccion + cualificacion + agenda)",
        "para": "agencias, consultoras, software, servicios B2B de ticket alto",
        "cura": "el equipo comercial pierde tiempo con leads frios y no escala la prospeccion",
        "entrega": ("sistema que detecta empresas objetivo, las cualifica, redacta el contacto "
                    "personalizado, gestiona seguimiento y agenda reuniones; con panel y reportes"),
        "precio": "2.000-5.000€ setup + 400-800€/mes",
        "stack_cliente_paga": "n8n, IA (Groq/Gemini), Email/WhatsApp, CRM, Calendar",
        "nichos": {"agencia_marketing", "consultora_negocio", "empresa_software",
                   "startup_tecnologica"},
    },
}

BASE = "speed_to_lead"   # servicio que siempre aplica si nada encaja mejor


def _senales_volumen_llamadas(perfil):
    """True si el perfil sugiere VOLUMEN telefonico (encaja agente de voz)."""
    txt = ((perfil.get("que_hace", "") or "") + " " +
           " ".join(perfil.get("servicios", []) or [])).lower()
    pistas = ("reserva", "cita", "agenda", "llamada", "telefon", "atencion",
              "consulta", "recepcion", "booking", "marcacao", "marcaci")
    return any(p in txt for p in pistas)


def elegir_servicio(lead, aud, perfil=None):
    """Devuelve (clave_servicio, definicion) que mejor cura el dolor del lead.
    Orden = del mas especifico/vendible al mas generico."""
    perfil = perfil or {}
    nicho = lead.get("nicho", "")
    angulo = aud.get("angulo", "")
    sig = aud.get("signals", {})

    # 1) PROSPECCION B2B: nichos B2B puros (agencias, software, consultoras).
    if nicho in SERVICIOS["prospeccion_b2b"]["nichos"]:
        return "prospeccion_b2b", SERVICIOS["prospeccion_b2b"]

    # 2) AGENTE DE VOZ: nicho de volumen telefonico + reservas/citas a mano.
    sv = SERVICIOS["agente_voz"]
    if nicho in sv["nichos"] and (_senales_volumen_llamadas(perfil)
                                  or not sig.get("tiene_booking", True)):
        return "agente_voz", sv

    # 3) RECEPCIONISTA WHATSAPP IA: negocios de cita que viven en WhatsApp.
    sv = SERVICIOS["recepcionista_wa"]
    if nicho in sv["nichos"]:
        return "recepcionista_wa", sv

    # 4) RESCATE NO-SHOWS: negocios de cita de valor (clinicas, estetica, gym).
    sv = SERVICIOS["no_shows"]
    if nicho in sv["nichos"] and not sig.get("tiene_booking", True):
        return "no_shows", sv

    # 5) RESENAS: el ROI mas visible, encaja en casi todo negocio local de cara al publico.
    sv = SERVICIOS["resenas"]
    if nicho in sv["nichos"]:
        return "resenas", sv

    # 6) Por angulo del auditor: automatizacion de proceso manual.
    if angulo == "automatizacion" and nicho in SERVICIOS["automatizacion"]["nichos"]:
        return "automatizacion", SERVICIOS["automatizacion"]

    # 7) Base: Speed-to-Lead (siempre aplica).
    return BASE, SERVICIOS[BASE]


def resumen_servicio(clave):
    sv = SERVICIOS.get(clave, SERVICIOS[BASE])
    return f"{sv['nombre']} — {sv['precio']}"


if __name__ == "__main__":
    import json
    from pathlib import Path
    p = json.loads((Path(__file__).parent / "pipeline.json").read_text(encoding="utf-8"))
    for l in p:
        if l.get("ht_estado") in ("descartado",):
            continue
        clave, sv = elegir_servicio(l, l.get("ht_audit", {}), l.get("ht_perfil", {}))
        print(f"  {l.get('nombre','')[:30]:30} [{l.get('nicho','')[:18]:18}] -> {clave}")
