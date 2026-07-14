# -*- coding: utf-8 -*-
"""
CUALIFICADOR INTELIGENTE — AstroNexo
====================================
Por cada negocio (lead) decide TRES cosas, que son las que hacen que un mensaje
cierre en vez de parecer spam:

  1) QUÉ SERVICIO necesita de verdad (web, menú QR, automatización WhatsApp,
     agente de voz, SEO local, automatización de facturas, gestión de redes...).
  2) QUÉ TICKET es (alto / medio / bajo) -> define cautela y precio mental.
  3) QUÉ TONO usar (sobrio-profesional vs cercano-de-barrio) según el sector.

Combina REGLAS deterministas (rápidas, gratis, fiables sobre los datos reales del
motor) con un toque de IA opcional para afinar el ángulo. Nunca inventa datos.

Uso como módulo:
    from cualificador import cualificar
    perfil = cualificar(nombre, lead_dict)
    # -> {servicio, servicio_label, ticket, precio_sugerido, tono, gancho,
    #     necesidades[], razon, valores[]}

Uso CLI (diagnóstico sobre la base del motor):
    python cualificador.py                 # resumen de toda la base
    python cualificador.py "Nombre Negocio" # cualifica uno
"""
import json
import re
import sys
from pathlib import Path

from local_paths import MOTOR

AQUI = Path(__file__).resolve().parent

# -------------------------------------------------------------------------
# CATÁLOGO DE SERVICIOS  (servicio -> label, precio, ticket base)
# Precios de partida realistas Esp/Pt para autónomo/estudio pequeño.
# El ticket final se ajusta según el sector (un dental paga más que un bar).
# -------------------------------------------------------------------------
SERVICIOS = {
    "web_landing": dict(label="web one-page / landing", precio="desde 290€", ticket="bajo"),
    "web_completa": dict(label="web completa multipágina", precio="desde 590€", ticket="medio"),
    "menu_qr": dict(label="carta digital con QR + web", precio="desde 190€", ticket="bajo"),
    "reservas": dict(label="sistema de reservas online", precio="desde 350€", ticket="medio"),
    "wa_auto": dict(label="automatización de WhatsApp / chatbot", precio="desde 450€", ticket="medio"),
    "voz_ia": dict(label="agente de voz IA (llamadas/reservas)", precio="desde 900€", ticket="alto"),
    "facturas": dict(label="automatización de facturas/admin", precio="desde 500€", ticket="medio"),
    "seo_local": dict(label="SEO local (aparecer en Google Maps/búsquedas)", precio="desde 350€/mes", ticket="medio"),
    "redes": dict(label="gestión de redes / marketing", precio="desde 400€/mes", ticket="medio"),
    "web_premium": dict(label="web premium a medida + imagen de marca", precio="desde 1.500€", ticket="alto"),
    # ECOMMERCE / tienda online: ticket alto, lo que pidió Alex trabajar.
    "tienda_online": dict(label="tienda online a medida (rápida, premium, sin comisiones)", precio="desde 1.200€", ticket="alto"),
    "mejora_ecommerce": dict(label="rediseño/mejora de tu tienda online para vender más", precio="desde 800€", ticket="alto"),
}

