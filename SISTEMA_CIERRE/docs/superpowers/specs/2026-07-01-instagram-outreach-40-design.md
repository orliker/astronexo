# Diseño: prospección personalizada de 40 negocios por Instagram

## Objetivo

Investigar, diagnosticar y contactar hoy a 40 negocios únicos por Instagram con mensajes breves basados en evidencias observables y una oferta AstroNexo coherente.

## Flujo

1. Reunir prospectos públicos con nombre, handle, sector, ubicación, bio, enlace y señales disponibles.
2. Enriquecer cada prospecto con señales observables de web, conversión, reservas, contacto, prueba social y operación comercial.
3. Separar evidencia de hipótesis. Las afirmaciones requieren evidencia; con confianza inferior a 0,70 el dolor se formula como pregunta.
4. Elegir un único servicio principal: web/conversión, SEO local, reservas y mensajería, llamadas con IA, ecommerce, prospección, aplicación de negocio o automatización.
5. Crear un DM con observación específica, impacto probable, propuesta concreta y CTA de baja fricción.
6. Rechazar mensajes sin evidencia, genéricos, incoherentes, duplicados o dirigidos a handles ya contactados.
7. Enviar progresivamente y registrar cada resultado. Ante una advertencia o restricción de Instagram, detener el envío para proteger la cuenta y conservar la cola.

## Criterios de calidad

- Exactamente 40 envíos nuevos confirmados en el registro del día.
- Cuarenta handles únicos y no contactados previamente.
- Cada registro conserva evidencia, diagnóstico, servicio, confianza y mensaje.
- Ningún mensaje inventa visitas, experiencia personal, métricas, pérdidas o problemas no observados.
- No se prometen rankings, clientes, ingresos ni resultados garantizados.
- El mensaje ofrece una sola solución principal y una sola llamada a la acción.

## Arquitectura

`instagram_research.py` normaliza y enriquece prospectos; `commercial_diagnosis.py` transforma señales en diagnóstico; `cerebro_ia.py` redacta; `message_guard.py` valida; `instagram_bridge.py` crea la cola; AuraMarketer envía y `sent_dms.json` prueba los resultados.

## Verificación

Las pruebas unitarias cubren evidencia, confianza, oferta y controles de mensaje. Antes del envío se genera un informe de 40 candidatos aprobados. Después se comparan el informe, la cola, el log del emisor y `sent_dms.json`; la meta solo se considera cumplida con 40 confirmaciones nuevas.
