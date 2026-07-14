# -*- coding: utf-8 -*-
"""
AUTO-RESPONDER IA — "El pescador" — AstroNexo
=============================================
Bot siempre activo que, cuando un cliente RESPONDE a tu email, analiza la situación
y juega la conversación para acercarlo a un "sí, enséñame la preview". Como pescar:
tenemos el anzuelo, vamos empujando poco a poco según lo que dice el cliente.

Filosofía (lo que pediste):
  - Si hay puerta abierta, SIEMPRE intenta avanzar, con tacto, sin presionar.
  - Maneja él solo las primeras vueltas: dudas, preguntas, objeciones suaves.
  - EN CUANTO el cliente pica de verdad (pide preview / precio / quiere avanzar / da
    su teléfono), el bot NO improvisa el cierre: PARA y te AVISA. Ahí cierras tú.
  - Nunca promete precios ni plazos, nunca inventa. Honesto y humano.

Uso:
    python auto_responder_ia.py --una-vez   # revisa el correo una vez
    python auto_responder_ia.py             # vigila el correo en bucle (cada 3 min)
"""
import email as emaillib
import imaplib
import json
import re
import sys
import time
from datetime import date, datetime
from email.header import decode_header
from pathlib import Path

import cerebro_ia
import enviar_email_directo as email_mod
from outreach_analytics import classify_response_reason

AQUI = Path(__file__).resolve().parent
REG_ENVIADOS = AQUI / "enviados_directo.json"
REG_RESP = AQUI / "auto_respondidos.json"
CALIENTES = AQUI / "LEADS_CALIENTES.md"
LOG = AQUI / "auto_responder.log"
VIGILA_MIN = 3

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


# ---------------- registros ----------------
def _cargar(p, default):
    if p.exists():
        try: return json.loads(p.read_text(encoding="utf-8"))
        except Exception: pass
    return default


def _enviados():
    return _cargar(REG_ENVIADOS, {})


def _respondidos():
    return _cargar(REG_RESP, {})


def _marcar_respondido(em, estado, n_vueltas, texto_cliente=""):
    d = _respondidos()
    d[em.lower()] = {"estado": estado, "vueltas": n_vueltas,
                     "response_reason": classify_response_reason(texto_cliente, estado),
                     "fecha": datetime.now().isoformat()}
    REG_RESP.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")
    # marcar también en enviados para que los follow-ups fríos NO le sigan molestando
    env = _enviados()
    if em.lower() in env:
        env[em.lower()]["respondido"] = True
        REG_ENVIADOS.write_text(json.dumps(env, indent=2, ensure_ascii=False), encoding="utf-8")


# ---------------- lectura de correo ----------------
def _decod(s):
    if not s:
        return ""
    out = []
    for txt, enc in decode_header(s):
        if isinstance(txt, bytes):
            try: out.append(txt.decode(enc or "utf-8", errors="replace"))
            except Exception: out.append(txt.decode("utf-8", errors="replace"))
        else:
            out.append(txt)
    return "".join(out)


def _cuerpo(msg):
    if msg.is_multipart():
        for part in msg.walk():
            if part.get_content_type() == "text/plain" and "attachment" not in str(part.get("Content-Disposition")):
                try:
                    return part.get_payload(decode=True).decode(
                        part.get_content_charset() or "utf-8", errors="replace")
                except Exception:
                    pass
        return ""
    try:
        return msg.get_payload(decode=True).decode(
            msg.get_content_charset() or "utf-8", errors="replace")
    except Exception:
        return ""


def _limpiar_cita(texto):
    """Quita el email citado debajo (lo que respondió queda arriba)."""
    cortes = [r"\nEl .* escribió:", r"\nOn .* wrote:", r"\n>.*", r"\n-{2,}\s*Mensaje original",
              r"\nDe:\s", r"\nFrom:\s"]
    for c in cortes:
        m = re.search(c, texto)
        if m:
            texto = texto[:m.start()]
    return texto.strip()


def _email_de(remitente):
    m = re.search(r"[\w.\-+]+@[\w.\-]+", remitente or "")
    return m.group(0).lower() if m else ""