# -------------------------------------------------------------------------
# MAPA NICHO -> necesidades típicas, en orden de prioridad.
# Basado en qué necesita de verdad cada tipo de negocio local.
# -------------------------------------------------------------------------
NICHO_NECESIDADES = {
    "restaurante":      ["menu_qr", "reservas", "web_landing", "redes"],
    "bar":              ["menu_qr", "web_landing", "redes"],
    "cafeteria":        ["menu_qr", "web_landing", "redes"],
    "peluqueria":       ["reservas", "web_landing", "redes"],
    "barberia":         ["reservas", "web_landing", "redes"],
    "estetica":         ["reservas", "web_landing", "redes"],
    "clinica":          ["web_completa", "seo_local", "reservas", "wa_auto"],
    "dental":           ["web_completa", "seo_local", "reservas", "voz_ia"],
    "medico":           ["web_completa", "seo_local", "reservas"],
    "fisio":            ["reservas", "web_landing", "seo_local"],
    "abogado":          ["web_completa", "seo_local", "facturas"],
    "asesoria":         ["web_completa", "facturas", "seo_local", "wa_auto"],
    "consultora":       ["web_completa", "seo_local", "facturas"],
    "inmobiliaria":     ["web_premium", "seo_local", "wa_auto", "redes"],
    "tienda":           ["tienda_online", "redes", "seo_local"],
    "ecommerce":        ["tienda_online", "redes", "seo_local"],
    "ecommerce_tienda": ["tienda_online", "mejora_ecommerce", "redes"],
    "moda":             ["tienda_online", "redes"],
    "boutique":         ["tienda_online", "redes"],
    "joyeria":          ["tienda_online", "web_premium", "redes"],
    "taller":           ["web_landing", "reservas", "seo_local"],
    "gimnasio":         ["reservas", "web_landing", "redes", "wa_auto"],
    "hotel":            ["web_premium", "reservas", "seo_local"],
    "turismo":          ["web_completa", "reservas", "redes"],
    "startup":          ["web_premium", "wa_auto", "voz_ia"],
    "industrial":       ["web_completa", "seo_local", "facturas"],
    "construccion":     ["web_landing", "seo_local", "redes"],
    "arquitecto":       ["web_premium", "seo_local"],
}

# Sectores de TICKET ALTO: aquí el cliente tiene más margen y el servicio vale más.
SECTORES_TICKET_ALTO = ("clinic", "dental", "medic", "abogad", "asesor", "consult",
                        "inmobil", "startup", "industrial", "arquitect", "hotel", "notari")
# Sectores cercanos / de barrio (tono cálido).
SECTORES_CERCANOS = ("restaurante", "bar", "cafe", "peluqu", "barber", "estetica",
                     "tienda", "taller", "gimnasio", "panaderia", "floristeria")


def _norm(s):
    return (s or "").lower().strip()


def _detectar_nicho(nombre, ld):
    """Devuelve la clave de nicho conocida más probable a partir del nicho del
    motor o de palabras en el nombre del negocio."""
    raw = _norm(ld.get("nicho") or ld.get("sector") or ld.get("tipo"))
    raw = raw.replace("_", " ")
    # match directo contra claves conocidas
    for clave in NICHO_NECESIDADES:
        if clave in raw:
            return clave
    # heurística por nombre del negocio
    n = _norm(nombre)
    pistas = {
        "restaurante": ["restaurante", "restaurant", "marisqueria", "asador", "grill", "cocina", "tapas", "bistro"],
        "bar": ["bar ", "taberna", "cerveceria", "pub"],
        "cafeteria": ["cafe", "cafeteria", "coffee", "pasteleria", "panaderia"],
        "peluqueria": ["peluqueria", "peluquer", "hair", "salon"],
        "barberia": ["barber", "barberia"],
        "estetica": ["estetica", "belleza", "beauty", "uñas", "nails", "spa"],
        "clinica": ["clinica", "clinic"],
        "dental": ["dental", "dentista", "odonto"],
        "fisio": ["fisio", "physio", "osteo"],
        "abogado": ["abogad", "legal", "law"],
        "asesoria": ["asesor", "gestoria", "gestor"],
        "inmobiliaria": ["inmobil", "real estate", "imobiliaria", "fincas"],
        "gimnasio": ["gym", "gimnasio", "fitness", "crossfit"],
        "hotel": ["hotel", "hostal", "alojamiento", "guesthouse"],
        "taller": ["taller", "mecanic", "automocion", "neumatic"],
        "tienda": ["tienda", "shop", "store", "boutique"],
        "arquitecto": ["arquitect", "estudio de arquitectura"],
    }
    for clave, kws in pistas.items():
        if any(k in n for k in kws):
            return clave
    return ""  # desconocido


def _nivel_y_tono(nicho, ld):
    raw = _norm(ld.get("nicho") or ld.get("sector") or nicho)
    if any(s in raw for s in SECTORES_TICKET_ALTO):
        return "alto", "sobrio"     # profesional, de socio a socio, máxima cautela
    if any(s in raw for s in SECTORES_CERCANOS):
        return "cercano", "cercano"  # cálido, de barrio, directo
    return "medio", "neutro"


