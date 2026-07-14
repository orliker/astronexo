# -*- coding: utf-8 -*-
"""
CEREBRO IA â€” Generador de mensajes hiper-humanos para AstroNexo.
================================================================
Un solo sitio que genera TODO el copy (WhatsApp 1er toque, seguimientos, email).

Doble motor, nunca cae a plantilla genÃ©rica si una funciona:
  1) GROQ (nube, gratis, rapidÃ­simo)  -> primero
  2) LM STUDIO (local, privado)       -> si Groq falla (sin internet/key)
  3) plantilla honesta                -> Ãºltimo recurso, marcada como tal

Calidad: investiga el negocio con los datos REALES del motor (nicho, estado de
la web, direcciÃ³n, redes, horario) y escribe como un humano que de verdad mirÃ³
ese negocio. Valida la salida (sin placeholders, sin "soy una IA", longitud, etc).

Config: crea un archivo  .env  junto a este con:
    GROQ_API_KEY=gsk_tu_key_aqui
(o exporta la variable de entorno GROQ_API_KEY)
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

import message_guard
from local_paths import MOTOR
from service_intelligence import diagnose_offer

# Windows: la consola por defecto (cp1252) no traga emojis. Forzar UTF-8.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

AQUI = Path(__file__).resolve().parent
ENV = AQUI / ".env"
LEADS_MOTOR = MOTOR / "leads.json"

# ------------------- configuraciÃ³n de motores -------------------
def _cargar_env():
    if ENV.exists():
        for linea in ENV.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
_cargar_env()

GROQ_KEY = os.environ.get("GROQ_API_KEY", "").strip()
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
# Cada modelo tiene su PROPIO cupo diario de tokens (free tier). Si el primero
# se agota (429 TPD), probamos el siguiente automÃ¡ticamente. El 8b-instant tiene
# un cupo mucho mayor y es de sobra para mensajes cortos.
GROQ_MODELOS = [
    "llama-3.3-70b-versatile",   # MEJOR obediencia/calidad -> primero (cupo ~160 msg/dÃ­a)
    "llama-3.1-8b-instant",      # rÃ¡pido, si el 70b se agota
    "openai/gpt-oss-20b",        # otra familia, otro cupo -> Ãºltimo recurso
]
GROQ_MODELO = GROQ_MODELOS[0]    # compat. con cÃ³digo que use el nombre suelto
MODEL_REQUEST_TIMEOUT_SECONDS = 12

LMSTUDIO_URL = "http://localhost:1234/v1/chat/completions"

_cache_motor = None

# ------------------- investigaciÃ³n del negocio -------------------
def investigar(nombre, ld):
    """ReÃºne TODO lo verificado del negocio cruzando el lead con la base del motor.
    Devuelve hechos reales (nunca inventa) para que la IA escriba con criterio."""
    global _cache_motor
    h = {
        "nombre": nombre.split("|")[0].strip(),
        "ciudad": ld.get("ciudad", ""),
        "sector": (ld.get("sector") or ld.get("nicho") or ld.get("tipo") or "").replace("_", " "),
        "gancho": ld.get("gancho", ""),
    }
    verified_status = str(ld.get("web_status") or "").lower()
    if verified_status == "none":
        h["situacion_web"] = "no se encontrÃ³ una web oficial tras una bÃºsqueda completada (verificado)"
        h["tiene_web"] = False
    elif verified_status == "broken":
        h["situacion_web"] = "la web oficial no cargÃ³ durante la comprobaciÃ³n (verificado)"
        h["tiene_web"] = True
    elif verified_status == "needs_refresh":
        h["situacion_web"] = "la web oficial presenta una oportunidad de mejora en mÃ³vil o velocidad (verificado)"
        h["tiene_web"] = True
    elif verified_status in {"good", "excellent"}:
        h["situacion_web"] = "tiene una web oficial funcional; enfoca la idea en conversiÃ³n o reservas"
        h["tiene_web"] = True
    elif verified_status == "unknown":
        h["situacion_web"] = (
            "no se pudo confirmar su web oficial; formula la observaciÃ³n con humildad y habla "
            "solo de visibilidad, reservas o de una idea observada en su ficha pÃºblica"
        )
        h["tiene_web"] = None
    if _cache_motor is None:
        try:
            data = json.loads(LEADS_MOTOR.read_text(encoding="utf-8"))
            _cache_motor = data if isinstance(data, list) else list(data.values())
        except Exception:
            _cache_motor = []
    m = None
    for c in _cache_motor:
        if isinstance(c, dict) and c.get("nombre", "").strip().lower() == h["nombre"].lower():
            m = c
            break
    if m:
        if m.get("nicho"):     h["sector"] = m["nicho"].replace("_", " ")
        if m.get("direccion"): h["direccion"] = m["direccion"]
        if m.get("horario"):   h["horario"] = m["horario"]
        if m.get("instagram"): h["instagram"] = m["instagram"]
        if m.get("web"):       h["web"] = m["web"]
        if not verified_status:
            h["tiene_web"] = m.get("tiene_web", False)
        h["tiene_social"] = m.get("tiene_social", False)
        # estado real de la web (lo mÃ¡s valioso para el gancho)
        if "situacion_web" not in h:
            if m.get("web_estado") in ("sin_web", "no_web") or m.get("tiene_web") is False:
                h["situacion_web"] = "no tiene web propia, solo ficha de Google (verificado)"
            elif m.get("web_estado") and m["web_estado"] != "ok":
                h["situacion_web"] = "su web da error / no carga (verificado)"
            elif m.get("web_lento"):
                h["situacion_web"] = "su web carga muy lenta (verificado)"
            elif m.get("tiene_web") and not m.get("web_mobile", True):
                h["situacion_web"] = "su web no se ve bien en el mÃ³vil (verificado)"
            elif not m.get("tiene_web"):
                h["situacion_web"] = "no tiene web propia, solo ficha de Google (verificado)"
    if "situacion_web" not in h:
        g = h.get("gancho", "")
        # CRÃTICO: si el gancho es 'mejora'/'web_movil'/'web_lenta' el negocio SÃ TIENE web.
        # Nunca decirle "no tiene web" (error que descarta al cliente, caso Souvenir).
        if g == "caida" or g == "web_caida":
            h["situacion_web"] = "su web no carga / da error (verificado)"
        elif g in ("mejora", "web_movil", "web_lenta", "mejorable"):
            h["situacion_web"] = "tiene web, pero podrÃ­a estar mÃ¡s a la altura de su marca"
        else:
            h["situacion_web"] = "no tiene web propia, solo ficha de Google (verificado)"
    # nivel de tono segÃºn el sector
    s = h["sector"].lower()
    if any(k in s for k in ("clinic", "medic", "dental", "abogad", "asesor", "consult",
                            "inmobil", "software", "startup", "industrial", "arquitect")):
        h["nivel"] = "alto"
    else:
        h["nivel"] = "cercano"
    return h


# ------------------- prompts -------------------
_REGLAS = """OBJETIVO: ser el MEJOR mensaje que ese negocio reciba esta semana. Que destaque
sobre cualquier agencia que les escriba. La clave NO es vender: es que sientan que alguien
de verdad mirÃ³ SU negocio y les aporta una idea Ãºtil. Lo que te diferencia: especificidad
real + una sola idea potente + ofrecer algo de valor gratis (nota breve, mini flujo, preview
o demo corta segÃºn el servicio), nunca un argumentario de venta.

