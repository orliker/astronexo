# -*- coding: utf-8 -*-
"""
ENTREGABILIDAD — que el correo LLEGUE y no a spam, y no quemar la cuenta.

Tres frentes (lo que de verdad mueve la aguja, por orden de impacto):

  1. NO REBOTAR. Cada rebote (buzon inexistente) le dice a Gmail "este remitente
     no sabe a quien escribe" y degrada tu reputacion rapido. Por eso verificamos
     el buzon por SMTP (RCPT TO) ANTES de enviar, no solo el MX del dominio.
     - Verde:  el servidor acepta el RCPT -> el buzon existe casi seguro.
     - Rojo:   rechazo 550/551/553 -> NO existe -> NO enviar.
     - Gris:   greylisting/timeout/catch-all -> no se puede afirmar -> politica
               conservadora: SE PERMITE (no tirar leads buenos), pero se marca.

  2. WARM-UP. Una cuenta Gmail que pasa de 0 a 50 correos/dia es sospechosa.
     Se empieza bajo y se sube gradual. (El tope efectivo lo calcula tope_hoy()).

  3. ASUNTO/CUERPO LIMPIOS. Sin palabras de spam, sin GRITAR en mayusculas, un
     solo enlace, texto que parece de persona. (El QA del redactor ya ayuda;
     aqui damos un chequeo extra de asunto.)

Nota honesta: la verificacion SMTP por RCPT no es 100% (hay catch-all y servidores
que mienten). Pero baja los rebotes de forma drastica vs. enviar a ciegas, que es
casi seguro lo que quemo los 500 correos anteriores.
"""
import datetime as _dt
import re
import smtplib
import socket
import sys
from pathlib import Path

