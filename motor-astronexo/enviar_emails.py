# -*- coding: utf-8 -*-
"""
AUTOPILOTO DE EMAIL - ENVIO.
Envia los emails personalizados a los leads del canal 'email'.
Tope diario con WARM-UP gradual, anti-duplicado, pausas humanas gaussianas,
horario comercial, cabeceras anti-spam. Modo prueba si no hay credenciales.

Uso:
    python enviar_emails.py            # envia (o modo prueba si faltan claves)
    python enviar_emails.py --dry      # solo muestra lo que enviaria, sin enviar
"""
import sys
import smtplib
import datetime as _dt
from email.mime.text import MIMEText
from email.utils import formataddr, make_msgid
from pathlib import Path

import config
import secreto
import core_registro
from core_io import leer_json, escribir_json
from core_log import log
from core_throttle import pausa_entre_emails, en_horario_comercial, KillSwitch

AQUI = Path(__file__).parent
EMAIL_PAUSE = AQUI.parent / "LEGACY_EMAIL_DISABLED.flag"
LEADS = AQUI / "leads.json"
CAMPANA = AQUI / "campana.json"


def cargar_campana():
    return leer_json(CAMPANA, {}) or {}


def guardar_campana(c):
    escribir_json(CAMPANA, c)


def tope_hoy(campana):
    """Tope de emails de hoy aplicando WARM-UP gradual.

    Persistimos la fecha del PRIMER envio en campana['_meta']. El tope crece desde
    EMAIL_WARMUP_INICIO sumando EMAIL_WARMUP_INCREMENTO por dia hasta el techo
    ENVIO_MAX_DIA_EMAIL. Asi Gmail ve un crecimiento natural, no una rafaga.
    """
    techo = config.ENVIO_MAX_DIA_EMAIL
    if not config.EMAIL_WARMUP:
        return techo
    meta = campana.setdefault("_meta", {})
    hoy = _dt.date.today()
    inicio_str = meta.get("warmup_inicio")
    if not inicio_str:
        meta["warmup_inicio"] = hoy.isoformat()
        dias = 0
    else:
        try:
            dias = (hoy - _dt.date.fromisoformat(inicio_str)).days
        except ValueError:
            dias = 0
    tope = config.EMAIL_WARMUP_INICIO + dias * config.EMAIL_WARMUP_INCREMENTO
    return max(1, min(techo, tope))


