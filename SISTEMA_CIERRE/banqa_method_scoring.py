# -*- coding: utf-8 -*-
"""
BANQA METHOD — SCORING DE LEADS TIPO BANQA
==========================================
BANQA (cliente que SÍ cerró) no era un lead de volumen: tenía web débil, era
premium, multi-servicio (tienda + interiorismo + home staging + proyectos) y en
EXPANSIÓN (2ª tienda en Costa Brava). El sistema de volumen (sin-web/restaurantes)
NO detecta estos leads. Este módulo sí: puntúa el "encaje BANQA" y devuelve el
ángulo, canal, oferta y la evidencia real para personalizar el mensaje.

NO toca el sistema actual. Es una capa nueva, opt-in. Devuelve un dict con:
  banqa_fit_score, premium_visual_fit, expansion_signal, web_mismatch_signal,
  multi_service_signal, preview_candidate, outreach_angle, suggested_channel,
  first_message_type, followup_strategy, recommended_offer, reason_for_contact,
  personalization_evidence
"""
import re

# Nichos premium / visuales / ticket medio-alto = terreno BANQA.
NICHOS_PREMIUM = {
    "inmobiliaria_premium": 30, "inmobiliaria": 28, "interiorismo": 30, "decoracion": 28,
    "mueble": 26, "arquitectura": 28, "arquitecto": 28, "consultora_negocio": 24,
    "consultora": 24, "clinica_medica": 22, "clinica": 22, "dental": 22, "optica": 20,
    "veterinaria": 18, "hotel_alojamiento": 22, "hotel": 22, "abogado": 18, "asesoria": 16,
    "joyeria": 24, "moda": 22, "boutique": 24, "fotografia": 18, "eventos": 18,
}
# Nichos BLOQUEADos / de bajo fit BANQA (el usuario los descarta para este método).
NICHOS_BLOQUEADOS = ("restaurante", "bar", "cafe", "comida", "tapas", "pizzeria",
                     "barberia", "peluqueria", "estetica", "belleza", "tatuaje",
                     "gimnasio", "fast", "kebab", "hamburgues")
# Señales de expansión / novedad en el texto del negocio.
_EXPANSION = re.compile(r"\b(nuevo|nueva|apertura|inaugura|pr[oó]xima|2[ªa]?\s*(tienda|sede|local)|"
                        r"segunda\s+(tienda|sede)|expansi[oó]n|ampliaci[oó]n|new|opening|coming soon)\b", re.I)
# Multi-servicio: el negocio hace varias cosas (señal BANQA fuerte).
_MULTISERVICIO = re.compile(r"\b(y|&|\+|,| e )\b.*\b(proyecto|asesor|dise[ñn]|interior|staging|"
                            r"consultor|reforma|servicio|taller|estudio)\b", re.I)


def _txt(ld):
    return " ".join(str(ld.get(k) or "") for k in
                    ("nombre", "web_titulo", "nicho", "descripcion", "categoria")).lower()


def _premium_visual_fit(nicho, ld):
    n = (nicho or "").lower()
    for k, pts in NICHOS_PREMIUM.items():
        if k in n:
            return pts, k.replace("_", " ")
    # marca con señales visuales aunque el nicho no esté listado
    if ld.get("tiene_social") and ld.get("instagram"):
        return 10, "marca con presencia visual"
    return 0, ""


def _web_mismatch(ld):
    """Web existente pero DÉBIL (lo de BANQA): web mejorable/lenta/no-móvil, o
    IG activo mientras la web flojea. Devuelve (puntos, evidencia)."""
    estado = (ld.get("web_estado") or "").lower()
    tiene_web = ld.get("tiene_web")
    social = ld.get("tiene_social") or ld.get("instagram")
    if tiene_web:
        if estado in ("mejorable", "antigua", "confusa") or ld.get("web_lento") or ld.get("web_mobile") is False:
            ev = "tiene web pero floja"
            if ld.get("web_lento"): ev += " (lenta)"
            if ld.get("web_mobile") is False: ev += " (mal en móvil)"
            extra = 8 if social else 0   # IG activo + web floja = mismatch fuerte
            return 26 + extra, ev
        if estado == "ok" and social:
            return 8, "web correcta pero su marca da para más"
    elif social:
        # sin web pero CON marca visual fuerte (IG) -> su presencia no está al nivel
        return 14, "tiene Instagram pero no web a la altura"
    return 0, ""


