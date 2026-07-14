# -*- coding: utf-8 -*-
"""Evidence extraction and honest Instagram outreach copy."""

from __future__ import annotations

import re
import unicodedata

import market_strategy


_PT_OFFERS = {
    "web_conversion": (
        "uma landing ou site orientado à conversão",
        "poderia haver margem para transformar melhor as visitas em pedidos",
        "tornar o próximo passo do cliente mais claro",
    ),
    "seo_local": (
        "SEO local e otimização da presença no Google",
        "poderia haver margem para converter melhor a visibilidade local em contactos",
        "aparecer melhor nas pesquisas locais e gerar contactos",
    ),
    "captacion_local": (
        "uma landing de conversão com SEO local",
        "poderia haver uma oportunidade de ligar melhor a presença local a pedidos e reservas",
        "captar procura local e encaminhá-la para um contacto claro",
    ),
    "ecommerce_recovery": (
        "um fluxo de ecommerce e recuperação de vendas",
        "poderia haver margem para simplificar o caminho entre interesse e compra",
        "reduzir fricção na compra e recuperar oportunidades",
    ),
    "whatsapp_instagram": (
        "automação de WhatsApp e Instagram",
        "poderia haver uma oportunidade de organizar melhor as marcações e perguntas que chegam pelas redes",
        "responder, filtrar e agendar sem tratar cada conversa manualmente",
    ),
    "call_automation": (
        "uma IA de chamadas com filtragem e agenda",
        "poderia haver uma oportunidade de atender e organizar chamadas sem sobrecarregar a equipa",
        "transformar chamadas em pedidos preparados e marcações",
    ),
    "bot_prospeccion": (
        "um bot próprio de pesquisa e prospeção de clientes",
        "poderia haver uma forma de gerar oportunidades sem depender tanto de pesquisa manual",
        "manter um fluxo constante de potenciais clientes",
    ),
    "business_app": (
        "uma aplicação interna ou portal de clientes",
        "poderia haver margem para simplificar processos e acompanhamento ainda manuais",
        "organizar a operação e o acompanhamento num único lugar",
    ),
    "automation_comercial": (
        "uma automação comercial feita à medida",
        "poderia haver uma oportunidade de reduzir tarefas comerciais repetitivas",
        "poupar tempo e encaminhar melhor cada contacto",
    ),
}

_ES_OFFERS = {
    "web_conversion": ("una landing o web de conversión", "podría haber margen para convertir mejor las visitas en consultas", "hacer más claro el siguiente paso comercial"),
    "seo_local": ("SEO local y optimización de la presencia en Google", "podría haber margen para convertir mejor la visibilidad local en contactos", "aparecer mejor en búsquedas locales y generar contactos"),
    "captacion_local": ("una landing de conversión con SEO local", "podría haber una oportunidad de conectar mejor la presencia local con consultas y reservas", "captar demanda local y dirigirla a un contacto claro"),
    "ecommerce_recovery": ("un flujo de ecommerce y recuperación de ventas", "podría haber margen para simplificar el camino entre el interés y la compra", "reducir fricción en la compra y recuperar oportunidades"),
    "whatsapp_instagram": ("automatización de WhatsApp e Instagram", "podría haber una oportunidad de ordenar mejor las reservas y preguntas que llegan por redes", "responder, filtrar y agendar sin gestionar cada conversación manualmente"),
    "call_automation": ("una IA de llamadas con filtrado y agenda", "podría haber una oportunidad de atender y ordenar llamadas sin cargar más al equipo", "convertir llamadas en solicitudes preparadas y citas"),
    "bot_prospeccion": ("un bot propio de búsqueda y prospección de clientes", "podría haber una forma de generar oportunidades sin depender tanto de búsquedas manuales", "mantener un flujo constante de clientes potenciales"),
    "business_app": ("una aplicación interna o portal de clientes", "podría haber margen para simplificar procesos y seguimientos todavía manuales", "ordenar la operación y el seguimiento en un solo lugar"),
    "automation_comercial": ("una automatización comercial a medida", "podría haber una oportunidad de reducir tareas comerciales repetitivas", "ahorrar tiempo y dirigir mejor cada contacto"),
}

