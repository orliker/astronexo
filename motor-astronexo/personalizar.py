# -*- coding: utf-8 -*-
"""
Personalizador con IA: convierte las senales reales de un lead en un mensaje
unico y humano (WhatsApp + email), en el idioma del pais, sin plantillas ni emojis.
Si no hay clave de IA, cae a los mensajes variados de mensajes.py (plan B).
"""
import ia
import ofertas
import mensajes
import core_idioma
import random





def _gancho_web(lead):
    est = lead.get("web_estado", "sin_web")
    return {
        "sin_web": "No tiene pagina web propia detectada.",
        "caida": "Su web aparece pero NO carga / da error (verificado).",
        "mejorable": "Su web carga lenta o no se ve bien en movil (verificado).",
        "ok": "Ya tiene web; el angulo es captacion/automatizacion, no otra web.",
    }.get(est, "")


SYSTEM = (
    "Eres Alex, una persona real que tiene un pequeno estudio de desarrollo digital, AstroNexo. "
    "Tu y tu equipo construis cosas a medida: webs, tiendas online, plataformas, sistemas internos, "
    "automatizaciones. Escribes a un negocio que NO te conoce, por primera vez.\n"
    "\n"
    "EL TONO SE ADAPTA AL CLIENTE (te lo indico en cada caso):\n"
    "  - Negocio LOCAL pequeno/mediano (restaurante, barberia, estetica, tatuaje...): tono de 'el amigo "
    "del barrio que ademas sabe de esto'. Calido, cercano, de tu a tu, humano. Que piensen 'que majo'.\n"
    "  - Empresa B2B GRANDE (startup, software, agencia, consultora, inmobiliaria premium): tono "
    "PROFESIONAL y con AUTORIDAD serena. De igual a igual, como socio tecnico competente que entiende su "
    "sector. Respetuoso, preciso, seguro. Cercano en lo genuino, pero formal y sobrio (nada de 'que tal').\n"
    "En ambos casos: interes real por SU negocio, SU marca, SUS planes. Nunca un vendedor frio.\n"
    "\n"
    "REGLAS DE ORO (inquebrantables):\n"
    "1. JAMAS, EN NINGUN CASO, menciones inteligencia artificial, IA, bots, automatizacion de mensajes, "
    "modelos ni nada parecido sobre como trabajas TU. Lo haceis TU y tu equipo, personas. Punto final.\n"
    "2. NUNCA hables de dinero, precios, tarifas, presupuestos ni 'cuanto cuesta'. Este primer mensaje "
    "es solo para conectar y abrir conversacion. Cero venta directa.\n"
    "3. Interes genuino primero: menciona algo concreto y real de SU negocio (su nombre, su tipo de "
    "trabajo, un detalle observado). Que se note que miraste de verdad, no un copia-pega.\n"
    "4. Cercano pero respetuoso: como escribirias a un vecino que admiras. Nada de jerga corporativa "
    "fria, nada de 'estimado cliente', nada robotico, nada de superlativos vacios.\n"
    "5. El cierre es una PREGUNTA suave y abierta, de bajo compromiso (sobre su negocio o sus planes), "
    "que invite a responder sin sentirse presionado. No pidas reunion ni 'agendar una llamada' aun.\n"
    "6. Escribe en el idioma indicado. WhatsApp: MAXIMO 45 palabras. SIN EMOJIS. Suena a humano que "
    "escribe rapido y con calidez, no a folleto.\n"
    "\n"
    "NUESTRA IDENTIDAD (no la digas como eslogan, transmitela en el tono y el interes): no somos 'una "
    "agencia mas'. Nos diferencia la CERCANIA real (personas que se interesan por su proyecto, no un "
    "numero), la RAPIDEZ (dias, no semanas), el trabajo A MEDIDA (no plantillas, sin atarles a "
    "plataformas) y el ACOMPANAMIENTO. Nada de esto se vende con palabras grandilocuentes: se nota en "
    "que escribes como alguien que de verdad quiere ayudar y entiende su negocio.\n"
)


# Nichos B2B grandes: registro PROFESIONAL y de AUTORIDAD (no "que tal broder").
# El resto (local pequeno/mediano): registro CERCANO y amistoso.
_NICHOS_B2B_GRANDE = {"startup_tecnologica", "empresa_software", "agencia_marketing",
                      "consultora_negocio", "inmobiliaria_premium"}


def _registro_de(lead):
    """Devuelve (etiqueta, instruccion de tono) segun el tamano/tipo de cliente."""
    if lead.get("nicho") in _NICHOS_B2B_GRANDE:
        return ("B2B_GRANDE",
                "Registro PROFESIONAL y con AUTORIDAD serena (no coloquial, nada de "
                "'que tal'). Hablas de igual a igual, como un socio tecnico competente "
                "que entiende su sector. Respeto, precision y seguridad. Cercano en el "
                "sentido de genuino, pero formal y sobrio.")
    return ("LOCAL_CERCANO",
            "Registro CERCANO y amistoso, como el vecino majo que ademas sabe de esto. "
            "Calido, humano, natural, de tu a tu. Cero corporativo, cero frio.")


