# -*- coding: utf-8 -*-
"""Deterministic commercial diagnosis based on observable lead evidence."""

from __future__ import annotations

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class CommercialDiagnosis:
    observed_evidence: list[str]
    pain_hypothesis: str
    service_key: str
    service_label: str
    expected_outcome: str
    decision_maker: str
    confidence: float
    claim_mode: str

    def to_dict(self) -> dict:
        return asdict(self)


SERVICE_CATALOG = {
    "no_target": {
        "service_label": "",
        "expected_outcome": "",
        "decision_maker": "",
        "pain_assertive": "",
        "pain_question": "",
        "confidence": 0.0,
    },
    "web_conversion": {
        "service_label": "landing o web de conversion",
        "expected_outcome": "convertir visitas y consultas dispersas en solicitudes comerciales mas claras",
        "decision_maker": "gerencia o responsable comercial",
        "pain_assertive": "la web ya existe, pero hoy deja demasiado espacio entre la visita y la consulta",
        "pain_question": "podria haber una oportunidad de mejorar como la web convierte visitas en consultas",
        "confidence": 0.84,
    },
    "seo_local": {
        "service_label": "seo local y optimizacion de ficha",
        "expected_outcome": "aparecer mejor en busquedas locales y convertir esa visibilidad en contactos",
        "decision_maker": "gerencia o propiedad",
        "pain_assertive": "la presencia local puede atraer mas demanda si la ficha y la visibilidad se ordenan mejor",
        "pain_question": "podria haber margen para mejorar la visibilidad local y convertirla mejor en contactos",
        "confidence": 0.8,
    },
    "captacion_local": {
        "service_label": "landing de conversion + SEO local",
        "expected_outcome": "captar mejor la demanda local que ya existe y llevarla a consultas o reservas mas claras",
        "decision_maker": "gerencia o propiedad",
        "pain_assertive": "la ficha local ya atrae interes, pero sin una landing propia parte de esa demanda se enfria antes de convertir",
        "pain_question": "podria haber una oportunidad de unir mejor la visibilidad local con una landing propia que convierta",
        "confidence": 0.91,
    },
    "ecommerce_recovery": {
        "service_label": "ecommerce y recuperacion de ventas",
        "expected_outcome": "recuperar mas ventas y simplificar el paso desde el catalogo hasta la compra",
        "decision_maker": "direccion o responsable comercial",
        "pain_assertive": "hay intencion de compra, pero el paso a checkout o seguimiento comercial parece demasiado manual",
        "pain_question": "podria haber una forma de simplificar el paso a compra y recuperar mas ventas",
        "confidence": 0.88,
    },
    "whatsapp_instagram": {
        "service_label": "automatizacion de WhatsApp e Instagram para responder, filtrar y agendar",
        "expected_outcome": "ordenar reservas, agenda y consultas desde Instagram y WhatsApp sin depender de responder una a una",
        "decision_maker": "gerencia o responsable comercial",
        "pain_assertive": "las consultas y reservas dependen demasiado de respuesta manual entre Instagram y WhatsApp",
        "pain_question": "podria haber una oportunidad de ordenar mejor las reservas y consultas que entran por Instagram o WhatsApp",
        "confidence": 0.82,
    },
    "call_automation": {
        "service_label": "bot de llamadas, filtrado y agenda",
        "expected_outcome": "convertir llamadas repetidas en citas y leads preparados sin frenar la operacion",
        "decision_maker": "operaciones o gerencia",
        "pain_assertive": "las llamadas repetidas y las citas a mano quitan tiempo y dejan oportunidades por cerrar",
        "pain_question": "podria haber una forma de ordenar llamadas y citas sin cargar mas al equipo",
        "confidence": 0.86,
    },
    "bot_prospeccion": {
        "service_label": "sistema propio de busqueda de clientes B2B (tipo Apollo, con prueba gratuita de unos dias)",
        "expected_outcome": "conseguir oportunidades nuevas sin depender de listas manuales ni prospeccion artesanal",
        "decision_maker": "direccion comercial o growth",
        "pain_assertive": "la captacion B2B sigue demasiado manual para sostener un flujo constante de oportunidades",
        "pain_question": "podria haber una forma de generar oportunidades B2B sin depender tanto de busqueda manual",
        "confidence": 0.87,
    },
    "business_app": {
        "service_label": "aplicacion a medida (movil o de escritorio) o portal de clientes",
        "expected_outcome": "ordenar la operacion comercial y el seguimiento sin hojas manuales ni pasos repetidos",
        "decision_maker": "operaciones o gerencia",
        "pain_assertive": "la operacion y el seguimiento interno siguen demasiado manuales para el volumen que manejan",
        "pain_question": "podria haber una oportunidad de ordenar mejor la operacion con una app o portal propio",
        "confidence": 0.89,
    },
    "automation_comercial": {
        "service_label": "automatizacion comercial concreta (agenda, facturas o seguimiento)",
        "expected_outcome": "ahorrar tiempo y convertir mejor conversaciones ya existentes",
        "decision_maker": "gerencia o propiedad",
        "pain_assertive": "hay margen para ordenar tareas comerciales que hoy dependen demasiado de hacerlo a mano",
        "pain_question": "podria haber una oportunidad de ordenar captacion o seguimiento sin aumentar la carga manual",
        "confidence": 0.58,
    },
    # Restaurantes/bares SIN reservas (walk-in): jamas ofrecer gestion de reservas.
    # El angulo es la experiencia digital en mesa: carta QR, pedidos, resenas.
    "menu_qr_experiencia": {
        "service_label": "carta digital con QR y experiencia digital en mesa (pedidos y resenas)",
        "expected_outcome": "que cada mesa vea la carta al dia, pida mas facil y deje resena sin trabajo extra del personal",
        "decision_maker": "propiedad o encargado de sala",
        "pain_assertive": "la carta en papel o PDF limita el ticket medio y las resenas que deja cada mesa",
        "pain_question": "podria haber margen para subir ticket medio y resenas con una carta QR y un flujo digital en mesa",
        "confidence": 0.84,
    },
}

