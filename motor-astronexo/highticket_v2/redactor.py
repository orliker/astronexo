# -*- coding: utf-8 -*-
"""
REDACTOR DE OUTREACH HIGH-TICKET v2 — email y WhatsApp DIFERENCIADOS,
con estrategia de ventas real y perfil verificado del negocio.

Entradas por lead:
  - aud:    auditoria tecnica (ventana rota REAL medida por auditor.py)
  - perfil: investigacion profunda (investigador.py) — que hace, servicios,
            idioma real, tono, gancho unico citable de SU web.

ESTRATEGIA (la que funciona en frio, sin humo):
  EMAIL  — Asunto: max 6 palabras, especifico, sin mayusculas de venta ni spam-words.
           Cuerpo (max 110 palabras):
             1. Apertura con el GANCHO UNICO de su web (demuestra que la vimos).
             2. Puente al problema medido (la ventana rota) y su coste, sin drama.
             3. Solucion en UNA frase concreta.
             4. CTA suave de bajo compromiso (pregunta de interes, no pedir reunion).
  WHATSAPP — Otro animal: max 40 palabras, tono de persona, primera linea gana
           la lectura, sin enlaces, UNA pregunta facil de responder. No es el email
           encogido: se escribe aparte.

REGLAS DE ORO: no inventar datos (solo gancho/evidencia reales), no prometer
ingresos, no sonar a IA ni plantilla, firmar AstroNexo Studio.
Si la IA falla -> plantilla solida (nunca bloquea).
"""
import re
import sys
from pathlib import Path

