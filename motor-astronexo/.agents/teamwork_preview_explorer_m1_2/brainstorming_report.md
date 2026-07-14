# Reporte de Brainstorming: Expansión de Canales de Captación

## Estado Actual
Actualmente, el sistema AstroNexo utiliza OpenStreetMap (Overpass API) y DuckDuckGo para encontrar prospectos. Aunque esto es gratuito, tiene limitaciones significativas:
1. **Baja densidad B2B:** OpenStreetMap es excelente para calles y restaurantes, pero carece de datos actualizados y densos sobre startups, agencias de marketing y empresas de software.
2. **Falta de señales de calidad:** No hay forma de saber si un negocio es próspero o si tiene clientes descontentos (carece de reseñas).

Para captar clientes de alto valor (Tickets Grandes definidos en `config.py`), necesitamos nuevas fuentes de leads y canales de visibilidad que operen a costo cero.

## 3 Ideas de Expansión de Alto Impacto

### 1. Extracción Avanzada de B2B en Google Maps (Selenium)
**Descripción:** Construir un scraper local usando Selenium que navegue por Google Maps buscando nichos específicos (ej. "agencia de marketing en Madrid"). El bot hace scroll automático en los resultados y extrae perfiles completos.
**Ventajas:** El directorio más grande del mundo. Contiene información crítica como valoraciones (empresas con bajas valoraciones necesitan urgentemente mejorar su presencia digital/sistemas) y enlaces a sitios web que pueden ser escaneados.
**Costo:** $0 (Selenium).

### 2. Scraping y Outreach en LinkedIn para Tomadores de Decisiones
**Descripción:** Usar DuckDuckGo (site:linkedin.com/in/) para localizar perfiles de "CEO", "Founder", o "Director de IT" en nichos específicos, y luego usar Selenium con un perfil de navegador local logueado para visitar sus perfiles y extraer su información de contacto (o preparar la pantalla para enviar un mensaje directo).
**Ventajas:** Acceso directo a quienes toman decisiones de tickets altos.
**Desventajas:** Alta probabilidad de bloqueo temporal de cuenta de LinkedIn si no se implementan esperas aleatorias y rotación severa de proxies. Mayor fricción técnica.

### 3. SEO Automatizado: Generación de Artículos Inbound
**Descripción:** Utilizar modelos LLM locales (o la cuota actual si se integrara) para generar artículos de blog (ej. "Por qué tu inmobiliaria necesita un CRM a medida") y publicarlos automáticamente en un blog de AstroNexo (WordPress/Blogger/Dev.to) vía herramientas gratuitas o requests HTTP.
**Ventajas:** Visibilidad orgánica a largo plazo. Trae leads cualificados ("inbound") en lugar de perseguirlos ("outbound").
**Desventajas:** Los resultados tardan meses en notarse. No genera leads inmediatos.

## Idea Seleccionada y Justificación
**Selección:** **1. Extracción Avanzada de B2B en Google Maps (Selenium)**

**Justificación:**
Ofrece el mejor equilibrio entre **impacto inmediato** (leads instantáneos), **calidad B2B** (esencial para vender software de alto ticket a agencias o inmobiliarias), y **factibilidad técnica** (Selenium puede navegar Google Maps sin requerir cuentas logueadas, reduciendo drásticamente el riesgo de bloqueos comparado con LinkedIn). Además, se integra directamente en el inicio del embudo (`1_buscar_leads.py`), enriqueciendo el `leads_raw.json` y aprovechando todo el sistema de generación de mensajes y paneles (demos) que ya existe.