EVIDENCE_LABELS = {
    "web_sin_cta": "web existente sin llamada a la accion clara",
    "formularios_dispersos": "formularios o puntos de contacto dispersos",
    "ficha_local_activa": "ficha local activa o presencia publica en Google",
    "sin_web_oficial": "sin web oficial verificada",
    "catalogo_sin_checkout": "catalogo visible sin checkout claro",
    "checkout_manual": "paso de compra o cierre todavia manual",
    "instagram_activo": "instagram activo",
    "sin_flujo_whatsapp": "sin flujo claro entre WhatsApp e Instagram",
    "reserva_por_dm": "las reservas parecen entrar por DM",
    "sin_reserva_online_visible": "web oficial verificada sin reserva o cita online visible",
    "ficha_publica_verificada": "ficha pública identificada con dirección y horario",
    "horario_sabado_publicado": "horario de sábado publicado",
    "horario_domingo_publicado": "horario de domingo publicado",
    "telefono_visible": "telefono comercial visible",
    "llamadas_repetidas": "llamadas repetidas o preguntas frecuentes por telefono",
    "citas_manual": "citas gestionadas a mano",
    "prospeccion_manual": "prospeccion manual",
    "servicio_b2b": "servicio B2B o venta consultiva",
    "formulario_pdf": "formularios o intake en PDF",
    "seguimiento_manual": "seguimiento manual",
    "sin_portal_clientes": "sin portal o app propia para clientes o equipo",
    "web_caida": "la web oficial no cargo en la comprobacion",
    "web_mejorable": "la web oficial presenta margen claro de mejora",
    "nicho_citas": "negocio con citas o atencion recurrente",
    "nicho_b2b": "negocio de venta consultiva o servicio B2B",
    "nicho_operativo": "operacion con llamadas y citas recurrentes",
    "sin_reservas_walk_in": "el negocio no acepta reservas (atencion walk-in)",
    "sin_carta_online": "sin carta o menu consultable online",
}

# Señales en texto libre (perfil de Instagram, evidencia scrapeada) de que el negocio
# NO acepta reservas. Si aparecen, ofrecer gestion de reservas es un tiro en el pie.
NO_RESERVATION_HINTS = (
    "no reserva", "sin reserva", "no aceptamos reserva", "walk-in", "walk in",
    "no bookings", "no booking", "walk ins", "sem reserva", "nao aceitamos reserva",
    "no hacemos reservas", "no se hacen reservas", "no se aceptan reservas",
    "nao fazemos reservas", "nao se fazem reservas", "nao aceitamos reservas",
    "sem marcacao", "sem marcacoes", "first come first served",
    "por orden de llegada", "orden de llegada",
)
RESTAURANT_LIKE = {"restaurante", "bar", "cafeteria", "cafe", "pizzeria", "hamburgueseria",
                   "taqueria", "cantina", "marisqueria", "asador", "brunch",
                   # Negocios de mostrador: atienden por orden de llegada, jamás
                   # ofrecerles gestión de reservas.
                   "panaderia", "pasteleria", "padaria", "pastelaria", "heladeria",
                   "gelateria", "kiosco", "fruteria", "carniceria", "pescaderia"}