_NICHE_LABELS_PT = {
    "barberia_peluqueria": "barbearia ou cabeleireiro", "estetica_belleza": "estúdio de estética",
    "gimnasio_academia": "ginásio ou academia", "ecommerce_tienda": "loja de produtos",
    "mueble_cocina": "mobiliário e interiores", "joyeria": "joalharia", "tatuaje": "estúdio de tatuagem",
    "clinica_medica": "clínica", "veterinaria": "veterinária", "restaurante": "restaurante",
}
_NICHE_LABELS_ES = {
    "barberia_peluqueria": "barbería o peluquería", "estetica_belleza": "centro de estética",
    "gimnasio_academia": "gimnasio o academia", "ecommerce_tienda": "tienda de productos",
    "mueble_cocina": "mobiliario e interiores", "joyeria": "joyería", "tatuaje": "estudio de tatuaje",
    "clinica_medica": "clínica", "veterinaria": "veterinaria", "restaurante": "restaurante",
}


def _plain(value: object) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    return "".join(ch for ch in text if not unicodedata.combining(ch)).lower()


def _profile_clue(meta: str, header: str) -> str:
    quoted = re.search(r'["“](.*?)["”]', meta, re.S)
    quoted_text = quoted.group(1).strip() if quoted else ""
    source = quoted_text if quoted_text and not re.match(r"^(sponsored|patrocinado)\s*:?$", quoted_text, re.I) else header
    source = source.replace("\\n", "\n")
    parts = [re.sub(r"\s+", " ", part).strip(" -|•") for part in re.split(r"[\n|]", source)]
    blocked = re.compile(r"^(\d+[,.]?\d*\s*(seguidores|followers|publica)|seguir$|mensagem$|mensaje$|sponsored:?$|patrocinado:?$)", re.I)
    for part in parts:
        handle_like = bool(re.fullmatch(r"[A-Za-z0-9._]{3,30}", part))
        if 5 <= len(part) <= 120 and not blocked.search(part) and "@" not in part and not handle_like:
            return part
    return "presença ativa no Instagram"


def build_evidence(prospect: dict) -> dict:
    """Return only signals visible in the scraped public profile."""
    meta = str(prospect.get("meta") or "")
    header = str(prospect.get("header") or "")
    text = _plain(f"{meta} {header}")
    evidence = ["instagram_activo"]

    if prospect.get("hasExternalLink"):
        evidence.append("web_link_visible")
    if any(token in text for token in ("linktr.ee", "linktree", "beacons.ai", "msha.ke")):
        evidence.append("link_in_bio_aggregator")
    if any(token in text for token in ("wa.me", "whatsapp", "w.app")):
        evidence.append("whatsapp_visible")
    if re.search(r"(reserv|marcac|marcaç|agend|booking).{0,18}(dm|direct|mensagem|mensaje)", text):
        evidence.append("reserva_por_dm")
    if re.search(r"(reserv|marcac|marcaç|agend|booking).{0,18}(online|link|site|web)", text):
        evidence.append("reserva_online_visible")
    if any(token in text for token in ("loja online", "tienda online", "shop online", "catalogo", "catálogo")):
        evidence.append("catalogo_visible")
    if re.search(r"(?:\+\d{1,3}[\s.-]?)?(?:\d[\s.-]?){8,12}", text):
        evidence.append("telefono_visible")
    if any(token in text for token in ("consultoria", "consultoría", "b2b", "software", "agencia", "agência")):
        evidence.append("servicio_b2b")

    detail_count = len(evidence) - 1
    return {
        "observed_evidence": list(dict.fromkeys(evidence)),
        "profile_clue": _profile_clue(meta, header),
        "research_completeness": min(1.0, round(0.35 + detail_count * 0.16, 2)),
        "source": f"https://www.instagram.com/{prospect.get('u') or prospect.get('username') or ''}/",
    }


