# -*- coding: utf-8 -*-
from pathlib import Path
from urllib.parse import quote
import time

from playwright.sync_api import sync_playwright

import enviar_whatsapp_directo as wa

AQUI = Path(__file__).resolve().parent

PHONE = "34642695906"
MSG = "Hola. Prueba tecnica, no enviar."

with sync_playwright() as pw:
    ctx = pw.chromium.launch_persistent_context(
        str(wa.PERFIL),
        headless=False,
        args=["--start-maximized"],
    )
    page = ctx.pages[0] if ctx.pages else ctx.new_page()
    page.goto("https://web.whatsapp.com", wait_until="domcontentloaded", timeout=60000)
    wa.dismiss_whatsapp_prompts(page)
    time.sleep(3)
    page.goto(
        f"https://web.whatsapp.com/send?phone={PHONE}&text={quote(MSG)}",
        wait_until="domcontentloaded",
        timeout=60000,
    )
    time.sleep(2)
    wa.dismiss_whatsapp_prompts(page)
    if "/send?phone=" not in page.url:
        page.goto(
            f"https://web.whatsapp.com/send?phone={PHONE}&text={quote(MSG)}",
            wait_until="domcontentloaded",
            timeout=60000,
        )
        time.sleep(2)
        wa.dismiss_whatsapp_prompts(page)
    time.sleep(20)
    caja = wa._caja_mensaje(page, segundos=8)
    text = f"URL: {page.url}\n\n"
    try:
        text += f"CAJA_ENCONTRADA: {bool(caja)}\n\n" + page.locator("body").inner_text(timeout=3000)
        modal = page.get_by_text("Novedades en WhatsApp Web", exact=True)
        if modal.count():
            text += "\n\nMODAL_HTML:\n" + modal.evaluate(
                "e => { let p=e; for(let i=0;i<5 && p;i++,p=p.parentElement) { if (p.querySelectorAll('button,[role=button]').length) return p.outerHTML; } return e.parentElement?.outerHTML || ''; }"
            )
    except Exception as exc:
        text = f"TEXT_ERROR: {exc}"
    (AQUI / "debug_whatsapp_followup_current.txt").write_text(text, encoding="utf-8")
    page.screenshot(path=str(AQUI / "debug_whatsapp_followup_current.png"), full_page=True)
    print("debug saved")
    ctx.close()