# ---------------- análisis IA ----------------
_SYS_ANALISIS = """Eres el asistente de Alex (AstroNexo Studio, webs para negocios locales).
Un negocio al que Alex escribió en frío ACABA de responder. Clasifica su respuesta y decide.
Devuelve EXACTAMENTE este formato:
CATEGORIA: <una de: CALIENTE | INTERESADO | OBJECION | NO | OTRO>
RESUMEN: <en 1 frase, qué dice el cliente>

Definiciones:
- CALIENTE: quiere avanzar de verdad -> pide ver la preview/mockup, PREGUNTA PRECIO/cuánto
  cuesta/presupuesto/tarifa, pide llamada, da su teléfono, dice "sí hazlo/adelante", quiere
  negociar. SIEMPRE que mencione dinero o precio -> CALIENTE. (Aquí para el bot y entra Alex.)
- INTERESADO: muestra curiosidad o hace preguntas, pero aún no se compromete.
- OBJECION: pone una pega (no tengo tiempo/dinero, ya tengo web, ahora no, ¿quién eres?).
- NO: rechazo claro, "no me interesa", "no escriban más".
- OTRO: autorespuesta, fuera de tema, vacaciones, spam."""

_SYS_RESPUESTA = """Eres Alex (AstroNexo Studio), respondiendo por email a un negocio local que
contestó a tu mensaje. Eres un humano cercano, nada vendedor. OBJETIVO: con tacto, acercarlo
al siguiente paso natural -> que acepte que le prepares una PREVIEW/mockup gratis de su web,
sin compromiso. Es como pescar: usa lo que ÉL dijo, resuelve su duda u objeción con calma y
valor, y termina con UNA pregunta fácil que invite a avanzar (p.ej. "¿te preparo un boceto
rápido para que lo veas?"). 2-4 frases, humano, sin listas. El TECHO del bot es conseguir
que pidan la preview; de ahí no pasa.
PROHIBIDO ABSOLUTO: decir un PRECIO, número, tarifa, presupuesto, coste, descuento o rango
de dinero, bajo NINGUNA circunstancia. Si el cliente pregunta cuánto cuesta, NO improvises:
eso ya lo gestiona Alex (esa respuesta se clasifica CALIENTE y no llegas tú aquí). Tampoco
negocies, ni prometas plazos o resultados, ni presiones, ni suenes a plantilla o IA, ni
inventes datos. Mismo idioma que el cliente. Una sola despedida breve al final.
FORMATO:\nASUNTO: <Re: ...>\nCUERPO:\n<tu respuesta>"""


def _analizar(texto_cliente, nombre):
    datos = f"Negocio: {nombre}\nLo que ha respondido el cliente:\n\"\"\"\n{texto_cliente[:1200]}\n\"\"\""
    txt, _ = cerebro_ia._generar(_SYS_ANALISIS, datos, max_tokens=120)
    cat = "OTRO"; resumen = ""
    if txt:
        mc = re.search(r"CATEGORIA\s*:\s*(\w+)", txt, re.I)
        mr = re.search(r"RESUMEN\s*:\s*(.+)", txt, re.I)
        if mc: cat = mc.group(1).upper()
        if mr: resumen = mr.group(1).strip()
    return cat, resumen


def _redactar_respuesta(texto_cliente, nombre, es_pt, sector=""):
    idioma = "portugués de Portugal" if es_pt else "español de España"
    # PRUEBA SOCIAL: un ejemplo real de nuestro trabajo (sube mucho la tasa de cierre)
    url, desc = cerebro_ia.ejemplo_portfolio(sector)
    bloque_ejemplo = ""
    if url:
        bloque_ejemplo = (f"\nPRUEBA SOCIAL (inclúyela con naturalidad si encaja, como ejemplo de "
                          f"trabajo real, NO como anuncio): ejemplo nuestro = {url} ({desc}).")
    datos = (f"Negocio: {nombre}\nIdioma: {idioma}\n"
             f"El cliente respondió:\n\"\"\"\n{texto_cliente[:1200]}\n\"\"\"{bloque_ejemplo}")
    for _ in range(3):
        txt, motor = cerebro_ia._generar(_SYS_RESPUESTA, datos, max_tokens=350)
        asunto, cuerpo = cerebro_ia._parsear_email(txt)
        if asunto and cerebro_ia._valido(cuerpo):
            return asunto, cuerpo, motor
    return None, None, None