def derive_lead_clue(lead: dict) -> dict:
    """Select the strongest already-verified observation from a premium lead."""
    evidence = {str(item) for item in (lead.get("evidence") or [])}
    if market_strategy.language_for_country(market_strategy.detect_country(lead), lead) == "English":
        return _derive_lead_clue_en(lead, evidence)
    portuguese = str(lead.get("idioma") or lead.get("country") or "").lower().startswith(("port", "pt"))
    city = str(lead.get("ciudad") or lead.get("ubicacion") or "").strip()
    niche_key = str(lead.get("nicho") or lead.get("sector") or "")
    status = str(lead.get("web_status") or lead.get("web_estado") or "unknown").lower()

    if "slow:True" in evidence:
        text = "o site oficial apresenta um carregamento mais lento" if portuguese else "la web oficial presenta una carga más lenta"
        return {"text": text, "source": "auditoria_web"}
    if "mobile:False" in evidence:
        text = "a experiência móvel do site pode ser simplificada" if portuguese else "la experiencia móvil de la web puede simplificarse"
        return {"text": text, "source": "auditoria_web"}
    if "sin_reserva_online_visible" in evidence or lead.get("missing_booking"):
        text = "não aparece uma marcação online visível no site" if portuguese else "no aparece una reserva online visible en la web"
        return {"text": text, "source": "auditoria_web"}
    if status in {"broken", "caida", "error"}:
        text = "o site oficial não abriu corretamente na verificação" if portuguese else "la web oficial no abrió correctamente durante la comprobación"
        return {"text": text, "source": "auditoria_web"}
    if status in {"needs_refresh", "mejorable"}:
        text = "o site oficial tem margem para tornar o próximo passo mais direto" if portuguese else "la web oficial tiene margen para hacer más directo el siguiente paso"
        return {"text": text, "source": "auditoria_web"}
    if "reserva_por_dm" in evidence:
        text = "as marcações são encaminhadas por mensagem direta" if portuguese else "las reservas se canalizan mediante mensaje directo"
        return {"text": text, "source": "perfil_instagram"}
    niche = (_NICHE_LABELS_PT if portuguese else _NICHE_LABELS_ES).get(
        niche_key, niche_key.replace("_", " ") or ("negócio" if portuguese else "negocio")
    )
    location = f" em {city}" if portuguese and city else (f" en {city}" if city else "")
    text = f"presença digital ativa como {niche}{location}" if portuguese else f"presencia digital activa como {niche}{location}"
    return {"text": text, "source": "datos_publicos"}


def build_instagram_dm(lead: dict, diagnosis: dict) -> str:
    """Build a short DM grounded in one visible clue and one offer."""
    if market_strategy.language_for_country(market_strategy.detect_country(lead), lead) == "English":
        return _build_instagram_dm_en(lead, diagnosis)
    name = str(lead.get("nombre") or "o negócio").strip()[:45]
    clue = str(lead.get("profile_clue") or "presença ativa no Instagram").strip()[:90]
    service = str(diagnosis.get("service_label") or "uma melhoria digital concreta").strip()
    pain = str(diagnosis.get("pain_point") or "poderia haver uma oportunidade de converter melhor os contactos").strip()
    outcome = str(diagnosis.get("expected_outcome") or "simplificar o contacto e o próximo passo").strip()
    portuguese = str(lead.get("idioma") or "").lower().startswith("port")

    clue_source = str(lead.get("clue_source") or "perfil_instagram")
    if portuguese:
        key = str(diagnosis.get("diagnosis_service_key") or diagnosis.get("service_key") or "")
        if key in _PT_OFFERS:
            service, pain, outcome = _PT_OFFERS[key]
        intro = "Vi no perfil" if clue_source == "perfil_instagram" else "Ao rever a presença digital, reparei"
        return (
            f"Olá, {name}. {intro}: “{clue}”. Uma pergunta: {pain}? "
            f"Criamos {service} para {outcome}. Posso enviar-te uma ideia curta aplicada ao {name}?"
        )
    key = str(diagnosis.get("diagnosis_service_key") or diagnosis.get("service_key") or "")
    if key in _ES_OFFERS:
        service, pain, outcome = _ES_OFFERS[key]
    intro = "Vi en el perfil" if clue_source == "perfil_instagram" else "Al revisar la presencia digital, observé"
    return (
        f"Hola, {name}. {intro}: «{clue}». Una pregunta: ¿{pain}? "
        f"Creamos {service} para {outcome}. ¿Te envío una idea breve aplicada a {name}?"
    )


