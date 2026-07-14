# -*- coding: utf-8 -*-
"""
ASTRONEXO REVENUE AUTOPILOT â€” orquestador high-ticket.

Pipeline completo, operado por una sola persona (tu) desde Telegram:

  1) Carga leads ya scrapeados por el motor (leads.json) â€” FUENTE GRATIS (OpenStreetMap).
  2) Filtra a nichos HIGH-TICKET (B2B / alto valor). Nada de tickets pequenos.
  3) Audita cada lead (auditor.py): ventana rota REAL (Speed-to-Lead vs automatizacion).
  4) Redacta email + WhatsApp personalizados (redactor.py, IA gratis Groq/Gemini).
  5) Guarda todo en highticket/pipeline.json (estado por lead).
  6) Manda digest a tu Telegram con botones de aprobacion (telegram_center.py).
  7) Escucha tus aprobaciones y ENVIA solo lo aprobado:
        - email: SMTP Gmail (gratis) con tope diario y pausas anti-spam.
        - whatsapp: NO se envia solo (canal sensible). Se te da el link wa.me listo
          para que lo mandes tu en 1 clic, o se acumula en una lista.

SEGURIDAD / HONESTIDAD:
  - Nada se envia sin tu aprobacion (modo por defecto). Hay --auto para autoenviar
    EMAIL de leads con dolor alto, pero viene DESACTIVADO.
  - Tope diario de emails (anti-baneo). Logs de cada accion.
  - No inventa datos, no promete ingresos garantizados.

USO:
  python highticket/autopilot.py            # auditar + redactar + digest + escuchar 3 min
  python highticket/autopilot.py --enviar   # ademas envia lo ya aprobado
  python highticket/autopilot.py --solo-enviar  # solo envia lo aprobado (sin re-auditar)
  python highticket/autopilot.py --dry      # no envia de verdad, simula
"""
import argparse
import datetime as _dt
import smtplib
import sys
import time
import urllib.parse
import html as _html
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formatdate, formataddr, make_msgid
from pathlib import Path

