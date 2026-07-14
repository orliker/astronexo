# -*- coding: utf-8 -*-
"""Deterministic, compositional copy used only when Gemini quota is exhausted."""

from __future__ import annotations

import hashlib
import re

from service_intelligence import diagnose_offer


QUOTA_MARKERS = (
    "daily_limit_reached",
    "quota",
    "resource_exhausted",
    "rate_limit",
    "too many requests",
    "http_429",
)


def is_quota_exhaustion(error: object) -> bool:
    value = str(error or "").lower()
    return any(marker in value for marker in QUOTA_MARKERS)


def _language(lead: dict) -> str:
    raw = str(lead.get("idioma") or "").lower()
    if raw.startswith(("port", "pt")):
        return "pt"
    if raw.startswith(("esp", "spa")):
        return "es"
    return "en"


def _clean(value: object, fallback: str, limit: int = 70) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip(" ,.-")
    return (text or fallback)[:limit]


def _seed(lead: dict, channel: str, service: str) -> str:
    identity = "|".join(
        str(lead.get(key) or "")
        for key in ("nombre", "email", "telefono", "instagram", "ciudad", "country")
    )
    return f"{identity}|{channel}|{service}"


def _pick(options: tuple[str, ...], seed: str, salt: str) -> str:
    digest = hashlib.sha256(f"{seed}|{salt}".encode("utf-8")).digest()
    return options[int.from_bytes(digest[:4], "big") % len(options)]


SERVICE_LINES = {
    "es": {
        "menu_qr_experiencia": "Una carta QR bien planteada podría facilitar los pedidos y ayudar a que más mesas descubran platos y dejen reseña.",
        "whatsapp_instagram": "Un flujo entre WhatsApp e Instagram podría responder la primera consulta, filtrar cada caso y pasar al equipo conversaciones más claras.",
        "web_conversion": "Hay margen para que la web lleve cada visita hacia una consulta o solicitud mucho más clara.",
        "captacion_local": "Una landing local sencilla podría convertir mejor la visibilidad que ya tenéis en consultas reales.",
        "seo_local": "Se podría ordenar la presencia local para aparecer mejor y facilitar que quien os encuentra dé el siguiente paso.",
        "ecommerce_recovery": "Acortar el recorrido entre producto, duda y compra podría hacer que más visitas terminen en pedido.",
        "call_automation": "Un filtro inicial para llamadas podría recoger cada solicitud y dejar al equipo solo los casos preparados.",
        "bot_prospeccion": "Un buscador propio de leads podría filtrar oportunidades y dejar la prospección lista para revisar.",
        "business_app": "Un portal ligero podría ordenar solicitudes y seguimiento sin añadir trabajo repetitivo al equipo.",
        "automation_comercial": "Un flujo pequeño y bien definido podría quitar pasos repetitivos de la operación comercial.",
    },
    "pt": {
        "menu_qr_experiencia": "Uma carta QR bem pensada poderia facilitar os pedidos e ajudar mais mesas a descobrir pratos e deixar avaliações.",
        "whatsapp_instagram": "Um fluxo entre WhatsApp e Instagram poderia responder ao primeiro contacto, filtrar cada caso e entregar conversas mais claras à equipa.",
        "web_conversion": "Há margem para o site encaminhar cada visita para um pedido ou contacto muito mais claro.",
        "captacion_local": "Uma landing local simples poderia transformar melhor a visibilidade que já têm em contactos reais.",
        "seo_local": "Seria possível organizar a presença local para aparecer melhor e facilitar o passo seguinte de quem vos encontra.",
        "ecommerce_recovery": "Encurtar o caminho entre produto, dúvida e compra poderia levar mais visitas a terminar em encomenda.",
        "call_automation": "Um filtro inicial para chamadas poderia recolher cada pedido e deixar à equipa apenas os casos preparados.",
        "bot_prospeccion": "Um sistema próprio de pesquisa de leads poderia filtrar oportunidades e deixar a prospeção pronta a rever.",
        "business_app": "Um portal simples poderia organizar pedidos e acompanhamento sem acrescentar tarefas repetitivas à equipa.",
        "automation_comercial": "Um fluxo pequeno e bem definido poderia retirar passos repetitivos da operação comercial.",
    },
    "en": {
        "menu_qr_experiencia": "A well-designed QR menu could make ordering easier and help more tables discover dishes and leave reviews.",
        "whatsapp_instagram": "A simple WhatsApp and Instagram flow could handle the first enquiry, qualify it and pass clearer conversations to the team.",
        "web_conversion": "There is room for the website to guide each visit towards a much clearer enquiry or request.",
        "captacion_local": "A focused local landing page could turn more of your existing visibility into genuine enquiries.",
        "seo_local": "Your local presence could be organised to rank more clearly and make the next step easier for people who find you.",
        "ecommerce_recovery": "Shortening the path from product to question to checkout could help more visits become orders.",
        "call_automation": "A first-line call flow could capture each request and leave the team with better prepared conversations.",
        "bot_prospeccion": "A tailored lead finder could filter opportunities and leave prospecting ready for a quick review.",
        "business_app": "A lightweight portal could organise requests and follow-up without adding repetitive work for the team.",
        "automation_comercial": "A small, focused workflow could remove repetitive steps from the commercial operation.",
    },
}


