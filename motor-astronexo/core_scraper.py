# -*- coding: utf-8 -*-
"""
Verificacion de webs de terceros INDETECTABLE, con Scrapling.

El scraper antiguo usaba urllib plano para abrir las webs de los negocios: muchas
(las que estan tras Cloudflare o anti-bot) devolvian 403/timeout y se marcaban
como 'caida' por error. Scrapling.StealthyFetcher usa un navegador real con
huella humana y resuelve esos bloqueos, asi la senal "su web carga / no carga /
es lenta" es de verdad fiable.

Degradacion elegante: si Scrapling no esta disponible en runtime, cae a urllib
(core_red) sin romper el pipeline.
"""
import re
import time
import urllib.parse

from core_log import log
import core_red
from core_validacion import EMAIL_EXTRACT_RE, EMAIL_BASURA

# Carga perezosa de Scrapling (es pesado de importar; solo si se usa).
_FETCHER = "sin_probar"


def _get_fetcher():
    global _FETCHER
    if _FETCHER != "sin_probar":
        return _FETCHER
    try:
        from scrapling.fetchers import StealthyFetcher
        _FETCHER = StealthyFetcher
        # Silenciar los logs internos de Scrapling ("Fetched (200) ...") que
        # ensucian la consola. Se crean al cargar la libreria; los bajamos a ERROR.
        import logging as _lg
        for _n in list(_lg.root.manager.loggerDict.keys()):
            low = _n.lower()
            if any(k in low for k in ("scrapling", "camoufox", "playwright", "fetch")):
                _lg.getLogger(_n).setLevel(_lg.ERROR)
        log.info("Verificacion de webs anti-bot disponible.")
    except Exception as e:
        _FETCHER = None
        log.info("Verificacion de webs por metodo rapido.")
    return _FETCHER


def _resultado_vacio():
    return {"email": "", "estado": "sin_web", "https": False, "mobile": False,
            "lento": False, "titulo": "", "ok": False}


def analizar_web(url):
    """Verifica de verdad un sitio: carga, https, mobile, lentitud, y extrae email.
    Devuelve dict de senales reales para personalizar el mensaje.

    Intenta Scrapling (stealth) y cae a urllib si no esta o si falla.
    """
    r = _resultado_vacio()
    if not url:
        return r
    u = url if url.startswith("http") else "http://" + url
    r["https"] = u.startswith("https")
    r["estado"] = "caida"  # por defecto, hasta que cargue

    html, dur = _descargar(u)
    if html is None:
        return r  # tiene web puesta pero no responde

    r["ok"] = True
    r["estado"] = "ok"
    r["lento"] = dur > 4.0
    low = html.lower()
    r["mobile"] = ('name="viewport"' in low) or ("name='viewport'" in low)
    m = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
    if m:
        r["titulo"] = re.sub(r"\s+", " ", m.group(1)).strip()[:120]
    r["email"] = _mejor_email(html, u)
    if r["lento"] or not r["mobile"]:
        r["estado"] = "mejorable"
    return r


# Verificar miles de webs con navegador real (Scrapling) es lentisimo. Para la
# verificacion MASIVA usamos solo urllib rapido: si una web no responde rapido, la
# tratamos como "caida" (que para nosotros es una OPORTUNIDAD, no necesitamos su
# HTML). El navegador anti-bot (Scrapling) se reserva para el harvesting de email
# B2B (core_fuentes), donde si vale la pena entrar a una web concreta.
def _descargar(u, permitir_stealth=False):
    """Devuelve (html, segundos) o (None, 0). urllib rapido; Scrapling solo si se pide."""
    t0 = time.time()
    txt = core_red.get_text(u, intentos=1, timeout=6)
    if txt:
        return txt[:300000], time.time() - t0

    if permitir_stealth:
        Fetcher = _get_fetcher()
        if Fetcher is not None:
            try:
                page = Fetcher.fetch(u, headless=True, timeout=8000,
                                     network_idle=False, retries=0)
                dur = time.time() - t0
                status = getattr(page, "status", 200)
                if status and status >= 400:
                    return None, dur
                html = getattr(page, "html_content", None) or str(getattr(page, "body", "") or "")
                if html:
                    return html[:300000], dur
            except Exception as e:
                log.debug("Stealth fallo en %s (%s)", _host(u), e)
    return None, 0


def _mejor_email(html, u):
    cands = []
    for em in EMAIL_EXTRACT_RE.findall(html):
        eml = em.lower()
        if any(b in eml for b in EMAIL_BASURA):
            continue
        cands.append(em)
    if not cands:
        return ""
    dom = urllib.parse.urlparse(u).netloc.replace("www.", "")
    # Prioriza emails del propio dominio y mas cortos (suelen ser el de contacto real).
    cands.sort(key=lambda e: (dom not in e.lower(), len(e)))
    return cands[0]


def _host(url):
    try:
        return urllib.parse.urlparse(url).netloc or url
    except Exception:
        return url
