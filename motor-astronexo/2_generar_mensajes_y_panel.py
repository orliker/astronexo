# -*- coding: utf-8 -*-
"""
PASO 2 - SCORING + MENSAJES + PANEL.
Lee leads_raw.json, puntua cada negocio, genera el mensaje de WhatsApp humano,
el seguimiento y el email, y construye:
  - leads.json   (datos enriquecidos)
  - panel.html   (tu centro de control, abrir con doble clic)

Uso: python 2_generar_mensajes_y_panel.py
"""
import json
import os
import time
import datetime
from pathlib import Path

import config
import mensajes
import personalizar
import secreto
import ia
from core_io import leer_json, escribir_json
from core_log import log
from core_throttle import pausa_humana

AQUI = Path(__file__).parent
ENTRADA = AQUI / "leads_raw.json"
SALIDA_JSON = AQUI / "leads.json"
SALIDA_PANEL = AQUI / "panel.html"
PLANTILLA = AQUI / "panel_template.html"


def _json_para_html(obj):
    """Serializa a JSON seguro para inyectar dentro de <script>.
    Escapa < > & para que un nombre con '</script>' no rompa la pagina (XSS)."""
    return (json.dumps(obj, ensure_ascii=False)
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


def main():
    if not ENTRADA.exists():
        log.info("No existe leads_raw.json. Ejecuta primero: python 1_buscar_leads.py")
        return

    raw = leer_json(ENTRADA, []) or []
    d = secreto.cargar()
    no_ia = os.environ.get("ASTRONEXO_NO_IA") == "1"
    modelo_local = None if no_ia else ia.local_disponible(d)
    # Prueba REAL con REINTENTOS: Groq/Cloudflare a veces bloquea la 1a llamada
    # (error 1010) y se recupera enseguida. Probamos hasta 4 veces antes de
    # rendirnos a plantillas, para no desactivar la IA por un fallo transitorio.
    prueba = None
    if not no_ia and (modelo_local or secreto.tiene_ia(d)):
        for _intento in range(4):
            prueba = ia.generar("Responde solo: ok", temperature=0, d=d)
            if prueba:
                break
            time.sleep(4)
    usar_ia = bool(prueba)
    if usar_ia:
        fuente = ("LM Studio local (" + modelo_local + ")") if modelo_local else "clave cloud"
        log.info("Personalizacion con IA: ACTIVADA via %s", fuente)
    else:
        log.info("Personalizacion con IA: desactivada (sin IA -> plantillas variadas)")
        if secreto.tiene_ia(d) and not modelo_local:
            log.info("  (tienes clave cloud pero no respondio: cuota agotada o sin server local)")

    enriquecidos = []
    n_ia = 0
    for idx, lead in enumerate(raw):
        score, tier, motivos = mensajes.puntuar(lead)
        clave_of, of = mensajes.oferta_de(lead)
        lead["score"] = score
        lead["tier"] = tier
        lead["motivos"] = motivos
        lead["canal"] = lead.get("canal", "whatsapp" if lead.get("tiene_tel") else "ninguno")
        lead["oferta"] = of["nombre"]
        lead["oferta_precio"] = of["precio"]

        # Resiliente: si la IA falla en ESTE lead (Cloudflare 1010, timeout...),
        # NO matamos la corrida -> ese lead usa plantilla y seguimos con el resto.
        p = None
        if usar_ia:
            try:
                p = personalizar.personalizar_lead(lead, d)
            except Exception as e:
                log.warning("   IA fallo en %s (uso plantilla): %s", lead.get("nombre", "?"), e)
                p = None
        if p:
            n_ia += 1
            lead["personalizado"] = True
            lead["mensaje"] = p["whatsapp"]
            lead["email_asunto"] = p["email_asunto"]
            lead["email_cuerpo"] = p["email_cuerpo"]
            lead["seguimiento"] = mensajes.generar_seguimiento(lead, config.SENDER)
        else:
            lead["personalizado"] = False
            lead["mensaje"] = mensajes.generar_mensaje(lead, idx, config.SENDER)
            lead["seguimiento"] = mensajes.generar_seguimiento(lead, config.SENDER)
            lead["email_asunto"] = mensajes.asunto_email(lead)
            lead["email_cuerpo"] = mensajes.cuerpo_email(lead, config.SENDER)

        enriquecidos.append(lead)
        if usar_ia:
            # Pausa corta SOLO si la IA respondio (separar llamadas). Si cayo a
            # plantilla (IA bloqueada), no esperamos: pasamos rapido al siguiente.
            if p:
                pausa_humana(media=3.0, sigma=0.8, minimo=2.0)
            if (idx + 1) % 10 == 0:
                log.info("   personalizados %d/%d (IA ok: %d)...", idx + 1, len(raw), n_ia)
                # Guardado INCREMENTAL cada 10 (lotes): no se pierde el avance y el
                # panel se va actualizando para poder enviar por tandas.
                escribir_json(SALIDA_JSON, enriquecidos + raw[idx + 1:])

    if usar_ia:
        log.info("Mensajes personalizados por IA: %d/%d", n_ia, len(raw))

    # Mejor primero: score alto, contactables
    enriquecidos.sort(key=lambda x: (-x["score"], not x["tiene_tel"]))

    escribir_json(SALIDA_JSON, enriquecidos)

    meta = {
        "total": len(enriquecidos),
        "calientes": sum(1 for l in enriquecidos if l["tier"] == "caliente"),
        "templados": sum(1 for l in enriquecidos if l["tier"] == "templado"),
        "con_tel": sum(1 for l in enriquecidos if l["tiene_tel"]),
        "sender": config.SENDER,
    }

    plantilla = PLANTILLA.read_text(encoding="utf-8")
    # XSS: el JSON se inyecta dentro de <script>; lo escapamos para que un nombre
    # con '</script>' no rompa la pagina ni ejecute codigo.
    html = (plantilla
            .replace("__LEADS_JSON__", _json_para_html(enriquecidos))
            .replace("__META_JSON__", _json_para_html(meta)))
    SALIDA_PANEL.write_text(html, encoding="utf-8")

    log.info("================ LISTO ================")
    log.info("Leads procesados:     %d", meta['total'])
    log.info("  Calientes:          %d", meta['calientes'])
    log.info("  Templados:          %d", meta['templados'])
    log.info("  Contactables (tel): %d", meta['con_tel'])
    log.info("Generado: %s", SALIDA_JSON.name)
    log.info("Generado: %s", SALIDA_PANEL.name)
    # ====== MODULO TRABAJADOR AUTONOMO ======
    reporte = [f"# Reporte de tu Trabajador Autonomo - {datetime.date.today()}"]
    reporte.append("\n¡Jefe! Aquí tienes los clientes de mayor valor que encontré hoy pero que, por no tener correo visible o requerir contacto especial, necesitas atacar tú directamente a mano. **Te dejé todo preparado:**\n")
    
    for l in enriquecidos:
        if l["tier"] == "caliente" and l["canal"] == "whatsapp":
            reporte.append("---")
            reporte.append(f"### 🔥 {l['nombre']} ({l['nicho'].upper()})")
            reporte.append(f"- **Ciudad:** {l['ciudad']}")
            reporte.append(f"- **Por qué es mina de oro:** {', '.join(l['motivos'])}")
            reporte.append(f"- **Problema:** {l.get('web_estado', 'sin_web').upper()}")
            
            recomendacion = l.get("accion_recomendada", "")
            if recomendacion:
                reporte.append(f"\n💡 **Mi recomendación para ti:** {recomendacion}")
            
            reporte.append(f"\n📞 **WhatsApp:** `+{l['telefono']}`")
            reporte.append(f"📱 **Mensaje listo para que copies y pegues:**")
            reporte.append(f"> {l['mensaje']}\n")
            
    if len(reporte) > 2:
        (AQUI / "REPORTE_TRABAJADOR.md").write_text("\n".join(reporte), encoding="utf-8")
        log.info("[+] REPORTE_TRABAJADOR.md generado (tareas manuales de alto valor).")
    # ========================================

    log.info(">> ABRE panel.html con doble clic para empezar a contactar.")


if __name__ == "__main__":
    main()
