# -*- coding: utf-8 -*-
"""
FUENTES adicionales de contacto para enriquecer leads (sobre todo B2B grande).

Cuando OSM da un negocio con web pero SIN email, aqui intentamos sacar su email
de contacto REAL visitando su propia web (home + paginas tipicas de contacto)
con Scrapling (indetectable). Tambien limpia "basura": prioriza emails del propio
dominio y descarta genericos inutiles.

No usa APIs de pago ni cuentas. Degrada con urllib si Scrapling no esta.
"""
import re
import urllib.parse

from core_log import log
from core_validacion import email_formato_ok, EMAIL_EXTRACT_RE

# Rutas tipicas donde un negocio pone su email de contacto.
RUTAS_CONTACTO = ("", "contacto", "contactos", "contact", "contacte", "contactos.html",
                  "contact-us", "sobre", "about", "quem-somos", "equipa", "team")

# Prioridad de "rol" del email: contacto real > generico aceptable > el que sea.
PREFERIDOS = ("contacto", "contact", "hola", "ola", "info", "geral", "comercial",
              "ventas", "vendas", "hello")


def _emails_de_html(html, dominio):
    cands = []
    for em in EMAIL_EXTRACT_RE.findall(html or ""):
        e = em.lower()
        if not email_formato_ok(e):
            continue
        cands.append(e)
    if not cands:
        return []
    # Ordena: del propio dominio primero, luego por "rol" preferido, luego corto.
    def clave(e):
        local = e.split("@", 1)[0]
        rol = 0 if any(local.startswith(p) for p in PREFERIDOS) else 1
        return (dominio not in e, rol, len(e))
    return sorted(set(cands), key=clave)


def email_desde_web(url, max_paginas=3):
    """Visita la web del negocio y devuelve su mejor email de contacto, o ''.

    Mira la home y un par de paginas de contacto tipicas. Usa Scrapling stealth
    (via core_scraper._descargar) para no ser bloqueado.
    """
    if not url:
        return ""
    base = url if url.startswith("http") else "http://" + url
    dominio = urllib.parse.urlparse(base).netloc.replace("www.", "").lower()
    vistas = 0
    mejores = []
    for ruta in RUTAS_CONTACTO:
        if vistas >= max_paginas:
            break
        objetivo = base.rstrip("/") + ("/" + ruta if ruta else "")
        # Aqui SI permitimos el navegador anti-bot: vale la pena para sacar el email.
        html, _ = core_scraper._descargar(objetivo, permitir_stealth=True)
        vistas += 1
        if not html:
            continue
        encontrados = _emails_de_html(html, dominio)
        if encontrados:
            mejores.extend(encontrados)
            # Si ya tenemos uno del propio dominio con rol preferido, basta.
            if dominio in mejores[0]:
                break
    if not mejores:
        return ""
    # Re-priorizar el conjunto acumulado.
    final = _emails_de_html(" ".join(mejores), dominio)
    return final[0] if final else ""


def enriquecer_email_b2b(leads, max_leads=120):
    """Para leads con web pero sin email, intenta sacar el email de su web.

    Modifica los leads in-place. Devuelve cuantos emails nuevos consiguio.
    Se limita a los de mayor score para no gastar tiempo en los flojos.
    """
    objetivo = [l for l in leads
                if l.get("tiene_web") and l.get("web") and not l.get("email")]
    objetivo.sort(key=lambda l: -l.get("score", 0))
    objetivo = objetivo[:max_leads]
    if not objetivo:
        return 0
    log.info("-> Buscando email de contacto en %d webs (B2B sin email)...", len(objetivo))
    nuevos = 0
    for l in objetivo:
        try:
            em = email_desde_web(l["web"])
        except Exception as e:
            log.debug("   ! no pude harvestear %s: %s", l.get("nombre"), e)
            em = ""
        if em:
            l["email"] = em
            l["tiene_email"] = True
            nuevos += 1
    log.info("   + %d emails de contacto recuperados de webs.", nuevos)
    return nuevos
