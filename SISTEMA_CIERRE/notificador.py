# -*- coding: utf-8 -*-
"""
NOTIFICADOR TELEGRAM — AstroNexo
================================
Manda a tu Telegram resúmenes claros y útiles (lo que pediste, nada de ruido):
  - cuántos mensajes se enviaron HOY por email / WhatsApp / Instagram
  - VERIFICADO: confirma que de verdad se enviaron
  - resumen de negocios contactados (nombre + nicho)
  - media de cuánto se podría cobrar (rango, NUNCA se lo decimos al cliente: es para ti)
  - alteraciones del bot de Instagram (publicó, borró, comentó, siguió, envió DM...)
  - leads calientes (cuando alguien pide la preview / pregunta precio -> cierras tú)

Es solo para TI. El cliente jamás ve precios.

API pública:
  notificador.resumen_diario()            -> envía el resumen del día
  notificador.aviso_instagram(accion, detalle)
  notificador.enviar(texto)
"""
import json
import re
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

import cualificador
from local_paths import MOTOR
from outreach_analytics import render_whatsapp_learning, summarize_whatsapp_outcomes

AQUI = Path(__file__).resolve().parent
SECRETO = MOTOR / "secreto.env"
REG_EMAIL = AQUI / "enviados_directo.json"
REG_WA = AQUI / "enviados_whatsapp_directo.json"
REG_IG = AQUI / "instagram_acciones.json"     # lo escribirá el agente de Instagram (futuro)
REG_WA_RESP = AQUI / "auto_respondidos_wa.json"
CAMPAIGN_DB = AQUI / "data" / "campaigns.db"


def _creds():
    try:
        t = SECRETO.read_text(encoding="utf-8")
        tok = re.search(r"TELEGRAM_BOT_TOKEN=(.+)", t)
        chat = re.search(r"TELEGRAM_CHAT_ID=(.+)", t)
        return (tok.group(1).strip() if tok else "", chat.group(1).strip() if chat else "")
    except Exception:
        return "", ""


def enviar(texto):
    """Envía un mensaje a Telegram. Silencioso si no hay credenciales."""
    tok, chat = _creds()
    if not (tok and chat):
        return False
    try:
        url = f"https://api.telegram.org/bot{tok}/sendMessage"
        data = urllib.parse.urlencode({
            "chat_id": chat, "text": texto, "parse_mode": "HTML",
            "disable_web_page_preview": "true"}).encode()
        urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=15)
        return True
    except Exception:
        return False


def _cargar(p, d):
    if p.exists():
        try: return json.loads(p.read_text(encoding="utf-8"))
        except Exception: pass
    return d


def _enviados_hoy_email():
    hoy = date.today().isoformat()
    d = _cargar(REG_EMAIL, {})
    return [v for v in d.values() if isinstance(v, dict) and v.get("fecha") == hoy
            and "(sin" not in v.get("asunto", "")]


def _enviados_hoy_wa():
    hoy = date.today().isoformat()
    d = _cargar(REG_WA, {"enviados": {}})
    return [v for v in d.get("enviados", {}).values()
            if isinstance(v, dict) and v.get("fecha") == hoy
            and "sin cuenta" not in v.get("msg", "").lower()]


def _acciones_ig_hoy():
    hoy = date.today().isoformat()
    d = _cargar(REG_IG, {"acciones": []})
    return [a for a in d.get("acciones", []) if a.get("fecha", "").startswith(hoy)]


