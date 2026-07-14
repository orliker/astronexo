# -*- coding: utf-8 -*-
"""
BANQA METHOD — GENERADOR DE MENSAJES
====================================
Genera mensajes con el PATRÓN que cerró BANQA, NO el genérico de volumen:
  observación específica + oportunidad concreta + cómo ayuda AstroNexo +
  propuesta ligera (mini preview / dirección visual) + cierre SIN presión.

Adapta por canal (email consultivo / WhatsApp corto / Instagram visual) usando la
EVIDENCIA REAL del lead (del banqa_method_scoring). No inventa datos.

API:
  primer_mensaje(nombre, ld, fit) -> {texto/asunto, motor, canal}
  secuencia(nombre, ld, fit)      -> dict con seguimientos + respuestas a objeciones
"""
import re
import cerebro_ia
import banqa_method_scoring as bq

_REGLAS_BANQA = """Eres Alex, de AstroNexo Studio (webs visuales premium para negocios que necesitan
transmitir mejor su valor y convertir visitas en consultas). Escribes el PRIMER contacto con el
MÉTODO BANQA (el que cerró un cliente real), NO un mensaje de "hago webs".

ESTRUCTURA OBLIGATORIA (en este orden, fluido y humano):
1. OBSERVACIÓN ESPECÍFICA del negocio usando la evidencia real que te doy (su tipo de negocio,
   que ofrece varias cosas, su Instagram, que su web no está al nivel, su expansión...). Que se
   note que MIRASTE el negocio de verdad.
2. OPORTUNIDAD CONCRETA: no "te hago una web", sino una MEJORA ESTRATÉGICA (ordenar sus servicios,
   convertir visitas en consultas/citas, que la web esté al nivel de su marca).
3. QUIÉN ERES en una frase (Alex, AstroNexo, webs visuales que transmiten valor y convierten).
4. PROPUESTA LIGERA: ofrecer una MINI dirección visual / preview SIN compromiso, para que lo VEAN.
5. CIERRE SIN PRESIÓN, estilo BANQA: "Si no encaja ahora, me lo decís y no insisto."

PROHIBIDO: sonar a IA o plantilla; vender "marketing"; decir solo "hago webs"; precios; prometer
resultados; placeholders; inventar datos; "disculpa que moleste"; tono desesperado; testamentos.
Usa SOLO la evidencia que te doy. Idioma exacto. Cálido, consultivo, seguro pero sin presión."""

_SYS_EMAIL = (_REGLAS_BANQA + "\nCANAL EMAIL: algo más estructurado y consultivo (4-6 frases). "
              "FORMATO:\nASUNTO: <5-8 palabras, concreto, sobre la OPORTUNIDAD (no 'webs')>\nCUERPO:\n<mensaje>")
_SYS_WA = (_REGLAS_BANQA + "\nCANAL WHATSAPP: CORTO y humano (2-4 frases). Una observación concreta + "
           "la oportunidad + ofrecer enseñar una mini idea visual + cierre suave. Nada de testamentos. "
           "Devuelve SOLO el mensaje.")
_SYS_IG = (_REGLAS_BANQA + "\nCANAL INSTAGRAM DM: visual y cercano (2-4 frases). Si su Instagram está "
           "mejor que su web, dilo: 'vuestro perfil está muy cuidado, la web podría estar al mismo nivel'. "
           "Ofrecer una mini idea visual. Devuelve SOLO el mensaje.")


def _datos(nombre, ld, fit, idioma):
    ev = "; ".join(fit.get("personalization_evidence", [])) or "negocio local"
    return (f"Negocio: {nombre}\nCiudad: {ld.get('ciudad','')}\n"
            f"Sector: {fit.get('premium_visual_fit') and (ld.get('nicho') or '') or (ld.get('nicho') or 'negocio')}\n"
            f"EVIDENCIA REAL (úsala, no inventes nada más): {ev}\n"
            f"Ángulo/oportunidad: {fit.get('outreach_angle','')}\n"
            f"¿Ofrecer mini preview?: {'sí' if fit.get('preview_candidate') else 'solo si encaja'}\n"
            f"Idioma OBLIGATORIO: {idioma}")


def _idioma(ld):
    return "portugués de Portugal" if (ld.get("ciudad", "").lower() in
        ("lisboa", "porto", "braga", "coimbra", "faro", "aveiro")) or \
        ld.get("idioma", "").lower().startswith("portugu") else "español de España"


