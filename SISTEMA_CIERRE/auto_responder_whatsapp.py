# -*- coding: utf-8 -*-
"""
AUTO-RESPONDER WHATSAPP — "El pescador (WhatsApp)" — AstroNexo
==============================================================
Igual que el pescador de Gmail, pero por WhatsApp. Cuando un CLIENTE al que
escribimos responde, analiza y juega la conversación hacia "sí, enséñame la preview".

⚠️ SEGURIDAD ABSOLUTA (lo que pediste): SOLO abre y responde chats de números a los que
NOSOTROS escribimos (los del registro enviados_whatsapp_directo.json). Tu mamá, amigos o
cualquier contacto personal NUNCA entran aquí: su número no está en la lista de clientes,
así que el bot ni siquiera abre su chat. Es imposible que le escriba a quien no toca.

Uso:
    python auto_responder_whatsapp.py --una-vez
    python auto_responder_whatsapp.py            # vigila en bucle (cada 5 min)
"""
import json
import random
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import cerebro_ia
from outreach_analytics import classify_response_reason
import auto_responder_ia as pescador          # reutiliza análisis/clasificación/escalado
import enviar_whatsapp_directo as wa           # reutiliza sesión Playwright

AQUI = Path(__file__).resolve().parent
REG_WA = AQUI / "enviados_whatsapp_directo.json"     # a quién escribimos (SOLO estos)
REG_RESP = AQUI / "auto_respondidos_wa.json"         # último msg procesado por número
LOG = AQUI / "auto_responder_whatsapp.log"
VIGILA_MIN = 5
MAX_REVISAR = 30                                      # cuántos chats revisar por pasada

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass


def reg(m):
    linea = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {m}"
    print(linea)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except Exception:
        pass


def _cargar(p, d):
    if p.exists():
        try: return json.loads(p.read_text(encoding="utf-8"))
        except Exception: pass
    return d


def _clientes_contactados():
    """SOLO los números a los que escribimos (claves del registro). Excluye los
    marcados 'sin cuenta'. Esta es la lista blanca: nadie más será tocado JAMÁS."""
    data = _cargar(REG_WA, {"enviados": {}})
    out = []
    for tel, info in data.get("enviados", {}).items():
        if not tel.isdigit():
            continue
        if "sin cuenta" in (info.get("msg", "").lower()):
            continue
        out.append((tel, info.get("nombre", "el negocio")))
    return out


def _procesados():
    return _cargar(REG_RESP, {})


def _marcar(tel, texto_cliente, estado, vueltas):
    d = _procesados()
    d[tel] = {"ultimo_cliente": texto_cliente[:200], "estado": estado,
              "response_reason": classify_response_reason(texto_cliente, estado),
              "vueltas": vueltas, "fecha": datetime.now().isoformat()}
    REG_RESP.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------------- lectura de un chat ----------------
def _ultimo_mensaje_entrante(page):
    """Devuelve (texto, es_ultimo_del_chat). es_ultimo=True si el cliente tiene la última
    palabra (su mensaje es el más reciente, está esperando respuesta)."""
    try:
        filas = page.query_selector_all("div.message-in, div.message-out")
        if not filas:
            return "", False
        ultima = filas[-1]
        cls = ultima.get_attribute("class") or ""
        es_entrante_ultimo = "message-in" in cls
        if not es_entrante_ultimo:
            return "", False           # lo último es NUESTRA respuesta -> nada que hacer
        # extraer texto del último mensaje entrante
        span = (ultima.query_selector("span.selectable-text") or
                ultima.query_selector("span[dir='ltr']") or
                ultima.query_selector(".copyable-text span"))
        texto = span.inner_text().strip() if span else ""
        return texto, True
    except Exception:
        return "", False


def _enviar_respuesta(page, texto):
    caja = wa._caja_mensaje(page)
    if not caja:
        return False
    caja.click()
    # escribir línea a línea (Shift+Enter para saltos, Enter final para enviar)
    for i, linea in enumerate(texto.split("\n")):
        if i:
            page.keyboard.down("Shift"); page.keyboard.press("Enter"); page.keyboard.up("Shift")
        caja.type(linea, delay=random.randint(8, 30))   # tecleo humano
    time.sleep(random.uniform(0.8, 1.8))
    caja.press("Enter")
    time.sleep(2)
    return True