REGLAS INNEGOCIABLES (si fallas una, el mensaje no sirve):
- LÃMITE MÃ“VIL ESTRICTO: mÃ¡ximo 330 caracteres totales, mÃ¡ximo 4 lÃ­neas y 2-3 frases.
  La primera lÃ­nea debe ser solo "Hola", "Buenas" u "OlÃ¡" (sin nombre despuÃ©s).
- Suena 100% HUMANO. Como un mensaje que un autÃ³nomo real escribe a las 11 de la maÃ±ana
  desde el mÃ³vil. Imperfecto-natural, no pulido-corporativo. Nada de "Espero que este
  mensaje le encuentre bien", nada de listas, nada de tono de folleto.
- UNA sola idea por mensaje. No metas tres argumentos. Usa el diagnÃ³stico comercial que te doy:
  problema real + necesidad + servicio especÃ­fico. No conviertas todo en "hacer una web".
- JAMÃS parezca plantilla, anuncio, copy de marketing ni IA. Si suena a ChatGPT, has fallado.
- Idioma EXACTO indicado. PortuguÃ©s de Portugal real (nÃ£o "portuguÃªs do Brasil"). O espaÃ±ol
  de EspaÃ±a. Nunca mezcles idiomas.
- Empieza con CALIDEZ humana y genuina: un saludo cercano y un reconocimiento sincero de algo
  del negocio (su tipo de negocio, su zona) â€” como "me gustÃ³ toparme con tu sitio" o "quÃ© buena
  pinta tiene tu...". Que sienta que le escribe una persona real que valora lo que hace, no un
  comercial. Sin exagerar ni hacer la pelota.
