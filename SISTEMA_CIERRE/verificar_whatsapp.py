# -*- coding: utf-8 -*-
"""Verifica si un número tiene cuenta de WhatsApp ANTES de meterlo en la tanda.

Abre el chat en WhatsApp Web una sola vez por número: si carga la caja de mensaje
-> tiene WhatsApp; si sale el diálogo "el número no está en WhatsApp" -> no tiene.
Cachea el resultado en whatsapp_numbers.json para no volver a comprobarlo (así el
coste de abrir el navegador solo se paga una vez por número).

NO envía nada: solo abre el chat y mira el estado. Uso:
    python verificar_whatsapp.py --telefonos 34600000000,351910000000
    (o se usa como módulo desde preparar_tanda_premium)
"""
from __future__ import annotations

import argparse
import json
import random
import time
from datetime import date, datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
PERFIL = AQUI.parent / ".wa_perfil"
CACHE = AQUI / "whatsapp_numbers.json"
CADUCIDAD_DIAS = 45  # re-verificar pasado este tiempo (un fijo puede pasar a móvil, etc.)


def _solo_digitos(t: str) -> str:
    return "".join(c for c in str(t or "") if c.isdigit())


def cargar_cache() -> dict:
    try:
        return json.loads(CACHE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def guardar_cache(data: dict) -> None:
    tmp = CACHE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(CACHE)


def _fresco(entry: dict) -> bool:
    try:
        d = datetime.fromisoformat(entry.get("checked_at", "")).date()
        return (date.today() - d).days < CADUCIDAD_DIAS
    except Exception:
        return False


def tiene_whatsapp_cache(tel: str, cache: dict | None = None) -> bool | None:
    """Devuelve True/False si está en caché y fresco; None si hay que comprobar."""
    cache = cache if cache is not None else cargar_cache()
    e = cache.get(_solo_digitos(tel))
    if e and _fresco(e):
        return bool(e.get("has_wa"))
    return None


# --- Comprobación con navegador (reutiliza la detección del sender) ---

def _comprobar_en_pagina(page, tel: str) -> bool | None:
    """True=tiene WhatsApp, False=no tiene, None=incierto."""
    import enviar_whatsapp_directo as s
    try:
        page.goto(f"https://web.whatsapp.com/send?phone={_solo_digitos(tel)}",
                  wait_until="domcontentloaded", timeout=30000)
    except Exception:
        return None
    # Espera acotada: caja cargó (tiene) o diálogo "no está en WhatsApp" (no tiene)
    for _ in range(12):  # ~24s máx
        if s._caja_mensaje(page, segundos=2):
            return True
        if s._numero_sin_whatsapp(page):
            return False
        time.sleep(2)
    return None


def verificar(telefonos: list[str], max_check: int = 120) -> dict:
    """Comprueba los números que no estén en caché fresca. Devuelve {tel: bool}.

    Abre el navegador UNA vez para toda la tanda. Pausas humanas anti-baneo.
    """
    from playwright.sync_api import sync_playwright

    cache = cargar_cache()
    pendientes = []
    resultado: dict[str, bool] = {}
    for t in telefonos:
        tt = _solo_digitos(t)
        if not tt:
            continue
        cached = tiene_whatsapp_cache(tt, cache)
        if cached is not None:
            resultado[tt] = cached
        elif tt not in pendientes:
            pendientes.append(tt)
    pendientes = pendientes[:max_check]
    if not pendientes:
        return resultado

    print(f"Comprobando WhatsApp de {len(pendientes)} números nuevos (caché: {len(resultado)})...")
    with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(str(PERFIL), headless=False,
                                                     args=["--window-position=-32000,-32000",
                                                           "--window-size=1280,800"])
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://web.whatsapp.com")
        time.sleep(6)
        import enviar_whatsapp_directo as s
        if not s._logueado(page):
            print("[!] WhatsApp Web sin sesión. Ejecuta: python enviar_whatsapp_directo.py --login")
            ctx.close()
            return resultado
        for i, tt in enumerate(pendientes, 1):
            estado = _comprobar_en_pagina(page, tt)
            if estado is None:
                # incierto: no lo damos por bueno (conservador), pero lo cacheamos como
                # no-verificado para no bloquear; se reintenta pasada la caducidad.
                cache[tt] = {"has_wa": False, "incierto": True,
                             "checked_at": date.today().isoformat()}
            else:
                cache[tt] = {"has_wa": bool(estado),
                             "checked_at": date.today().isoformat()}
                resultado[tt] = bool(estado)
            marca = "✓ tiene" if estado else ("? incierto" if estado is None else "✗ no tiene")
            print(f"  [{i}/{len(pendientes)}] +{tt}: {marca}")
            guardar_cache(cache)
            time.sleep(random.uniform(4, 9))  # ritmo humano
        ctx.close()
    return resultado


def filtrar_con_whatsapp(leads: list[dict]) -> tuple[list[dict], list[dict]]:
    """Divide leads en (con_whatsapp, sin_whatsapp) usando SOLO la caché.

    No abre navegador. Los que no están en caché se consideran 'desconocidos' y se
    dejan pasar (optimista) para no vaciar la tanda; la verificación previa se hace
    con verificar()."""
    cache = cargar_cache()
    con, sin = [], []
    for l in leads:
        tel = _solo_digitos(l.get("telefono") or l.get("telefono_visible"))
        estado = tiene_whatsapp_cache(tel, cache)
        if estado is False:
            sin.append(l)
        else:
            con.append(l)  # True o desconocido -> pasa
    return con, sin


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--telefonos", type=str, default="", help="coma-separados")
    parser.add_argument("--max", type=int, default=120)
    args = parser.parse_args(argv)
    tels = [t.strip() for t in args.telefonos.split(",") if t.strip()]
    if not tels:
        print("Pasa --telefonos 34600000000,351910000000")
        return 1
    res = verificar(tels, max_check=args.max)
    con = sum(1 for v in res.values() if v)
    print(f"\nResultado: {con} con WhatsApp de {len(res)} comprobados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