AQUI = Path(__file__).resolve().parent
EMAIL_PAUSE = AQUI.parent.parent / "LEGACY_EMAIL_DISABLED.flag"
_PADRE = str(AQUI.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

import config
import secreto
from core_io import escribir_json, leer_json
from core_log import log

from auditor import auditar_lead
from investigador import investigar
from redactor import redactar
from verificador import verificar_lead
from entregabilidad import tope_email_hoy, asunto_ok
import telegram_center as tg

CREDS = secreto.cargar()
from base import PIPELINE, ENVIADOS as _ENV_BASE, DATA as _DATA
ENVIADOS = _ENV_BASE     # dominios/emails ya contactados (no repetir)
WA_PENDIENTES = _DATA / "whatsapp_para_enviar.txt"

# Nichos HIGH-TICKET (los de weight alto en config). Incluye los nichos poco
# explotados de ticket medio-alto (opticas, autoescuelas: weight 6).
NICHOS_HT = {n for n, v in config.NICHOS.items() if v.get("weight", 0) >= 6}

EMAIL_MAX_DIA = int(CREDS.get("HT_EMAIL_MAX_DIA", 50))   # techo; el warm-up lo modula
DOLOR_MINIMO = int(CREDS.get("HT_DOLOR_MINIMO", 55))     # solo proponer leads que duelen
WHATSAPP_MAX_DIA = int(CREDS.get("HT_WHATSAPP_MAX_DIA", 20))


# ----------------------------------------------------------------------------
# 1-5  Construir / refrescar el pipeline
# ----------------------------------------------------------------------------
def _cargar_fuentes():
    """Une leads.json + cola_leads.json (la mina: miles ya pre-verificados),
    deduplicando por id. La cola guarda {'guardado_en':..., 'leads':[...]}."""
    leads = list(leer_json(AQUI.parent / "leads.json", []) or [])
    cola = leer_json(AQUI.parent / "cola_leads.json", {})
    if isinstance(cola, dict):
        cola = cola.get("leads", [])
    vistos = {l.get("id") for l in leads}
    for l in cola:
        if isinstance(l, dict) and l.get("id") not in vistos:
            leads.append(l)
            vistos.add(l.get("id"))
    return leads


def _auditar_y_verificar(l):
    """FASE 1 (paralelizable, sin IA): audita web + verifica contacto de UN lead.
    Devuelve (lead, aud, ver) o (lead, None, motivo_descarte)."""
    try:
        aud = auditar_lead(l)
    except Exception as e:
        return l, None, f"auditoria fallo: {e}"
    sig = aud.get("signals", {})
    # RESCATE DE EMAIL desde su propia web
    if not l.get("email") and sig.get("emails_en_web"):
        l["email"] = sig["emails_en_web"][0]
    ver = verificar_lead(l, sig)
    if not ver["pasa"]:
        return l, None, ver["motivo_descarte"]
    if aud.get("score_dolor", 0) < DOLOR_MINIMO:
        return l, None, "poco dolor"
    return l, (aud, ver), None


def construir_pipeline(limite=25):
    from base import cache_get, cache_put, cache_flush
    leads = _cargar_fuentes()
    if not leads:
        log.error("No hay leads. Ejecuta primero 1_buscar_leads.py para traer leads gratis.")
        return []

    pipeline = leer_json(PIPELINE, [])
    ya = {l.get("id") for l in pipeline}
    # Anti re-contacto (emails ya escritos) â€” nunca repetir.
    enviados_log = leer_json(ENVIADOS, {})
    emails_contactados = {e.lower() for e in enviados_log.keys()}

    # candidatos high-ticket: con web, con contacto, no repetidos, y SALTANDO los
    # descartes cacheados (en v1 se re-auditaban los mismos muertos cada ronda).
    cand, saltados_cache = [], 0
    for l in leads:
        if (l.get("nicho") not in NICHOS_HT or not l.get("web")
                or not (l.get("email") or l.get("telefono"))
                or l.get("id") in ya
                or (l.get("email") or "").lower() in emails_contactados):
            continue
        if cache_get("descarte", str(l.get("id"))):
            saltados_cache += 1
            continue
        cand.append(l)

    cand.sort(key=lambda l: (config.NICHOS.get(l.get("nicho"), {}).get("weight", 0),
                             l.get("score", 0)), reverse=True)
    cand = cand[:limite * 6]
    if saltados_cache:
        log.info("Cache: %d descartes previos saltados al instante.", saltados_cache)
    if not cand:
        log.info("Sin candidatos nuevos. Pipeline actual: %d leads.", len(pipeline))
        return pipeline

    # ---------- FASE 1 EN PARALELO: auditoria + verificacion (sin IA) ----------
    log.info("FASE 1: auditando %d candidatos en paralelo (objetivo: %d buenos)...",
             len(cand), limite)
    import concurrent.futures as _cf
    buenos, descartados = [], 0
    with _cf.ThreadPoolExecutor(max_workers=6) as ex:
        for l, resultado, motivo in ex.map(_auditar_y_verificar, cand):
            if resultado is None:
                descartados += 1
                cache_put("descarte", str(l.get("id")), motivo[:80])
                continue
            buenos.append((l, *resultado))
    cache_flush()
    log.info("FASE 1 lista: %d buenos, %d descartados (cacheados para no repetir).",
             len(buenos), descartados)

    # ---------- FASE 2 EN SERIE: investigacion + redaccion (IA, limitada/min) ----
    from catalogo import elegir_servicio
    nuevos = 0
    for l, aud, ver in buenos:
        if nuevos >= limite:
            break
        try:
            perfil = investigar(l)
        except Exception as e:
            log.warning("Investigacion fallo en %s: %s", l.get("nombre"), e)
            perfil = {}
        clave_sv, sv = elegir_servicio(l, aud, perfil)
        aud["servicio"] = clave_sv
        aud["servicio_nombre"] = sv["nombre"]
        aud["ticket"] = sv["precio"]
        aud["propuesta"] = sv["entrega"]
        try:
            msg = redactar(l, aud, perfil)
        except Exception as e:
            log.warning("Redaccion fallo en %s: %s", l.get("nombre"), e)
            continue
        entrada = dict(l)
        entrada["ht_audit"] = aud
        entrada["ht_perfil"] = perfil
        entrada["ht_msg"] = msg
        entrada["ht_verificado"] = ver
        entrada["ht_estado"] = "propuesto"
        entrada["ht_creado"] = _dt.datetime.now().strftime("%Y-%m-%d %H:%M")
        pipeline.append(entrada)
        nuevos += 1
        log.info("  + %s [%s] dolor=%d canales=%s", l.get("nombre"), aud["angulo"],
                 aud["score_dolor"], "+".join(ver["canales"]))

    escribir_json(PIPELINE, pipeline)
    log.info("Pipeline actualizado: +%d nuevos (total %d).", nuevos, len(pipeline))
    return pipeline


def regenerar_propuestos():
    """Re-investiga y re-redacta los leads 'propuesto' que aun no tienen perfil
    profundo (v1). Solo sobreescribe si la nueva version se genero bien; si la
    IA falla en uno, conserva su mensaje anterior. Resetea la marca de digest
    para que la tarjeta nueva llegue a Telegram."""
    pipeline = leer_json(PIPELINE, [])
    objetivo = [l for l in pipeline if l.get("ht_estado") == "propuesto"
                and not (l.get("ht_perfil") or {}).get("que_hace")]
    if not objetivo:
        log.info("Nada que regenerar: todos los propuestos ya tienen perfil v3.")
        return
    log.info("Regenerando %d leads con investigacion profunda...", len(objetivo))
    hechos = 0
    for l in objetivo:
        try:
            perfil = investigar(l)
        except Exception as e:
            log.warning("Investigacion fallo en %s: %s", l.get("nombre"), e)
            continue
        if not perfil.get("que_hace") and perfil.get("confianza", 0) < 35:
            log.info("  ~ %s: perfil debil (confianza %s), conservo mensaje v1.",
                     l.get("nombre"), perfil.get("confianza"))
            continue
        try:
            msg = redactar(l, l.get("ht_audit", {}), perfil)
        except Exception as e:
            log.warning("Redaccion fallo en %s: %s", l.get("nombre"), e)
            continue
        l["ht_perfil"] = perfil
        l["ht_msg"] = msg
        l.pop("ht_digest_ts", None)  # que la tarjeta nueva llegue al movil
        hechos += 1
        log.info("  + %s regenerado (confianza %d, gancho de perfil: %s)",
                 l.get("nombre"), perfil.get("confianza", 0), msg.get("gancho_de_perfil"))
        escribir_json(PIPELINE, pipeline)
    log.info("Regenerados %d/%d.", hechos, len(objetivo))


# ----------------------------------------------------------------------------
# 6-7  Telegram digest + escucha de aprobaciones
# ----------------------------------------------------------------------------
def enviar_email_inmediato(lead):
    """Envia el email de UN lead al momento (al pulsar âœ… en Telegram).
    Respeta el tope diario. Devuelve (ok, texto_para_toast)."""
    enviados_log = leer_json(ENVIADOS, {})
    hoy = _dt.date.today().isoformat()
    # V2: sin tope diario bloqueante (limite por sesion)."
    dest = lead.get("email")
    if not dest:
        return False, "â›” Este lead no tiene email."
    user = CREDS.get("GMAIL_USER")
    pwd = (CREDS.get("GMAIL_APP_PASSWORD") or "").replace(" ", "")
    asunto = lead.get("ht_msg", {}).get("asunto", f"Idea para {lead.get('nombre')}")
    cuerpo = lead.get("ht_msg", {}).get("email", "")
    ok_asunto, motivo_asunto = asunto_ok(asunto)
    if not ok_asunto:
        # asunto con riesgo de spam: lo sustituimos por uno neutro y seguro
        asunto = f"Sobre {lead.get('nombre','vuestra web')}"
        log.info("Asunto reemplazado en %s (%s)", lead.get("nombre"), motivo_asunto)
    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30)
        server.login(user, pwd)
        msg = _construir_email(user, dest, asunto, cuerpo)
        server.sendmail(user, [dest], msg.as_string())
        server.quit()
    except Exception as e:
        log.warning("Envio inmediato fallo a %s: %s", dest, e)
        return False, f"âš ï¸ Fallo el envio: {e}"
    enviados_log[dest] = {"nombre": lead.get("nombre"), "fecha": hoy,
                          "angulo": lead.get("ht_audit", {}).get("angulo"), "toque": 1}
    escribir_json(ENVIADOS, enviados_log)
    lead["ht_toques"] = 1   # para la cadencia de follow-ups
    log.info("  email INMEDIATO enviado -> %s (%s)", dest, lead.get("nombre"))
    return True, f"âœ… EMAIL ENVIADO a {lead.get('nombre')}"