- Menciona algo CONCRETO y verificable del negocio (su sector real, su ciudad/zona, que
  tienen Instagram pero no web, etc.) para que se note que NO es un envÃ­o masivo.
- âš ï¸ LEE LA "SituaciÃ³n verificada de su web" QUE TE DOY Y RESPÃ‰TALA SIEMPRE:
  Â· Si dice que SÃ TIENE WEB (ej. "tiene web pero podrÃ­a estar mÃ¡s a la altura"): habla SOLO de
    MEJORARLA / ponerla al nivel de su marca / que convierta mÃ¡s. JAMÃS digas "no encontrÃ© tu
    web", "no di con tu web" ni nada que insinÃºe que no la tiene. Tiene web â€” serÃ­a mentira y
    te descarta (caso real: un restaurante respondiÃ³ "tengo QR y web" y se perdiÃ³).
  Â· Si dice que NO tiene web propia: presÃ©ntalo con humildad, "no di con una web tuya buscando
    en Google" (nunca el categÃ³rico "NO tienes web", por si el dato falla).
  Â· Si la web carga lenta/da error: "me costÃ³ abrir tu web" en vez de afirmar fallos rotundos.
- Conecta el problema con un DOLOR concreto suyo (clientes que les buscan y se van a la
  competencia, reservas que se pierden) y ASOMA la soluciÃ³n como algo fÃ¡cil y a su alcance.
- Ofrece algo de VALOR GRATIS y de bajo compromiso como gancho: una nota breve, mini flujo,
  preview o demo corta SEGÃšN el servicio recomendado. Si ya tienen web, NO ofrezcas
  "ejemplo visual de una pÃ¡gina web"; ofrece el sistema, flujo o mejora comercial concreta.
- Puedes transmitir que es ACCESIBLE / sin gran inversiÃ³n / pensado para negocios pequeÃ±os,
  pero SIN decir ningÃºn precio ni cifra concreta.
- Termina con UNA pregunta abierta, fÃ¡cil y natural de responder (no un "Â¿le interesa?").
- 2 a 4 frases. MÃ¡ximo 1 emoji (o ninguno). Sin asunto, sin firma larga.
- PROHIBIDO: hablar de precio, prometer resultados o cifras,
  poner placeholders tipo [nombre]/[ciudad]/XXX, inventar datos (horarios, premios, nÂº de
  clientes). Solo usa los hechos que te doy.
- PROHIBIDO ABSOLUTO inventar experiencia personal con el negocio: NO digas que has
  estado allÃ­, que comiste/bebiste/te atendieron, que eres cliente, que un amigo te lo
  recomendÃ³, ni que "pasabas por la zona", ni "me encanta tu/vuestro ambiente/comida". NO
  conoces el sitio en persona. Lo Ãºnico cierto es que lo encontraste por internet/Google.
- PROHIBIDO inventar el NOMBRE de la persona. No sabes cÃ³mo se llama el dueÃ±o. NO escribas
  "Hola Pablo/MarÃ­a/[nombre]". Saluda SIN nombre propio: "Hola" / "OlÃ¡" / "Buenas", o usa el
  nombre del NEGOCIO. Inventar un nombre de persona arruina el mensaje.
- COHERENCIA del gancho: si no tiene web, di "no tiene web"; si la web falla, di "no carga".
  Nunca mezcles ambas ni te contradigas.