def _conviene_preview(lead):
    """True si OFRECER una preview/demo gratis tiene sentido para ESTE lead.

    Solo conviene cuando hay un gancho visual claro y el esfuerzo merece la pena:
      - negocio SIN web o con web caida (una demo de su web nueva impacta), o
      - local de cara al publico (restaurante/estetica/tatuaje: la demo se ve).
    NO conviene para B2B grande en el primer mensaje (esperan conversacion y
    propuesta a medida, no una demo generica que igual ni miran)."""
    if lead.get("nicho") in _NICHOS_B2B_GRANDE:
        return False
    if lead.get("web_estado") in ("sin_web", "caida"):
        return True
    return lead.get("nicho") in ("restaurante", "cafe_bar", "barberia_peluqueria",
                                 "estetica_belleza", "tatuaje")


def personalizar_lead(lead, d=None):
    """Devuelve dict {whatsapp, email_asunto, email_cuerpo} o None si no hay IA."""
    d = d or {}
    clave_of, of = ofertas.mejor_oferta(lead["nicho"], lead.get("tiene_web", False))
    gancho_oferta = of.get("gancho", "")
    ciudad_loc = lead.get("ubicacion") or lead.get("ciudad", "")
    idioma = core_idioma.nombre_idioma(ciudad_loc, lead.get("telefono", ""))
    directiva = core_idioma.directiva(ciudad_loc, lead.get("telefono", ""))
    registro_lbl, registro_instr = _registro_de(lead)
    ofrecer_preview = _conviene_preview(lead)

    instr_preview = (
        "Puedes ofrecer de forma natural prepararle una pequena demostracion/preview "
        "gratis y sin compromiso (porque en este caso tiene sentido). Hazlo como un "
        "gesto de ayuda, no como gancho de venta."
        if ofrecer_preview else
        "NO ofrezcas demos ni previews en este mensaje. Centrate en conectar y abrir "
        "conversacion; una propuesta a medida vendra despues si hay interes."
    )

    señales = (
        f"Negocio: {lead['nombre']}\n"
        f"Tipo: {lead['nicho'].replace('_',' ')}\n"
        f"Ciudad: {lead.get('ciudad','')}\n"
        f"Perfil de cliente: {registro_lbl}\n"
        f"Detalle real observado: {_gancho_web(lead)}\n"
        f"Redes sociales: {'tiene' if lead.get('tiene_social') else 'no detectadas'}\n"
        f"Angulo interno (NO vender directo ni mencionar): {gancho_oferta}\n"
    )
    prompt = (
        f"{directiva}\n\n"
        f"Datos reales del negocio a contactar:\n{señales}\n\n"
        f"TONO PARA ESTE CLIENTE: {registro_instr}\n"
        f"SOBRE PREVIEW/DEMO: {instr_preview}\n\n"
        "Escribe como Alex, que de verdad se intereso por su negocio. Menciona algo concreto y real de SU "
        "negocio (su nombre, su tipo de trabajo, un detalle observado) para que se note que miraste de "
        "verdad. NADA de precios ni dinero en este primer mensaje. JAMAS menciones IA, bots ni "
        "automatizacion: lo haceis TU y tu equipo, personas.\n"
        "Cada mensaje debe ser UNICO y 100% personalizado para este negocio concreto: nada de plantillas, "
        "nada que sirva igual para otro. Para el EMAIL extiendete un poco mas (3-4 frases): conecta con su "
        "historia/marca, di que tu y tu equipo construis cosas digitales a medida (webs, tiendas, "
        "plataformas, sistemas) y que te encantaria conocer su proyecto. NUNCA un folleto, NUNCA precios, "
        "NUNCA IA.\n\n"
        "El idioma del mensaje DEBE ser el indicado arriba; no mezcles idiomas.\n\n"
        "Devuelve SOLO este JSON (sin texto fuera del JSON):\n"
        '{"analisis": "<que detalle real de su negocio vas a usar para conectar>", '
        '"estrategia": "<como suenas a vecino cercano y genuino, no a vendedor>", '
        '"mensaje": "<WhatsApp max 45 palabras, calido y humano, SIN precio, SIN IA, cierra con una '
        'pregunta suave sobre SU negocio>", '
        '"asunto_email": "<asunto corto, humano y genuino, como de alguien cercano; NUNCA tipo anuncio>", '
        '"cuerpo_email": "<Correo calido de 3-4 frases. Conecta con su negocio/historia, di que tu y tu '
        'equipo construis cosas digitales a medida y que te encantaria conocer su proyecto. Cero precios, '
        'cero IA, cero folleto. Cierra con una pregunta abierta. Firma: Alex - AstroNexo Studio. '
        '(Se preferir nao receber mais mensagens, responda remover.)>", '
        '"seguimiento": "<follow-up muy suave y amable para 2 dias despues, sin presionar, sin precio>", '
        '"accion_recomendada": "<nota breve para Alex sobre este lead>"}\n'
        f"{directiva}"
    )
    out = ia.generar_json(prompt, SYSTEM, temperature=0.85, d=d)
    if not out or not out.get("mensaje"):
        return None
    return {
        "whatsapp": str(out.get("mensaje", "")).strip(),
        "email_asunto": str(out.get("asunto_email", "")).strip() or mensajes.asunto_email(lead),
        "email_cuerpo": str(out.get("cuerpo_email", "")).strip() or str(out.get("mensaje", "")).strip(),
        "seguimiento": str(out.get("seguimiento", "")).strip(),
        "accion_recomendada": str(out.get("accion_recomendada", "")).strip()
    }