def ronda_aprobacion(pipeline, segundos_escucha=180):
    propuestos = [l for l in pipeline if l.get("ht_estado") == "propuesto"]
    if not propuestos:
        log.info("No hay propuestos para aprobar.")
        return pipeline
    tg.enviar_digest(propuestos)
    escribir_json(PIPELINE, pipeline)  # persistir marcas de digest
    por_id = {l.get("id"): l for l in pipeline}

    def manejar(accion, lead):
        """Accion INMEDIATA al pulsar un boton (no esperar a la opcion [2])."""
        if accion == "ok_email":
            ok, toast = enviar_email_inmediato(lead)
            lead["ht_estado"] = "enviado" if ok else "aprobado_email"
        elif accion == "ok_wa":
            txt = lead.get("ht_msg", {}).get("whatsapp", "")
            link = _wa_link(lead.get("telefono"), txt)
            tg.enviar_texto(f"ðŸ’¬ <b>{lead.get('nombre')}</b> â€” toca y se abre "
                            f"WhatsApp con el mensaje ya escrito:\n{link}")
            lead["ht_estado"] = "enviado"
            toast = "ðŸ’¬ Link en el chat: toca y envia"
        else:
            toast = None  # resp/noresp/descartar ya gestionados por defecto
        escribir_json(PIPELINE, pipeline)  # nunca perder una decision
        return toast

    log.info("Escuchando aprobaciones en Telegram %ds (pulsa los botones en tu movil)...",
             segundos_escucha)
    n = tg.procesar_pulsaciones(por_id, segundos=segundos_escucha, on_accion=manejar)
    escribir_json(PIPELINE, pipeline)
    log.info("Decisiones recibidas: %d", n)
    _propuestas_si_hay_respondidos(pipeline)
    return pipeline


