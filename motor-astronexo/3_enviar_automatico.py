# -*- coding: utf-8 -*-
"""
PASO 3 - ORQUESTADOR DE WHATSAPP (humanizado, antibloqueo).

Envia los mensajes de WhatsApp a los leads del canal 'whatsapp', con:
  - limite diario (WHATSAPP_MAX_DIA), contando lo ya enviado hoy,
  - solo en horario comercial,
  - pausas LARGAS gaussianas entre cada envio (exito o fallo),
  - registro en campana.json para no repetir,
  - kill-switch si hay fallos seguidos (probable challenge de WhatsApp).

El EMAIL no se gestiona aqui: lo hace enviar_emails.py. Instagram esta FUERA de
scope; los leads que solo tengan IG se reportan como tarea manual.

Uso:  python 3_enviar_automatico.py
"""
import datetime as _dt
import json
import subprocess
import sys
from pathlib import Path

import config
import core_registro
from core_io import leer_json, escribir_json
from core_log import log
from core_throttle import en_horario_comercial

AQUI = Path(__file__).parent
LEADS_JSON = AQUI / "leads.json"
CAMPANA = AQUI / "campana.json"
REPORTE_MD = AQUI / "REPORTE_TRABAJADOR.md"
WHATSAPP_DIR = AQUI / "whatsapp_bot"
NODE_BATCH = WHATSAPP_DIR / "send_batch.js"
BATCH_PAYLOAD = WHATSAPP_DIR / "whatsapp_batch_payload.json"
SENTFILE = WHATSAPP_DIR / "whatsapp_enviados.json"


def cargar_leads():
    leads = leer_json(LEADS_JSON, None)
    if leads is None:
        log.info("No existe leads.json. Ejecuta el paso 2 primero.")
        return []
    return leads


def enviados_wpp_hoy(campana):
    hoy = _dt.date.today().strftime("%Y-%m-%d")
    return sum(1 for k, v in campana.items()
               if k != "_meta" and isinstance(v, dict)
               and v.get("canal") == "whatsapp"
               and v.get("enviado_en", "").startswith(hoy))


def normalizar_tel(telefono):
    return "".join(c for c in str(telefono or "") if c.isdigit())


def telefonos_en_campana(campana):
    usados = set()
    for k, v in campana.items():
        if k == "_meta" or not isinstance(v, dict):
            continue
        usados.add(normalizar_tel(k))
        usados.add(normalizar_tel(v.get("telefono", "")))
    # ANTI-REENVIO ROBUSTO: incluir tambien whatsapp_enviados.json, que Node
    # escribe INMEDIATAMENTE tras cada envio (aunque este Python se corte). Asi
    # nunca reenviamos a quien ya recibio el mensaje.
    sent = leer_json(SENTFILE, {}) or {}
    for num in sent:
        usados.add(normalizar_tel(num))
    return {u for u in usados if u}


def ejecutar_lote_node(leads):
    if not NODE_BATCH.exists():
        raise FileNotFoundError(f"Falta {NODE_BATCH}")

    payload = [
        {
            "index": i,
            "nombre": l.get("nombre", ""),
            "telefono": l.get("telefono", ""),
            "mensaje": l.get("mensaje", ""),
        }
        for i, l in enumerate(leads)
    ]
    escribir_json(BATCH_PAYLOAD, payload)

    pausa_min = "55000"
    pausa_max = "75000"
    if "--rapido" in sys.argv:
        # Solo para tandas manuales pequeñas. Sigue dejando separación entre envíos.
        pausa_min = "12000"
        pausa_max = "18000"

    cmd = [
        "node", str(NODE_BATCH),
        "--payload", str(BATCH_PAYLOAD),
        "--pause-min", pausa_min,
        "--pause-max", pausa_max,
    ]
    proc = subprocess.run(
        cmd,
        cwd=str(WHATSAPP_DIR),
        text=True,
        encoding="utf-8",
        errors="replace",
        capture_output=True,
    )

    for line in (proc.stdout or "").splitlines():
        log.info("[whatsapp-web] %s", line)
    for line in (proc.stderr or "").splitlines():
        log.warning("[whatsapp-web] %s", line)

    marker = "ASTRONEXO_WHATSAPP_RESULTS="
    for line in reversed((proc.stdout or "").splitlines()):
        if line.startswith(marker):
            return json.loads(line[len(marker):])

    raise RuntimeError(f"whatsapp-web.js no devolvio resultados. Exit code {proc.returncode}")


def cargar_sent():
    return leer_json(SENTFILE, {}) or {}


def guardar_sent(data):
    escribir_json(SENTFILE, data)


