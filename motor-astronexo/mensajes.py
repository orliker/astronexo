# -*- coding: utf-8 -*-
"""
Logica de scoring y de generacion de mensajes humanos (PT de Portugal).
Sin emojis. Personalizado por nombre, nicho y senales detectadas.
Principios: corto, humano, especifico, oferta de demo gratis sin compromiso,
CTA suave en forma de pregunta (micro-compromiso). Nada de spam.
"""
import config
import ofertas
import core_idioma
import core_validacion
import random

# --------------------------------------------------------------------------
# SCORING 0-100. Premia: nicho de valor, sin web, con telefono, con redes
# (les importa el online pero no tienen web -> compran mas facil), negocio activo.
# --------------------------------------------------------------------------
def puntuar(lead):
    s = 0
    motivos = []

    peso_nicho = config.NICHOS.get(lead["nicho"], {}).get("weight", 5)
    s += peso_nicho * 4  # 20..40
    if peso_nicho >= 9:
        # Ticket alto (~500€): es donde mas dinero hay. Bonus para que el embudo
        # los priorice por encima de los locales pequenos.
        s += 12
        motivos.append(f"nicho de TICKET ALTO ({lead['nicho']})")
    elif peso_nicho >= 7:
        s += 5
        motivos.append(f"nicho de buen valor ({lead['nicho']})")
    else:
        motivos.append(f"nicho {lead['nicho']}")

    if not lead["tiene_web"]:
        s += 24
        motivos.append("sin web detectada (necesidad clara)")
    elif lead.get("web_estado") in ("caida", "mejorable"):
        s += 18
        motivos.append(f"web {lead.get('web_estado')} (oportunidad clara)")
    if lead["tiene_tel"]:
        s += 14
        motivos.append("telefono disponible (contactable ya)")
    if lead.get("email"):
        if core_validacion.dominio_recibe_correo(lead["email"].split("@", 1)[1].lower()):
            s += 15
            motivos.append("email verificado (recibe correo)")
        else:
            s += 5
            motivos.append("email disponible")
    if lead.get("email") and lead["tiene_tel"]:
        s += 12
        motivos.append("multi-canal (email + telefono)")
    if lead["tiene_social"] and not lead["tiene_web"]:
        s += 8
        motivos.append("activo en redes pero sin web (compra facil)")
    if lead["horario"]:
        s += 4
        motivos.append("negocio activo (con horario)")

    s = max(0, min(100, s))
    if s >= 85:
        tier = "caliente"
    elif s >= 70:
        tier = "templado"
    else:
        tier = "frio"
    return s, tier, motivos


# --------------------------------------------------------------------------
# MENSAJES. Varias aperturas para que NO parezcan plantilla (humano > spam).
# Se elige de forma determinista por nicho + indice para dar variedad real.
# --------------------------------------------------------------------------
def detectar_idioma(lead):
    """Codigo de idioma del lead, via core_idioma (fuente unica de verdad).
    Devuelve pt/es/en/it/fr/de/nl. Para fallback sin IA solo hay plantillas en
    pt/es/en; it/fr/de/nl caen a ingles (mejor que mandar portugues a un aleman)."""
    cod = core_idioma.codigo_idioma(
        lead.get("ubicacion") or lead.get("ciudad", ""), lead.get("telefono", ""))
    if cod in _DICT_IDIOMAS:
        return cod
    # it/fr/de/nl: sin plantilla propia -> ingles (neutro), NUNCA pt/es por error.
    return "en"

