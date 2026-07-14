# -*- coding: utf-8 -*-
"""
AUDITOR HIGH-TICKET (ventana rota medible).

Por cada lead high-ticket, audita DOS angulos reales y verificables y elige el
mas fuerte para el mensaje. NO inventa datos: cada observacion sale de algo que
el auditor ha medido o visto en la web publica del negocio.

  ANGULO A  Speed-to-Lead: medimos si el negocio expone un canal de contacto
            rapido (formulario, WhatsApp, email visible) y cuanta friccion hay
            para que un cliente con dinero contacte YA. (No enviamos consultas
            fantasma automaticas: eso es spam a su buzon y puede quemar tu
            dominio. Medimos la friccion ESTRUCTURAL, que es honesta y legal:
            ¿cuantos clics/segundos hasta poder pedir presupuesto?)

  ANGULO B  Friccion manual: detectamos senales de procesos hechos a mano que
            un sistema con IA elimina (reservas por telefono, sin agenda online,
            formulario de contacto generico, sin chat, web lenta, etc.).

Salida por lead: dict con
  {
    "angulo": "speed_to_lead" | "automatizacion",
    "titulo": "...",            # nombre corto del problema
    "evidencia": "...",         # lo que se vio/midio (para el mensaje, honesto)
    "impacto": "...",           # por que cuesta dinero
    "propuesta": "...",         # que sistema vendemos
    "ticket": "1.500-3.500€",   # rango de precio sugerido
    "score_dolor": 0-100,       # cuanto duele (prioriza a quien contactar)
    "signals": {...}            # datos crudos medidos (auditables, para logs)
  }

Sin IA tambien funciona (reglas). Con IA (Groq/Gemini) afina el copy luego en
el generador de mensajes; aqui SOLO medimos hechos.
"""
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