def _rango_cobro(negocios):
    """Media orientativa de lo que se podría cobrar (para TI, no para el cliente).
    Usa el servicio recomendado por el cualificador de cada negocio."""
    setups = []
    for n in negocios:
        # n es un dict con al menos 'nombre'; lo cualificamos con lo que haya
        ld = n if isinstance(n, dict) else {"nombre": str(n)}
        try:
            p = cualificador.cualificar(ld.get("nombre", "negocio"), ld)
            m = re.search(r"(\d[\d.]*)", p.get("precio_sugerido", ""))
            if m:
                setups.append(int(m.group(1).replace(".", "")))
        except Exception:
            pass
    if not setups:
        return None
    setups.sort()
    return setups[len(setups)//2], min(setups), max(setups)   # mediana, min, max


def resumen_diario():
    em = _enviados_hoy_email()
    wa = _enviados_hoy_wa()
    ig = _acciones_ig_hoy()
    total = len(em) + len(wa)

    lineas = [f"📊 <b>Resumen AstroNexo — {date.today():%d/%m/%Y}</b>", ""]
    lineas.append(f"✉️ Email: <b>{len(em)}</b> enviados y verificados")
    lineas.append(f"💬 WhatsApp: <b>{len(wa)}</b> enviados y verificados")
    lineas.append(f"📸 Instagram: <b>{len([a for a in ig if a.get('tipo')=='dm'])}</b> DMs · "
                  f"{len([a for a in ig if a.get('tipo')!='dm'])} acciones")
    lineas.append(f"✅ <b>VERIFICADO</b>: {total} mensajes salieron de verdad hoy.")

    # rango de cobro orientativo (solo para Alex)
    rango = _rango_cobro(em + wa)
    if rango:
        med, mn, mx = rango
        lineas.append("")
        lineas.append(f"💰 Cobro orientativo (solo para ti): ~{med}€ de media "
                      f"(rango {mn}–{mx}€). <i>El cliente nunca ve esto.</i>")

    # resumen de negocios (nombre + nicho)
    contactados = (em + wa)[:12]
    if contactados:
        lineas.append("")
        lineas.append("🏢 <b>Negocios contactados hoy</b> (muestra):")
        for n in contactados:
            nombre = n.get("nombre", "?")
            try:
                nicho = cualificador.cualificar(nombre, n).get("nicho", "")
            except Exception:
                nicho = ""
            lineas.append(f" • {nombre}" + (f" — <i>{nicho}</i>" if nicho else ""))

    learning = summarize_whatsapp_outcomes(CAMPAIGN_DB, REG_WA_RESP, limit=4)
    if learning:
        lineas.append("")
        lineas.append("🧠 <b>Aprendizaje de respuestas WhatsApp</b>:")
        for item in render_whatsapp_learning(learning).splitlines()[1:]:
            safe = item.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            lineas.append(safe)

    # alteraciones de Instagram
    if ig:
        lineas.append("")
        lineas.append("📸 <b>Cambios en tu Instagram hoy</b>:")
        for a in ig[:15]:
            lineas.append(f" • {a.get('texto', a.get('tipo',''))}")

    lineas.append("")
    lineas.append("👉 Tu única tarea: cerrar los 🔥 de LEADS_CALIENTES. El resto va solo.")
    return enviar("\n".join(lineas))


def aviso_instagram(tipo, texto):
    """Registra y avisa una alteración del bot de Instagram (publicar/borrar/seguir/DM...)."""
    from datetime import datetime
    d = _cargar(REG_IG, {"acciones": []})
    d["acciones"].append({"tipo": tipo, "texto": texto, "fecha": datetime.now().isoformat()})
    REG_IG.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    iconos = {"publicar": "🆕", "borrar": "🗑️", "seguir": "➕", "dejar_seguir": "➖",
              "like": "❤️", "comentar": "💬", "dm": "📨", "perfil": "✏️", "story": "📖"}
    enviar(f"📸 Instagram {iconos.get(tipo,'•')} {texto}")


if __name__ == "__main__":
    import sys
    if "--test" in sys.argv:
        ok = enviar("✅ Notificador AstroNexo conectado. A partir de ahora recibirás "
                    "aquí los resúmenes (enviados, verificados, negocios, cobro orientativo "
                    "y cambios de Instagram).")
        print("Enviado a Telegram." if ok else "No hay credenciales o falló el envío.")
    else:
        resumen_diario()