_DICT_IDIOMAS = {
    "pt": {
        "saudacoes": ["Olá, tudo bem?", "Boa tarde.", "Olá, bom dia.", "Olá!"],
        "observaciones_caida": [
            "tentei ver o site do {nombre} e parece que nao chega a abrir",
            "fui ao vosso site mas da erro a carregar",
            "queria dar uma vista de olhos no site mas parece estar em baixo"
        ],
        "observaciones_mejorable": [
            "vi o site do {nombre} e gostei, mas notei que talvez carregue um pouco lento no telemovel",
            "estive a ver o site no telemovel e parece um pouco lento a carregar",
            "gostei da vossa pagina, mas reparei que a versao movil demora a abrir"
        ],
        "observaciones_sin_web": [
            "encontrei o {nombre} e gostei do conceito, mas nao dei com um site vosso",
            "estava a procurar-vos online mas acho que nao tem pagina web",
            "vi o vosso negocio mas nao consegui encontrar o vosso site"
        ],
        "ctas": [
            "Costumam receber clientes que vos descobrem online? Pergunto porque trabalho com negocios locais e fiquei curioso, sem compromisso nenhum.",
            "Voces recebem muitos clientes pela internet? Ajudo negocios nesta area e gostava de perceber como funcionam, sem compromisso.",
            "As vossas marcacoes costumam vir mais do boca a boca ou da internet? Trabalho com presenca digital e fiquei curioso."
        ],
        "seguimiento": "Ola, so para retomar, sem querer incomodar. Fiquei genuinamente curioso sobre o {nombre}. Se fizer sentido trocarmos duas ideias sobre a vossa presenca online, e so dizer. Sem compromisso.",
        "email_asunto": "Uma pergunta rapida sobre o {nombre}",
        "email_cuerpo": (
            "Ola,\n\n"
            "Chamo-me {me}, sou do Porto e tenho um pequeno estudio, o {marca}. Encontrei o {nombre} "
            "e gostei mesmo do que fazem - {obs}.\n\n"
            "Pergunto-me se costumam receber clientes que vos descobrem online, e se e algo que vos "
            "interessaria melhorar. Ajudo negocios locais nisso, mas escrevo sem qualquer compromisso: "
            "so queria perceber se faz sentido para voces.\n\n"
            "Faria sentido trocarmos duas ideias?\n\n"
            "Um abraco,\n{me}\n{marca}\n\n"
            "(Se preferir nao voltar a receber mensagens, responda 'remover' e nao volto a escrever.)"
        )
    },
    "es": {
        "saudacoes": ["¡Hola, qué tal?", "Buenas tardes.", "¡Hola, buenos días!", "¡Hola!"],
        "observaciones_caida": [
            "intenté entrar a la web de {nombre} y parece que no carga",
            "fui a su página web pero da un error al abrir",
            "quería echar un vistazo a su web pero parece estar caída"
        ],
        "observaciones_mejorable": [
            "vi la web de {nombre} y me gustó, pero noté que carga un poco lento en el móvil",
            "estuve mirando la web en el móvil y me pareció algo lenta",
            "me gustó su página, pero vi que la versión móvil tarda en cargar"
        ],
        "observaciones_sin_web": [
            "encontré {nombre} y me gustó el concepto, pero no di con su página web",
            "estaba buscándolos online pero creo que no tienen web",
            "vi su negocio pero no logré encontrar su página web"
        ],
        "ctas": [
            "¿Suelen recibir clientes que los descubren online? Pregunto porque trabajo con negocios locales y me dio curiosidad, sin compromiso.",
            "¿Reciben muchos clientes por internet? Ayudo a negocios en esto y quería entender cómo funcionan, sin compromiso.",
            "¿Sus reservas suelen venir más del boca a boca o de internet? Trabajo con presencia digital y me dio curiosidad."
        ],
        "seguimiento": "Hola, solo para retomar, sin querer molestar. Me dio curiosidad genuina sobre {nombre}. Si tiene sentido intercambiar ideas sobre su presencia online, solo díganme. Sin compromiso.",
        "email_asunto": "Una pregunta rápida sobre {nombre}",
        "email_cuerpo": (
            "Hola,\n\n"
            "Me llamo {me} y tengo un pequeño estudio, {marca}. Encontré {nombre} "
            "y me gustó mucho lo que hacen - {obs}.\n\n"
            "Me pregunto si suelen recibir clientes por internet, y si es algo que les "
            "interesaría mejorar. Ayudo a negocios locales en eso, pero escribo sin compromiso: "
            "solo quería entender si tiene sentido para ustedes.\n\n"
            "¿Tendría sentido que hablemos un momento?\n\n"
            "Un abrazo,\n{me}\n{marca}\n\n"
            "(Si prefiere no recibir más mensajes, responda 'remover'.)"
        )
    },
    "en": {
        "saudacoes": ["Hi, how are you?", "Good afternoon.", "Hi, good morning.", "Hello!"],
        "observaciones_caida": [
            "I tried checking the website for {nombre} but it doesn't seem to load",
            "I went to your website but got an error",
            "I wanted to take a look at your site but it seems to be down"
        ],
        "observaciones_mejorable": [
            "I saw the {nombre} website and liked it, but noticed it loads a bit slow on mobile",
            "I was looking at your site on my phone and it seemed a bit slow",
            "I liked your page, but noticed the mobile version takes a while to load"
        ],
        "observaciones_sin_web": [
            "I came across {nombre} and liked the concept, but couldn't find a website",
            "I was looking for you online but I think you don't have a website",
            "I saw your business but couldn't find your website"
        ],
        "ctas": [
            "Do you usually get clients finding you online? I ask because I work with local businesses and was curious, no strings attached.",
            "Do you get many clients from the internet? I help businesses with this and wanted to understand how you operate, no pressure.",
            "Do your bookings usually come from word of mouth or online? I work with digital presence and was curious."
        ],
        "seguimiento": "Hi, just following up, not wanting to bother you. I was genuinely curious about {nombre}. If it makes sense to share a few ideas about your online presence, let me know. No pressure.",
        "email_asunto": "A quick question about {nombre}",
        "email_cuerpo": (
            "Hi,\n\n"
            "My name is {me} and I run a small studio, {marca}. I found {nombre} "
            "and really liked what you do - {obs}.\n\n"
            "I was wondering if you usually get clients finding you online, and if it's something "
            "you'd be interested in improving. I help local businesses with this, but I'm writing without any pressure: "
            "I just wanted to see if it makes sense for you.\n\n"
            "Would it make sense to have a quick chat?\n\n"
            "Best,\n{me}\n{marca}\n\n"
            "(If you'd prefer not to receive more messages, reply 'remove'.)"
        )
    }
}