NICHES_WHATSAPP = {
    "clinica_medica",
    "veterinaria",
    "optica",
    "gimnasio_academia",
    "barberia_peluqueria",
    "estetica_belleza",
    "autoescuela",
}
NICHES_CALL = {"inmobiliaria_premium", "despacho_legal", "taller_mecanico"}
NICHES_B2B = {"agencia_marketing", "consultora_negocio", "empresa_software", "startup_tecnologica"}
NICHES_ECOMMERCE = {"ecommerce_tienda", "joyeria", "mueble_cocina"}
# Restaurantes RE-INCLUIDOS (decisión del usuario 2026-06-29): un restaurante sin web
# es un lead legítimo (necesita web + carta online + reservas). Ya no se excluyen.
EXCLUDED_NICHES: set[str] = set()


def diagnose_commercial_need(lead: dict) -> CommercialDiagnosis:
    niche = _normalized(lead.get("nicho") or lead.get("sector"))
    web_status = _normalized(lead.get("web_status") or lead.get("web_estado"))
    markers = _collect_markers(lead, niche, web_status)

    if niche in EXCLUDED_NICHES:
        return _diagnosis("no_target", set())
    # COHERENCIA CRÍTICA: si el negocio NO acepta reservas (walk-in), ofrecer
    # automatización de reservas/citas es incoherente y quema el lead. El ángulo
    # correcto es la experiencia digital en mesa (carta QR, pedidos, reseñas).
    if "sin_reservas_walk_in" in markers:
        if niche in RESTAURANT_LIKE or niche == "restaurante":
            return _diagnosis("menu_qr_experiencia", markers)
        if web_status in {"broken", "caida", "error", "needs_refresh", "mejorable"} or (
            {"web_caida", "web_mejorable", "web_sin_cta"} & markers
        ):
            return _diagnosis("web_conversion", markers)
        return _diagnosis("seo_local", markers, confidence=0.66)
    # Restaurante: web/landing + visibilidad local si no tiene web; renovación si la
    # web falla; reservas por WhatsApp/IG si ya tiene web buena. Servicio concreto,
    # nunca genérico.
    if niche == "restaurante" or niche in RESTAURANT_LIKE:
        if web_status in {"broken", "caida", "error", "needs_refresh", "mejorable"} or (
            {"web_caida", "web_mejorable", "web_sin_cta"} & markers
        ):
            return _diagnosis("web_conversion", markers)
        if "sin_carta_online" in markers:
            return _diagnosis("menu_qr_experiencia", markers, confidence=0.72)
        # Una web buena no demuestra que el negocio acepte reservas. Solo ofrecemos
        # automatizarlas cuando el perfil aporta una señal positiva y concreta.
        if web_status in {"good", "ok", "excellent"} and (
            {"reserva_por_dm", "reservas_por_whatsapp", "reservas_manual"} & markers
        ):
            return _diagnosis("whatsapp_instagram", markers, confidence=0.66)
        if web_status in {"good", "ok", "excellent"}:
            return _diagnosis("menu_qr_experiencia", markers, confidence=0.7)
        if "sin_web_oficial" in markers:
            return _diagnosis("captacion_local", markers)
        # Un perfil sin enlace visible no demuestra que el negocio carezca de web.
        # Mantenemos la oportunidad, pero como hipótesis/pregunta de baja confianza.
        return _diagnosis("captacion_local", markers, confidence=0.62)
    if {"ficha_local_activa", "sin_web_oficial"} <= markers:
        return _diagnosis("captacion_local", markers)
    if ({"formulario_pdf", "seguimiento_manual"} & markers) and (
        "sin_portal_clientes" in markers or niche in {"despacho_legal", "empresa_software"}
    ):
        return _diagnosis("business_app", markers)
    if {"prospeccion_manual", "servicio_b2b"} <= markers:
        return _diagnosis("bot_prospeccion", markers)
    if ({"catalogo_sin_checkout", "checkout_manual"} & markers):
        return _diagnosis("ecommerce_recovery", markers)
    if ({"telefono_visible", "llamadas_repetidas"} & markers) and (
        niche in NICHES_CALL or "citas_manual" in markers
    ):
        return _diagnosis("call_automation", markers)
    # Una fricción web verificada es más específica que una suposición derivada
    # únicamente del sector. Solo cede ante señales explícitas de un flujo mejor.
    if web_status in {"broken", "caida", "error", "needs_refresh", "mejorable"} or (
        {"web_sin_cta", "formularios_dispersos", "web_caida", "web_mejorable"} & markers
    ):
        return _diagnosis("web_conversion", markers)
    if niche in NICHES_B2B:
        return _diagnosis("bot_prospeccion", markers, confidence=0.63)
    if niche in NICHES_ECOMMERCE:
        return _diagnosis("ecommerce_recovery", markers, confidence=0.66)
    if niche in NICHES_CALL and not markers:
        return _diagnosis("call_automation", markers, confidence=0.65)
    if ({"instagram_activo", "sin_flujo_whatsapp", "sin_reserva_online_visible"} & markers):
        return _diagnosis("whatsapp_instagram", markers)
    if niche in NICHES_WHATSAPP:
        confidence = 0.62 if not ({"sin_flujo_whatsapp", "reserva_por_dm"} & markers) else 0.68
        return _diagnosis("whatsapp_instagram", markers, confidence=confidence)
    if "ficha_local_activa" in markers:
        return _diagnosis("seo_local", markers)
    return _diagnosis("automation_comercial", markers, confidence=0.58 if markers else 0.52)