OPENINGS = {
    "es": (
        "Hola, {name}. Soy Alex, de AstroNexo Studio.",
        "Buenas, equipo de {name}. Soy Alex, de AstroNexo Studio.",
        "Hola, {name}. Me llamo Alex y trabajo en AstroNexo Studio.",
        "Buenas, {name}. Soy Alex; llevo la parte de proyectos en AstroNexo Studio.",
    ),
    "pt": (
        "Olá, {name}. Sou o Alex, da AstroNexo Studio.",
        "Olá, equipa da {name}. Sou o Alex, da AstroNexo Studio.",
        "Bom dia, {name}. Chamo-me Alex e trabalho na AstroNexo Studio.",
        "Olá, {name}. Sou o Alex; acompanho os projetos na AstroNexo Studio.",
    ),
    "en": (
        "Hi {name}, I'm Alex from AstroNexo Studio.",
        "Hello {name} team, I'm Alex from AstroNexo Studio.",
        "Hi {name}, my name is Alex and I work at AstroNexo Studio.",
        "Hello {name}, I'm Alex; I look after projects at AstroNexo Studio.",
    ),
}


BRIDGES = {
    "es": (
        "Estuve viendo cómo presentáis el negocio y se me ocurrió una mejora concreta.",
        "Llegué a vuestro perfil y vi una oportunidad que merece la pena enseñaros con algo visual.",
        "Al revisar vuestra presencia digital pensé en un cambio pequeño, pero útil para el cliente.",
        "Me detuve en vuestro negocio porque hay una idea bastante concreta que podría encajar.",
    ),
    "pt": (
        "Estive a ver como apresentam o negócio e surgiu-me uma melhoria concreta.",
        "Cheguei ao vosso perfil e vi uma oportunidade que vale a pena mostrar de forma visual.",
        "Ao rever a vossa presença digital pensei numa alteração pequena, mas útil para o cliente.",
        "Parei no vosso negócio porque há uma ideia bastante concreta que pode fazer sentido.",
    ),
    "en": (
        "I was looking through how you present the business and a practical improvement stood out.",
        "I came across your profile and saw an opportunity worth showing rather than merely describing.",
        "While reviewing your digital presence, I thought of a small change that could be useful for customers.",
        "Your business caught my attention because there is a fairly specific idea that could fit.",
    ),
}


PREVIEWS = {
    "es": (
        "Puedo montaros una muestra breve con vuestro propio negocio para que la valoréis sin compromiso.",
        "Antes de hablar de contratar nada, puedo preparar una versión corta aplicada a {name}.",
        "Si os sirve, preparo un ejemplo visual propio para que decidáis viendo algo real.",
        "Podría dejaros una propuesta de una página con el primer flujo y dos mejoras concretas.",
    ),
    "pt": (
        "Posso montar uma amostra curta com o vosso próprio negócio para avaliarem sem compromisso.",
        "Antes de falarmos em contratar, posso preparar uma versão curta aplicada à {name}.",
        "Se for útil, preparo um exemplo visual próprio para decidirem com algo real à frente.",
        "Posso deixar uma proposta de uma página com o primeiro fluxo e duas melhorias concretas.",
    ),
    "en": (
        "I can put together a short sample using your own business so you can judge it without commitment.",
        "Before discussing any work, I can prepare a short version applied to {name}.",
        "I can make a visual example for you, so there is something real to assess first.",
        "I could send a one-page proposal showing the first flow and two concrete improvements.",
    ),
}