- No empieces con una pregunta retÃ³rica tipo "Â¿SabÃ­as que...?". Empieza con un saludo real.
- Escribe en lengua NATIVA y correcta. Si es portuguÃ©s de Portugal, portuguÃ©s impecable
  (nada de palabras en inglÃ©s ni en espaÃ±ol mezcladas). Una sola despedida al final."""

_SYS_WA_PRIMERO = "Eres Alex, dueÃ±o de AstroNexo Studio (estudio de webs, en Porto). Escribes el PRIMER WhatsApp en frÃ­o a un negocio local que acabas de investigar. Objetivo: que respondan con curiosidad. NO vendes, abres conversaciÃ³n.\n\n" + _REGLAS + "\nDevuelve SOLO el mensaje, sin comillas ni explicaciÃ³n."

_SYS_WA_SEGUIR = "Eres Alex, de AstroNexo Studio. Ya enviaste un primer WhatsApp a este negocio hace unos dÃ­as y no han contestado. Escribe un SEGUIMIENTO breve, sin reproche, que reabra la conversaciÃ³n aportando algo (una idea, ofrecer enseÃ±arles un ejemplo de cÃ³mo quedarÃ­a su web). Que se note humano y relajado, no insistente.\n\n" + _REGLAS + "\nDevuelve SOLO el mensaje."

_SYS_EMAIL = "Eres Alex, dueÃ±o de AstroNexo Studio (estudio de webs, en Porto). Escribes un email en frÃ­o, corto y humano, a un negocio local que investigaste. Objetivo: que respondan. Tono de persona, no de empresa.\n\n" + _REGLAS + """
FORMATO DE SALIDA EXACTO (no uses JSON, no uses comillas, respeta estas etiquetas):
ASUNTO: <4-7 palabras, concreto, que dÃ© curiosidad sin parecer spam; sin MAYÃšSCULAS ni "!!!">
CUERPO:
<3-5 frases: saludo + observaciÃ³n concreta del negocio + el detalle detectado + pregunta abierta.
TERMINA con la pregunta. NO escribas despedida ni firma ni tu nombre al final: eso se aÃ±ade
aparte. Nada de "Un saludo", "Um abraÃ§o", "Alex" ni similares al cierre.>"""


def _datos_para_ia(h, idioma, ctx=None, plan=None):
    extra = []
    if h.get("direccion"):    extra.append(f"DirecciÃ³n/zona: {h['direccion']}")
    if h.get("horario"):      extra.append(f"Horario: {h['horario']}")
    if h.get("instagram"):    extra.append(f"Instagram activo: @{h['instagram']}")
    if h.get("tiene_social") and h.get("tiene_web") is False:
        extra.append("Tienen redes sociales activas pero NO web propia (oportunidad clara)")
    plan = plan or diagnose_offer(ctx.get("lead") if isinstance(ctx, dict) and ctx.get("lead") else h)
    bloque_ctx = ""
    if ctx:
        bloque_ctx = (
            f"\n--- CÃ“MO ENFOCAR ESTE MENSAJE (adÃ¡ptalo, NO lo cites literal) ---\n"
            f"Servicio que mejor le encaja (puedes insinuarlo, sin dar precio): {ctx.get('servicio_label','')}\n"
            f"Nivel de ticket: {ctx.get('ticket','')}\n"
            f"GuÃ­a de trato para este ticket: {ctx.get('guia_trato','')}\n"
            f"Valores/personalidad probable del negocio (refleja ese tono): "
            f"{', '.join(ctx.get('valores', []))}\n")
        if ctx.get("portfolio_url"):
            bloque_ctx += (
                f"PRUEBA SOCIAL: incluye este ejemplo REAL de nuestro trabajo de forma natural, "
                f"como muestra de lo que hacemos ('te dejo un trabajo nuestro para que veas el "
                f"estilo: {ctx['portfolio_url']}'). {ctx.get('portfolio_desc','')}. "
                f"Ver trabajo real da confianza y sube el interÃ©s.\n")
    return (f"Negocio: {h['nombre']}\n"
            f"Ciudad: {h['ciudad']}\n"
            f"Sector real: {h['sector'] or 'negocio local'}\n"
            f"SituaciÃ³n verificada de su web: {h['situacion_web']}\n"
            f"Servicio recomendado: {plan['service_label']}\n"
            f"Problema probable: {plan['pain_point']}\n"
            f"Beneficio concreto: {plan['benefit']}\n"
            f"Oferta ligera/CTA: {plan['cta_asset']}\n"
            f"Evitar: {plan['avoid']}\n"
            + ("".join(e + "\n" for e in extra))
            + f"Nivel/tono ('alto'=sobrio y profesional, 'cercano'=de barrio y cÃ¡lido): {h['nivel']}\n"
            + bloque_ctx
            + f"Idioma OBLIGATORIO del mensaje: {idioma}")


# ------------------- llamadas a los motores -------------------
# Groq/Cloudflare bloquea el User-Agent por defecto de Python (Python-urllib).
# Hay que mandar uno de navegador normal o devuelve 403 Forbidden.
_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AstroNexo/1.0"


def _llamar(
    url,
    headers,
    modelo,
    system,
    user,
    temp=0.85,
    max_tokens=300,
    timeout=MODEL_REQUEST_TIMEOUT_SECONDS,
):
    payload = {
        "model": modelo,
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": user}],
        "temperature": temp,
        "max_tokens": max_tokens,
    }
    headers = {**headers, "User-Agent": _UA}
    req = urllib.request.Request(url, headers=headers,
                                 data=json.dumps(payload).encode("utf-8"))
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["choices"][0]["message"]["content"].strip()


def _generar(system, user, max_tokens=300):
    """Intenta cada motor una vez dentro de un presupuesto de latencia acotado."""
    import time as _t
    if GROQ_KEY:
        for modelo in GROQ_MODELOS:
            try:
                txt = _llamar(
                    GROQ_URL,
                    {
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {GROQ_KEY}",
                    },
                    modelo,
                    system,
                    user,
                    max_tokens=max_tokens,
                )
                if txt and txt.strip():
                    return txt, f"groq:{modelo.split('/')[-1].split('-')[0]}"
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    continue
                _t.sleep(0.2)
            except Exception:
                _t.sleep(0.2)
    # 2) LM Studio local
    try:
        txt = _llamar(
            LMSTUDIO_URL,
            {"Content-Type": "application/json"},
            "auto",
            system,
            user,
            max_tokens=max_tokens,
            timeout=4,
        )
        if txt and txt.strip():
            return txt, "lmstudio"
    except Exception:
        pass
    return None, None


# ------------------- validaciÃ³n de calidad -------------------
def _limpio(txt):
    if not txt:
        return None
    txt = txt.strip().strip('"').strip("'").strip()
    # quita un posible "AquÃ­ tienes el mensaje:" que a veces aÃ±aden
    txt = re.sub(r"^[^:\n]{0,40}:\s*\n", "", txt).strip()
    # quita despedidas sueltas raras al final (Ola, Buenas, Adeus, Saludos...)
    txt = re.sub(r"\n+\s*(ola|olÃ¡|buenas|adeus|adi[oÃ³]s|saludos|saluda?|um abra[Ã§c]o|"
                 r"un saludo|atte\.?|atentamente|cumprimentos)\s*[.!]?\s*$", "", txt, flags=re.I).strip()
    return txt


def _valido(txt):
    if not txt or not (20 < len(txt) < 700):
        return False
    if re.search(r"[\[\{<]|XXX|placeholder|insert|nombre del contacto", txt, re.I):
        return False
    if re.search(r"\b(soy una IA|como IA|chatgpt|language model|automÃ¡tic)", txt, re.I):
        return False
    # anti-invenciÃ³n: frases que fingen experiencia/visita personal
    if re.search(r"(he estado|estive|estuve|pas(Ã©|ei|ando) por|me encant|adoro o vosso|"
                 r"adoro a vossa|comÃ­|comi|cenÃ©|jantei|provei|degustei|fui cliente|"
                 r"recomend(Ã³|aram)-?me|un amigo me)", txt, re.I):
        return False
    # saludo con nombre propio inventado: "Hola Pablo," / "OlÃ¡ JoÃ£o,"
    if re.search(r"^(hola|olÃ¡|ola|buenas)\s+[A-ZÃÃ‰ÃÃ“Ãš][a-zÃ¡Ã©Ã­Ã³Ãº]{2,}\s*[,!]", txt.strip()):
        return False
    return True


# ------------------- API pÃºblica -------------------
def mensaje_whatsapp(nombre, ld, seguimiento=False, ctx=None):
    h = investigar(nombre, ld)
    plan = diagnose_offer(ctx.get("lead") if isinstance(ctx, dict) and ctx.get("lead") else ld)
    if plan.get("diagnosis_service_key") == "no_target":
        return {
            "texto": "",
            "motor": "lead_bloqueado",
            "fallback": True,
            "quality_errors": ["lead_excluido_no_target"],
            "fingerprint": "",
        }
    idioma = "portugu?s de Portugal" if ld.get("idioma", "").lower().startswith("portugu") else "espa?ol de Espa?a"
    system = _SYS_WA_SEGUIR if seguimiento else _SYS_WA_PRIMERO
    datos = _datos_para_ia(h, idioma, ctx, plan=plan)
    quality_context = dict(ld)
    quality_context.setdefault(
        "web_status",
        "broken" if h.get("gancho") == "caida" else "unknown",
    )
    quality_context.setdefault("idioma", ld.get("idioma", ""))
    evidence_context = {
        "service_key": plan.get("diagnosis_service_key") or plan.get("service_key"),
        "service_label": plan.get("service_label", ""),
        "observed_evidence": plan.get("observed_evidence", []),
        "claim_mode": plan.get("claim_mode", ""),
    }
    last_errors = []
    for _ in range(3):
        prompt = datos
        if last_errors:
            prompt += (
                "\n\nCORRECCI?N OBLIGATORIA: el intento anterior fue rechazado por "
                + ", ".join(last_errors)
                + ". Reescribe desde cero, m?ximo 330 caracteres, 4 l?neas y 3 frases."
            )
        generated = _generar(system, prompt, max_tokens=160)
        if not generated:
            last_errors = ["motor_no_disponible"]
            break
        txt, motor = generated
        if not txt:
            last_errors = ["motor_no_disponible"]
            break
        txt = message_guard.normalize_message(_limpio(txt) or "")
        last_errors = _message_errors(txt, quality_context, evidence_context)
        if _valido(txt) and not last_errors:
            return {
                "texto": txt,
                "motor": motor,
                "fallback": False,
                "quality_errors": [],
                "fingerprint": message_guard.message_fingerprint(txt, nombre),
            }
    fallback = message_guard.normalize_message(_plantilla_wa(h, ld, seguimiento, plan))
    fallback_errors = _message_errors(fallback, quality_context, evidence_context)
    if _valido(fallback) and not fallback_errors:
        return {
            "texto": fallback,
            "motor": "plantilla",
            "fallback": True,
            "quality_errors": [],
            "fingerprint": message_guard.message_fingerprint(fallback, nombre),
        }
    return {
        "texto": "",
        "motor": "rechazado_calidad",
        "fallback": True,
        "quality_errors": fallback_errors or last_errors or ["mensaje_no_valido"],
        "fingerprint": "",
    }

def email(nombre, ld, ctx=None):
    """Genera asunto+cuerpo de email. ctx = perfil de cualificaciÃ³n para el tono."""
    h = investigar(nombre, ld)
    plan = diagnose_offer(ctx.get("lead") if isinstance(ctx, dict) and ctx.get("lead") else ld)
    if plan.get("diagnosis_service_key") == "no_target":
        return {"asunto": "", "cuerpo": "", "motor": "lead_bloqueado", "fallback": True}
    idioma = "portuguÃ©s de Portugal" if ld.get("idioma", "").lower().startswith("portugu") else "espaÃ±ol de EspaÃ±a"
    datos = _datos_para_ia(h, idioma, ctx, plan=plan)
    quality_context = dict(ld)
    quality_context.setdefault("web_status", "broken" if h.get("gancho") == "caida" else "unknown")
    quality_context.setdefault("idioma", ld.get("idioma", ""))
    evidence_context = {
        "service_key": plan.get("diagnosis_service_key") or plan.get("service_key"),
        "service_label": plan.get("service_label", ""),
        "observed_evidence": plan.get("observed_evidence", []),
        "claim_mode": plan.get("claim_mode", ""),
    }
    last_errors = []
    for _ in range(3):
        prompt = datos
        if last_errors:
            prompt += "\n\nCORRECCION OBLIGATORIA: " + ", ".join(last_errors)
        txt, motor = _generar(_SYS_EMAIL, prompt, max_tokens=500)
        asunto, cuerpo = _parsear_email(txt)
        last_errors = _message_errors(cuerpo, quality_context, evidence_context)
        if asunto and _valido(cuerpo) and 3 < len(asunto) < 90 and not last_errors:
            return {"asunto": asunto, "cuerpo": cuerpo, "motor": motor, "fallback": False}
    a, c = _plantilla_email(h)
    if _message_errors(c, quality_context, evidence_context):
        if idioma.startswith("portugu"):
            c = (f"OlÃ¡. Vi a presenÃ§a online de {nombre} e perguntei-me se vos ajudaria "
                 "organizar melhor os pedidos e o seguimento. Quer que envie uma nota breve?")
        else:
            c = (f"Hola. Vi la presencia online de {nombre} y me preguntaba si os ayudaria "
                 "ordenar mejor las consultas y el seguimiento. Â¿Te envio una nota breve?")
        a = "Una pregunta breve" if not idioma.startswith("portugu") else "Uma pergunta breve"
    return {"asunto": a, "cuerpo": c, "motor": "plantilla", "fallback": True}


def _parsear_email(txt):
    """Extrae (asunto, cuerpo). Robusto a que el modelo omita la etiqueta CUERPO:
    o pegue el cuerpo justo despuÃ©s del asunto."""
    if not txt:
        return "", ""
    txt = txt.strip().strip("`").strip()
    m_c = re.search(r"CUERPO\s*:\s*\n?(.+)", txt, re.I | re.S)
    m_a = re.search(r"ASUNTO\s*:\s*(.+)", txt, re.I)
    asunto = (m_a.group(1).strip().strip('"').splitlines()[0].strip() if m_a else "")
    if m_c:
        cuerpo = m_c.group(1).strip().strip('"')
    elif m_a:
        # no hay etiqueta CUERPO: -> el cuerpo es todo lo que sigue a la lÃ­nea del asunto
        resto = txt[m_a.end():].strip()
        # si la lÃ­nea del asunto traÃ­a mÃ¡s texto pegado, quÃ­tale solo esa primera lÃ­nea
        resto = re.sub(r"^.*\n", "", txt[m_a.start():], count=1).strip() if "\n" in txt[m_a.start():] else resto
        cuerpo = resto.strip().strip('"')
    else:
        # sin etiquetas: 1Âª lÃ­nea = asunto, resto = cuerpo
        lineas = [l for l in txt.splitlines() if l.strip()]
        asunto = lineas[0][:80] if lineas else ""
        cuerpo = "\n".join(lineas[1:]) if len(lineas) > 1 else txt
    return asunto, cuerpo


# ------------------- plantillas de Ãºltimo recurso -------------------
def _message_errors(text, quality_context, evidence_context):
    return list(
        dict.fromkeys(
            message_guard.validate_message(text, quality_context)
            + message_guard.validate_evidence_message(text, evidence_context)
        )
    )
def _plantilla_wa(h, ld, seguimiento, plan=None):
    pt = ld.get("idioma", "").lower().startswith("portugu")
    n = h["nombre"]
    status = str(ld.get("web_status") or "").lower()
    caida = status == "broken" or h.get("gancho") == "caida"
    mejora = status in {"good", "excellent", "needs_refresh"}
    service_label = (plan or {}).get("service_label", "")
    benefit = (plan or {}).get("benefit", "")
    claim_mode = str((plan or {}).get("claim_mode") or "")
    if not seguimiento and claim_mode == "question":
        if pt:
            return (
                f"Ol?. Vi a presen?a online do {n} e perguntei-me se vos ajudaria "
                f"{benefit or 'ter uma forma mais clara de gerar reservas e contactos'}. "
                f"Quer que vos mostre uma nota curta?"
            )
        return (
            f"Hola. Vi la presencia online de {n} y me pregunte si os ayudaria "
            f"{benefit or 'tener una forma mas clara de captar reservas y consultas'}. "
            f"?Te enseno una nota breve?"
        )
    if seguimiento:
        if pt:
            return (
                f"Ol? de novo. Sei que andam ocupados. Se fizer sentido, preparo uma nota curta "
                f"sobre {service_label or 'uma melhoria comercial concreta'} para o {n}. Quer ver?"
            )
        return (
            f"Buenas de nuevo. S? que vais liados. Si tiene sentido, preparo una nota breve sobre "
            f"{service_label or 'una mejora comercial concreta'} para {n}. ?Te la ense?o?"
        )
    if pt:
        if caida:
            return (
                f"Ol?. Ao rever o site oficial do {n}, tive dificuldade em abri-lo. "
                f"Pensei numa forma simples de {benefit or 'melhorar reservas e contactos'}. "
                f"Quer que lha mostre por aqui?"
            )
        if mejora:
            return (
                f"Ol?. Vi a presen?a online do {n} e pensei numa melhoria concreta "
                f"para {benefit or 'melhorar reservas e contactos'}. Quer ver uma nota curta?"
            )
        return (
            f"Ol?. Vi a ficha p?blica do {n} e perguntei-me se vos ajudaria ter uma forma mais clara de "
            f"{benefit or 'gerar reservas e contactos'}. Quer que vos mostre uma ideia curta?"
        )
    if caida:
        return (
            f"Hola. Al revisar la web oficial de {n}, me cost? abrirla bien. "
            f"Pens? una forma simple de {benefit or 'mejorar reservas y consultas'}. "
            f"?Te la ense?o por aqu??"
        )
    if mejora:
        return (
            f"Hola. Vi la presencia online de {n} y pens? una mejora concreta para "
            f"{benefit or 'mejorar reservas y consultas'}. ?Te ense?o una nota breve?"
        )
    return (
        f"Hola. Vi la ficha p?blica de {n} y me pregunt? si os ayudar?a una forma m?s clara de "
        f"{benefit or 'captar reservas y consultas'}. ?Te ense?o una idea corta?"
    )

def _plantilla_email(h):
    n = h["nombre"]
    return (f"Una pregunta rÃ¡pida sobre {n}",
            f"Hola,\n\nMe llamo Alex y tengo un pequeÃ±o estudio de webs, AstroNexo. "
            f"EncontrÃ© {n} buscando en {h['ciudad']} y vi que {h['situacion_web'].replace(' (verificado)','')}. "
            f"Lo comento porque suele ser por ahÃ­ donde se escapan clientes que ya os buscan.\n\n"
            f"Â¿Os llegan ahora los clientes sobre todo por recomendaciÃ³n, o tambiÃ©n de internet?\n\n"
            f"Un saludo,\nAlex â€” AstroNexo Studio")


# ------------------- diagnÃ³stico -------------------
_PORTFOLIO = AQUI / "portfolio.json"


def ejemplo_portfolio(sector=""):
    """Devuelve (url, descripciÃ³n) del mejor ejemplo de trabajo para ese sector.
    Prueba social: enseÃ±ar trabajo real sube mucho la tasa de respuesta."""
    try:
        d = json.loads(_PORTFOLIO.read_text(encoding="utf-8"))
        s = (sector or "").lower()
        for e in d.get("ejemplos", []):
            if any(k in s for k in e.get("sectores", [])):
                return e.get("url", ""), e.get("desc", "")
        return d.get("default", ""), ""
    except Exception:
        return "", ""


def estado_motores():
    """Comprueba quÃ© motores estÃ¡n disponibles ahora mismo."""
    res = {"groq": False, "lmstudio": False}
    if GROQ_KEY:
        try:
            urllib.request.urlopen(urllib.request.Request(
                "https://api.groq.com/openai/v1/models",
                headers={"Authorization": f"Bearer {GROQ_KEY}",
                         "User-Agent": _UA}), timeout=10)
            res["groq"] = True
        except Exception:
            pass
    try:
        urllib.request.urlopen(LMSTUDIO_URL.replace("/chat/completions", "/models"), timeout=4)
        res["lmstudio"] = True
    except Exception:
        pass
    return res


if __name__ == "__main__":
    print("=== Estado de los motores de IA ===")
    e = estado_motores()
    print(f"  GROQ (nube):     {'âœ… disponible' if e['groq'] else 'âŒ no (revisa GROQ_API_KEY en .env)'}")
    print(f"  LM Studio (local): {'âœ… disponible' if e['lmstudio'] else 'âŒ no (Ã¡brelo con un modelo)'}")
    if not e["groq"] and not e["lmstudio"]:
        print("\n  âš ï¸  Sin motores: los mensajes saldrÃ¡n con plantilla genÃ©rica.")
    print("\n=== Mensaje de prueba ===")
    demo = {"idioma": "Espanol", "gancho": "caida", "ciudad": "Madrid", "sector": "peluqueria"}
    r = mensaje_whatsapp("PeluquerÃ­a Ejemplo", demo)
    print(f"  [motor: {r['motor']}]")
    print(f"  {r['texto']}")