def _avisar_caliente(nombre, em, resumen, texto):
    """Registra el lead caliente y manda a Telegram TODO para cerrar desde el móvil:
    negocio, contacto y qué dijo. Así no hace falta abrir el ordenador."""
    bloque = (f"\n## 🔥 {nombre} <{em}> — {datetime.now():%Y-%m-%d %H:%M}\n"
              f"- **Dice:** {resumen}\n"
              f"- **Su mensaje:** {texto[:300].strip()}\n"
              f"- **ACCIÓN:** responder TÚ y cerrar (preview/precio). El bot no sigue aquí.\n")
    with open(CALIENTES, "a", encoding="utf-8") as f:
        f.write(bloque)
    reg(f"🔥 LEAD CALIENTE: {nombre} <{em}> -> {resumen}. ¡Cierra tú!")
    # ¿hay teléfono para llamar? (si el contacto es un número o un WhatsApp)
    import re as _re
    tel = _re.sub(r"\D", "", em)
    es_tel = len(tel) >= 9 and ("@" not in em)
    if es_tel:
        accion = (f"📞 <b>LLÁMALE HOY</b> al <code>+{tel}</code> (o WhatsApp).\n"
                  f"Usa el guion BANQA: pregunta primero, ofrece la preview, sin presión.")
    else:
        accion = ("✍️ Respóndele tú y, si encaja, propón una llamada breve.\n"
                  "Guion BANQA: entiende el negocio, ofrece la preview, sin presión.")
    msg = (f"🔥 <b>LEAD CALIENTE — toca actuar</b>\n"
           f"🏢 {nombre}\n"
           f"📇 Contacto: <code>{em}</code>\n"
           f"💬 Dijo: \"{texto[:200].strip()}\"\n"
           f"👉 {resumen}\n\n"
           f"{accion}\n\n"
           f"El bot ya no sigue: ahora cierras tú.")
    _avisar_telegram(msg)


def _avisar_telegram(texto):
    """Aviso simple por Telegram (solo texto, sin botones). Silencioso si no hay config."""
    try:
        secreto = email_mod.SECRETO.read_text(encoding="utf-8")
        tok = re.search(r"TELEGRAM_BOT_TOKEN=(.+)", secreto)
        chat = re.search(r"TELEGRAM_CHAT_ID=(.+)", secreto)
        if not (tok and chat):
            return
        import urllib.request, urllib.parse
        url = f"https://api.telegram.org/bot{tok.group(1).strip()}/sendMessage"
        data = urllib.parse.urlencode({"chat_id": chat.group(1).strip(), "text": texto,
                                       "parse_mode": "HTML"}).encode()
        urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=15)
    except Exception:
        pass