_EMAIL_GENERICO = ("gmail", "hotmail", "outlook", "yahoo", "live.", "icloud",
                   "sapo.pt", "clix.pt", "aol.", "gmx.", "protonmail")


def _web_por_email(ld):
    """Si el email es de dominio PROPIO (no gmail/hotmail...), ese dominio ES su web.
    Detecta el error del scraper que marca 'sin web' a negocios que sí tienen.
    Devuelve el dominio si tiene web propia, o None."""
    em = (ld.get("email") or "").lower().strip()
    if "@" not in em:
        return None
    dom = em.split("@")[1].strip()
    if dom and not any(g in dom for g in _EMAIL_GENERICO) and "." in dom:
        return dom
    return None


def _situacion_web(ld):
    """Lee el estado REAL de la web del lead. Devuelve (texto_situacion, gancho).
    PRIMERO comprueba si en realidad SÍ tiene web (por el dominio del email), para
    NO decirle 'no tienes web' a quien sí la tiene (error que descarta al cliente)."""
    estado = _norm(ld.get("web_estado"))
    tiene_web = ld.get("tiene_web")
    # PRIORIDAD máxima: si hay una URL de web verificada (campo web), SÍ tiene web -> "mejora".
    # Esto manda sobre web_estado='sin_web' del scraper (que puede estar equivocado).
    web_url = (ld.get("web") or "").strip()
    if web_url:
        return f"tiene web ({web_url}) pero quizá no le saca partido", "mejora"
    # corrección anti-error: ¿el email revela un dominio propio? -> SÍ tiene web
    dom = _web_por_email(ld)
    if dom:
        return f"tiene web ({dom}) pero quizá no le saca partido", "mejora"
    # 'sin_web' del motor: tratarlo como sin web (nunca como 'web con error')
    if estado in ("sin_web", "no_web", "none") or tiene_web is False:
        return "no tiene web propia (solo ficha de Google)", "sin_web"
    if ld.get("gancho") == "caida" or (estado and estado not in ("ok", "")):
        return "su web da error / no carga", "web_caida"
    if ld.get("web_lento"):
        return "su web carga muy lenta", "web_lenta"
    if tiene_web and ld.get("web_mobile") is False:
        return "su web no se ve bien en el móvil", "web_movil"
    return "su web es mejorable", "mejora"


def cualificar(nombre, ld):
    """Devuelve el perfil de cualificación completo del lead."""
    nicho = _detectar_nicho(nombre, ld)
    nivel, tono = _nivel_y_tono(nicho, ld)
    sit_txt, gancho = _situacion_web(ld)

    # necesidades por nicho (o genérico razonable si nicho desconocido)
    necesidades = list(NICHO_NECESIDADES.get(nicho, []))
    if not necesidades:
        necesidades = ["web_landing", "seo_local", "redes"]

    # ajuste por la situación detectada: si no tiene web, la web sube a prioridad 1
    if gancho == "sin_web":
        base_web = "web_completa" if nivel == "alto" else "web_landing"
        if nicho in ("restaurante", "bar", "cafeteria"):
            base_web = "menu_qr"   # para resto, lo que más les duele es la carta+web
        if base_web in necesidades:
            necesidades.remove(base_web)
        necesidades.insert(0, base_web)
    elif gancho in ("web_caida", "web_lenta", "web_movil"):
        # ya tienen web pero mala -> rehacerla es lo primero
        web_fix = "web_premium" if nivel == "alto" else "web_completa"
        if web_fix in necesidades:
            necesidades.remove(web_fix)
        necesidades.insert(0, web_fix)

    servicio = necesidades[0]
    info = SERVICIOS.get(servicio, SERVICIOS["web_landing"])

    # ticket final: el del servicio, pero un sector de alto valor sube el ticket bajo a medio
    ticket = info["ticket"]
    if nivel == "alto" and ticket == "bajo":
        ticket = "medio"
    # Una tanda premium ya verificada puede traer un ticket comercial calculado
    # con más señales (capacidad, momento, decisor). No lo degradamos aquí.
    ticket_verificado = _norm(ld.get("ticket"))
    if ticket_verificado in ("alto", "medio", "bajo"):
        ticket = ticket_verificado

    valores = _valores_probables(nicho, nivel)

    return {
        "nombre": nombre.split("|")[0].strip(),
        "nicho": nicho or "negocio local",
        "servicio": servicio,
        "servicio_label": info["label"],
        "precio_sugerido": info["precio"],
        "ticket": ticket,
        "tono": tono,
        "nivel": nivel,
        "gancho": gancho,
        "situacion_web": sit_txt,
        "necesidades": necesidades[:3],
        "necesidades_label": [SERVICIOS[s]["label"] for s in necesidades[:3] if s in SERVICIOS],
        "valores": valores,
        "razon": f"{nicho or 'negocio'} con {sit_txt}; encaja {info['label']} ({ticket} ticket)",
    }