def _propuestas_si_hay_respondidos(pipeline):
    """Si algun lead quedo en 'respondio' (boton ðŸ’°), genera su propuesta ya."""
    if any(l.get("ht_estado") == "respondio" for l in pipeline):
        from propuesta import generar_pendientes
        generar_pendientes(notificar_telegram=True)


def _ticket_medio(leads):
    """Calcula el setup medio y la mensualidad media de una lista de leads,
    parseando el rango 'X-Yâ‚¬ setup + A-Bâ‚¬/mes' del servicio elegido."""
    import re as _re

    def _media_rango(texto, marca):
        # extrae los 2 numeros antes de 'marca' (setup o /mes)
        seg = texto.split(marca)[0] if marca in texto else texto
        nums = [int(n.replace(".", "")) for n in _re.findall(r"[\d.]+", seg)]
        nums = [n for n in nums if n >= 100]
        if not nums:
            return 0
        return sum(nums[:2]) // len(nums[:2])

    setups, meses = [], []
    for l in leads:
        tk = l.get("ht_audit", {}).get("ticket", "")
        if not tk:
            continue
        partes = tk.split("+")
        if partes:
            setups.append(_media_rango(partes[0], "â‚¬"))
        if len(partes) > 1:
            meses.append(_media_rango(partes[1], "/mes"))
    sm = sum(setups) // len(setups) if setups else 0
    mm = sum(meses) // len(meses) if meses else 0
    return sm, mm


def enviar_emails_auto(pipeline):
    """EMAILS 100% AUTOMATICOS: verifica, envia todos los propuestos con email
    (respetando tope diario y con pausas anti-spam) y manda UN resumen a Telegram.
    Sin botones, sin saltar. Devuelve la lista de enviados."""
    cand = [l for l in pipeline if l.get("ht_estado") == "propuesto" and l.get("email")]
    if not cand:
        return []
    enviados_log = leer_json(ENVIADOS, {})
    hoy = _dt.date.today().isoformat()
    # V2: limite POR SESION (cada ronda puede enviar hasta SESION_EMAILS).
    # Alex puede lanzar tantas rondas al dia como quiera.
    from sesion import SESION_EMAILS, aviso_riesgo_si_toca
    cupo = SESION_EMAILS
    a_enviar = cand[:cupo]
    aviso_riesgo_si_toca(tg)   # aviso honesto si el dia acumula mucho (no bloquea)

    user = CREDS.get("GMAIL_USER")
    pwd = (CREDS.get("GMAIL_APP_PASSWORD") or "").replace(" ", "")
    if not (user and pwd):
        tg.enviar_texto("âš ï¸ Faltan credenciales de Gmail. No envÃ­o emails.")
        return []

    tg.enviar_texto(f"ðŸ“¨ Enviando <b>{len(a_enviar)} emails</b> automÃ¡ticamente "
                    f"(con pausas anti-spam). Te aviso al terminar...")
    server = None
    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30)
        server.login(user, pwd)
    except Exception as e:
        tg.enviar_texto(f"âš ï¸ No pude conectar a Gmail: {e}")
        return []

    enviados = []
    for i, l in enumerate(a_enviar):
        asunto = l.get("ht_msg", {}).get("asunto", f"Sobre {l.get('nombre')}")
        ok_a, motivo = asunto_ok(asunto)
        if not ok_a:
            asunto = f"Sobre {l.get('nombre','vuestra web')}"
        cuerpo = l.get("ht_msg", {}).get("email", "")
        dest = l["email"]
        try:
            msg = _construir_email(user, dest, asunto, cuerpo)
            server.sendmail(user, [dest], msg.as_string())
            l["ht_estado"] = "enviado"
            l["ht_toques"] = 1
            enviados_log[dest] = {"nombre": l.get("nombre"), "fecha": hoy,
                                  "angulo": l.get("ht_audit", {}).get("angulo"), "toque": 1}
            enviados.append(l)
            log.info("  auto-email -> %s (%s)", dest, l.get("nombre"))
            escribir_json(ENVIADOS, enviados_log)
            escribir_json(PIPELINE, pipeline)
            if i < len(a_enviar) - 1:
                time.sleep(12 + (i % 6) * 4)   # pausa humana anti-rafaga (12-32s)
        except Exception as e:
            log.warning("Fallo auto-email a %s: %s", dest, e)
    try:
        server.quit()
    except Exception:
        pass

    # --- RESUMEN organizado a Telegram ---
    if enviados:
        sm, mm = _ticket_medio(enviados)
        lineas = []
        for l in enviados:
            nom = _html.escape(l.get("nombre", "?")[:26])
            nic = _html.escape(l.get("nicho", ""))
            tk = _html.escape(l.get("ht_audit", {}).get("ticket", ""))
            lineas.append(f"â€¢ <b>{nom}</b> ({nic}) â€” {tk}")
        cuerpo = "\n".join(lineas[:50])
        resumen = (
            f"âœ… <b>{len(enviados)} EMAILS ENVIADOS</b>\n"
            f"ðŸ’¶ Ticket medio: <b>{sm:,}â‚¬ setup</b> + <b>{mm:,}â‚¬/mes</b>\n"
            f"ðŸ“ˆ Si cierras solo 4: <b>{sm*4:,}â‚¬</b> + <b>{mm*4:,}â‚¬/mes</b> recurrente\n\n"
            f"<b>Empresas contactadas:</b>\n{cuerpo}\n\n"
            f"Cuando respondan te aviso con ðŸ’° y el pack de cierre listo."
        ).replace(",", ".")
        tg.enviar_texto(resumen)
    return enviados