# ---------------- ciclo principal ----------------
def revisar_una_vez(solo_avisar=False):
    user, pwd = email_mod._creds()
    if not user or not pwd:
        reg("[ERROR] Sin credenciales Gmail."); return
    enviados = _enviados()           # emails a los que escribimos (sus respuestas nos interesan)
    respondidos = _respondidos()
    try:
        M = imaplib.IMAP4_SSL("imap.gmail.com", timeout=30)
        M.login(user, pwd)
        M.select("INBOX")
    except Exception as e:
        reg(f"[red] No pude abrir IMAP (reintento luego): {str(e)[:80]}"); return

    try:
        typ, data = M.search(None, "UNSEEN")
        nums = data[0].split() if data and data[0] else []
        if not nums:
            reg("Sin correos nuevos."); M.logout(); return
        reg(f"{len(nums)} correos nuevos. Analizando los que son respuestas a nuestro outreach...")
        server_smtp = None
        for num in nums:
            typ, md = M.fetch(num, "(RFC822)")
            msg = emaillib.message_from_bytes(md[0][1])
            de = _email_de(msg.get("From"))
            if not de:
                continue
            # ¿es respuesta de alguien a quien escribimos?
            info = enviados.get(de)
            if not info:
                continue            # correo ajeno al outreach: no tocar
            if respondidos.get(de, {}).get("estado") in ("CALIENTE", "NO"):
                continue            # ya escalado o cerrado, no insistir
            nombre = info.get("nombre", "el negocio")
            texto = _limpiar_cita(_cuerpo(msg))
            if not texto:
                continue
            # MODO SOLO AVISAR: el bot NO responde; solo te avisa a Telegram de que
            # alguien contestó, para que tú gestiones/cierres. Todo el peso va al 1er contacto.
            if solo_avisar:
                _avisar_telegram(
                    f"📩 <b>RESPUESTA de un lead</b>\n🏢 {nombre}\n"
                    f"📇 <code>{de}</code>\n💬 \"{texto[:240].strip()}\"\n\n"
                    f"Responde y cierra TÚ. El bot no contesta (decisión tuya).")
                _marcar_respondido(de, "AVISADO", respondidos.get(de, {}).get("vueltas", 0) + 1, texto)
                reg(f"  📩 Aviso enviado: {nombre} <{de}> respondió.")
                continue
            cat, resumen = _analizar(texto, nombre)
            es_pt = bool(re.search(r"\b(olá|não|obrigad|vosso|gostaria|cumprimentos)\b", texto, re.I))
            vueltas = respondidos.get(de, {}).get("vueltas", 0) + 1
            reg(f"  • {nombre} <{de}>: {cat} — {resumen}")

            if cat == "CALIENTE":
                _avisar_caliente(nombre, de, resumen, texto)
                _marcar_respondido(de, "CALIENTE", vueltas, texto)
            elif cat in ("INTERESADO", "OBJECION") and vueltas <= 3:
                asunto, cuerpo, motor = _redactar_respuesta(texto, nombre, es_pt)
                if not cuerpo:
                    reg(f"    (no pude redactar respuesta de calidad, escalo a ti)")
                    _avisar_caliente(nombre, de, resumen + " [revisar manual]", texto)
                    _marcar_respondido(de, "ESCALADO", vueltas, texto); continue
                cuerpo = email_mod._firmar(cuerpo, es_pt)
                if not asunto.lower().startswith("re:"):
                    asunto = "Re: " + asunto
                if server_smtp is None:
                    server_smtp = email_mod._conectar(user, pwd)
                try:
                    email_mod.enviar_smtp(server_smtp, user, "Alex — AstroNexo Studio",
                                          de, asunto, cuerpo)
                    _marcar_respondido(de, cat, vueltas, texto)
                    reg(f"    ✉ Respondido (vuelta {vueltas}, empujando hacia la preview).")
                    time.sleep(6)
                except Exception as e:
                    reg(f"    [fallo envío respuesta] {str(e)[:60]}")
            elif cat == "NO":
                _marcar_respondido(de, "NO", vueltas, texto)
                reg(f"    Cliente no interesado. Marcado, no se le molesta más.")
            else:
                _marcar_respondido(de, "OTRO", vueltas, texto)
        if server_smtp:
            try: server_smtp.quit()
            except Exception: pass
        M.logout()
    except Exception as e:
        reg(f"[error revisando correo, recuperado]: {str(e)[:100]}")
        try: M.logout()
        except Exception: pass


def main():
    una = ("--una-vez" in sys.argv) or ("--solo-avisar" in sys.argv)
    solo_avisar = "--solo-avisar" in sys.argv
    modo = " [SOLO AVISAR]" if solo_avisar else (" [UNA VEZ]" if una else "")
    reg("AUTO-RESPONDER IA ('el pescador') arrancado." + modo)
    while True:
        try:
            revisar_una_vez(solo_avisar=solo_avisar)
        except Exception as e:
            reg(f"⚠ Error (recuperado, sigo vigilando): {str(e)[:120]}")
        if una:
            break
        time.sleep(VIGILA_MIN * 60)


if __name__ == "__main__":
    main()