def main():
    dry = "--dry" in sys.argv
    if not dry and EMAIL_PAUSE.exists():
        log.error("EMAIL PAUSADO: el motor antiguo no puede enviar mientras exista %s", EMAIL_PAUSE)
        return
    d = secreto.cargar()
    if not secreto.tiene_gmail(d):
        log.info("No hay credenciales de Gmail -> MODO PRUEBA (no se envia nada).")
        log.info("Para activar: pon GMAIL_USER y GMAIL_APP_PASSWORD en secreto.env")
        log.info("(https://myaccount.google.com/apppasswords)")
        dry = True

    if not LEADS.exists():
        log.info("Falta leads.json. Ejecuta antes los pasos 1 y 2.")
        return
    leads = leer_json(LEADS, []) or []
    campana = cargar_campana()

    # Horario comercial: fuera de el, no enviamos (parece bot enviar a las 3am).
    if not dry and not en_horario_comercial():
        log.info("Fuera de horario comercial (%d-%dh, lun-sab). No envio ahora.",
                 9, 21)
        return

    tope = tope_hoy(campana)
    # Emails ya enviados HOY (solo canal email, para no pasarnos del tope diario).
    hoy = _dt.date.today().strftime("%Y-%m-%d")
    enviados_hoy = sum(1 for k, v in campana.items()
                       if k != "_meta" and isinstance(v, dict)
                       and v.get("canal") != "whatsapp"
                       and v.get("enviado_en", "").startswith(hoy))
    # restante diario, pero ademas limitado al TOPE POR TANDA (no enviar todo de
    # golpe -> repartido en 2 tandas: manana y tarde).
    restante_dia = max(0, tope - enviados_hoy)
    restante = min(restante_dia, config.EMAIL_MAX_POR_TANDA)

    sender_user = d.get("GMAIL_USER", config.SENDER["email"])
    sender_nombre = f"{config.SENDER['nombre']} - {config.SENDER['marca']}"

    candidatos = [l for l in leads
                  if l.get("canal") == "email" and l.get("email")
                  and l["email"] not in campana]
    candidatos = candidatos[:restante]

    if not candidatos:
        log.info("No hay emails nuevos por enviar hoy (tope %d, ya enviados hoy %d).",
                 tope, enviados_hoy)
        return

    log.info("%sEmails a enviar: %d (tope hoy %d con warm-up, ya enviados hoy %d)",
             "[PRUEBA] " if dry else "", len(candidatos), tope, enviados_hoy)

    server = None
    if not dry:
        try:
            server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30)
            server.login(sender_user, d["GMAIL_APP_PASSWORD"].replace(" ", ""))
        except Exception as e:
            log.error("No pude conectar a Gmail: %s. Revisa GMAIL_APP_PASSWORD.", e)
            return

    ks = KillSwitch(max_fallos=3, etiqueta="Email")
    enviados = 0
    try:
        for l in candidatos:
            asunto = l.get("email_asunto") or f"Ideia para o {l['nombre']}"
            cuerpo = l.get("email_cuerpo") or l.get("mensaje", "")
            if dry:
                log.info("--- PARA: %s (%s) ---", l["email"], l["nombre"])
                log.info("ASUNTO: %s", asunto)
                log.info("%s%s", cuerpo[:300], "..." if len(cuerpo) > 300 else "")
                continue
            try:
                cuerpo_html = cuerpo.replace("\n", "<br>")
                msg = MIMEText(cuerpo_html, "html", "utf-8")
                msg["Subject"] = asunto
                msg["From"] = formataddr((sender_nombre, sender_user))
                msg["To"] = l["email"]
                msg["Reply-To"] = sender_user
                # Cabecera anti-spam: ayuda a entregabilidad y reduce el riesgo de
                # que Gmail marque la cuenta como spammer.
                msg["List-Unsubscribe"] = f"<mailto:{sender_user}?subject=remover>"
                mid = make_msgid()
                msg["Message-ID"] = mid
                server.sendmail(sender_user, [l["email"]], msg.as_string())
                campana[l["email"]] = {
                    "nombre": l["nombre"], "nicho": l["nicho"], "ciudad": l.get("ciudad", ""),
                    "oferta": l.get("oferta", ""), "asunto": asunto,
                    "enviado_en": _dt.datetime.now().strftime("%Y-%m-%d %H:%M"), "estado": "enviado",
                    "telefono": l.get("telefono", ""), "msgid": mid,
                    "hilo": [{"rol": "yo", "texto": cuerpo, "ts": _dt.datetime.now().strftime("%Y-%m-%d %H:%M")}],
                }
                guardar_campana(campana)
                core_registro.registrar_contacto(l, "email")  # registro permanente
                enviados += 1
                ks.ok()
                log.info("  enviado -> %s (%s)", l["email"], l["nombre"])
                pausa_entre_emails()  # pausa humana gaussiana anti-spam
            except KillSwitch.ParadaSeguridad:
                raise
            except Exception as e:
                log.warning("  FALLO -> %s: %s", l["email"], e)
                try:
                    ks.fallo()
                except KillSwitch.ParadaSeguridad:
                    raise
    except KillSwitch.ParadaSeguridad as e:
        log.error("PARADA DE SEGURIDAD: %s", e)
    finally:
        if server:
            try:
                server.quit()
            except Exception:
                pass

    log.info("%s: %d", "[PRUEBA] Simulados" if dry else "Enviados",
             len(candidatos) if dry else enviados)
    if not dry:
        log.info("Las respuestas llegaran a tu Gmail. El auto-respondedor las gestionara.")


if __name__ == "__main__":
    main()