_PADRE = str(Path(__file__).resolve().parent.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

try:
    from core_log import log
except Exception:  # pragma: no cover
    import logging
    log = logging.getLogger("entregabilidad")

try:
    import dns.resolver as _dns
    _HAS_DNS = True
except Exception:
    _HAS_DNS = False

# remitente para el dialogo SMTP de prueba (no se envia nada, solo se pregunta)
_MAIL_FROM = "contacto@ejemplo.com"
_CACHE = {}   # email -> (estado, motivo)


def _mx_de(dominio):
    if not _HAS_DNS:
        return []
    try:
        registros = sorted(_dns.resolve(dominio, "MX", lifetime=8),
                           key=lambda r: r.preference)
        return [str(r.exchange).rstrip(".") for r in registros]
    except Exception:
        try:
            _dns.resolve(dominio, "A", lifetime=6)
            return [dominio]  # sin MX pero con A: a veces recibe
        except Exception:
            return []


def verificar_buzon(email, timeout=10):
    """Comprueba por SMTP si el buzon existe. Devuelve (estado, motivo).
    estado in {'verde','gris','rojo'}."""
    email = (email or "").strip().lower()
    if email in _CACHE:
        return _CACHE[email]
    try:
        from base import cache_get
        pers = cache_get("buzon", email)
        if pers:
            _CACHE[email] = tuple(pers)
            return _CACHE[email]
    except Exception:
        pass
    if "@" not in email:
        res = ("rojo", "email sin formato")
        _CACHE[email] = res
        return res
    dominio = email.split("@", 1)[1]
    mxs = _mx_de(dominio)
    if not mxs:
        res = ("rojo", "dominio sin servidor de correo")
        _CACHE[email] = res
        return res
    # Gmail/Google y Outlook/Microsoft NO fiabilizan RCPT (catch-all-ish): para
    # esos, si el dominio tiene su MX, el buzon casi nunca rebota -> GRIS-ok.
    # Importante: comparar contra el HOST del MX, no contra subcadenas del dominio
    # del cliente (eso marcaba TODO como "proveedor grande" por error).
    mx0 = mxs[0].lower()
    GIGANTES = ("google.com", "googlemail.com", "l.google.com", "aspmx.l.google.com",
                "outlook.com", "protection.outlook.com", "office365.com", "hotmail.com",
                "pphosted.com", "mimecast.com", "messagelabs.com")
    if any(mx0.endswith(g) or ("." + g) in mx0 for g in GIGANTES):
        res = ("gris", f"correo gestionado por {mx0.split('.')[-2]}.{mx0.split('.')[-1]}: bajo riesgo de rebote")
        _CACHE[email] = res
        return res
    try:
        server = smtplib.SMTP(timeout=timeout)
        server.connect(mxs[0])
        server.helo("astronexo.com")
        server.mail(_MAIL_FROM)
        code, _msg = server.rcpt(email)
        try:
            server.quit()
        except Exception:
            pass
    except (socket.timeout, smtplib.SMTPException, OSError) as e:
        res = ("gris", f"no verificable ({type(e).__name__})")
        _CACHE[email] = res
        return res
    if code in (250, 251):
        res = ("verde", "buzon aceptado por el servidor")
    elif code in (550, 551, 553, 501, 502):
        res = ("rojo", f"buzon rechazado (SMTP {code})")
    else:
        res = ("gris", f"respuesta ambigua (SMTP {code})")
    _CACHE[email] = res
    return res


def email_enviable(email):
    """True salvo que sea seguro que el buzon NO existe (rojo)."""
    estado, _ = verificar_buzon(email)
    return estado != "rojo"


# ---------------------------------------------------------------------------
# WARM-UP del tope diario de email.
# ---------------------------------------------------------------------------
_FECHA_INICIO = _dt.date(2026, 6, 11)   # dia 1 del calentamiento high-ticket
# Alex quiere volumen desde el dia 1 (~40-50). Subimos el arranque, PERO mantenemos
# pausas largas entre envios (en autopilot) para que Gmail no lo vea como rafaga.
# Aviso: es agresivo para una cuenta nueva; lo compensan las pausas + texto plano.
_INICIO = 50          # emails permitidos el dia 1
_INCREMENTO = 10      # +10 cada dia (Alex quiere el maximo de correos)
_TECHO = 120          # objetivo alto. Aviso: por encima de ~50-80/dia desde Gmail
                      # sin dominio propio sube el riesgo de spam. Lo ideal para mas
                      # volumen es el dominio de envio propio (ver ENTREGABILIDAD_LEEME).


def tope_email_hoy(maximo=_TECHO, fecha=None):
    """Tope de emails para HOY segun warm-up. Sube gradual hasta `maximo`."""
    fecha = fecha or _dt.date.today()
    dias = max(0, (fecha - _FECHA_INICIO).days)
    return min(maximo, _INICIO + _INCREMENTO * dias)


# ---------------------------------------------------------------------------
# Chequeo de asunto (evitar patrones de spam evidentes).
# ---------------------------------------------------------------------------
_SPAM_ASUNTO = ("gratis", "free", "oferta", "descuento", "promo", "urgente",
                "gana dinero", "ingresos", "garantiz", "$$$", "100%", "click aqui",
                "oportunidad unica", "!!!", "compra ya")


def asunto_ok(asunto):
    """True si el asunto no parece spam. Devuelve (ok, motivo)."""
    if not asunto:
        return False, "asunto vacio"
    a = asunto.strip()
    bajo = a.lower()
    if any(s in bajo for s in _SPAM_ASUNTO):
        return False, "contiene palabra de spam"
    # demasiadas mayusculas = grito = spam
    letras = [c for c in a if c.isalpha()]
    if letras and sum(c.isupper() for c in letras) / len(letras) > 0.5:
        return False, "demasiadas mayusculas"
    if a.count("!") > 1:
        return False, "exceso de exclamaciones"
    if len(a) > 70:
        return False, "asunto demasiado largo"
    return True, ""


if __name__ == "__main__":
    import json
    p = json.loads((Path(__file__).parent / "pipeline.json").read_text(encoding="utf-8"))
    print("tope de email hoy (warm-up):", tope_email_hoy())
    print()
    for l in p[:8]:
        e = l.get("email")
        if not e:
            continue
        estado, motivo = verificar_buzon(e)
        print(f"  {e:42} -> {estado.upper():5} ({motivo})")


def persistir_cache_buzones():
    """V2: vuelca el cache en memoria de buzones al cache persistente."""
    try:
        from base import cache_put
        for em, res in _CACHE.items():
            cache_put("buzon", em, list(res))
    except Exception:
        pass
