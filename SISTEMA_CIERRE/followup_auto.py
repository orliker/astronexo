# -*- coding: utf-8 -*-
"""
FOLLOW-UP AUTOMÁTICO — AstroNexo
================================
Envía SOLO, sin botones ni Telegram, el 2º y 3er toque a quien ya contactaste
por email y no ha respondido. (El usuario pidió esto: el botón de Telegram NO
funciona, así que aquí NO hay aprobación manual: es 100% automático.)

Lógica:
  - lee el registro de enviados (email: enviados_directo.json)
  - el que lleve >= DIAS_TOQUE2 días desde el 1er envío y no tenga toque 2 -> toque 2
  - el que lleve >= DIAS_TOQUE3 desde el toque 2 -> toque 3
  - "sin respuesta" se asume si no está marcado como respondido. Si conectas IMAP
    más adelante, se puede afinar; de momento es por tiempo (simple y fiable).

Uso:
    python followup_auto.py --dry        # enseña a quién y qué enviaría
    python followup_auto.py --enviar     # envía los follow-ups que tocan hoy
"""
import json
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path

import cerebro_ia
import cualificador
import enviar_email_directo as email_mod

AQUI = Path(__file__).resolve().parent
REG_EMAIL = AQUI / "enviados_directo.json"
RESERVA = email_mod.MOTOR / "cola_leads.json"
LOG = AQUI / "followup_auto.log"

DIAS_TOQUE2 = 3
DIAS_TOQUE3 = 6
TOPE = 40            # follow-ups por ejecución

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass


def reg(m):
    print("  " + m)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {m}\n")
    except Exception:
        pass


def _dias(fecha_iso):
    try:
        return (date.today() - date.fromisoformat(fecha_iso)).days
    except Exception:
        return 0


def _idx_reserva():
    """email -> lead, para recuperar los datos del negocio."""
    idx = {}
    try:
        for l in json.loads(RESERVA.read_text(encoding="utf-8"))["leads"]:
            if isinstance(l, dict) and l.get("email"):
                idx[l["email"].lower()] = l
    except Exception:
        pass
    return idx


def _toques_pendientes():
    """Devuelve lista de (email, registro, num_toque) a enviar hoy."""
    if not REG_EMAIL.exists():
        return []
    data = json.loads(REG_EMAIL.read_text(encoding="utf-8"))
    pend = []
    for em, info in data.items():
        if info.get("respondido"):
            continue                       # no molestar a quien ya contestó
        toque = info.get("toque", 1)
        f_ref = info.get("fecha_toque2", info.get("fecha"))
        if toque == 1 and _dias(info.get("fecha", "")) >= DIAS_TOQUE2:
            pend.append((em, info, 2))
        elif toque == 2 and _dias(f_ref) >= DIAS_TOQUE3:
            pend.append((em, info, 3))
    return pend[:TOPE]


_SYS_FUP = ("Eres Alex, de AstroNexo Studio. Ya enviaste un email a este negocio hace unos "
            "días y no han contestado. Escribe un SEGUIMIENTO MUY breve (2-3 frases), humano "
            "y sin reproche, que reabra la conversación aportando algo. Si te doy un link de "
            "PRUEBA SOCIAL, inclúyelo de forma natural ('te dejo un ejemplo de algo que hicimos, "
            "por si quieres ver el estilo: <link>') — ver trabajo real da confianza. No repitas "
            "el primer email. Idioma exacto del negocio. Sin precio, sin presión, sin parecer "
            "plantilla.\nFORMATO:\nASUNTO: <breve, puede empezar con 'Re:'>\nCUERPO:\n<2-3 frases + pregunta>")


def _redactar_followup(em, info, idx):
    ld = idx.get(em.lower(), {"nombre": info.get("nombre", "negocio"),
                              "ciudad": "", "email": em})
    ld = dict(ld)
    ld["idioma"] = email_mod._idioma_por_ciudad(ld)
    h = cerebro_ia.investigar(ld.get("nombre", "negocio"), ld)
    idioma = "portugués de Portugal" if ld["idioma"].lower().startswith("portugu") else "español de España"
    datos = cerebro_ia._datos_para_ia(h, idioma)
    # PRUEBA SOCIAL en el seguimiento: enseñar un ejemplo real sube la tasa de respuesta
    url, desc = cerebro_ia.ejemplo_portfolio(ld.get("nicho") or ld.get("sector") or "")
    if url:
        datos += (f"\nPRUEBA SOCIAL (inclúyela con naturalidad, como ejemplo de trabajo real "
                  f"que pueden ver sin compromiso): {url} ({desc}).")
    for _ in range(3):
        txt, motor = cerebro_ia._generar(_SYS_FUP, datos, max_tokens=350)
        asunto, cuerpo = cerebro_ia._parsear_email(txt)
        if asunto and cerebro_ia._valido(cuerpo):
            return asunto, cuerpo, motor, ld["idioma"].lower().startswith("portugu")
    # fallback breve
    n = ld.get("nombre", "vosotros")
    if ld["idioma"].lower().startswith("portugu"):
        return (f"Re: {n}", f"Olá, só para retomar 🙂 Se quiserem, preparo-vos um pequeno "
                f"exemplo de como ficaria o site de {n}, sem compromisso. Querem ver?",
                "plantilla", True)
    return (f"Re: {n}", f"Hola, solo para retomar 🙂 Si te apetece, te preparo un ejemplo "
            f"rápido de cómo quedaría la web de {n}, sin compromiso. ¿Te lo enseño?",
            "plantilla", False)


def run(enviar):
    pend = _toques_pendientes()
    if not pend:
        reg("No hay follow-ups que tocar hoy (nadie cumple los días mínimos).")
        return
    idx = _idx_reserva()
    reg(f"{'[ENVIAR]' if enviar else '[SIMULACIÓN]'} {len(pend)} follow-ups pendientes.")

    server = None
    if enviar:
        user, pwd = email_mod._creds()
        server = email_mod._conectar(user, pwd)
        if not server:
            reg("[ERROR] No pude conectar a Gmail. Abortado.")
            return

    data = json.loads(REG_EMAIL.read_text(encoding="utf-8"))
    hechos = 0
    for em, info, num in pend:
        asunto, cuerpo, motor, es_pt = _redactar_followup(em, info, idx)
        cuerpo = email_mod._firmar(cuerpo, es_pt)
        if not enviar:
            reg(f"\n--- Toque {num} -> {info.get('nombre')} <{em}> [{motor}]")
            reg(f"    ASUNTO: {asunto}")
            for l in cuerpo.split("\n"):
                reg(f"    | {l}")
            continue
        try:
            user, _ = email_mod._creds()
            email_mod.enviar_smtp(server, user, "Alex — AstroNexo Studio", em, asunto, cuerpo)
            data[em]["toque"] = num
            data[em][f"fecha_toque{num}"] = date.today().isoformat()
            REG_EMAIL.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            hechos += 1
            reg(f"[{hechos}] Toque {num} ENVIADO a {info.get('nombre')} <{em}>")
            time.sleep(8)
        except Exception as e:
            reg(f"[fallo] {em}: {str(e)[:70]}")
    if server:
        try: server.quit()
        except Exception: pass
    if enviar:
        reg(f"\n=== HECHO: {hechos} follow-ups enviados automáticamente (sin botones). ===")


if __name__ == "__main__":
    run("--enviar" in sys.argv)