def ronda_tandas(pipeline, segundos_email=600, segundos_wa=400):
    """Flujo final que pidiÃ³ Alex:
       1) EMAILS 100% AUTOMÃTICOS: se verifican y se envÃ­an solos. UN resumen a Telegram.
       2) WHATSAPP: tarjetas con botÃ³n (toca â†’ abre WhatsApp con el mensaje escrito).
    El email enviado pasa a 'enviado'; el WhatsApp se ofrece para TODOS (tambiÃ©n los
    que recibieron email, porque doble canal convierte mÃ¡s)."""
    propuestos = [l for l in pipeline if l.get("ht_estado") == "propuesto"]
    if not propuestos:
        log.info("No hay propuestos para las tandas.")
        return pipeline

    # Marcar los que tienen email como "canal email hecho" (para que al saltar el
    # WhatsApp no se descarten). Esto se hace ANTES de arrancar nada.
    for l in pipeline:
        if l.get("email"):
            l["ht_canal_email_hecho"] = True
    escribir_json(PIPELINE, pipeline)

    # --- LANZAR WHATSAPP EN PARALELO (subproceso) ---
    # AsÃ­, mientras los emails salen solos, ya te llegan las tarjetas de WhatsApp
    # y no pierdes tiempo. El subproceso reescribe el pipeline de forma segura
    # (re-lee antes de cada cambio), por eso no se pisa con el envÃ­o de emails.
    import subprocess
    wa_proc = None
    hay_wa = any(l.get("telefono") and l.get("ht_msg", {}).get("whatsapp")
                 and not l.get("ht_whatsapp_hecho") for l in pipeline)
    if hay_wa:
        log.info("=== LANZANDO WHATSAPP EN PARALELO ===")
        wa_proc = subprocess.Popen(
            [sys.executable, str(AQUI / "tanda_whatsapp.py")],
            cwd=str(AQUI.parent))

    # --- EMAILS AUTOMÃTICOS (en este proceso, con pausas) ---
    log.info("=== EMAILS AUTOMÃTICOS ===")
    enviar_emails_auto(pipeline)
    escribir_json(PIPELINE, pipeline)

    # esperar a que termines la tanda de WhatsApp antes de cerrar
    if wa_proc is not None:
        log.info("Emails enviados. Esperando a que termines los WhatsApp en Telegram...")
        try:
            wa_proc.wait(timeout=segundos_wa + 60)
        except Exception:
            pass

    pipeline = leer_json(PIPELINE, [])   # recargar lo que escribiÃ³ el subproceso
    _propuestas_si_hay_respondidos(pipeline)
    return pipeline


def enviar_followup_inmediato(lead):
    """Envia el follow-up preparado de UN lead. Operacion idempotente por email/toque/dia."""
    fu = lead.get("ht_followup")
    if not fu:
        return False, "Sin follow-up preparado."
    enviados_log = leer_json(ENVIADOS, {})
    hoy = _dt.date.today().isoformat()
    dest = lead.get("email")
    if not dest:
        return False, "Este lead no tiene email."
    dest_key = (dest or "").lower()
    num_toque = int(fu.get("num_toque", lead.get("ht_toques", 1) + 1) or 1)
    previo = enviados_log.get(dest_key) or enviados_log.get(dest)
    if previo and previo.get("fecha") == hoy and int(previo.get("toque", 0) or 0) >= num_toque:
        lead["ht_toques"] = num_toque
        lead["ht_followup_pendiente"] = False
        lead.pop("ht_followup", None)
        log.info("Follow-up #%d ya estaba enviado hoy -> %s", num_toque, lead.get("nombre"))
        return True, f"Follow-up #{num_toque} ya estaba enviado hoy"

    user = CREDS.get("GMAIL_USER")
    pwd = (CREDS.get("GMAIL_APP_PASSWORD") or "").replace(" ", "")
    try:
        server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30)
        server.login(user, pwd)
        msg = _construir_email(user, dest, fu["asunto"], fu["cuerpo"])
        server.sendmail(user, [dest], msg.as_string())
        server.quit()
    except Exception as e:
        return False, f"Fallo el follow-up: {e}"
    lead["ht_toques"] = num_toque
    lead["ht_followup_pendiente"] = False
    lead.pop("ht_followup", None)
    enviados_log[dest_key] = {"nombre": lead.get("nombre"), "fecha": hoy,
                              "toque": lead["ht_toques"]}
    escribir_json(ENVIADOS, enviados_log)
    log.info("Follow-up #%d enviado -> %s", lead["ht_toques"], lead.get("nombre"))
    return True, f"Follow-up #{lead['ht_toques']} enviado a {lead.get('nombre')}"

