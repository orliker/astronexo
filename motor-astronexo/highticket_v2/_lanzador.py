# -*- coding: utf-8 -*-
"""
LANZADOR de un clic del AstroNexo Revenue Autopilot (high-ticket).

Lo invoca el .bat del escritorio. Hace que arrancar sea a prueba de tontos:
  1. Comprueba que las dependencias estan; si falta alguna, la instala sola.
  2. Comprueba que las credenciales criticas cargan (Telegram, IA, Gmail).
  3. Muestra el menu. Cada opcion llama al autopilot con los flags correctos.

Pensado para que Alex solo haga doble clic y trabaje, sin tocar nada tecnico.
"""
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MOTOR = AQUI.parent
sys.path.insert(0, str(MOTOR))
sys.path.insert(0, str(AQUI))

PY = sys.executable
DEPS = ("dns", "dotenv", "requests")  # scrapling solo hace falta para buscar leads


def _check_deps():
    faltan = []
    import importlib
    for m in DEPS:
        try:
            importlib.import_module(m)
        except Exception:
            faltan.append("dnspython" if m == "dns" else
                          "python-dotenv" if m == "dotenv" else m)
    if faltan:
        print(f"Instalando dependencias que faltan: {', '.join(faltan)} ...")
        subprocess.run([PY, "-m", "pip", "install", "--quiet", *faltan])
        print("Listo.\n")


def _check_creds():
    try:
        import secreto
        d = secreto.cargar()
    except Exception as e:
        print(f"[AVISO] No pude cargar credenciales: {e}")
        return
    faltan = [k for k in ("TELEGRAM_BOT_TOKEN", "GMAIL_USER", "OPENAI_API_KEY") if not d.get(k)]
    if faltan:
        print("[AVISO] Faltan credenciales:", ", ".join(faltan))
        print("        El sistema funciona en modo degradado. Revisa ~/.astronexo/secreto.env\n")
    else:
        ia = "Groq" if d.get("OPENAI_API_KEY") else ("Gemini" if d.get("GEMINI_API_KEY") else "ninguna")
        print(f"✔ Credenciales OK · Telegram conectado · IA: {ia}\n")


def _run(*args):
    subprocess.run([PY, str(AQUI / "autopilot.py"), *args])


MENU = """
============================================================
   ASTRONEXO REVENUE AUTOPILOT  ·  HIGH-TICKET
   Tu maquina de conseguir clientes. Tu solo cierras.
============================================================

  [1] RONDA           -> hasta 60 emails + 10 WhatsApp POR RONDA (repetible)
                        (emails automaticos + WhatsApp con link; lanza las rondas que quieras)
  [2] REVISAR GMAIL  -> detecta quien respondio -> pack de cierre
  [3] FOLLOW-UPS     -> 2o/3er toque a quien no respondio (sube respuestas 3-5x)
  [4] SEGUIMIENTO WA -> marca quien te contesto por WhatsApp (boton 💰)
  [5] LEADS FRESCOS  -> trae negocios nuevos (tarda unos minutos)
  [6] REGENERAR      -> mejora mensajes con investigacion profunda
  [7] PROPUESTA      -> genera el pack de cierre de un lead concreto
  [8] PRUEBA         -> modo simulacion (no envia nada)
  [0] Salir
"""


def main():
    print("Comprobando sistema...")
    _check_deps()
    _check_creds()
    while True:
        print(MENU)
        op = input("Elige opcion: ").strip()
        if op == "1":
            _run("--limite", "60", "--tandas")
        elif op == "2":
            _run("--respuestas")
        elif op == "3":
            _run("--followup", "--escucha", "400")
        elif op == "4":
            _run("--seguimiento", "--escucha", "240")
        elif op == "5":
            subprocess.run([PY, str(MOTOR / "1_buscar_leads.py")])
        elif op == "6":
            _run("--regenerar")
        elif op == "7":
            lid = input("ID del lead (ej. way/123456): ").strip()
            subprocess.run([PY, str(AQUI / "propuesta.py"), lid])
        elif op == "8":
            _run("--limite", "5", "--escucha", "60", "--enviar", "--dry")
        elif op == "0":
            break
        else:
            print("Opcion no valida.")
        input("\n[Enter para volver al menu] ")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nHasta luego.")
