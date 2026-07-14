# -*- coding: utf-8 -*-
"""
ENRIQUECEDOR BANQA — deriva señales que el scraper NO rellena
=============================================================
Problema real detectado: el scoring (lead_scoring.py) está LISTO para señales tipo
BANQA (premium_positioning, automation_fit, missing_booking, growth_signals...), pero
el scraper deja esos campos vacíos. Resultado: leads premium ideales (inmobiliaria,
clínica, hotel boutique con web débil) salen con probabilidad baja y NO se contactan.

Este módulo deriva esas señales de los datos crudos que SÍ existen (nicho, web_estado,
instagram, nombre/título), de forma CONSERVADORA: solo marca una señal cuando hay
evidencia real, nunca infla. Así el scoring puntúa los leads BANQA como lo que son.

Uso:  lead = enriquecer(lead_crudo); luego score_lead(lead).
"""
import re
import unicodedata

# Nichos premium por definición (ticket medio-alto, decisión que necesita confianza).
_NICHOS_PREMIUM = {
    "inmobiliaria_premium", "hotel_alojamiento", "clinica_medica", "consultora_negocio",
    "despacho_legal", "optica", "veterinaria", "empresa_software", "startup_tecnologica",
    "agencia_marketing", "arquitectura", "interiorismo", "decoracion",
    # nichos BANQA recién añadidos al scraper
    "interiorismo_decoracion", "mueble_cocina", "joyeria", "fotografia_pro", "ecommerce_tienda", "moda", "boutique",
}
# Nichos donde una web/reservas online aporta mucho (automation/booking fit).
_NICHOS_BOOKING = {
    "clinica_medica", "hotel_alojamiento", "gimnasio_academia", "veterinaria",
    "optica", "estetica_belleza", "barberia_peluqueria", "autoescuela",
}
# Señales de expansión/novedad en el texto del negocio (nombre + título web).
_EXPANSION = re.compile(
    r"\b(nuev[oa]|apertura|inaugura|pr[oó]xima|2[ªa]?\s*(tienda|sede|local|cl[ií]nica)|"
    r"segunda\s+(tienda|sede)|expansi[oó]n|ampliaci[oó]n|new|opening|coming soon|grand opening)\b",
    re.I,
)
# Señales de múltiples sedes/líneas en el texto.
_MULTI = re.compile(
    r"\b(sucursal|filial|sedes|varias\s+(tiendas|cl[ií]nicas|sedes)|grupo|"
    r"\+\s*servicios|proyectos\s+y|asesor[ií]a\s+y|interiorismo\s+y|y\s+proyectos)\b",
    re.I,
)


def _txt(lead):
    return " ".join(str(lead.get(k) or "") for k in
                    ("nombre", "web_titulo", "categoria", "descripcion")).lower()


def _norm_web_status(lead):
    """Estado de web normalizado (igual criterio que lead_scoring._legacy_web_status)."""
    if lead.get("web_status"):
        return lead["web_status"]
    state = str(lead.get("web_estado") or "").lower()
    if state in {"sin_web", "no_web"} or lead.get("tiene_web") is False:
        return "none"
    if state in {"caida", "error"}:
        return "broken"
    if state == "mejorable" or lead.get("web_lento") or lead.get("web_mobile") is False:
        return "needs_refresh"
    if state == "ok" or lead.get("tiene_web") is True:
        return "good"
    return "unknown"


def enriquecer(lead: dict) -> dict:
    """Devuelve una COPIA del lead con las señales BANQA derivadas (conservador).
    No pisa valores ya presentes; solo rellena los que faltan con evidencia real."""
    out = dict(lead)
    niche = str(out.get("nicho") or out.get("sector") or "").lower()
    texto = _txt(out)
    web_status = _norm_web_status(out)
    tiene_presencia = bool(out.get("tiene_web") or out.get("web") or
                           out.get("instagram") or out.get("tiene_social"))

    # premium_positioning: nicho premium + tiene presencia real (no inventado: el nicho lo dice)
    if out.get("premium_positioning") is None and niche in _NICHOS_PREMIUM and tiene_presencia:
        out["premium_positioning"] = True

    # automation_fit / missing_booking: nichos de reservas con web no-óptima
    if out.get("automation_fit") is None and niche in _NICHOS_BOOKING:
        if web_status in {"none", "broken", "needs_refresh", "unknown"}:
            out["automation_fit"] = True
    if out.get("missing_booking") is None and niche in _NICHOS_BOOKING and web_status in {"none", "broken"}:
        out["missing_booking"] = True

    # growth_signals: solo si hay TEXTO real de expansión (nunca inventar)
    if not out.get("growth_signals"):
        signals = []
        if _EXPANSION.search(texto):
            signals.append("nueva_apertura")
        if signals:
            out["growth_signals"] = signals

    # multiple_locations / multi-servicio: solo con texto real
    if out.get("multiple_locations") is None and _MULTI.search(texto):
        out["multiple_locations"] = True

    # presencia social activa (señal de timing) ya la usa el scoring vía instagram/tiene_social
    out["web_status"] = web_status
    out["_banqa_enriquecido"] = True
    return out


if __name__ == "__main__":
    from lead_scoring import score_lead, eligible_for_whatsapp
    casos = [
        {"nombre": "ApaBCN Inmobiliaria", "nicho": "inmobiliaria_premium", "instagram": "apabcn",
         "tiene_social": True, "web_estado": "mejorable", "telefono": "34699792993",
         "contact_confidence": 0.8, "country": "ES"},
        {"nombre": "Clínica Dental Sonríe, nueva clínica en Aveiro", "nicho": "clinica_medica",
         "instagram": "sonrie", "tiene_social": True, "web_estado": "sin_web",
         "telefono": "351931879822", "contact_confidence": 0.8, "country": "PT"},
    ]
    for c in casos:
        antes = score_lead(c)
        despues = score_lead(enriquecer(c))
        print(f"\n{c['nombre'][:35]}")
        print(f"  ANTES:   prob={antes['probability_score']} priority={antes['commercial_priority_score']} "
              f"wa_elegible={eligible_for_whatsapp(antes)}")
        print(f"  DESPUÉS: prob={despues['probability_score']} priority={despues['commercial_priority_score']} "
              f"wa_elegible={eligible_for_whatsapp(despues)}")