def banqa_fit(nombre, ld):
    """Calcula el encaje BANQA del lead. Devuelve el dict completo de señales."""
    nicho = (ld.get("nicho") or ld.get("sector") or "").lower()
    texto = _txt(ld)

    bloqueado = any(b in nicho or b in texto for b in NICHOS_BLOQUEADOS)
    premium_pts, premium_ev = _premium_visual_fit(nicho, ld)
    mismatch_pts, mismatch_ev = _web_mismatch(ld)
    expansion = bool(_EXPANSION.search(texto))
    multiservicio = bool(_MULTISERVICIO.search(texto))

    score = premium_pts + mismatch_pts
    if expansion:    score += 18
    if multiservicio: score += 16
    if ld.get("tiene_social"): score += 4
    # ticket aparente (score del motor) suma un poco
    try: score += min(int(ld.get("score", 0)) // 20, 6)
    except Exception: pass
    # penalizaciones
    if bloqueado:                              score -= 45
    if not (ld.get("web") or ld.get("instagram") or ld.get("email")):  # imposible de contactar/ver
        score -= 25
    if not premium_ev and not mismatch_ev and not expansion and not multiservicio:
        score -= 20                            # sin ángulo claro = no es BANQA
    score = max(0, min(100, score))

    # evidencia real para personalizar (NO inventar)
    evidencias = []
    if premium_ev:    evidencias.append(premium_ev)
    if mismatch_ev:   evidencias.append(mismatch_ev)
    if expansion:     evidencias.append("señales de nueva apertura/expansión")
    if multiservicio: evidencias.append("ofrece varias líneas (no solo una cosa)")
    if ld.get("instagram"): evidencias.append(f"Instagram @{ld['instagram']}")

    # ángulo de outreach
    if mismatch_ev and "floja" in mismatch_ev:
        angle = "Su web no está al nivel de su marca: ordenarla y hacerla convertir."
    elif expansion:
        angle = "Aprovechar la nueva apertura/expansión para una web a la altura."
    elif multiservicio:
        angle = "Ordenar sus varias líneas de negocio en una experiencia clara."
    elif "Instagram" in " ".join(evidencias) and not ld.get("tiene_web"):
        angle = "Su Instagram es fuerte pero no tiene web que lo acompañe."
    else:
        angle = "Mejorar su presencia digital para transmitir mejor su valor."

    # canal sugerido (según fit y datos)
    if premium_pts >= 22 and ld.get("email"):
        canal = "email"          # premium/B2B -> email consultivo
    elif ld.get("instagram") and (not ld.get("tiene_web") or "floja" in (mismatch_ev or "")):
        canal = "instagram"      # IG mejor que web
    elif ld.get("telefono") or ld.get("telefono_visible"):
        canal = "whatsapp"
    elif ld.get("email"):
        canal = "email"
    else:
        canal = "instagram"

    preview_candidate = score >= 55 and (premium_pts >= 14 or mismatch_pts >= 20)

    # oferta recomendada por ticket
    if score >= 75:
        oferta = "Fase 1 mejora estratégica (ancla arriba: reconstrucción / tienda premium)"
    elif score >= 55:
        oferta = "Fase 1 mejora visual+estratégica de la web, con preview previa"
    else:
        oferta = "Web/landing base orientada a conversión"

    return {
        "banqa_fit_score": score,
        "premium_visual_fit": premium_pts,
        "expansion_signal": expansion,
        "web_mismatch_signal": bool(mismatch_ev),
        "multi_service_signal": multiservicio,
        "preview_candidate": preview_candidate,
        "outreach_angle": angle,
        "suggested_channel": canal,
        "first_message_type": "consultivo" if canal == "email" else "corto-humano",
        "followup_strategy": "humano sin presión (estilo BANQA): 2 toques suaves, 0 insistencia",
        "recommended_offer": oferta,
        "reason_for_contact": angle,
        "personalization_evidence": evidencias,
        "bloqueado": bloqueado,
    }


if __name__ == "__main__":
    # demo rápida
    casos = [
        ("BANQA", {"nicho": "mueble", "tiene_web": True, "web_estado": "mejorable",
                   "tiene_social": True, "instagram": "banqa", "web_titulo": "Banqa tienda y proyectos de interiorismo, nueva tienda Costa Brava", "email": "contacto@ejemplo.com", "score": 80}),
        ("Pizzería Pepe", {"nicho": "restaurante", "tiene_web": False, "web_estado": "sin_web", "telefono": "34600000000"}),
        ("Óptica Clara", {"nicho": "optica", "tiene_web": True, "web_estado": "mejorable", "web_lento": True, "instagram": "opticaclara", "tiene_social": True, "email": "contacto@ejemplo.com"}),
    ]
    import json
    for n, ld in casos:
        r = banqa_fit(n, ld)
        print(f"\n{n}: fit={r['banqa_fit_score']} canal={r['suggested_channel']} preview={r['preview_candidate']}")
        print("  ángulo:", r["outreach_angle"])
        print("  evidencia:", r["personalization_evidence"])