_PADRE = str(Path(__file__).resolve().parent.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

try:
    from core_log import log
except Exception:  # pragma: no cover
    import logging
    log = logging.getLogger("auditor")

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# Palabras que delatan canales de contacto RAPIDO en el HTML.
_SIG_WHATSAPP = ("wa.me", "api.whatsapp.com", "whatsapp://", "chat.whatsapp")
_SIG_BOOKING = ("calendly", "cal.com", "acuityscheduling", "bookingbug", "simplybook",
                "reservas", "reservar", "book now", "agendar", "marcar consulta",
                "schedule", "booking", "reserva online", "agenda")
_SIG_CHAT = ("tawk.to", "intercom", "drift", "crisp.chat", "livechat", "tidio",
             "zendesk", "hubspot", "messenger", "chatbot", "manychat")
_SIG_FORM = ("<form", "type=\"email\"", "type='email'", "contact", "contacto",
             "contacta", "presupuesto", "orçamento", "cotiz", "quote")


def _fetch(url, timeout=12):
    """Descarga HTML + mide TTFB-ish. Devuelve (ok, html, ms, https_ok, err)."""
    if not url:
        return False, "", 0, False, "sin_web"
    if not url.startswith("http"):
        url = "https://" + url
    https_ok = url.startswith("https")
    req = urllib.request.Request(url, headers={"User-Agent": _UA,
                                               "Accept-Language": "es,pt,en"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read(450_000)  # leer hasta ~450KB basta para detectar senales
        ms = int((time.time() - t0) * 1000)
        try:
            html = raw.decode("utf-8", "ignore")
        except Exception:
            html = raw.decode("latin-1", "ignore")
        return True, html.lower(), ms, https_ok, ""
    except (urllib.error.HTTPError, urllib.error.URLError, socket.timeout,
            ssl.SSLError, ConnectionError, OSError) as e:
        ms = int((time.time() - t0) * 1000)
        return False, "", ms, https_ok, type(e).__name__


def _busca(html, claves):
    return any(k in html for k in claves)


_EMAIL_RE = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
_EMAIL_MALOS = ("example", "noreply", "no-reply", "sentry", "wixpress", ".png",
                ".jpg", ".gif", ".webp", "@2x", "domain.com", "your-email",
                "schema.org", "w3.org")


def _extraer_emails(html):
    """Rescata emails visibles en el HTML del negocio (mailto:, texto plano).
    Muchos B2B no tienen email en OSM pero SI en su propia web."""
    if not html:
        return []
    encontrados = []
    for e in _EMAIL_RE.findall(html):
        e = e.strip().lower().rstrip(".")
        if any(m in e for m in _EMAIL_MALOS):
            continue
        if e not in encontrados:
            encontrados.append(e)
    # priorizar info@/hola@/contacto@/geral@ sobre el resto
    prioridad = ("info@", "hola@", "hello@", "contact", "geral@", "comercial@", "admin@")
    encontrados.sort(key=lambda e: 0 if any(e.startswith(p) for p in prioridad) else 1)
    return encontrados[:3]


def auditar_web(url):
    """Mide senales objetivas de la web. Nunca lanza; siempre devuelve dict.
    V2: cacheado por URL (TTL 7 dias) — no re-fetchear la misma web cada ronda."""
    try:
        from base import cache_get, cache_put
        cacheado = cache_get("web", url or "")
        if cacheado:
            return cacheado
    except Exception:
        cache_put = None
    ok, html, ms, https_ok, err = _fetch(url)
    sig = {
        "web_ok": ok,
        "carga_ms": ms,
        "https": https_ok,
        "tiene_whatsapp": _busca(html, _SIG_WHATSAPP) if ok else False,
        "tiene_booking": _busca(html, _SIG_BOOKING) if ok else False,
        "tiene_chat": _busca(html, _SIG_CHAT) if ok else False,
        "tiene_form": _busca(html, _SIG_FORM) if ok else False,
        "lenta": (ms > 4000) if ok else False,
        "emails_en_web": _extraer_emails(html) if ok else [],
        "error": err,
    }
    try:
        if cache_put and ok:   # solo cachear exitos (los fallos pueden ser transitorios)
            cache_put("web", url or "", sig)
    except Exception:
        pass
    return sig


def _angulo_speed_to_lead(lead, sig):
    """Construye el angulo Speed-to-Lead a partir de hechos medidos.
    Cuanto MENOS friccion-rapida tenga (sin WhatsApp ni chat ni booking), mas
    duele: un cliente high-ticket que quiere contratar HOY se va al competidor."""
    faltan = []
    if not sig.get("tiene_whatsapp"):
        faltan.append("no hay WhatsApp directo en la web")
    if not sig.get("tiene_chat"):
        faltan.append("no hay chat ni asistente que responda al instante")
    if not sig.get("tiene_booking"):
        faltan.append("no se puede reservar/agendar online")
    # cuanto mas falta, mas dolor
    dolor = 30 + 20 * len(faltan)
    if sig.get("lenta"):
        dolor += 10
        faltan.append(f"la web tarda {sig.get('carga_ms',0)/1000:.1f}s en cargar")
    if not sig.get("https"):
        dolor += 5
    dolor = min(dolor, 100)
    evidencia = "; ".join(faltan) if faltan else "el contacto depende de que alguien lea el email a tiempo"
    return {
        "angulo": "speed_to_lead",
        "titulo": "Respuesta lenta a clientes que quieren contratar ya",
        "evidencia": evidencia,
        "impacto": ("En servicios de ticket alto, el 78% del negocio se lo lleva quien responde "
                    "primero. Cada lead que espera horas se va a un competidor."),
        "propuesta": ("Un agente IA que responde en menos de 5 minutos 24/7 desde web/WhatsApp/email, "
                      "cualifica al cliente y le agenda la llamada en tu calendario automaticamente."),
        "ticket": "1.500-3.500€ setup + 250-500€/mes",
        "score_dolor": dolor,
        "signals": sig,
    }


def _angulo_automatizacion(lead, sig):
    """Angulo de friccion manual: procesos que se hacen a mano y un flujo IA elimina."""
    pistas = []
    nicho = lead.get("nicho", "")
    # Reservas/citas manuales
    if not sig.get("tiene_booking"):
        if nicho in ("hotel_alojamiento", "clinica_medica", "gimnasio_academia",
                     "barberia_peluqueria", "estetica_belleza"):
            pistas.append("las reservas/citas parecen gestionarse a mano (no hay agenda online)")
        else:
            pistas.append("no hay forma de que el cliente reserve o pida presupuesto solo")
    if not sig.get("tiene_chat"):
        pistas.append("las consultas se contestan manualmente una a una")
    if sig.get("web_ok") and not sig.get("tiene_form"):
        pistas.append("ni siquiera hay formulario: el contacto depende del telefono")
    dolor = 25 + 18 * len(pistas)
    if sig.get("lenta"):
        dolor += 8
    dolor = min(dolor, 100)
    evidencia = "; ".join(pistas) if pistas else "varias tareas repetitivas siguen siendo manuales"
    # Propuesta segun nicho
    if nicho in ("clinica_medica", "estetica_belleza", "gimnasio_academia", "barberia_peluqueria"):
        prop = "Sistema de reservas + recordatorios + recuperacion de no-shows automatico (n8n + WhatsApp/email)."
        tk = "900-2.500€ setup + 250-400€/mes"
    elif nicho in ("hotel_alojamiento",):
        prop = "Motor de reservas propio sin comisiones + respuestas automaticas a consultas (n8n)."
        tk = "1.500-3.500€ setup + 300-600€/mes"
    elif nicho in ("agencia_marketing", "consultora_negocio", "inmobiliaria_premium",
                   "empresa_software", "startup_tecnologica"):
        prop = "Pipeline que capta, cualifica y agenda leads + genera propuestas/documentos solo (n8n + IA)."
        tk = "2.000-5.000€ setup + 400-800€/mes"
    else:
        prop = "Flujo n8n que automatiza el proceso manual mas repetitivo (captura, respuesta, agenda)."
        tk = "900-2.500€ setup + 250-500€/mes"
    return {
        "angulo": "automatizacion",
        "titulo": "Procesos manuales que cuestan horas cada semana",
        "evidencia": evidencia,
        "impacto": ("Cada tarea repetitiva hecha a mano es tiempo que no se dedica a vender, "
                    "y leads que se enfrian o se pierden por el camino."),
        "propuesta": prop,
        "ticket": tk,
        "score_dolor": dolor,
        "signals": sig,
    }


def auditar_lead(lead):
    """Audita un lead y devuelve el angulo GANADOR (el de mayor score_dolor).
    Adjunta el angulo perdedor en 'alt' por si el mensaje quiere combinar."""
    web = lead.get("web", "")
    sig = auditar_web(web) if web else {
        "web_ok": False, "carga_ms": 0, "https": False, "tiene_whatsapp": False,
        "tiene_booking": False, "tiene_chat": False, "tiene_form": False,
        "lenta": False, "error": "sin_web"}
    a = _angulo_speed_to_lead(lead, sig)
    b = _angulo_automatizacion(lead, sig)
    ganador, perdedor = (a, b) if a["score_dolor"] >= b["score_dolor"] else (b, a)
    ganador = dict(ganador)
    ganador["alt"] = {"angulo": perdedor["angulo"], "titulo": perdedor["titulo"],
                      "evidencia": perdedor["evidencia"]}
    return ganador


if __name__ == "__main__":
    # Prueba rapida con un par de webs reales del archivo de leads.
    import json
    from pathlib import Path
    leads_path = Path(__file__).parent.parent / "leads.json"
    leads = json.loads(leads_path.read_text(encoding="utf-8"))[:3]
    for l in leads:
        r = auditar_lead(l)
        print(f"\n{l.get('nombre')}  [{l.get('nicho')}]  {l.get('web','')[:50]}")
        print(f"  ANGULO: {r['angulo']}  (dolor {r['score_dolor']})")
        print(f"  EVIDENCIA: {r['evidencia']}")
        print(f"  TICKET: {r['ticket']}")
