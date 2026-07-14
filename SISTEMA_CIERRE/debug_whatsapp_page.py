# -*- coding: utf-8 -*-
"""Diagnóstico seguro de WhatsApp Web: abre un chat y guarda lo que ve.

No escribe ni envía nada. Sirve para entender por qué no aparece la caja.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

import enviar_whatsapp_directo as sender

AQUI = Path(__file__).resolve().parent
PERFIL = AQUI.parent / ".wa_perfil"


def main() -> int:
    tel = "".join(c for c in (sys.argv[1] if len(sys.argv) > 1 else "351920155343") if c.isdigit())
    out_png = AQUI / "debug_whatsapp_current.png"
    out_txt = AQUI / "debug_whatsapp_current.txt"
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(PERFIL),
            headless=False,
            args=["--window-size=1280,900"],
        )
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://web.whatsapp.com", wait_until="domcontentloaded", timeout=45000)
        time.sleep(8)
        logged = sender._logueado(page)
        page.goto(f"https://web.whatsapp.com/send?phone={tel}", wait_until="domcontentloaded", timeout=45000)
        time.sleep(20)
        box = sender._caja_mensaje(page, segundos=3)
        invalid = sender._numero_sin_whatsapp(page)
        text = ""
        try:
            text = page.locator("body").inner_text(timeout=3000)
        except Exception as exc:
            text = f"(no pude leer body: {exc})"
        page.screenshot(path=str(out_png), full_page=True)
        out_txt.write_text(
            f"url={page.url}\nlogged={logged}\nbox={bool(box)}\ninvalid={invalid}\n\n{text[:6000]}",
            encoding="utf-8",
        )
        print(f"debug_png={out_png}")
        print(f"debug_txt={out_txt}")
        print(f"logged={logged} box={bool(box)} invalid={invalid}")
        ctx.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