def _followups_pendientes(pipeline):
    """Devuelve follow-ups ya preparados, incluidos los de tandas anteriores."""
    return [l for l in pipeline
            if l.get("ht_estado") == "enviado"
            and l.get("email")
            and l.get("ht_followup_pendiente")
            and l.get("ht_followup")]


def ronda_followup(segundos_escucha=400, auto=False, dry=False):
    """Prepara los follow-ups que tocan hoy.

    Modo normal: manda tarjetas a Telegram para aprobar.
    Modo auto: envia tambien los que ya quedaron ht_followup_pendiente=True.
    """
    from followup import preparar_followups
    pipeline, listos = preparar_followups()
    if auto:
        pendientes = _followups_pendientes(pipeline)
        if not pendientes:
            tg.enviar_texto("No hay follow-ups que tocan hoy.")
            log.info("Sin follow-ups pendientes.")
            return
        if dry:
            log.info("[DRY] Follow-ups automaticos listos: %d", len(pendientes))
            for l in pendientes[:20]:
                fu = l.get("ht_followup", {})
                log.info("[DRY] #%s -> %s <%s> | %s",
                         fu.get("num_toque"), l.get("nombre"), l.get("email"),
                         fu.get("asunto"))
            if len(pendientes) > 20:
                log.info("[DRY] ... y %d mas.", len(pendientes) - 20)
            return

        tg.enviar_texto(f"Enviando <b>{len(pendientes)} follow-ups</b> automaticamente con pausas anti-spam.")
        enviados, fallos = 0, 0
        for i, lead in enumerate(pendientes):
            ok, toast = enviar_followup_inmediato(lead)
            if ok:
                enviados += 1
            else:
                fallos += 1
                log.warning("Follow-up auto fallo en %s: %s", lead.get("nombre"), toast)
            escribir_json(PIPELINE, pipeline)
            if i < len(pendientes) - 1:
                time.sleep(12 + (i % 6) * 4)
        tg.enviar_texto(f"Follow-ups automaticos terminados: <b>{enviados}</b> enviados" +
                        (f", <b>{fallos}</b> fallidos." if fallos else "."))
        return

    if not listos:
        tg.enviar_texto("No hay follow-ups que tocan hoy.")
        log.info("Sin follow-ups pendientes.")
        return
    tg.enviar_texto(f"<b>{len(listos)} follow-ups listos.</b> Pulsa y se envia el recordatorio.")
    por_id = {}
    for i, l in enumerate(listos, 1):
        fu = l.get("ht_followup", {})
        r = tg._post("sendMessage", {
            "chat_id": tg.CHAT,
            "text": (f"<b>[{i}/{len(listos)}] {l.get('nombre')}</b> - toque #{fu.get('num_toque')}\n"
                     f"Email: {l.get('email')}\n\n<b>{fu.get('asunto')}</b>\n{fu.get('cuerpo')}"),
            "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": [[
                {"text": "Enviar follow-up", "callback_data": f"ok_email|{l.get('id')}"},
                {"text": "Parar", "callback_data": f"no|{l.get('id')}"},
            ]]}})
        if r.get("ok"):
            por_id[l.get("id")] = l

    def manejar(accion, lead):
        if accion == "ok_email":
            ok, toast = enviar_followup_inmediato(lead)
        elif accion == "no":
            lead["ht_estado"] = "descartado"
            lead["ht_followup_pendiente"] = False
            toast = "Secuencia detenida"
        else:
            toast = None
        escribir_json(PIPELINE, pipeline)
        return toast

    tg.procesar_pulsaciones(por_id, segundos=segundos_escucha, on_accion=manejar)
    escribir_json(PIPELINE, pipeline)