def _valores_probables(nicho, nivel):
    """Valores/personalidad probable del negocio, para adaptar el tono del mensaje.
    Son hipótesis razonables por sector, NO datos inventados sobre el negocio."""
    if nivel == "alto":
        return ["profesionalidad", "confianza", "discreción", "resultados"]
    mapa = {
        "restaurante": ["cercanía", "experiencia", "buen producto"],
        "bar": ["ambiente", "cercanía"],
        "peluqueria": ["cuidado", "estética", "trato personal"],
        "barberia": ["estilo", "trato cercano"],
        "estetica": ["cuidado", "imagen", "confianza"],
        "gimnasio": ["motivación", "comunidad", "resultados"],
        "tienda": ["producto", "atención"],
    }
    return mapa.get(nicho, ["cercanía", "buen servicio"])


# ----------------------- ticket -> guía de trato -----------------------
GUIA_TICKET = {
    "alto": ("MÁXIMA CAUTELA. Trato de socio a socio, sin prisa, sin presión. "
             "Aporta valor primero (observación útil, no venta). Nunca precio en el "
             "primer contacto. El objetivo es una conversación, no cerrar ya."),
    "medio": ("Profesional y cercano. Demuestra que entiendes su negocio. "
              "Ofrece enseñar algo concreto (mockup/idea). Precio solo si lo piden."),
    "bajo": ("Cercano y directo, sin rodeos. Puedes ir más rápido al grano y "
             "ofrecer ver un ejemplo. Aun así, nada de spam ni precio de entrada."),
}


# ----------------------------- CLI -----------------------------
def _cargar_base():
    for ruta in (
        MOTOR / "leads.json",
        AQUI.parent / "pipeline.json",
    ):
        if ruta.exists():
            try:
                d = json.loads(ruta.read_text(encoding="utf-8"))
                if isinstance(d, dict) and "leads" in d:
                    return [{"nombre": k, **v} for k, v in d["leads"].items()]
                if isinstance(d, list):
                    return d
            except Exception:
                pass
    return []


def _resumen():
    base = _cargar_base()
    print(f"Cualificando {len(base)} leads de la base...\n")
    from collections import Counter
    serv, tick = Counter(), Counter()
    ejemplos = []
    for l in base:
        nombre = l.get("nombre", "?")
        p = cualificar(nombre, l)
        serv[p["servicio_label"]] += 1
        tick[p["ticket"]] += 1
        if len(ejemplos) < 8:
            ejemplos.append(p)
    print("=== SERVICIO recomendado (top) ===")
    for s, c in serv.most_common(10):
        print(f"  {c:4}  {s}")
    print("\n=== TICKET ===")
    for t in ("alto", "medio", "bajo"):
        print(f"  {tick.get(t,0):4}  {t}")
    print("\n=== Ejemplos cualificados ===")
    for p in ejemplos:
        print(f"  • {p['nombre'][:30]:30} | {p['nicho'][:14]:14} | "
              f"{p['ticket']:5} | {p['servicio_label']} ({p['precio_sugerido']})")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        nombre = sys.argv[1]
        base = _cargar_base()
        ld = next((l for l in base if _norm(l.get("nombre")) == _norm(nombre)), {"nombre": nombre})
        p = cualificar(nombre, ld)
        print(json.dumps(p, indent=2, ensure_ascii=False))
        print("\nGuía de trato:", GUIA_TICKET[p["ticket"]])
    else:
        _resumen()
