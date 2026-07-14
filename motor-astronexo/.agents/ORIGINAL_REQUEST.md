# Original User Request

## Initial Request — 2026-06-06T10:32:13Z

# Teamwork Project Prompt — Draft

> Status: Launched
> Goal: Teamwork agent executing the Advanced Scraping and Lead Validation System.

Desarrollar un Motor de Extracción y Validación de Leads B2B ultra-robusto. El sistema debe ser capaz de eludir protecciones anti-bots para extraer información pública de alta calidad, y debe incluir un módulo estricto de verificación (Ping/SMTP para correos, validación de formato/existencia para WhatsApp) para garantizar que el 100% de los contactos entregados sean válidos. Además, debe incluir un simulador de estrategias de mercado para optimizar el mensaje de venta High-Ticket (3000€).

Working directory: C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo
Integrity mode: development

## Requirements

### R1. Motor de Scrapeo Avanzado (Anti-Bot Bypass)
Desarrollar un mecanismo de recolección de datos públicos capaz de sortear protecciones de seguridad (Cloudflare, etc.) usando herramientas avanzadas de scraping o cloud bypass para asegurar un flujo constante y fiable de prospectos.

### R2. Sistema de Validación Estricta de Contactos
Construir un verificador que analice la lista obtenida y purgue cualquier contacto inservible. Debe verificar la viabilidad de los correos electrónicos (ej. conexión SMTP sin enviar correo) y la validez de los números de teléfono para WhatsApp, entregando únicamente "joyas" 100% contactables.

### R3. Simulador de Estrategias de Mercado
Diseñar un entorno de simulación donde agentes IA asuman el rol de clientes B2B. El sistema deberá probar diferentes variaciones del mensaje de prospección y medir qué ángulo genera mayor confianza e intención de compra para un servicio de 3000€.

## Acceptance Criteria

### Extracción y Evasión
- [ ] Ejecutar un script de prueba que demuestre la extracción exitosa de 5 negocios desde un entorno web protegido, devolviendo los datos en formato JSON.

### Validación
- [ ] Procesar una lista de 5 correos (incluyendo 2 falsos conocidos) y verificar que el sistema rechaza los falsos y aprueba los reales usando validación SMTP/DNS sin enviar el correo.
- [ ] Validar una lista de 5 números telefónicos demostrando qué formato es válido para WhatsApp.

### Simulación
- [ ] Ejecutar el simulador devolviendo un reporte con 3 estrategias ("A/B/C") de mensajes, indicando un "Win Rate" simulado para cada una en un escenario B2B High-Ticket.