def primer_mensaje(nombre, ld, fit=None, canal=None):
    fit = fit or bq.banqa_fit(nombre, ld)
    canal = canal or fit["suggested_channel"]
    idioma = _idioma(ld)
    datos = _datos(nombre, ld, fit, idioma)
    if canal == "email":
        for _ in range(3):
            txt, motor = cerebro_ia._generar(_SYS_EMAIL, datos, max_tokens=480)
            asunto, cuerpo = cerebro_ia._parsear_email(txt)
            if asunto and cerebro_ia._valido(cuerpo):
                return {"canal": "email", "asunto": asunto, "texto": cuerpo, "motor": motor}
        return {"canal": "email", "asunto": f"Una idea para {nombre}", "texto": _fallback(nombre, ld, fit, "email"), "motor": "plantilla"}
    sys = _SYS_IG if canal == "instagram" else _SYS_WA
    for _ in range(3):
        txt, motor = cerebro_ia._generar(sys, datos, max_tokens=300)
        txt = cerebro_ia._limpio(txt)
        if cerebro_ia._valido(txt) and len(txt) <= 360:
            return {"canal": canal, "texto": txt, "motor": motor}
    return {"canal": canal, "texto": _fallback(nombre, ld, fit, canal), "motor": "plantilla"}


def _fallback(nombre, ld, fit, canal="email"):
    angulo = fit.get("outreach_angle", "").rstrip(".")
    op = (angulo[0].lower() + angulo[1:]) if angulo else "ordenar mejor vuestra web y que convierta más"
    if canal in ("whatsapp", "instagram"):
        # CORTO y humano para WhatsApp/Instagram (sin testamentos)
        return (f"Hola {nombre} 🙂 vi vuestro negocio y creo que hay una oportunidad clara: {op}. "
                f"Soy Alex, de AstroNexo Studio. ¿Os preparo una mini idea visual sin compromiso para "
                f"que la veáis? Si no encaja, me lo decís y ya está.")
    # email: más consultivo
    return (f"Hola {nombre}, estuve viendo vuestro negocio y creo que hay una oportunidad clara: {op}. "
            f"Soy Alex, de AstroNexo Studio (webs visuales que transmiten mejor el valor y convierten "
            f"visitas en consultas). Si os interesa, os preparo una mini idea visual sin compromiso "
            f"para que la veáis. Si no encaja ahora, me lo decís y no insisto.")


# --- secuencias de seguimiento y respuestas a objeciones (guía lista para usar) ---
def secuencia(nombre, ld, fit=None):
    fit = fit or bq.banqa_fit(nombre, ld)
    pm = primer_mensaje(nombre, ld, fit)
    return {
        "primer_mensaje": pm,
        "seguimiento_1": f"Hola de nuevo 🙂 Os dejé un mensaje sobre {nombre}. Sin prisa — si os apetece, "
                         f"os preparo esa mini idea visual para que la veáis. ¿Le echo un ojo?",
        "seguimiento_2": f"Última y no insisto más 🙂 Si en algún momento queréis darle una vuelta a la web "
                         f"de {nombre}, aquí me tenéis. ¡Un saludo!",
        "respuestas": {
            "envíame info": "Claro. Lo mejor es que os enseñe una mini dirección visual concreta de vuestra "
                            "web (no genérico). ¿Os la preparo y os la paso para que la veáis?",
            "precio": "Depende del alcance, así que prefiero entenderlo bien antes de daros un número justo. "
                      "¿Os va una llamada breve (10 min) para verlo? Suelo trabajar por fases, con una "
                      "primera accesible. [AQUÍ entra Alex: el bot no da precio]",
            "ya tenemos web": "¡Perfecto! No es para empezar de cero, sino para que esa web esté al nivel de "
                              "vuestra marca y convierta más. ¿Os enseño una mini idea de mejora sin compromiso?",
            "ahora no": "Sin problema, me adapto a vuestros tiempos. Os dejo la puerta abierta — cuando queráis, "
                       "me decís y lo vemos con calma.",
            "llamada": "Genial. ¿Qué día/hora os viene mejor? Es una charla breve para entender vuestro negocio "
                      "y ver si una mejora encaja. Sin compromiso.",
            "ejemplo/portfolio": f"Claro, os dejo un trabajo nuestro para que veáis el estilo: "
                                 f"{cerebro_ia.ejemplo_portfolio(ld.get('nicho',''))[0]}. ¿Os preparo una idea "
                                 f"parecida para {nombre}?",
        },
        "followup_strategy": fit["followup_strategy"],
    }


if __name__ == "__main__":
    ld = {"nicho": "interiorismo", "ciudad": "Barcelona", "tiene_web": True, "web_estado": "mejorable",
          "tiene_social": True, "instagram": "estudioxyz", "email": "contacto@ejemplo.com",
          "web_titulo": "Estudio de interiorismo, proyectos y home staging, nueva sede"}
    fit = bq.banqa_fit("Estudio XYZ", ld)
    print("FIT:", fit["banqa_fit_score"], "| canal:", fit["suggested_channel"], "| preview:", fit["preview_candidate"])
    pm = primer_mensaje("Estudio XYZ", ld, fit)
    print(f"\n[{pm['canal']} | {pm['motor']}]")
    if pm.get("asunto"): print("ASUNTO:", pm["asunto"])
    print(pm["texto"])