_PADRE = str(Path(__file__).resolve().parent.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

try:
    import ia2 as ia
except Exception:  # pragma: no cover
    ia = None

try:
    from core_log import log
except Exception:  # pragma: no cover
    import logging
    log = logging.getLogger("redactor")

import config

SENDER = config.SENDER

SYSTEM = (
    "Eres un profesional que escribe a OTRO profesional de igual a igual, como "
    "escribirias a un colega que no conoces pero respetas. NO eres un vendedor ni "
    "un anuncio.\n"
    "PROHIBIDO ABSOLUTO (esto delata publicidad barata y el destinatario es gente "
    "de negocios con criterio):\n"
    "- Abrir con pregunta retorica de marketing ('¿Pierden clientes...?', "
    "'¿Cansado de...?', '¿Sabias que...?'). Un mensaje real NUNCA abre asi.\n"
    "- Frases de folleto: 'solucion innovadora', 'potencia tu negocio', "
    "'no pierdas mas', 'aumenta tus ventas'.\n"
    "- Preguntas vacias de cierre tipo '¿Necesita ayuda?' o '¿Le interesa?'.\n"
    "- Inventar datos, prometer cifras, urgencia falsa, exclamaciones de venta.\n"
    "COMO SI escribe una persona real:\n"
    "- Saluda y da el contexto creible de por que escribe (estuvo viendo su web).\n"
    "- Menciona algo ESPECIFICO de ese negocio con naturalidad, incluso "
    "reconociendo algo que hacen bien, antes de senalar lo que vio.\n"
    "- La observacion se cuenta como un comentario entre profesionales, no como "
    "un problema-drama.\n"
    "- Cierra con una pregunta conversacional concreta ('¿te enseno como lo "
    "haria con vosotros?'), nunca generica.\n"
    "Frases cortas, tono sobrio y seguro. Cero adornos."
)

_IDIOMAS = {"es": "espanol", "pt": "portugues de Portugal", "en": "ingles",
            "fr": "frances", "it": "italiano", "de": "aleman", "nl": "neerlandes"}

# Pais (texto) -> idioma. El PAIS manda: es el dato mas fiable para el idioma.
_PAIS_IDIOMA = {
    "portugal": "portugues de Portugal", "brasil": "portugues de Brasil",
    "espana": "espanol", "españa": "espanol", "spain": "espanol",
    "mexico": "espanol", "méxico": "espanol", "colombia": "espanol",
    "argentina": "espanol", "chile": "espanol", "peru": "espanol", "perú": "espanol",
    "uruguay": "espanol", "ecuador": "espanol", "bolivia": "espanol",
    "france": "frances", "francia": "frances",
    "italia": "italiano", "italy": "italiano",
    "germany": "aleman", "alemania": "aleman", "deutschland": "aleman",
    "austria": "aleman", "schweiz": "aleman",
    "netherlands": "neerlandes", "nederland": "neerlandes", "holanda": "neerlandes",
    "belgium": "frances", "belgica": "frances", "bélgica": "frances",
    "united kingdom": "ingles", "uk": "ingles", "england": "ingles",
    "ireland": "ingles", "irlanda": "ingles", "united states": "ingles",
    "usa": "ingles", "canada": "ingles",
}

# Dominio web (.pt, .es...) -> idioma. Senal fuerte cuando el pais no esta claro.
_TLD_IDIOMA = {
    ".pt": "portugues de Portugal", ".es": "espanol", ".fr": "frances",
    ".it": "italiano", ".de": "aleman", ".at": "aleman", ".ch": "aleman",
    ".nl": "neerlandes", ".be": "frances", ".co.uk": "ingles", ".uk": "ingles",
    ".ie": "ingles", ".com.mx": "espanol", ".com.ar": "espanol", ".cl": "espanol",
    ".com.co": "espanol", ".com.br": "portugues de Brasil",
}


def _idioma(lead, perfil=None):
    # 1) PAIS (lo mas fiable): buscar el pais en ubicacion/direccion/ciudad.
    blob = (lead.get("ubicacion", "") + " " + lead.get("direccion", "") + " " +
            lead.get("ciudad", "")).lower()
    for pais, idioma in _PAIS_IDIOMA.items():
        if pais in blob:
            return idioma
    # 2) DOMINIO de su web (.pt, .es, .fr...): senal fuerte.
    web = (lead.get("web", "") or "").lower()
    for tld, idioma in sorted(_TLD_IDIOMA.items(), key=lambda x: -len(x[0])):
        if tld in web:
            return idioma
    # 3) idioma que detecto la IA en su web (si lo tiene).
    if perfil and perfil.get("idioma") in _IDIOMAS:
        return _IDIOMAS[perfil["idioma"]]
    # 4) por defecto, ingles (mercado internacional high-ticket).
    return "ingles"


def _gancho(aud, perfil):
    """El detalle citable: del perfil si es fiable, sino la evidencia tecnica."""
    if perfil and perfil.get("confianza", 0) >= 35 and perfil.get("gancho_unico"):
        return perfil["gancho_unico"], True
    return aud.get("evidencia", "").split(";")[0].strip(), False


def _plantilla_email(lead, aud, perfil):
    nombre = lead.get("nombre", "vuestro negocio")
    gancho, es_perfil = _gancho(aud, perfil)
    # pool rotativo: que los fallback no repitan el mismo asunto (patron de spam)
    import random as _rnd
    asunto = _rnd.choice([
        f"sobre la web de {nombre}",
        f"una idea para {nombre}",
        f"{nombre} — consulta rapida",
        f"vuestra atencion al cliente en {nombre}",
        f"pregunta sobre {nombre}",
    ])
    idioma = _idioma(lead, perfil)
    # PT y EN tienen plantilla propia; el resto cae a ES (la IA cubre FR/IT/DE).
    if idioma.startswith("portugues"):
        asunto = _rnd.choice([f"sobre o site de {nombre}", f"uma ideia para {nombre}",
                              f"{nombre} — questão rápida"])
        det = (f"reparei no \"{gancho}\" e nota-se o cuidado" if es_perfil
               else f"reparei que {gancho}")
        cuerpo = (
            f"Olá, boa tarde.\n\n"
            f"Sou o {SENDER['nombre']}, trabalho com negócios como o vosso a montar "
            f"sistemas que respondem e gerem clientes sozinhos. Estive a ver o site "
            f"de {nombre} — {det}.\n\n"
            f"O que me ficou na cabeça: os contactos que chegam fora de horário ou "
            f"quando estão ocupados ficam à espera, e isso costuma acabar no "
            f"concorrente que respondeu primeiro.\n\n"
            f"Se fizer sentido, preparo um exemplo de como o resolveria para {nombre} "
            f"em concreto. Envio?\n\n"
            f"{SENDER['nombre']} — {SENDER['marca']}"
        )
        return asunto, cuerpo
    if idioma == "ingles":
        asunto = _rnd.choice([f"about {nombre}'s website", f"an idea for {nombre}",
                              f"quick question about {nombre}"])
        det = (f"I noticed \"{gancho}\" — nicely done" if es_perfil
               else f"I noticed that {gancho}")
        cuerpo = (
            f"Hi,\n\n"
            f"I'm {SENDER['nombre']}; I build systems that answer and manage "
            f"customers automatically for businesses like yours. I was looking at "
            f"{nombre}'s website — {det}.\n\n"
            f"What stuck with me: enquiries that arrive after hours or when you're "
            f"busy just sit there, and that usually ends with the competitor who "
            f"replied first.\n\n"
            f"If you like, I'll put together an example of how I'd solve it for "
            f"{nombre} specifically. Want me to send it over?\n\n"
            f"{SENDER['nombre']} — {SENDER['marca']}"
        )
        return asunto, cuerpo
    detalle = (f"vi lo de \"{gancho}\" y se nota que lo tenéis trabajado"
               if es_perfil else f"me fijé en que {gancho}")
    cuerpo = (
        f"Hola, buenas.\n\n"
        f"Soy {SENDER['nombre']}, trabajo con negocios como el vuestro montando "
        f"sistemas que responden y gestionan clientes solos. Estuve mirando la web "
        f"de {nombre} — {detalle}.\n\n"
        f"Lo que me quedó rondando: las consultas que os llegan fuera de horario o "
        f"cuando estáis liados se quedan esperando, y en vuestro sector eso suele "
        f"acabar en el competidor que contestó antes.\n\n"
        f"Si te parece, te preparo un ejemplo de cómo lo resolvería para {nombre} en "
        f"concreto y me dices qué te parece. ¿Te lo mando?\n\n"
        f"{SENDER['nombre']} — {SENDER['marca']}"
    )
    return asunto, cuerpo


def _plantilla_whatsapp(lead, aud, perfil):
    nombre = lead.get("nombre", "vuestro negocio")
    gancho, es_perfil = _gancho(aud, perfil)
    idioma = _idioma(lead, perfil)
    if idioma.startswith("portugues"):
        det = f"reparei no \"{gancho}\"" if es_perfil else f"reparei que {gancho}"
        return (f"Olá, boa tarde. Sou o {SENDER['nombre']}, da {SENDER['marca']} — "
                f"monto sistemas de atendimento automático para negócios. Estive a "
                f"ver o site de {nombre} e {det}. Tenho uma ideia concreta para "
                f"vocês; posso mostrar por aqui?")
    if idioma == "ingles":
        det = f"I noticed \"{gancho}\"" if es_perfil else f"I noticed that {gancho}"
        return (f"Hi, I'm {SENDER['nombre']} from {SENDER['marca']} — I build "
                f"automated customer-response systems. I was looking at {nombre}'s "
                f"website and {det}. I have a concrete idea for you; want me to "
                f"show you here?")
    detalle = (f"vi lo de \"{gancho}\"" if es_perfil
               else f"me fijé en que {gancho}")
    return (f"Hola, buenas. Soy {SENDER['nombre']}, de {SENDER['marca']} — monto "
            f"sistemas de atención automática para negocios. Estuve viendo la web de "
            f"{nombre} y {detalle}. Tengo una idea concreta para vosotros; "
            f"¿te la enseño por aquí?")


def _limpiar(txt):
    if not txt:
        return ""
    txt = txt.strip()
    txt = re.sub(r'^\s*["“”\']+|["“”\']+\s*$', "", txt)
    return txt.strip()


def _qa(txt, max_len=1200, es_apertura=False):
    """QA anti-IA/anti-spam/anti-ANUNCIO. True = aceptable.
    es_apertura=True ademas rechaza mensajes que abren como publicidad
    (pregunta retorica de marketing = anuncio barato, lo que Alex no quiere)."""
    if not txt:
        return False
    bajo = txt.lower()
    rojos = ("como modelo de lenguaje", "as an ai", "espero que este mensaje",
             "i hope this email finds you", "estimado/a", "{{", "}}",
             "garantizado", "100% gratis", "oferta limitada", "increible oportunidad",
             # frases de folleto que delatan anuncio
             "solucion innovadora", "potencia tu negocio", "no pierdas mas",
             "aumenta tus ventas", "lleva tu negocio al siguiente nivel",
             "¿sabias que", "¿esta cansado", "¿estas cansado", "¿necesita ayuda?",
             "¿necesitas ayuda?", "¿le interesa?", "¿te interesa?\n")
    if any(r in bajo for r in rojos):
        return False
    if es_apertura:
        # un mensaje real NUNCA abre con pregunta retorica de marketing
        primera = txt.strip()[:1]
        if primera in ("¿", "?"):
            return False
    return len(txt) <= max_len


def redactar(lead, aud, perfil=None):
    """Genera asunto+email y whatsapp DIFERENCIADOS. Nunca bloquea."""
    perfil = perfil or lead.get("ht_perfil") or {}
    idioma = _idioma(lead, perfil)
    nombre = lead.get("nombre", "el negocio")
    gancho, gancho_de_perfil = _gancho(aud, perfil)

    contexto = (
        f"NEGOCIO: {nombre} ({lead.get('nicho','')}, {lead.get('ciudad','')}).\n"
        f"QUE HACE (segun su propia web): {perfil.get('que_hace') or 'no disponible'}.\n"
        f"SERVICIOS QUE OFRECE: {', '.join(perfil.get('servicios', [])[:5]) or 'no disponible'}.\n"
        f"SU TONO al comunicar: {perfil.get('tono') or 'desconocido'}.\n"
        f"GANCHO citable de su web: {gancho}.\n"
        f"PROBLEMA MEDIDO en su web (real): {aud.get('evidencia','')}.\n"
        f"NUESTRA SOLUCION: {aud.get('propuesta','')}.\n"
    )

    asunto = cuerpo = wa = None
    if ia is not None:
        # ---------- EMAIL + WHATSAPP en UNA SOLA llamada (ahorra cuota IA: ~33% mas
        # leads/dia). Pedimos un JSON con los 3 campos. ----------
        prompt = (
            f"{contexto}\n"
            f"Genera EN {idioma.upper()} (idioma del cliente, aunque este briefing este "
            f"en espanol) un JSON con EXACTAMENTE estas 3 claves:\n\n"
            f'"asunto": asunto de email, max 6 palabras, especifico de este negocio, '
            f"minusculas naturales, como el asunto de un email entre colegas (nada de "
            f"titular publicitario).\n"
            f'"email": email de primer contacto, MAX 80 palabras, escrito de profesional '
            f"a profesional. Estructura natural: (1) saludo + por que escribo (estuve "
            f"viendo su web); (2) UNA observacion especifica de SU negocio contada con "
            f"naturalidad — puedes reconocer algo que hacen bien antes del 'pero'; "
            f"(3) que hago yo, en una frase sobria, sin folleto; (4) pregunta "
            f"conversacional concreta ofreciendo ensenarle un ejemplo hecho para su caso. "
            f"Firma: {SENDER['nombre']} — {SENDER['marca']}. SIN enlaces. PROHIBIDO abrir "
            f"con pregunta retorica.\n"
            f'"whatsapp": mensaje de WhatsApp DISTINTO del email, MAX 45 palabras. Es un '
            f"mensaje de una persona real a otra: saludo breve + quien soy + por que "
            f"escribo + UNA observacion especifica de su negocio + pregunta "
            f"conversacional concreta. PROHIBIDO abrir con pregunta retorica de "
            f"marketing o sonar a anuncio. SIN enlaces."
        )
        try:
            data = ia.generar_json(prompt, system=SYSTEM, temperature=0.7)
        except Exception as e:
            log.warning("IA redactar fallo (%s); plantilla", e)
            data = None
        if isinstance(data, dict):
            asunto = _limpiar(data.get("asunto", "")) or None
            cuerpo = _limpiar(data.get("email", "")) or None
            wa = _limpiar(data.get("whatsapp", "")) or None

    # ---------- QA + fallback (es_apertura: rechaza aperturas de anuncio) ----------
    if not (asunto and cuerpo and _qa(cuerpo, es_apertura=True) and _qa(asunto, 90)):
        asunto, cuerpo = _plantilla_email(lead, aud, perfil)
    if not (wa and _qa(wa, 420, es_apertura=True)):
        wa = _plantilla_whatsapp(lead, aud, perfil)

    return {"asunto": asunto, "email": cuerpo, "whatsapp": wa,
            "idioma": idioma, "via_ia": bool(ia),
            "gancho_usado": gancho, "gancho_de_perfil": gancho_de_perfil}


if __name__ == "__main__":
    import json
    from auditor import auditar_lead
    from investigador import investigar
    leads = json.loads((Path(__file__).parent / "pipeline.json").read_text(encoding="utf-8"))
    activos = [l for l in leads if l.get("ht_estado") == "propuesto"][:2]
    for l in activos:
        aud = l.get("ht_audit") or auditar_lead(l)
        perfil = investigar(l)
        msg = redactar(l, aud, perfil)
        print("=" * 70)
        print(f"{l.get('nombre')}  ({msg['idioma']}; gancho de perfil: {msg['gancho_de_perfil']})")
        print(f"\nASUNTO: {msg['asunto']}\n\n{msg['email']}")
        print(f"\n--- WHATSAPP ---\n{msg['whatsapp']}")
