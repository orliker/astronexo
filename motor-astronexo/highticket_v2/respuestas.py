# -*- coding: utf-8 -*-
"""
DETECTOR DE RESPUESTAS (Gmail IMAP, gratis) + disparo automatico de propuesta.

Revisa la bandeja de entrada de Gmail buscando correos de los leads a los que
ya escribimos (estado "enviado" en pipeline.json). Cuando un lead responde:

  1) Marca el lead como "respondio" en el pipeline.
  2) Te avisa a Telegram al instante: "💰 RESPONDIO {negocio}" con su texto.
  3) Genera AUTOMATICAMENTE la propuesta personalizada (propuesta.py) y te manda
     a Telegram la respuesta sugerida + guion de llamada + ruta del documento.

Se puede ejecutar a mano o dejarlo vigilando en bucle:
    python highticket/respuestas.py            # una pasada
    python highticket/respuestas.py --vigilar  # cada 5 min, indefinido
"""
import argparse
import datetime as _dt
import email as _email
import email.header
import imaplib
import sys
import time
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_PADRE = str(AQUI.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

import secreto
from core_io import escribir_json, leer_json
from core_log import log

import telegram_center as tg
from propuesta import generar_pendientes

CREDS = secreto.cargar()
from base import PIPELINE, DATA as _DATA
VISTOS = _DATA / "respuestas_vistas.json"   # message-ids ya procesados


def _decodificar(s):
    if not s:
        return ""
    out = []
    for trozo, enc in _email.header.decode_header(s):
        if isinstance(trozo, bytes):
            out.append(trozo.decode(enc or "utf-8", "ignore"))
        else:
            out.append(trozo)
    return "".join(out)


def _cuerpo_texto(msg):
    """Extrae texto plano del email (max 600 chars)."""
    try:
        if msg.is_multipart():
            for parte in msg.walk():
                if parte.get_content_type() == "text/plain":
                    raw = parte.get_payload(decode=True) or b""
                    return raw.decode(parte.get_content_charset() or "utf-8", "ignore")[:600]
            for parte in msg.walk():
                if parte.get_content_type() == "text/html":
                    raw = parte.get_payload(decode=True) or b""
                    import re as _re
                    txt = _re.sub(r"<[^>]+>", " ", raw.decode("utf-8", "ignore"))
                    return " ".join(txt.split())[:600]
        else:
            raw = msg.get_payload(decode=True) or b""
            return raw.decode(msg.get_content_charset() or "utf-8", "ignore")[:600]
    except Exception:
        pass
    return ""


def revisar_una_vez(dias=7):
    """Una pasada por la bandeja. Devuelve numero de respuestas nuevas detectadas."""
    pipeline = leer_json(PIPELINE, [])
    enviados = {(l.get("email") or "").lower(): l for l in pipeline
                if l.get("ht_estado") in ("enviado", "respondio", "propuesta_lista")
                and l.get("email")}
    if not enviados:
        log.info("No hay leads en estado 'enviado' que vigilar todavia.")
        return 0

    vistos = set(leer_json(VISTOS, []))
    user = CREDS.get("GMAIL_USER")
    pwd = (CREDS.get("GMAIL_APP_PASSWORD") or "").replace(" ", "")
    if not (user and pwd):
        log.error("Faltan credenciales Gmail para IMAP.")
        return 0

    try:
        M = imaplib.IMAP4_SSL("imap.gmail.com", 993)
        M.login(user, pwd)
        M.select("INBOX")
    except Exception as e:
        log.error("IMAP fallo: %s", e)
        return 0

    desde = (_dt.date.today() - _dt.timedelta(days=dias)).strftime("%d-%b-%Y")
    nuevas = 0
    try:
        # un solo SEARCH por dominio seria ideal; por simplicidad buscamos correos
        # recientes y filtramos por remitente contra nuestros leads enviados.
        typ, data = M.search(None, f'(SINCE "{desde}")')
        ids = data[0].split() if typ == "OK" and data and data[0] else []
        # solo los ultimos 200 para no eternizar
        for num in ids[-200:]:
            typ, raw = M.fetch(num, "(RFC822)")
            if typ != "OK" or not raw or not raw[0]:
                continue
            msg = _email.message_from_bytes(raw[0][1])
            mid = msg.get("Message-ID", "") or f"sin-id-{num.decode()}"
            if mid in vistos:
                continue
            remitente = _email.utils.parseaddr(msg.get("From", ""))[1].lower()
            lead = enviados.get(remitente)
            # tambien matchear por dominio (responden desde otra cuenta del mismo
            # negocio) — PERO NUNCA con dominios publicos (gmail/hotmail/yahoo...):
            # un lead con email @gmail.com matchearia cualquier correo de gmail.
            PUBLICOS = ("gmail.com", "hotmail.com", "outlook.com", "yahoo.com",
                        "icloud.com", "live.com", "msn.com", "aol.com", "proton.me",
                        "protonmail.com", "gmx.com", "mail.com", "sapo.pt")
            if not lead and "@" in remitente:
                dom = remitente.split("@", 1)[1]
                if dom not in PUBLICOS:
                    lead = next((l for e, l in enviados.items()
                                 if e.split("@", 1)[-1] == dom), None)
            vistos.add(mid)
            if not lead:
                continue
            if lead.get("ht_estado") in ("respondio", "propuesta_lista"):
                continue  # ya gestionado
            asunto = _decodificar(msg.get("Subject", ""))
            cuerpo = _cuerpo_texto(msg)
            lead["ht_estado"] = "respondio"
            lead["ht_respuesta"] = {"de": remitente, "asunto": asunto,
                                    "texto": cuerpo,
                                    "ts": _dt.datetime.now().strftime("%Y-%m-%d %H:%M")}
            nuevas += 1
            log.info("RESPUESTA de %s (%s)", lead.get("nombre"), remitente)
            tg.enviar_texto(
                f"💰 <b>¡RESPONDIÓ {lead.get('nombre')}!</b>\n"
                f"✉️ {remitente}\n"
                f"<b>{asunto}</b>\n\n{cuerpo[:400]}\n\n"
                f"⏱ Responde en menos de 15 min (ahí se gana). "
                f"Generando propuesta personalizada...")
    finally:
        try:
            M.logout()
        except Exception:
            pass

    escribir_json(VISTOS, sorted(vistos)[-2000:])  # no crecer infinito
    escribir_json(PIPELINE, pipeline)

    if nuevas:
        # Propuesta automatica para cada respondido
        generar_pendientes(notificar_telegram=True)
    return nuevas


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--vigilar", action="store_true", help="bucle cada 5 min")
    ap.add_argument("--dias", type=int, default=7)
    args = ap.parse_args()
    if args.vigilar:
        log.info("Vigilando respuestas cada 5 min. Ctrl+C para parar.")
        while True:
            try:
                n = revisar_una_vez(args.dias)
                if n:
                    log.info("%d respuestas nuevas.", n)
            except KeyboardInterrupt:
                break
            except Exception as e:
                log.warning("Pasada fallo: %s", e)
            time.sleep(300)
    else:
        n = revisar_una_vez(args.dias)
        print(f"Respuestas nuevas detectadas: {n}")


if __name__ == "__main__":
    main()
