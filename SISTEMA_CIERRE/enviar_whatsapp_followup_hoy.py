# -*- coding: utf-8 -*-
import json
import random
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import quote

from playwright.sync_api import sync_playwright

import enviar_whatsapp_directo as wa

AQUI = Path(__file__).resolve().parent
REG = AQUI / "enviados_whatsapp_directo.json"
LOG = AQUI / "enviar_whatsapp_followup_hoy.log"


def reg(msg):
    print(msg)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}\n")


def load_registry():
    try:
        data = json.loads(REG.read_text(encoding="utf-8"))
    except Exception:
        data = {"enviados": {}}
    data.setdefault("enviados", {})
    data.setdefault("followups", {})
    return data


def save_registry(data):
    tmp = REG.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(REG)


def clean_phone(value):
    return re.sub(r"\D", "", str(value or ""))


def message_for(info):
    name = str(info.get("nombre") or "tu negocio").strip()
    old = str(info.get("msg") or "").lower()
    is_pt = (
        str(info.get("idioma") or "").lower().startswith("port")
        or str(info.get("country") or "").upper() == "PT"
        or str(info.get("telefono") or "").startswith("351")
    )
    if is_pt:
        return (
            f"Olá, {name}. Só para fechar o círculo: deixei uma ideia breve por aqui há uns dias. "
            "Se fizer sentido, posso preparar uma prévia simples e específica para o vosso negócio, sem compromisso. "
            "Quer que eu envie?"
        )
    return (
        f"Hola, {name}. Solo para cerrar el círculo: te dejé una idea breve por aquí hace unos días. "
        "Si tiene sentido, puedo prepararte una preview sencilla y específica para vuestro negocio, sin compromiso. "
        "¿Te la envío?"
    )


def dismiss_whatsapp_prompts(page):
    wa.dismiss_whatsapp_prompts(page)


def pick_candidates(limit):
    data = load_registry()
    today = date.today().isoformat()
    picked = []
    for tel, info in data["enviados"].items():
        if len(picked) >= limit:
            break
        if not isinstance(info, dict):
            continue
        status = info.get("status")
        sent_ok = status in ("sent", "confirmed")
        sent_date = str(info.get("fecha") or "")
        try:
            days_since_first_touch = (date.today() - date.fromisoformat(sent_date)).days
        except ValueError:
            continue
        # Un seguimiento es continuidad comercial, no una repetición inmediata.
        if not sent_ok or sent_date == today or days_since_first_touch < 7:
            continue
        if data["followups"].get(tel, {}).get("fecha") == today:
            continue
        phone = clean_phone(tel)
        if not phone:
            continue
        picked.append((phone, info))
    return picked, data


def send_followups(limit=8):
    picked, data = pick_candidates(limit)
    if not picked:
        reg("No hay contactos historicos elegibles para follow-up.")
        return 0

    sent = 0
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(wa.PERFIL),
            headless=False,
            args=wa.ARGS_SEGUNDO_PLANO,
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://web.whatsapp.com", wait_until="domcontentloaded", timeout=60000)
        dismiss_whatsapp_prompts(page)
        if not wa._sesion_iniciada(page):
            reg("WhatsApp Web no tiene sesion. No envio.")
            ctx.close()
            return 0
        if not wa.esperar_bandeja_lista(page, segundos=120):
            reg("WhatsApp Web sigue sincronizando. Reintento en el próximo ciclo.")
            ctx.close()
            return 0
        reg(f"Sesion OK. Enviando {len(picked)} follow-ups WhatsApp...")
        for idx, (tel, info) in enumerate(picked, 1):
            name = info.get("nombre") or tel
            msg = message_for({**info, "telefono": tel})
            try:
                page.goto(
                    f"https://web.whatsapp.com/send?phone={tel}&text={quote(msg)}",
                    wait_until="domcontentloaded",
                    timeout=60000,
                )
                dismiss_whatsapp_prompts(page)
                if "/send?phone=" not in page.url:
                    page.goto(
                        f"https://web.whatsapp.com/send?phone={tel}&text={quote(msg)}",
                        wait_until="domcontentloaded",
                        timeout=60000,
                    )
                    time.sleep(2)
                    dismiss_whatsapp_prompts(page)
                caja = wa._caja_mensaje(page, segundos=35)
                if caja is None:
                    reg(f"[skip] {name} (+{tel}): no cargo caja.")
                    continue
                time.sleep(random.uniform(2, 4))
                caja.click()
                baseline = wa.outgoing_message_count(page)
                caja.press("Enter")
                if not wa.confirm_outgoing_message(page, msg, baseline):
                    reg(f"[incierto] {name} (+{tel}): no confirme burbuja. Paro.")
                    break
                data["followups"][tel] = {
                    "nombre": name,
                    "fecha": date.today().isoformat(),
                    "timestamp": datetime.now().isoformat(timespec="seconds"),
                    "status": "sent",
                    "msg": msg,
                }
                save_registry(data)
                sent += 1
                reg(f"[{sent}/{limit}] Follow-up enviado a {name} (+{tel})")
                if idx < len(picked):
                    pause = random.uniform(75, 150)
                    reg(f"Pausa {int(pause)}s...")
                    time.sleep(pause)
            except Exception as exc:
                reg(f"[fallo] {name} (+{tel}): {str(exc)[:90]}")
                continue
        ctx.close()
    reg(f"HECHO: {sent} follow-ups WhatsApp enviados hoy.")
    return sent


if __name__ == "__main__":
    if "--force-manual" not in sys.argv:
        reg("BLOQUEADO: los follow-ups automáticos están desactivados; no se repiten contactos.")
        raise SystemExit(2)
    n = 8
    for arg in sys.argv[1:]:
        if arg.isdigit():
            n = int(arg)
    raise SystemExit(0 if send_followups(n) else 1)