def _diagnosis(service_key: str, markers: set[str], confidence: float | None = None) -> CommercialDiagnosis:
    spec = SERVICE_CATALOG[service_key]
    if service_key == "no_target":
        return CommercialDiagnosis(
            observed_evidence=[],
            pain_hypothesis="",
            service_key="no_target",
            service_label="",
            expected_outcome="",
            decision_maker="",
            confidence=0.0,
            claim_mode="no_target",
        )
    final_confidence = confidence if confidence is not None else spec["confidence"]
    claim_mode = "question" if final_confidence < 0.7 else "assertive"
    pain_key = "pain_question" if claim_mode == "question" else "pain_assertive"
    observed = [_render_evidence(marker) for marker in sorted(markers, key=_evidence_sort_key)] or [
        "evidencia observada insuficiente"
    ]
    return CommercialDiagnosis(
        observed_evidence=observed,
        pain_hypothesis=spec[pain_key],
        service_key=service_key,
        service_label=spec["service_label"],
        expected_outcome=spec["expected_outcome"],
        decision_maker=spec["decision_maker"],
        confidence=round(final_confidence, 2),
        claim_mode=claim_mode,
    )


def _collect_markers(lead: dict, niche: str, web_status: str) -> set[str]:
    markers = {
        _normalized(item)
        for item in lead.get("evidence", [])
        if str(item or "").strip()
    }
    if web_status in {"none", "sin_web", "no_web"}:
        markers.add("sin_web_oficial")
    elif web_status in {"broken", "caida", "error"}:
        markers.add("web_caida")
    elif web_status in {"needs_refresh", "mejorable"}:
        markers.add("web_mejorable")
    if lead.get("instagram"):
        markers.add("instagram_activo")
    # Texto libre observado (perfil IG, notas del scraper): si dice que no aceptan
    # reservas, marcarlo para que el diagnóstico nunca ofrezca gestión de reservas.
    free_text = " ".join(
        str(lead.get(key) or "")
        for key in ("profile_clue", "descripcion", "bio", "notas")
    ).lower() + " " + " ".join(str(item or "") for item in lead.get("evidence", [])).lower()
    if any(hint in free_text for hint in NO_RESERVATION_HINTS):
        markers.add("sin_reservas_walk_in")
    return {marker for marker in markers if marker}


def _render_evidence(marker: str) -> str:
    return EVIDENCE_LABELS.get(marker, marker.replace("_", " "))


def _evidence_sort_key(marker: str) -> tuple[int, str]:
    return (0 if "web" in marker else 1, marker)


def _normalized(value: object) -> str:
    return str(value or "").strip().lower().replace(" ", "_")


__all__ = ["CommercialDiagnosis", "diagnose_commercial_need"]