# ---------------- pasada principal ----------------
def revisar_una_vez():
    clientes = _clientes_contactados()
    if not clientes:
        reg("No hay clientes contactados por WhatsApp todavía."); return
    if not (cerebro_ia.estado_motores()["groq"] or cerebro_ia.estado_motores()["lmstudio"]):
        reg("[AVISO] IA caída. No respondo para no improvisar mal. Reviso luego."); return

    procesados = _procesados()
    # priorizar los contactados hace poco (más probable que hayan respondido), máx MAX_REVISAR
    clientes = clientes[-MAX_REVISAR:]
    reg(f"Revisando hasta {len(clientes)} chats de CLIENTES (solo estos, nadie más)...")

    import wa_lock
    if not wa_lock.adquirir("pescador"):
        reg("WhatsApp ocupado por un envío en curso. Reviso respuestas en el próximo ciclo.")
        return
    from playwright.sync_api import sync_playwright
    actuados = 0
    try:
      with sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(wa.PERFIL), headless=wa.HEADLESS,
            args=["--disable-blink-features=AutomationControlled"] +
                 (wa.ARGS_SEGUNDO_PLANO if not wa.HEADLESS else []))
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://web.whatsapp.com")
        if not wa._sesion_iniciada(page):
            reg("[!] WhatsApp Web sin sesión. Ejecuta: python enviar_whatsapp_directo.py --login")
            ctx.close(); return

        for tel, nombre in clientes:
            try:
                page.goto(f"https://web.whatsapp.com/send?phone={tel}")
                if wa._caja_mensaje(page, segundos=15) is None:
                    continue           # número sin chat válido
                time.sleep(random.uniform(1.5, 3))
                texto, es_ultimo = _ultimo_mensaje_entrante(page)
                if not texto or not es_ultimo:
                    continue           # no respondió, o lo último ya es nuestra respuesta
                # ¿ya procesamos este mismo mensaje?
                prev = procesados.get(tel, {})
                if prev.get("ultimo_cliente", "")[:200] == texto[:200]:
                    continue
                if prev.get("estado") in ("CALIENTE", "NO"):
                    continue           # ya escalado o cerrado

                cat, resumen = pescador._analizar(texto, nombre)
                es_pt = bool(re.search(r"\b(olá|não|obrigad|vosso|bom dia|boa tarde)\b", texto, re.I))
                vueltas = prev.get("vueltas", 0) + 1
                reg(f"  • {nombre} (+{tel}): {cat} — {resumen}")

                if cat == "CALIENTE":
                    pescador._avisar_caliente(nombre, f"WhatsApp +{tel}", resumen, texto)
                    _marcar(tel, texto, "CALIENTE", vueltas)
                elif cat in ("INTERESADO", "OBJECION") and vueltas <= 3:
                    r = cerebro_ia.mensaje_whatsapp(nombre, {"idioma": "Portugues" if es_pt else "Espanol"},
                                                    seguimiento=True)
                    # respuesta conversacional real basada en lo que dijo el cliente
                    asunto, cuerpo, motor = pescador._redactar_respuesta(texto, nombre, es_pt)
                    msg = cuerpo if cuerpo else r["texto"]
                    # limpiar firma de email si la trae (en WhatsApp no firmamos)
                    msg = re.split(r"\n\n(?:Um abra|Un salud)", msg)[0].strip()
                    if _enviar_respuesta(page, msg):
                        _marcar(tel, texto, cat, vueltas)
                        actuados += 1
                        reg(f"    💬 Respondido (vuelta {vueltas}, empujando a la preview).")
                        time.sleep(random.uniform(20, 45))   # pausa humana entre respuestas
                elif cat == "NO":
                    _marcar(tel, texto, "NO", vueltas)
                    reg(f"    Cliente no interesado. No se le molesta más.")
                else:
                    _marcar(tel, texto, "OTRO", vueltas)
            except Exception as e:
                reg(f"  [aviso] {nombre} (+{tel}): {str(e)[:70]}. Sigo.")
        ctx.close()
      reg(f"Pasada hecha. {actuados} respuestas enviadas a clientes.")
    finally:
        wa_lock.liberar()


def main():
    una = "--una-vez" in sys.argv
    reg("PESCADOR WHATSAPP arrancado (solo responde a CLIENTES contactados)." +
        (" [UNA VEZ]" if una else ""))
    while True:
        try:
            revisar_una_vez()
        except Exception as e:
            reg(f"⚠ Error (recuperado, sigo): {str(e)[:120]}")
        if una:
            break
        time.sleep(VIGILA_MIN * 60)


if __name__ == "__main__":
    main()
