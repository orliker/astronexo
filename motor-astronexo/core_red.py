# -*- coding: utf-8 -*-
"""
Capa HTTP robusta UNIFICADA del Motor AstroNexo.

Antes habia dos implementaciones de http_get/http_post (en 1_buscar_leads.py y
extra_whatsapp.py) que divergian: una con backoff y otra sin reintentos. Aqui
hay UNA sola, con:
  - backoff exponencial + jitter (anti-429 / anti-baneo),
  - rotacion de User-Agent realista,
  - rotacion de mirrors (para Overpass),
  - timeouts sensatos,
  - todo logueado (nada de fallos en silencio).

Usa urllib (stdlib) para no anadir dependencias al fetching base de OSM.
El scraping "indetectable" de webs de terceros vive en core_scraper.py (Scrapling).
"""
import json
import random
import time
import urllib.error
import urllib.parse
import urllib.request

from core_log import log

# Pool de User-Agents reales y actuales. Se rota para no presentar siempre la
# misma huella. Para las APIs de OSM usamos el UA identificativo de config
# (buena practica), pero para webs de terceros rotamos estos.
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0 Safari/537.36 Edg/121.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36",
]


def ua_aleatorio():
    return random.choice(USER_AGENTS)


def _backoff(intento, base=3.0, tope=30.0):
    """Espera exponencial con jitter: base * 2^intento + ruido, con techo."""
    espera = min(tope, base * (2 ** intento)) + random.uniform(0.5, 2.5)
    return espera


def get_text(url, params=None, ua=None, intentos=3, timeout=30):
    """GET que devuelve texto, con reintentos y backoff. None si falla del todo."""
    if params:
        url = url + "?" + urllib.parse.urlencode(params)
    headers = {"User-Agent": ua or ua_aleatorio(),
               "Accept-Language": "en;q=0.9,pt;q=0.8,es;q=0.7"}
    req = urllib.request.Request(url, headers=headers)
    for i in range(intentos):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read().decode("utf-8", "ignore")
        except urllib.error.HTTPError as e:
            espera = _backoff(i)
            log.warning("GET %s -> HTTP %s. Reintento en %.1fs (%d/%d)",
                        _host(url), e.code, espera, i + 1, intentos)
            time.sleep(espera)
        except Exception as e:
            espera = _backoff(i)
            log.warning("GET %s -> error red (%s). Reintento en %.1fs (%d/%d)",
                        _host(url), e, espera, i + 1, intentos)
            time.sleep(espera)
    log.error("GET %s agotó reintentos.", _host(url))
    return None


def get_json(url, params=None, ua=None, intentos=3, timeout=30):
    """GET + json.loads. None si falla la red o el JSON es invalido."""
    txt = get_text(url, params, ua, intentos, timeout)
    if not txt:
        return None
    try:
        return json.loads(txt)
    except json.JSONDecodeError as e:
        log.warning("Respuesta de %s no es JSON valido: %s", _host(url), e)
        return None


def post_mirrors(urls, data, ua, intentos=4, timeout=120):
    """POST probando varios mirrors (p. ej. Overpass) con backoff agresivo anti-429.

    Recorre cada mirror; dentro de cada uno reintenta con backoff exponencial.
    Devuelve el texto del primer mirror que responda, o None.
    """
    body = data.encode("utf-8")
    for url in urls:
        for i in range(intentos):
            try:
                req = urllib.request.Request(
                    url, data=body,
                    headers={"User-Agent": ua,
                             "Content-Type": "application/x-www-form-urlencoded"},
                )
                with urllib.request.urlopen(req, timeout=timeout) as r:
                    return r.read().decode("utf-8", "ignore")
            except urllib.error.HTTPError as e:
                espera = _backoff(i, base=5.0, tope=40.0)
                log.warning("POST %s bloqueado (HTTP %s). Espero %.1fs (%d/%d)",
                            _host(url), e.code, espera, i + 1, intentos)
                time.sleep(espera)
            except Exception as e:
                espera = _backoff(i, base=3.0)
                log.warning("POST %s error red (%s). Espero %.1fs (%d/%d)",
                            _host(url), e, espera, i + 1, intentos)
                time.sleep(espera)
        log.info("Mirror %s no respondió; probando siguiente.", _host(url))
    log.error("Ningún mirror respondió al POST.")
    return None


def _host(url):
    try:
        return urllib.parse.urlparse(url).netloc or url
    except Exception:
        return url