SHORT_PREVIEWS = {
    "es": (
        "Puedo preparar una muestra aplicada a {name}, sin compromiso.",
        "Os puedo enseñar un ejemplo hecho para {name} antes de hablar de contratar.",
        "Puedo dejaros una muestra visual para que valoréis la idea con algo real.",
        "Os preparo un ejemplo corto con el primer flujo y dos mejoras concretas.",
    ),
    "pt": (
        "Posso preparar uma amostra aplicada à {name}, sem compromisso.",
        "Posso mostrar um exemplo feito para a {name} antes de falarmos em contratar.",
        "Posso deixar uma amostra visual para avaliarem a ideia com algo real.",
        "Preparo um exemplo curto com o primeiro fluxo e duas melhorias concretas.",
    ),
    "en": (
        "I can prepare a sample for {name}, with no commitment.",
        "I can show you an example made for {name} before discussing any work.",
        "I can send a visual sample so you can assess the idea properly.",
        "I can prepare a short example with the first flow and two concrete improvements.",
    ),
}


CTAS = {
    "es": ("¿Os la preparo?", "¿Queréis que os enseñe esa muestra?", "¿Tiene sentido que os la envíe?", "¿Os gustaría verla?"),
    "pt": ("Querem que a prepare?", "Posso mostrar-vos essa amostra?", "Faz sentido enviar-vos essa ideia?", "Gostariam de a ver?"),
    "en": ("Shall I put it together?", "Would you like to see that sample?", "Would it be useful if I sent it over?", "May I prepare it for you?"),
}


SUBJECTS = {
    "es": ("Una mejora concreta para {name}", "Una idea visual para {name}", "Algo que prepararía para {name}", "Propuesta breve para {name}"),
    "pt": ("Uma melhoria concreta para {name}", "Uma ideia visual para {name}", "Algo que prepararia para {name}", "Proposta breve para {name}"),
    "en": ("A practical improvement for {name}", "A visual idea for {name}", "Something I would build for {name}", "A short proposal for {name}"),
}


EMAIL_MIDDLES = {
    "es": (
        "No os escribo para venderos algo genérico. La idea sería resolver un punto concreto y dejar claro el siguiente paso para el cliente.",
        "Lo plantearía como una mejora pequeña y medible, sin rehacer por rehacer ni cargar al equipo con otra herramienta.",
        "La intención es simplificar una decisión del cliente, no añadir tecnología porque sí.",
    ),
    "pt": (
        "Não vos escrevo para vender algo genérico. A ideia seria resolver um ponto concreto e tornar claro o passo seguinte para o cliente.",
        "Pensaria nisto como uma melhoria pequena e mensurável, sem refazer por refazer nem carregar a equipa com outra ferramenta.",
        "A intenção é simplificar uma decisão do cliente, não acrescentar tecnologia sem motivo.",
    ),
    "en": (
        "I'm not writing to sell you something generic. The aim would be to solve one specific point and make the customer's next step clearer.",
        "I would treat this as a small, measurable improvement, without rebuilding for its own sake or burdening the team with another tool.",
        "The intention is to simplify one customer decision, not add technology for the sake of it.",
    ),
}


def generate(lead: dict, channel: str) -> dict:
    language = _language(lead)
    plan = diagnose_offer(lead)
    service = str(plan.get("diagnosis_service_key") or "automation_comercial")
    if service == "no_target":
        return {"ok": False, "error": "fallback_no_target"}
    name = _clean(lead.get("nombre"), {"es": "vuestro negocio", "pt": "o vosso negócio", "en": "your business"}[language])
    seed = _seed(lead, channel, service)
    opening = _pick(OPENINGS[language], seed, "opening").format(name=name)
    bridge = _pick(BRIDGES[language], seed, "bridge")
    service_line = SERVICE_LINES[language].get(service, SERVICE_LINES[language]["automation_comercial"])
    preview = _pick(PREVIEWS[language], seed, "preview").format(name=name)
    cta = _pick(CTAS[language], seed, "cta")

    if channel == "email":
        subject = _pick(SUBJECTS[language], seed, "subject").format(name=name)[:110]
        middle = _pick(EMAIL_MIDDLES[language], seed, "middle")
        body = f"{opening}\n\n{bridge} {service_line}\n\n{middle}\n\n{preview}\n\n{cta}"
        return {"ok": True, "subject": subject, "body": body, "provider": "fallback", "model": "composed-v1", "engine": "fallback:composed-v1"}

    if channel == "whatsapp":
        short_preview = _pick(SHORT_PREVIEWS[language], seed, "short_preview").format(name=name)
        text = f"{opening} {service_line} {short_preview} {cta}"
    else:
        text = f"{opening} {bridge} {service_line} {preview} {cta}"
    return {"ok": True, "text": text, "provider": "fallback", "model": "composed-v1", "engine": "fallback:composed-v1"}


__all__ = ["generate", "is_quota_exhaustion"]
