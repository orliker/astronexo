# -*- coding: utf-8 -*-
"""
VERIFICADOR ESTRICTO DE CONTACTOS (nada muerto entra al pipeline).

Politica: "lo mejor de lo mejor". Antes de proponer un lead en Telegram:

  EMAIL:
    1) Formato valido y no-basura (noreply, example, etc.)  [core_validacion]
    2) El dominio RECIBE correo de verdad (DNS MX o A)      [core_validacion]
  TELEFONO / WHATSAPP:
    3) Formato E.164 plausible                              [core_validacion]
    4) Es MOVIL de pais donde WhatsApp es masivo            [core_validacion]
       (un fijo o un +1 USA casi nunca tiene WhatsApp -> se marca, no se ofrece WA)
  WEB:
    5) La web carga HOY (ya lo mide auditor.auditar_web; aqui se exige)

Resultado por lead: dict "verificado" con
    email_ok, whatsapp_ok, web_ok, canales (lista de canales UTILIZABLES),
    motivo_descarte (si no queda ningun canal util).

Un lead SOLO pasa si tiene al menos UN canal 100% utilizable.
"""
import sys
from pathlib import Path

_PADRE = str(Path(__file__).resolve().parent.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

from core_validacion import (email_contactable, telefono_ok,
                             tiene_whatsapp_probable)
try:
    from entregabilidad import verificar_buzon
except Exception:
    verificar_buzon = None

try:
    from core_log import log
except Exception:  # pragma: no cover
    import logging
    log = logging.getLogger("verificador")


def verificar_lead(lead, signals_web=None):
    """Verifica email + whatsapp + web. Devuelve dict con el veredicto.

    signals_web: dict del auditor (auditar_web) si ya se hizo; evita re-fetchear.
    """
    email = (lead.get("email") or "").strip()
    tel = lead.get("telefono") or ""

    email_ok = bool(email) and email_contactable(email)
    # Capa extra: verificacion SMTP del buzon. Solo DESCARTA si es 'rojo' (rebote
    # seguro). 'verde'/'gris' siguen valiendo. Asi bajamos rebotes sin tirar leads.
    email_estado = "n/d"
    if email_ok and verificar_buzon is not None:
        try:
            email_estado, _m = verificar_buzon(email)
            if email_estado == "rojo":
                email_ok = False
        except Exception:
            email_estado = "n/d"
    whatsapp_ok = bool(tel) and tiene_whatsapp_probable(tel)
    tel_valido = bool(tel) and telefono_ok(tel)
    web_ok = bool(signals_web and signals_web.get("web_ok"))

    canales = []
    if email_ok:
        canales.append("email")
    if whatsapp_ok:
        canales.append("whatsapp")

    motivo = ""
    if not canales:
        partes = []
        if email and not email_ok:
            partes.append("email muerto/basura")
        elif not email:
            partes.append("sin email")
        if tel and not whatsapp_ok:
            partes.append("telefono fijo o pais sin WhatsApp")
        elif not tel:
            partes.append("sin telefono")
        motivo = ", ".join(partes) or "sin contacto utilizable"

    return {
        "email_ok": email_ok,
        "email_estado": email_estado,
        "whatsapp_ok": whatsapp_ok,
        "telefono_valido": tel_valido,
        "web_ok": web_ok,
        "canales": canales,
        "pasa": bool(canales) and web_ok,   # exige ademas web viva (es lo que auditamos)
        "motivo_descarte": motivo if not canales else ("web caida" if not web_ok else ""),
    }


if __name__ == "__main__":
    import json
    leads = json.loads((Path(__file__).parent.parent / "leads.json").read_text(encoding="utf-8"))[:8]
    sys.path.insert(0, str(Path(__file__).parent))
    from auditor import auditar_web
    for l in leads:
        sig = auditar_web(l.get("web", ""))
        v = verificar_lead(l, sig)
        estado = "PASA" if v["pasa"] else f"FUERA ({v['motivo_descarte']})"
        print(f"{l.get('nombre','?')[:32]:32} email_ok={v['email_ok']} wa_ok={v['whatsapp_ok']} "
              f"web_ok={v['web_ok']} -> {estado}")