def _angulo(nicho):
    return config.NICHOS.get(nicho, {}).get("angulo", "uma presença online profissional")


def oferta_de(lead):
    return ofertas.mejor_oferta(lead["nicho"], lead.get("tiene_web", False))


def _observacion(lead, lang="pt"):
    nombre = lead["nombre"]
    est = lead.get("web_estado", "sin_web")
    dic = _DICT_IDIOMAS.get(lang, _DICT_IDIOMAS["pt"])
    if est == "caida":
        obs_lista = dic["observaciones_caida"]
    elif est == "mejorable":
        obs_lista = dic["observaciones_mejorable"]
    else:
        obs_lista = dic["observaciones_sin_web"]
    
    return random.choice(obs_lista).format(nombre=nombre)


def generar_mensaje(lead, idx, sender):
    """Primer WhatsApp: ABRE CONVERSACION y confianza. Combinatorio por idioma."""
    lang = detectar_idioma(lead)
    dic = _DICT_IDIOMAS.get(lang, _DICT_IDIOMAS["pt"])
    saudacao = random.choice(dic["saudacoes"])
    obs = _observacion(lead, lang)
    cta = random.choice(dic["ctas"])
    return f"{saudacao} {obs[0].upper() + obs[1:]}. {cta}"


def generar_seguimiento(lead, sender):
    """Seguimiento suave (2-3 dias despues, si no responden)."""
    lang = detectar_idioma(lead)
    dic = _DICT_IDIOMAS.get(lang, _DICT_IDIOMAS["pt"])
    return dic["seguimiento"].format(nombre=lead["nombre"])


def asunto_email(lead):
    lang = detectar_idioma(lead)
    dic = _DICT_IDIOMAS.get(lang, _DICT_IDIOMAS["pt"])
    return dic["email_asunto"].format(nombre=lead["nombre"])


def cuerpo_email(lead, sender):
    lang = detectar_idioma(lead)
    dic = _DICT_IDIOMAS.get(lang, _DICT_IDIOMAS["pt"])
    obs = _observacion(lead, lang)
    return dic["email_cuerpo"].format(
        me=sender["nombre"],
        marca=sender["marca"],
        nombre=lead["nombre"],
        obs=obs
    )

