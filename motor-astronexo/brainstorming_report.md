# Reporte de Brainstorming: Expansión de Canales de Visibilidad y Captación

## Estado Actual
El motor AstroNexo actualmente extrae leads utilizando OpenStreetMap (vía Overpass API y Nominatim) y DuckDuckGo (búsqueda web superficial). Aunque es funcional, OpenStreetMap carece de muchos negocios locales que no actualizan sus datos en mapas colaborativos, y las búsquedas genéricas de DuckDuckGo pueden ser ruidosas.

## 3 Ideas de Expansión de Alto Impacto (Costo Cero)

### 1. Extracción de Leads B2B en Google Maps (Selenium/Playwright)
**Descripción:** Automatizar un navegador web en modo "headless" (invisible) usando Playwright para buscar directamente en Google Maps (ej. "clínicas dentales en Madrid"). El sistema extrae el nombre del negocio, URL web, teléfono y calificación directamente de los resultados del mapa.
**Ventajas:** Google Maps es el directorio comercial más completo del mundo. Obtiene datos extremadamente precisos de los negocios locales más activos.
**Implementación:** Usar `playwright` (ya instalado en el entorno) para interactuar con la página y saltar el banner de cookies.

### 2. Scraping de Perfiles de LinkedIn B2B vía Dorks
**Descripción:** Utilizar DuckDuckGo HTML scraping (sin usar la librería inestable, directamente mediante peticiones HTTP) para buscar `site:linkedin.com/in/ "CEO" OR "Fundador" "Ciudad"`.
**Ventajas:** Excelente para ventas de muy alto ticket a nivel B2B empresarial (agencias, SaaS), llegando directamente al tomador de decisión.
**Implementación:** Fácil de programar mediante `urllib` y parseo de HTML. Sin riesgo de bloqueo de cuenta de LinkedIn ya que no requiere login.
**Desventajas:** Rara vez incluye el teléfono o correo electrónico; requiere adivinar el correo con patrones (ej. `contacto@ejemplo.com`), lo cual baja la tasa de conversión en este sistema automatizado actual.

### 3. Publicación de Visibilidad Automatizada en Directorios (Yelp / Foursquare)
**Descripción:** Un bot que utiliza Playwright para navegar a páginas de directorios de negocios locales, o grupos públicos, y postea el servicio de AstroNexo o raspa negocios de esas listas.
**Ventajas:** No solo capta leads, sino que inyecta visibilidad directamente (Outbound activo).
**Desventajas:** Muy frágil a cambios en la interfaz de los sitios web y alto riesgo de baneos de IPs si se automatiza el login.

---

## Idea Seleccionada y Justificación
**Idea ganadora:** Extracción de Leads B2B en Google Maps mediante Playwright.

**Por qué:** 
1. Impacto masivo en el volumen de leads en comparación con OpenStreetMap.
2. Perfecta alineación con la base actual de clientes (negocios locales).
3. Obtiene el "teléfono" directo, que es el dato de mayor conversión en el sistema AstroNexo actual (`2_generar_mensajes_y_panel.py`).
4. Es completamente gratuito (Costo 0) y Playwright ya está instalado en el sistema, lo que reduce la fricción técnica.

## Estrategia de Implementación

**Módulo:** `expansion_marketing.py`
1. Se inicializa Playwright de forma síncrona en modo `headless=True`.
2. Se navega a `https://www.google.com/maps/search/{nicho}+en+{ciudad}`.
3. Se acepta el diálogo de cookies si existe (`button:has-text("Aceptar todo")`).
4. Se espera a que carguen los resultados (`a[href*="/maps/place/"]`).
5. Opcionalmente se hace scroll en el panel lateral para cargar más de 8 resultados.
6. Se extraen los nombres, enlaces de Google Maps, y si es posible la web (usando selectores robustos).
7. Se retornan en una lista de diccionarios que respete el esquema actual (`id`, `nombre`, `telefono`, `web`, `nicho`, etc.) para no romper nada.

**Prueba:** `verificar_expansion.py`
1. Se llama directamente a la función de `expansion_marketing.py` con una consulta pequeña ("Agencia de marketing en Valencia").
2. Se imprime el número de leads encontrados.
3. Se valida con `assert` que al menos se extraiga un lead válido con un nombre y enlace, terminando con `exit code 0` sin gastar ni un token de IA.
