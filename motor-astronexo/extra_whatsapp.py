# -*- coding: utf-8 -*-
"""
Buscador enfocado de leads MOVIL/WhatsApp: barberias, cabeleireiros, estetica,
tatuaje en Porto/Gaia/Matosinhos (esos usan movil, no fijo). Sin web.
Los anade a leads.json como canal 'whatsapp' con mensaje PT listo.
"""
import json
from pathlib import Path

import config
import mensajes
import personalizar
import secreto
import ia
import core_red
from core_io import leer_json, escribir_json
from core_log import log
from core_throttle import pausa_humana

AQUI = Path(__file__).parent
LEADS = AQUI / "leads.json"
HIST = AQUI / "historial_ids.json"

CIUDADES = ["Porto, Portugal", "Vila Nova de Gaia, Portugal", "Matosinhos, Portugal", "Braga, Portugal"]
TAGS = ["shop=hairdresser", "shop=barber", "shop=beauty", "shop=tattoo", "shop=massage"]
NICHO_DE = {"hairdresser": "barberia_peluqueria", "barber": "barberia_peluqueria",
            "beauty": "estetica_belleza", "tattoo": "tatuaje", "massage": "fisio_estetica_avanzada"}


def es_movil(t):
    if t.startswith("351"):
        return t[3:4] == "9"
    if t.startswith("34"):
        return t[2:3] in ("6", "7")
    return False


def normtel(raw):
    d = "".join(c for c in (raw or "").split(";")[0] if c.isdigit())
    if d.startswith(("351", "34")):
        return d
    if len(d) == 9:
        return "351" + d
    return d


def main():
    leads = leer_json(LEADS, []) or []
    tel_existentes = {l.get("telefono") for l in leads}
    hist = set(leer_json(HIST, []) or [])
    nuevos = []
    for ciudad in CIUDADES:
        arr = core_red.get_json(config.NOMINATIM_URL,
                                {"q": ciudad, "format": "json", "limit": 1},
                                ua=config.USER_AGENT)
        pausa_humana(media=1.3, sigma=0.3, minimo=1.1)
        try:
            bb = arr[0]["boundingbox"]
            box = f"({bb[0]},{bb[2]},{bb[1]},{bb[3]})"
        except (TypeError, KeyError, IndexError):
            log.info("   x sin bbox para %s", ciudad)
            continue
        lineas = []
        for spec in TAGS:
            k, _, v = spec.partition("=")
            lineas.append(f'  node["{k}"="{v}"]{box};')
            lineas.append(f'  way["{k}"="{v}"]{box};')
        q = "[out:json][timeout:90];\n(\n" + "\n".join(lineas) + "\n);\nout tags center;"
        resp = core_red.post_mirrors(config.OVERPASS_URLS, q, ua=config.USER_AGENT)
        if not resp:
            continue
        try:
            elementos = json.loads(resp).get("elements", [])
        except Exception as e:
            log.warning("   x JSON invalido: %s", e)
            continue
        for el in elementos:
            tags = el.get("tags", {})
            nombre = tags.get("name")
            if not nombre:
                continue
            web = tags.get("website") or tags.get("contact:website")
            if web:
                continue  # queremos sin web
            tel = normtel(tags.get("phone") or tags.get("contact:phone") or tags.get("contact:mobile"))
            if not tel or not es_movil(tel) or tel in tel_existentes:
                continue
            idd = f'{el.get("type")}/{el.get("id")}'
            if idd in hist:
                continue
            shopv = tags.get("shop", "")
            nicho = NICHO_DE.get(shopv, "barberia_peluqueria")
            lead = {
                "id": idd, "nombre": nombre.strip(), "nicho": nicho,
                "telefono": tel, "telefono_visible": tags.get("phone", ""),
                "web": "", "email": "", "instagram": tags.get("contact:instagram", ""),
                "facebook": "", "direccion": "", "ciudad": ciudad.split(",")[0],
                "ubicacion": ciudad, "tiene_web": False, "tiene_tel": True,
                "tiene_social": bool(tags.get("contact:instagram")), "tiene_email": False,
                "horario": tags.get("opening_hours", ""), "web_estado": "sin_web",
                "canal": "whatsapp",
            }
            tel_existentes.add(tel)
            hist.add(idd)
            nuevos.append(lead)
        pausa_humana(media=1.6, sigma=0.4, minimo=1.2)

    # enriquecer con score/oferta + mensaje PERSONALIZADO con IA (sniper), fallback plantilla
    cred = secreto.cargar()
    usar_ia = secreto.tiene_ia(cred) or bool(ia.local_disponible(cred))
    for i, l in enumerate(nuevos):
        s, tier, mot = mensajes.puntuar(l)
        clave, of = mensajes.oferta_de(l)
        l["score"] = s; l["tier"] = tier; l["motivos"] = mot
        l["oferta"] = of["nombre"]; l["oferta_precio"] = of["precio"]
        p = personalizar.personalizar_lead(l, cred) if usar_ia else None
        if p and p.get("whatsapp"):
            l["personalizado"] = True
            l["mensaje"] = p["whatsapp"]
        else:
            l["personalizado"] = False
            l["mensaje"] = mensajes.generar_mensaje(l, i, config.SENDER)
        l["seguimiento"] = mensajes.generar_seguimiento(l, config.SENDER)
        l["email_asunto"] = ""; l["email_cuerpo"] = ""
        if usar_ia:
            pausa_humana(media=3.0, sigma=0.8, minimo=2.0)  # rate limit Groq

    leads = nuevos + leads
    escribir_json(LEADS, leads)
    escribir_json(HIST, sorted(hist))
    log.info("Nuevos leads MOVIL/WhatsApp (barberia/estetica/tattoo): %d", len(nuevos))
    for l in nuevos[:15]:
        log.info("  %s | %s | %s | %s", l['nombre'], l['nicho'], l['ciudad'], l['telefono'])


if __name__ == "__main__":
    main()