def _derive_lead_clue_en(lead: dict, evidence: set[str]) -> dict:
    city = str(lead.get("ciudad") or lead.get("ubicacion") or "").strip()
    niche_key = str(lead.get("nicho") or lead.get("sector") or "").replace("_", " ")
    status = str(lead.get("web_status") or lead.get("web_estado") or "unknown").lower()
    if "slow:True" in evidence:
        return {"text": "the official site appears slower than expected", "source": "auditoria_web"}
    if "mobile:False" in evidence:
        return {"text": "the mobile website experience could be clearer", "source": "auditoria_web"}
    if "sin_reserva_online_visible" in evidence or lead.get("missing_booking"):
        return {"text": "I could not see a clear online booking step", "source": "auditoria_web"}
    if status in {"broken", "caida", "error"}:
        return {"text": "the official website did not open cleanly during the check", "source": "auditoria_web"}
    if status in {"needs_refresh", "mejorable"}:
        return {"text": "the official site could make the next step clearer", "source": "auditoria_web"}
    if "reserva_por_dm" in evidence:
        return {"text": "bookings appear to be handled through direct messages", "source": "perfil_instagram"}
    location = f" in {city}" if city else ""
    return {"text": f"active digital presence as a {niche_key or 'business'}{location}", "source": "datos_publicos"}


def _build_instagram_dm_en(lead: dict, diagnosis: dict) -> str:
    name = str(lead.get("nombre") or "your business").strip()[:45]
    clue = str(lead.get("profile_clue") or "an active Instagram presence").strip()[:90]
    service = "a practical digital improvement"
    pain = "could the next step be clearer for interested visitors"
    outcome = "make the next step easier"
    key = str(diagnosis.get("diagnosis_service_key") or diagnosis.get("service_key") or "")
    offers = {
        "whatsapp_instagram": (
            "WhatsApp/Instagram automation for replies, qualification and booking",
            "could there be an opportunity to make enquiries easier to handle",
            "reduce manual replies and move more conversations toward booking",
        ),
        "web_conversion": (
            "a conversion-focused landing page or website flow",
            "could the next step be clearer for interested visitors",
            "turn more visits into enquiries, bookings or quote requests",
        ),
        "ecommerce_flow": (
            "a simple ecommerce and sales-recovery flow",
            "could there be friction between interest and checkout",
            "make ordering easier and recover missed opportunities",
        ),
    }
    service, pain, outcome = offers.get(key, (service, pain, outcome))
    clue_source = str(lead.get("clue_source") or "perfil_instagram")
    intro = "I noticed on the profile" if clue_source == "perfil_instagram" else "While reviewing the digital presence, I noticed"
    return (
        f"Hi {name}. {intro}: \"{clue}\". Quick question: {pain}? "
        f"We build {service} to {outcome}. Would you like me to send a short idea for {name}?"
    )


__all__ = ["build_evidence", "build_instagram_dm", "derive_lead_clue"]
