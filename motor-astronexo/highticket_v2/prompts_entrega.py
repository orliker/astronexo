# -*- coding: utf-8 -*-
"""
PROMPTS-MAESTRO DE ENTREGA — lo que pegas en Claude Code para CONSTRUIR el
servicio vendido, cuando el cliente cierra. Deterministas, 0 tokens, datos reales
del lead. Coste de APIs = lo paga el cliente en el setup.

prompt_de_entrega(clave_servicio, lead, aud, perfil) -> str listo para pegar.
"""


def _ctx(lead, perfil):
    return (f"- Cliente: {lead.get('nombre','')} ({lead.get('nicho','')}, "
            f"{lead.get('ciudad','')})\n"
            f"- Web: {lead.get('web','')}\n"
            f"- Que hace: {perfil.get('que_hace') or 'ver su web'}\n"
            f"- Servicios: {', '.join(perfil.get('servicios', [])[:5]) or 'ver su web'}\n"
            f"- Idioma: {perfil.get('idioma') or 'es'}")


def _agente_voz(lead, aud, perfil):
    return f"""# CONSTRUIR: Agente de voz IA 24/7 para {lead.get('nombre','')}
# Pegalo en Claude Code (Antigravity/terminal). Sigue el orden tal cual.

Eres el ingeniero de AstroNexo Studio. Vas a construir, en una sesion, un sistema
de agente de voz IA para este cliente. NO inventes datos del negocio.

## CONTEXTO DEL CLIENTE
{_ctx(lead, perfil)}
- Problema que paga: {aud.get('evidencia','')}

## STACK (el cliente paga estas APIs; pidele que cree las cuentas y te de las keys)
- Vapi AI -> voz del agente (recibe y hace llamadas)
- Twilio -> numero de telefono real (con Voice)
- Modal -> alojar las automatizaciones en la nube (URL publica)
- Notion -> CRM (leads, propiedades/servicios, historial de llamadas)
- cal.com -> agendar citas
- Anthropic API -> resumen + score post-llamada

## PASOS (hazlos en este orden, verificando cada uno)
1. Crea el proyecto y un CLAUDE.md con este contexto. Pide y guarda las keys en .env.
2. Arma el backend en Python sobre Modal con estas TOOLS que el agente podra usar:
   a) buscar_servicio/propiedad (consulta el CRM de Notion segun lo que pide el cliente)
   b) guardar_lead (crea el lead en Notion con sus datos)
   c) agendar_cita (cal.com + refleja en Notion)
   d) actualizar_estado_lead (hot/warm/cold + proxima accion)
   e) resumen_postllamada (toma la transcripcion -> Anthropic -> resumen + score -> Notion)
3. Crea las 3 bases de datos en Notion (LEADS, CATALOGO, LLAMADAS) via su API/MCP.
   Recuerda dar permiso a la integracion sobre cada pagina nueva.
4. Despliega las tools en Modal (URL publica) y verifica con tests.
5. Crea el agente INBOUND en Vapi (voz en {perfil.get('idioma') or 'espanol'}, tono de
   recepcionista amable y directa) conectado a las tools de Modal. Prueba con run test.
6. Crea el agente OUTBOUND (mismo cerebro, tono para llamar) + un worker (cron cada hora
   en Modal) que llame a los leads 'pendiente de llamar' del CRM, uno a uno.
7. Conecta el numero de Twilio (SIP trunk) para que sea un numero real.
8. Construye un DASHBOARD de cliente (Next.js + shadcn, tipografia premium) donde el
   cliente vea: leads, nº llamadas, citas agendadas, tasa de exito, temperatura de
   leads, funnel, llamadas recientes, costes; y pueda editar la prompt del agente y
   disparar llamadas, SIN tocar Vapi.

## CALIDAD (innegociable)
- Valida JSON en cada tool; logs de cada llamada (input/output/error) en Notion.
- Limites de llamadas/dia; modo pausa. Prueba: lead bueno, malo, sin telefono, error API.
- Al final verifica el flujo entero como si el cliente lo usara manana.

## ENTREGABLES
- Repo + .env.example, export de agentes Vapi, bases Notion, dashboard desplegado,
  doc de uso de 1 pagina para el cliente, checklist de pruebas con resultado.
"""


def _generico(clave, sv, lead, aud, perfil):
    return f"""# CONSTRUIR: {sv['nombre']} para {lead.get('nombre','')}
# Pegalo en Claude Code. No inventes datos del negocio.

Eres el ingeniero de AstroNexo Studio. Construye el sistema vendido a este cliente.

## CONTEXTO DEL CLIENTE
{_ctx(lead, perfil)}
- Problema que paga: {aud.get('evidencia','')}

## QUE ENTREGAR
{sv['entrega']}

## STACK (coste minimo; APIs de pago las paga el cliente)
{sv['stack_cliente_paga']}

## PASOS
1. Proyecto + CLAUDE.md con este contexto; pide y guarda credenciales en .env.
2. Construye el flujo principal en n8n (o codigo si encaja mejor) que cumpla lo de
   "QUE ENTREGAR", conectando los canales del cliente (web/WhatsApp/email/calendario).
3. CRM/registro minimo en Google Sheets con pestanas ENTRADAS, ESTADOS, LOGS.
4. Validacion JSON en cada paso, logs de cada ejecucion, limites diarios, modo pausa.
5. Panel simple para que el cliente vea cada oportunidad, su estado y proxima accion.
6. Pruebas: entrada buena, basura, duplicado, fuera de horario, error de API.

## ENTREGABLES
- Workflows exportados + instrucciones, Sheet plantilla, doc de uso de 1 pagina,
  checklist de pruebas con resultado. Verifica el flujo entero antes de entregar.
"""


def prompt_de_entrega(clave, sv, lead, aud, perfil=None):
    perfil = perfil or {}
    if clave == "agente_voz":
        return _agente_voz(lead, aud, perfil)
    return _generico(clave, sv, lead, aud, perfil)