def guardar_reporte(reporte_fallos):
    if not reporte_fallos:
        return
    previo = ""
    if REPORTE_MD.exists():
        previo = REPORTE_MD.read_text(encoding="utf-8") + "\n\n"
    bloque = [f"## Accion manual requerida ({_dt.datetime.now().strftime('%H:%M:%S')})"]
    for f in reporte_fallos:
        bloque.append("---")
        bloque.append(f"### {f['nombre']} ({f.get('nicho','').upper()})")
        bloque.append(f"- Motivo: {f['motivo']}")
        bloque.append(f"- Recomendacion: {f.get('accion_recomendada') or 'Escribele manualmente.'}")
        bloque.append(f"- Datos: Tel {f.get('telefono','')} | Web {f.get('web','')} | IG {f.get('instagram','')}")
        bloque.append(f"- Mensaje para copiar:\n> {f.get('mensaje','')}\n")
    REPORTE_MD.write_text(previo + "\n".join(bloque), encoding="utf-8")
    log.info("[!] Fallos/manuales guardados en REPORTE_TRABAJADOR.md")


def main():
    force = "--force" in sys.argv
    ignore_cupo = force or "--ignore-cupo" in sys.argv

    leads = cargar_leads()
    if not leads:
        return

    if "--ignore-horario" not in sys.argv and not en_horario_comercial():
        log.info("Fuera de horario comercial. No envio WhatsApp ahora (vuelve entre 9-21h, lun-dom).")
        return

    campana = leer_json(CAMPANA, {}) or {}
    ya_hoy = enviados_wpp_hoy(campana)
    # Cupo diario restante, limitado ademas al tope POR TANDA (no todo de golpe).
    if ignore_cupo:
        cupo = len(leads)
    else:
        restante_dia = max(0, config.WHATSAPP_MAX_DIA - ya_hoy)
        cupo = min(restante_dia, config.WHATSAPP_MAX_POR_TANDA)
    if cupo == 0:
        log.info("Tope de WhatsApp de hoy alcanzado (%d/dia). No envio mas en esta tanda.",
                 config.WHATSAPP_MAX_DIA)
        return

    # Solo leads de canal whatsapp, con telefono, no contactados antes.
    usados = telefonos_en_campana(campana)
    objetivo = [l for l in leads
                if l.get("canal") == "whatsapp" and l.get("telefono")
                and (force or normalizar_tel(l["telefono"]) not in usados)]
    objetivo = objetivo[:cupo]

    log.info("Orquestador WhatsApp: %d envios (cupo restante hoy %d de %d).",
             len(objetivo), cupo, config.WHATSAPP_MAX_DIA)

    if not objetivo:
        log.info("No hay leads de WhatsApp pendientes para enviar.")
        return 0  # nada que enviar = exito (no reintentar)

    try:
        resultados = ejecutar_lote_node(objetivo)
    except Exception as e:
        log.warning("WhatsApp Web no conecto en este intento (%s).", e)
        return 1  # senal para que el .bat reintente
    sent = cargar_sent()
    fallos, exitos = [], 0
    hoy = _dt.date.today().isoformat()
    ahora = lambda: _dt.datetime.now().strftime("%Y-%m-%d %H:%M")

    for r in resultados:
        idx = r.get("index")
        if idx is None or idx >= len(objetivo):
            continue
        l = objetivo[idx]
        status = r.get("status")
        ok = status in ("sent", "sent_unconfirmed")
        if ok:
            exitos += 1
            sello = ahora()
            campana[l["telefono"]] = {
                "nombre": l.get("nombre", ""), "nicho": l.get("nicho", ""),
                "ciudad": l.get("ciudad", ""), "oferta": l.get("oferta", ""),
                "canal": "whatsapp", "telefono": l["telefono"],
                "enviado_en": sello,
                "estado": "enviado",
                "whatsapp_status": status,
                "whatsapp_ack": r.get("ack"),
                "whatsapp_message_id": r.get("messageId"),
                "hilo": [{"rol": "yo", "texto": l.get("mensaje", ""), "ts": sello}],
            }
            escribir_json(CAMPANA, campana)
            core_registro.registrar_contacto(l, "whatsapp")

            dig = r.get("digits") or normalizar_tel(l.get("telefono"))
            sent[dig] = {
                "nombre": l.get("nombre", ""),
                "dia": hoy,
                "oferta": l.get("oferta", ""),
                "nicho": l.get("nicho", ""),
                "ciudad": l.get("ciudad", ""),
                "estado": status,
                "ts": int(_dt.datetime.now().timestamp() * 1000),
            }
            guardar_sent(sent)
        else:
            motivo = {
                "invalid_number": "Numero invalido para WhatsApp.",
                "no_whatsapp": "El numero no esta registrado en WhatsApp.",
                "error": f"Error whatsapp-web.js: {r.get('error','')}",
            }.get(status, f"Fallo WhatsApp: {status}")
            fallos.append({**l, "motivo": motivo})

    guardar_reporte(fallos)
    log.info("==================================")
    log.info("Envios WhatsApp exitosos: %d", exitos)
    log.info("Fallos/manuales:          %d", len(fallos))
    log.info("==================================")
    # Exito si conecto y envio al menos uno; si conecto pero 0 enviados (todos
    # fallaron) tambien devolvemos 1 para que el reintento lo intente de nuevo.
    return 0 if exitos > 0 else 1


if __name__ == "__main__":
    import sys as _sys
    codigo = main()
    _sys.exit(codigo if isinstance(codigo, int) else 0)