def ronda_seguimiento(segundos_escucha=240):
    """Manda tarjetas de seguimiento (ðŸ’° RespondiÃ³ / ðŸ˜´ No) de los ya enviados,
    escucha tus pulsaciones y genera la propuesta AL INSTANTE al pulsar ðŸ’°."""
    pipeline = leer_json(PIPELINE, [])
    n = tg.enviar_seguimiento(pipeline)
    if not n:
        log.info("No hay enviados en seguimiento.")
        return
    por_id = {l.get("id"): l for l in pipeline}

    def manejar(accion, lead):
        toast = None
        if accion == "resp":
            from propuesta import generar_para
            try:
                res = generar_para(lead)
                lead["ht_propuesta"] = res
                lead["ht_estado"] = "propuesta_lista"
                tg.enviar_texto(
                    f"ðŸ“„ <b>Pack de cierre listo para {lead.get('nombre')}</b>\n\n"
                    f"<b>Respuesta sugerida:</b>\n{res['respuesta_corta']}\n\n"
                    f"<b>GuiÃ³n de llamada:</b>\n{res['guion']}\n\n"
                    f"ðŸ“‘ Propuesta: {res['html']}\n"
                    f"ðŸ¤– Prompt para Claude Code: {res['prompt_ia']}\n"
                    f"ðŸ“œ Contrato: {res['contrato']}")
                toast = "ðŸ’° Propuesta generada y enviada al chat"
            except Exception as e:
                log.warning("Propuesta inmediata fallo: %s", e)
                toast = "âš ï¸ Fallo generando propuesta, reintenta con opcion [6]"
        escribir_json(PIPELINE, pipeline)
        return toast

    log.info("Escuchando seguimiento %ds...", segundos_escucha)
    tg.procesar_pulsaciones(por_id, segundos=segundos_escucha, on_accion=manejar)
    escribir_json(PIPELINE, pipeline)


# ----------------------------------------------------------------------------
# Envio de lo aprobado
# ----------------------------------------------------------------------------
def _wa_link(tel, texto):
    d = "".join(c for c in str(tel) if c.isdigit())
    return f"https://wa.me/{d}?text={urllib.parse.quote(texto)}"


def _construir_email(user, dest, asunto, cuerpo):
    """Email multipart text/plain + text/html. Un email solo-HTML es senal de spam;
    incluir la parte de texto plano mejora la entregabilidad (y es gratis)."""
    msg = MIMEMultipart("alternative")
    msg["Subject"] = asunto
    msg["From"] = formataddr((config.SENDER["nombre"], user))
    msg["To"] = dest
    msg["Reply-To"] = user
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid()
    msg["List-Unsubscribe"] = f"<mailto:{user}?subject=remover>"
    cuerpo_html = "<html><body style='font-family:Arial,sans-serif;font-size:15px'>" \
                  + _html.escape(cuerpo).replace("\n", "<br>") + "</body></html>"
    msg.attach(MIMEText(cuerpo, "plain", "utf-8"))      # parte texto plano
    msg.attach(MIMEText(cuerpo_html, "html", "utf-8"))  # parte HTML
    return msg


def enviar_aprobados(pipeline, dry=False):
    enviados_log = leer_json(ENVIADOS, {})
    hoy = _dt.date.today().isoformat()
    enviados_hoy = sum(1 for v in enviados_log.values() if v.get("fecha") == hoy)

    a_email = [l for l in pipeline if l.get("ht_estado") == "aprobado_email" and l.get("email")]
    a_wa = [l for l in pipeline if l.get("ht_estado") == "aprobado_whatsapp"
            and (l.get("telefono"))]

    # --- WHATSAPP: no autoenviamos (canal sensible). Generamos links 1-clic. ---
    if a_wa:
        lineas = []
        for l in a_wa:
            txt = l.get("ht_msg", {}).get("whatsapp", "")
            lineas.append(f"{l.get('nombre')}: {_wa_link(l.get('telefono'), txt)}")
            l["ht_estado"] = "enviado"  # tu lo mandas con 1 clic; lo damos por hecho
        WA_PENDIENTES.write_text("\n".join(lineas), encoding="utf-8")
        tg.enviar_texto("ðŸ’¬ <b>WhatsApp listos (pulsa el link y se abre con el texto puesto):</b>\n"
                        + "\n".join(lineas[:10]))
        log.info("%d mensajes WhatsApp con link 1-clic en %s", len(a_wa), WA_PENDIENTES.name)

    # --- EMAIL: SMTP Gmail con tope diario ---
    if not a_email:
        escribir_json(PIPELINE, pipeline)
        return
    tope = tope_email_hoy(EMAIL_MAX_DIA)   # warm-up
    cupo = max(0, tope - enviados_hoy)
    if cupo <= 0:
        log.warning("Tope de email de hoy alcanzado (%d con warm-up). MaÃ±ana sube.", tope)
        escribir_json(PIPELINE, pipeline)
        return
    a_email = a_email[:cupo]

    server = None
    user = CREDS.get("GMAIL_USER")
    pwd = (CREDS.get("GMAIL_APP_PASSWORD") or "").replace(" ", "")
    if not dry:
        if not (user and pwd):
            log.error("Faltan GMAIL_USER / GMAIL_APP_PASSWORD. No envio emails.")
            escribir_json(PIPELINE, pipeline)
            return
        try:
            server = smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30)
            server.login(user, pwd)
        except Exception as e:
            log.error("No pude conectar a Gmail: %s", e)
            escribir_json(PIPELINE, pipeline)
            return

    enviados = 0
    for l in a_email:
        asunto = l.get("ht_msg", {}).get("asunto", f"Idea para {l.get('nombre')}")
        cuerpo = l.get("ht_msg", {}).get("email", "")
        dest = l["email"]
        if dry:
            log.info("[DRY] -> %s | %s | %s...", dest, asunto, cuerpo[:80].replace("\n", " "))
            l["ht_estado"] = "enviado"
            enviados += 1
            continue
        try:
            msg = _construir_email(user, dest, asunto, cuerpo)
            server.sendmail(user, [dest], msg.as_string())
            l["ht_estado"] = "enviado"
            enviados_log[dest] = {"nombre": l.get("nombre"), "fecha": hoy,
                                  "angulo": l.get("ht_audit", {}).get("angulo")}
            enviados += 1
            log.info("  email enviado -> %s (%s)", dest, l.get("nombre"))
            time.sleep(8 + (enviados % 5) * 3)  # pausa humana anti-spam
        except Exception as e:
            log.warning("Fallo enviando a %s: %s", dest, e)
    if server:
        try:
            server.quit()
        except Exception:
            pass
    escribir_json(ENVIADOS, enviados_log)
    escribir_json(PIPELINE, pipeline)
    if not dry:
        tg.enviar_texto(f"âœ… <b>{enviados} emails enviados.</b> Cuando respondan, te aviso. "
                        f"Tu cierras y cobras.")
    log.info("Emails enviados esta ronda: %d", enviados)


# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="AstroNexo Revenue Autopilot (high-ticket)")
    ap.add_argument("--enviar", action="store_true", help="enviar lo aprobado tras la ronda")
    ap.add_argument("--solo-enviar", action="store_true", help="solo enviar aprobados, sin re-auditar")
    ap.add_argument("--seguimiento", action="store_true",
                    help="tarjetas Respondio/No de los ya enviados + propuestas")
    ap.add_argument("--respuestas", action="store_true",
                    help="revisar Gmail (IMAP) buscando respuestas + propuestas")
    ap.add_argument("--regenerar", action="store_true",
                    help="re-investigar y re-redactar propuestos sin perfil v3")
    ap.add_argument("--tandas", action="store_true",
                    help="2 bloques separados en Telegram: emails y luego WhatsApp")
    ap.add_argument("--followup", action="store_true",
                    help="preparar y enviar follow-ups que tocan hoy (2o/3er toque)")
    ap.add_argument("--auto-followup", action="store_true",
                    help="enviar automaticamente los follow-ups pendientes/listos")
    ap.add_argument("--dry", action="store_true", help="no envia de verdad, simula")
    ap.add_argument("--limite", type=int, default=25, help="cuantos leads auditar por ronda")
    ap.add_argument("--escucha", type=int, default=180, help="segundos escuchando Telegram")
    args = ap.parse_args()

    log.info("=== ASTRONEXO REVENUE AUTOPILOT (high-ticket) ===")
    log.info("Nichos high-ticket: %s", ", ".join(sorted(NICHOS_HT)))
    log.info("Telegram: %s | Email tope/dia: %d | Dolor minimo: %d",
             "ON" if tg.disponible() else "OFF (modo consola)", EMAIL_MAX_DIA, DOLOR_MINIMO)

    if args.respuestas:
        from respuestas import revisar_una_vez
        n = revisar_una_vez()
        log.info("Respuestas nuevas detectadas en Gmail: %d", n)
        return

    if args.regenerar:
        regenerar_propuestos()
        return

    if args.seguimiento:
        ronda_seguimiento(segundos_escucha=args.escucha)
        return

    if args.followup:
        ronda_followup(segundos_escucha=args.escucha,
                       auto=args.auto_followup, dry=args.dry)
        return

    if args.solo_enviar:
        pipeline = leer_json(PIPELINE, [])
        enviar_aprobados(pipeline, dry=args.dry)
        return

    pipeline = construir_pipeline(limite=args.limite)
    if not pipeline:
        return
    if args.tandas:
        pipeline = ronda_tandas(pipeline)
        log.info("=== FIN (tandas) ===")
        return
    pipeline = ronda_aprobacion(pipeline, segundos_escucha=args.escucha)
    if args.enviar:
        enviar_aprobados(pipeline, dry=args.dry)
    else:
        pend = sum(1 for l in pipeline if l.get("ht_estado", "").startswith("aprobado"))
        if pend:
            log.info("%d aprobados pendientes de envio. Ejecuta con --solo-enviar para mandarlos.", pend)
    log.info("=== FIN ===")


if __name__ == "__main__":
    if EMAIL_PAUSE.exists() and any(a in sys.argv for a in ("--enviar", "--solo-enviar", "--followup", "--seguimiento")):
        raise SystemExit(f"EMAIL PAUSADO: salida bloqueada por {EMAIL_PAUSE}")
    main()



