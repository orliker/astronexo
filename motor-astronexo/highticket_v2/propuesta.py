# -*- coding: utf-8 -*-
"""
GENERADOR DE PROPUESTAS / MINI-AUDITORIAS personalizadas.

Cuando un lead RESPONDE (detectado por IMAP o marcado por boton en Telegram),
este modulo genera en segundos lo que Alex necesita para cerrar:

  1) PROPUESTA.html  — mini-auditoria + plan + precio, diseno premium, lista para
     mandar como link/adjunto o imprimir a PDF (Ctrl+P en el navegador).
  2) respuesta_corta — texto listo para contestar el email/WhatsApp del lead.
  3) guion_llamada   — 5 bullets para la llamada (problema, solucion, precio, piloto).

Todo sale de la auditoria REAL (ht_audit) + IA gratis (Groq). Sin inventar datos,
sin prometer ingresos garantizados. Credito AstroNexo Studio.

Uso directo:
    python highticket/propuesta.py            # genera para todos los marcados "respondio"
    python highticket/propuesta.py <lead_id>  # genera para uno concreto
"""
import datetime as _dt
import html as _html
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
_PADRE = str(AQUI.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

import config
from core_io import escribir_json, leer_json
from core_log import log

try:
    import ia2 as ia
except Exception:
    ia = None

from base import PIPELINE, PROPUESTAS_DIR as CARPETA
CARPETA.mkdir(exist_ok=True)

SENDER = config.SENDER

SYSTEM = (
    "Eres consultor de automatizacion con IA. Escribes propuestas comerciales claras, "
    "concretas y honestas en el idioma indicado. Prohibido: inventar datos del negocio, "
    "prometer ingresos garantizados, sonar a IA. Usa frases cortas. Se especifico."
)


def _idioma(lead):
    pais = (lead.get("ciudad", "") + lead.get("direccion", "") + lead.get("ubicacion", "")).lower()
    if "portugal" in pais:
        return "portugues de Portugal"
    if any(p in pais for p in ("espana", "españa", "spain", "mexico", "colombia",
                               "argentina", "chile", "peru")):
        return "espanol"
    return "ingles"


def _plan_fallback(lead, aud):
    """Plan generico solido si la IA no responde (nunca bloquea)."""
    return {
        "diagnostico": aud.get("evidencia", ""),
        "plan": [
            "Semana 1: conectar los canales de entrada (web, WhatsApp, email) a un sistema unico.",
            "Semana 1-2: agente IA que responde, cualifica y agenda en menos de 5 minutos, 24/7.",
            "Semana 2: panel simple con cada oportunidad, su estado y proxima accion.",
            "Continuo: ajustes, informes mensuales y soporte directo del fundador.",
        ],
        "resultado": ("Ninguna oportunidad se queda sin respuesta y el negocio deja de perder "
                      "clientes por lentitud o falta de seguimiento."),
        "respuesta_corta": (f"Gracias por responder. Preparé una mini-auditoría de "
                            f"{lead.get('nombre')} con lo que vi y un plan concreto. "
                            f"¿Te va bien una llamada de 15 minutos esta semana para enseñártelo?"),
        "guion": [
            f"Problema observado: {aud.get('evidencia','')[:120]}",
            "Que cuesta: oportunidades que se enfrian o se van al competidor que responde antes.",
            f"Solucion: {aud.get('propuesta','')[:140]}",
            f"Inversion: {aud.get('ticket','')} (setup + mensualidad).",
            "Cierre: piloto de 7 dias con una sola automatizacion para verlo funcionando sin riesgo.",
        ],
    }


def _plan_ia(lead, aud):
    if ia is None:
        return None
    idioma = _idioma(lead)
    prompt = (
        f"Negocio: {lead.get('nombre')} ({lead.get('nicho','')}, {lead.get('ciudad','')}).\n"
        f"Problema REAL observado en su web: {aud.get('evidencia','')}.\n"
        f"Solucion que vendemos: {aud.get('propuesta','')}.\n"
        f"Rango de precio: {aud.get('ticket','')}.\n\n"
        f"Genera JSON con estas claves exactas (textos en {idioma}):\n"
        f'  "diagnostico": 2-3 frases sobre el problema y su coste real (sin cifras inventadas),\n'
        f'  "plan": lista de 4 pasos concretos de implantacion (semana a semana),\n'
        f'  "resultado": 1-2 frases del resultado esperado (sin garantizar cifras),\n'
        f'  "respuesta_corta": respuesta al email del lead, max 60 palabras, proponiendo llamada de 15 min,\n'
        f'  "guion": lista de 5 bullets para la llamada (problema, coste, solucion, inversion, piloto 7 dias).'
    )
    try:
        out = ia.generar_json(prompt, system=SYSTEM, temperature=0.5)
    except Exception as e:
        log.warning("IA propuesta fallo: %s", e)
        return None
    if not out or not isinstance(out, dict):
        return None
    needed = {"diagnostico", "plan", "resultado", "respuesta_corta", "guion"}
    if not needed.issubset(out.keys()):
        return None
    return out


_PLANTILLA_HTML = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Propuesta — {nombre}</title>
<style>
  :root {{ --azul:#0e1a2b; --acento:#f5a623; --gris:#6b7280; }}
  * {{ margin:0; padding:0; box-sizing:border-box; }}
  body {{ font-family:Georgia,'Times New Roman',serif; color:#1a1a1a; background:#fff; line-height:1.6; }}
  .pagina {{ max-width:820px; margin:0 auto; padding:48px 40px; }}
  header {{ border-bottom:3px solid var(--azul); padding-bottom:24px; margin-bottom:32px; }}
  .marca {{ font-size:13px; letter-spacing:3px; text-transform:uppercase; color:var(--gris); }}
  h1 {{ font-size:30px; color:var(--azul); margin-top:8px; }}
  .fecha {{ color:var(--gris); font-size:14px; margin-top:4px; }}
  h2 {{ font-size:15px; letter-spacing:2px; text-transform:uppercase; color:var(--acento);
       margin:32px 0 12px; }}
  p, li {{ font-size:16px; }}
  ul {{ padding-left:22px; }} li {{ margin-bottom:8px; }}
  .caja {{ background:#f7f8fa; border-left:4px solid var(--azul); padding:18px 22px; margin:16px 0; }}
  .precio {{ background:var(--azul); color:#fff; padding:22px 26px; border-radius:6px; margin:20px 0;
            font-size:18px; }}
  .precio b {{ color:var(--acento); }}
  footer {{ margin-top:48px; padding-top:20px; border-top:1px solid #ddd; color:var(--gris);
           font-size:13px; }}
  @media print {{ .pagina {{ padding:20px; }} }}
</style></head><body><div class="pagina">
<header>
  <div class="marca">AstroNexo Studio · Automatizacion con IA</div>
  <h1>Mini-auditoría y propuesta para {nombre}</h1>
  <div class="fecha">{fecha} · Preparada por {sender_nombre} · {sender_email}</div>
</header>

<h2>1 · Lo que observamos (datos reales de vuestra web)</h2>
<div class="caja"><p>{diagnostico}</p></div>

<h2>2 · Plan de implantación</h2>
<ul>{plan_lis}</ul>

<h2>3 · Resultado esperado</h2>
<p>{resultado}</p>

<h2>4 · Inversión</h2>
<div class="precio">{ticket} — <b>setup + mensualidad</b>. Incluye soporte directo del fundador.</div>
<p>Si preferís empezar sin riesgo: <b>piloto de 7 días</b> con una sola automatización
funcionando en vuestras cuentas, y decidís después.</p>

<footer>
  {sender_marca} · {sender_web} · {sender_tel}<br>
  Esta propuesta se basa en observaciones públicas de vuestra web. No prometemos cifras
  de ingresos: prometemos un sistema funcionando y medible.
</footer>
</div></body></html>"""


def _slug(s):
    s = re.sub(r"[^\w\s-]", "", s or "propuesta").strip().lower()
    return re.sub(r"[\s_-]+", "-", s)[:50] or "propuesta"


# ============================================================================
# PROMPT PARA LA IA QUE CONSTRUYE EL TRABAJO (Claude Code / Codex / etc.)
# Plantilla determinista con los DATOS REALES del lead: 0 tokens, 0 invencion.
# ============================================================================
def _generar_prompt_ia(lead, aud, perfil, plan):
    nombre = lead.get("nombre", "")
    servicios = ", ".join(perfil.get("servicios", [])[:5]) or "no documentados"
    pasos = "\n".join(f"  {i+1}. {p}" for i, p in enumerate(plan.get("plan", [])))
    if aud.get("angulo") == "automatizacion":
        objetivo = ("Construir el flujo de automatizacion vendido: capturar cada consulta "
                    "entrante, responder/cualificar automaticamente y registrar todo en un "
                    "panel simple para el dueno.")
        stack = ("n8n (self-host o cloud free) como orquestador; Google Sheets como CRM "
                 "minimo; Gmail/WhatsApp del cliente como canales; webhooks para el "
                 "formulario de su web. Sin APIs de pago salvo que el cliente las tenga.")
    else:
        objetivo = ("Construir el sistema Speed-to-Lead vendido: agente que responde en "
                    "menos de 5 minutos 24/7 desde los canales del cliente, cualifica con "
                    "3-4 preguntas y propone/agenda llamada automaticamente.")
        stack = ("n8n como orquestador; webhook del formulario web; WhatsApp (manual-asistido "
                 "o Business API si el cliente la tiene); Gmail SMTP/IMAP; Google Calendar "
                 "para agendar; Google Sheets como registro. Sin APIs de pago salvo acuerdo.")
    return f"""# PROMPT PARA CLAUDE CODE — construir el sistema de {nombre}
# (Generado por AstroNexo Revenue Autopilot. Pegalo tal cual en Claude Code.)

Eres el ingeniero de AstroNexo Studio. Construye el sistema vendido al cliente
"{nombre}" siguiendo EXACTAMENTE este contexto real (no inventes nada del negocio):

## EL CLIENTE (datos verificados de su web)
- Negocio: {nombre} ({lead.get('nicho','')}, {lead.get('ciudad','')})
- Que hace: {perfil.get('que_hace') or 'ver su web'}
- Servicios que ofrece: {servicios}
- Web: {lead.get('web','')}
- Idioma de trabajo: {perfil.get('idioma') or 'es'}

## EL PROBLEMA (medido en su web, es el motivo de la venta)
{aud.get('evidencia','')}

## OBJETIVO DEL SISTEMA A CONSTRUIR
{objetivo}

## PLAN VENDIDO AL CLIENTE (respetalo)
{pasos}

## STACK OBLIGATORIO (coste minimo)
{stack}

## REQUISITOS DE CALIDAD (innegociables)
1. Validacion de datos en cada paso (JSON schemas en n8n); ningun output de IA
   se escribe o envia sin validar.
2. Logs de cada ejecucion (input, output, hora, error) en una pestana LOGS.
3. Modo pausa: el flujo se puede detener desde una celda de control.
4. Limites diarios de envio para proteger los canales del cliente.
5. Aprobacion humana para mensajes sensibles hasta que el cliente autorice autoenvio.
6. Probar con: lead bueno, lead basura, duplicado, fuera de horario y error de API
   antes de declarar terminado.

## ENTREGABLES
- Workflows n8n exportados (.json) + instrucciones de importacion.
- Google Sheet plantilla con pestanas (ENTRADAS, ESTADOS, LOGS).
- Documento corto de uso para el dueno (1 pagina, lenguaje no tecnico).
- Checklist de pruebas ejecutadas con resultado.

Trabaja por fases, ensena el plan antes de ejecutar, y al final verifica todo
end-to-end como si el cliente fuera a usarlo manana por la manana.
"""


# ============================================================================
# CONTRATO DE SERVICIO personalizado (plantilla seria, imprimible).
# ============================================================================
_CONTRATO_HTML = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<title>Contrato de servicios — {nombre}</title>
<style>
  body {{ font-family:Georgia,serif; color:#1a1a1a; line-height:1.7; max-width:780px;
         margin:0 auto; padding:48px 36px; }}
  h1 {{ font-size:22px; text-align:center; letter-spacing:1px; }}
  h2 {{ font-size:15px; margin-top:28px; text-transform:uppercase; letter-spacing:1px; }}
  p, li {{ font-size:15px; }}
  .partes {{ background:#f7f8fa; padding:16px 22px; margin:18px 0; border-left:4px solid #0e1a2b; }}
  .firmas {{ display:flex; gap:60px; margin-top:70px; }}
  .firma {{ flex:1; border-top:1px solid #333; padding-top:8px; font-size:14px; }}
  .nota {{ font-size:12px; color:#6b7280; margin-top:40px; }}
</style></head><body>
<h1>CONTRATO DE PRESTACIÓN DE SERVICIOS<br>DE AUTOMATIZACIÓN E INTELIGENCIA ARTIFICIAL</h1>

<div class="partes">
<p><b>PRESTADOR:</b> {sender_nombre} — {sender_marca}, con email {sender_email}
y teléfono {sender_tel} (en adelante, "el Prestador").</p>
<p><b>CLIENTE:</b> {nombre}, con domicilio en {direccion} (en adelante, "el Cliente").</p>
<p>Fecha: {fecha}</p>
</div>

<h2>1. Objeto del contrato</h2>
<p>El Prestador implementará para el Cliente el siguiente sistema: {objeto}</p>

<h2>2. Alcance del servicio</h2>
<ul>{alcance_lis}</ul>

<h2>3. Precio y forma de pago</h2>
<p>Implantación (setup): <b>{precio_setup}</b>, pagadero 50% a la firma del presente
contrato y 50% a la entrega verificada del sistema.</p>
<p>Mantenimiento mensual: <b>{precio_mensual}</b>, que incluye monitorización,
correcciones, ajustes razonables y soporte directo. Facturado por adelantado cada mes.
Cancelable por cualquiera de las partes con 30 días de preaviso.</p>

<h2>4. Plazos</h2>
<p>El Prestador entregará el sistema en un plazo orientativo de {plazo} días laborables
desde la firma y la recepción de los accesos necesarios. Los retrasos imputables a la
falta de accesos o respuestas del Cliente extienden el plazo proporcionalmente.</p>

<h2>5. Obligaciones del Cliente</h2>
<ul>
<li>Facilitar los accesos necesarios (web, correo, canales) en un plazo razonable.</li>
<li>Designar una persona de contacto para validaciones.</li>
<li>Abonar los pagos en los plazos pactados.</li>
</ul>

<h2>6. Garantía de trabajo y límites</h2>
<p>El Prestador garantiza la entrega de un sistema funcionando y probado conforme al
alcance del punto 2, así como la corrección sin coste de los defectos de implementación
durante los 30 días siguientes a la entrega. El Prestador NO garantiza cifras de
ingresos, volumen de clientes ni resultados comerciales concretos, que dependen de
factores ajenos al sistema.</p>

<h2>7. Confidencialidad y datos</h2>
<p>Ambas partes mantendrán confidencial la información no pública de la otra. El
Cliente es responsable del cumplimiento normativo (incl. RGPD) del uso de los datos
de sus clientes finales; el Prestador configurará el sistema siguiendo instrucciones
razonables del Cliente al respecto.</p>

<h2>8. Propiedad</h2>
<p>Entregado y pagado el setup, el Cliente es titular de los flujos y configuraciones
implantados en sus cuentas. El Prestador conserva la titularidad de sus herramientas,
plantillas y conocimientos previos.</p>

<h2>9. Resolución</h2>
<p>El incumplimiento grave de cualquiera de las partes faculta a la otra a resolver el
contrato con efecto inmediato, sin perjuicio de los importes devengados.</p>

<div class="firmas">
  <div class="firma">El Prestador<br>{sender_nombre}</div>
  <div class="firma">El Cliente<br>{nombre}</div>
</div>

<p class="nota">Documento base de trabajo entre las partes. No constituye asesoría
jurídica; para operaciones de importe elevado se recomienda revisión por un
profesional legal del país correspondiente.</p>
</body></html>"""


def _generar_contrato(lead, aud, plan):
    ticket = aud.get("ticket", "")
    precio_setup = ticket.split("setup")[0].strip(" +-") or ticket
    precio_mensual = ticket.split("+")[-1].strip() if "+" in ticket else "a convenir"
    alcance = plan.get("plan", []) or [aud.get("propuesta", "")]
    alcance_lis = "".join(f"<li>{_html.escape(str(p))}</li>" for p in alcance)
    return _CONTRATO_HTML.format(
        nombre=_html.escape(lead.get("nombre", "")),
        direccion=_html.escape(lead.get("direccion", "") or lead.get("ciudad", "") or "—"),
        fecha=_dt.date.today().strftime("%d/%m/%Y"),
        sender_nombre=_html.escape(SENDER["nombre"]),
        sender_marca=_html.escape(SENDER["marca"]),
        sender_email=_html.escape(SENDER["email"]),
        sender_tel=_html.escape(SENDER["telefono"]),
        objeto=_html.escape(aud.get("propuesta", "")),
        alcance_lis=alcance_lis,
        precio_setup=_html.escape(precio_setup),
        precio_mensual=_html.escape(precio_mensual),
        plazo="10-15",
    )


def generar_para(lead):
    """Genera PROPUESTA.html + PROMPT_IA.txt + CONTRATO.html + textos para un lead."""
    aud = lead.get("ht_audit", {})
    perfil = lead.get("ht_perfil", {}) or {}
    plan = _plan_ia(lead, aud) or _plan_fallback(lead, aud)

    plan_lis = "".join(f"<li>{_html.escape(str(p))}</li>" for p in plan.get("plan", []))
    htmlout = _PLANTILLA_HTML.format(
        nombre=_html.escape(lead.get("nombre", "")),
        fecha=_dt.date.today().strftime("%d/%m/%Y"),
        sender_nombre=_html.escape(SENDER["nombre"]),
        sender_email=_html.escape(SENDER["email"]),
        sender_marca=_html.escape(SENDER["marca"]),
        sender_web=_html.escape(SENDER["web"]),
        sender_tel=_html.escape(SENDER["telefono"]),
        diagnostico=_html.escape(str(plan.get("diagnostico", ""))),
        plan_lis=plan_lis,
        resultado=_html.escape(str(plan.get("resultado", ""))),
        ticket=_html.escape(aud.get("ticket", "")),
    )
    slug = _slug(lead.get("nombre"))
    ruta = CARPETA / f"{slug}.html"
    ruta.write_text(htmlout, encoding="utf-8")

    # PROMPT para la IA que construye el trabajo (Claude Code) — 0 tokens, datos reales.
    # Usa el prompt-maestro del SERVICIO elegido en el catalogo (agente de voz, etc.);
    # si no hay servicio, cae al prompt generico interno.
    ruta_prompt = CARPETA / f"{slug}_PROMPT_IA.txt"
    clave_sv = aud.get("servicio")
    contenido_prompt = None
    if clave_sv:
        try:
            from catalogo import SERVICIOS
            from prompts_entrega import prompt_de_entrega
            sv = SERVICIOS.get(clave_sv)
            if sv:
                contenido_prompt = prompt_de_entrega(clave_sv, sv, lead, aud, perfil)
        except Exception as e:
            log.warning("prompt de entrega del servicio fallo: %s", e)
    if not contenido_prompt:
        contenido_prompt = _generar_prompt_ia(lead, aud, perfil, plan)
    ruta_prompt.write_text(contenido_prompt, encoding="utf-8")

    # CONTRATO personalizado (imprimible / firmable)
    ruta_contrato = CARPETA / f"{slug}_CONTRATO.html"
    ruta_contrato.write_text(_generar_contrato(lead, aud, plan), encoding="utf-8")

    guion = plan.get("guion", [])
    guion_txt = "\n".join(f"  • {g}" for g in guion)
    return {
        "html": str(ruta),
        "prompt_ia": str(ruta_prompt),
        "contrato": str(ruta_contrato),
        "respuesta_corta": str(plan.get("respuesta_corta", "")),
        "guion": guion_txt,
    }


def generar_pendientes(notificar_telegram=True):
    """Genera propuesta para todo lead en estado 'respondio' sin propuesta aun."""
    pipeline = leer_json(PIPELINE, [])
    hechas = 0
    tg = None
    if notificar_telegram:
        try:
            import telegram_center as tg
        except Exception:
            tg = None
    for l in pipeline:
        if l.get("ht_estado") == "respondio" and not l.get("ht_propuesta"):
            log.info("Generando propuesta para %s...", l.get("nombre"))
            try:
                res = generar_para(l)
            except Exception as e:
                log.warning("Propuesta fallo en %s: %s", l.get("nombre"), e)
                continue
            l["ht_propuesta"] = res
            l["ht_estado"] = "propuesta_lista"
            hechas += 1
            if tg:
                tg.enviar_texto(
                    f"📄 <b>Pack de cierre listo para {l.get('nombre')}</b>\n\n"
                    f"<b>Respuesta sugerida (copia y pega):</b>\n{res['respuesta_corta']}\n\n"
                    f"<b>Guión de llamada:</b>\n{res['guion']}\n\n"
                    f"📑 Propuesta: {res['html']}\n"
                    f"🤖 Prompt para Claude Code: {res['prompt_ia']}\n"
                    f"📜 Contrato: {res['contrato']}\n"
                    f"(Abre los .html y Ctrl+P para PDF.)")
    escribir_json(PIPELINE, pipeline)
    log.info("Propuestas generadas: %d", hechas)
    return hechas


if __name__ == "__main__":
    if len(sys.argv) > 1:
        pid = sys.argv[1]
        pipeline = leer_json(PIPELINE, [])
        lead = next((l for l in pipeline if l.get("id") == pid), None)
        if not lead:
            print("Lead no encontrado:", pid)
            sys.exit(1)
        lead["ht_estado"] = "respondio"
        escribir_json(PIPELINE, pipeline)
    n = generar_pendientes()
    print(f"OK: {n} propuestas generadas en {CARPETA}")
