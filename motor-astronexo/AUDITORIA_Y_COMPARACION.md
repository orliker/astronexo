# Auditoría del Motor v2 + comparación con el bot anterior

*Generado tras la reescritura. El bot anterior está intacto en
`..\motor-astronexo_BACKUP_20260606_175210` por si quieres volver.*

---

## 1) Estado del código nuevo (auditoría)

| Comprobación | Resultado |
|--------------|-----------|
| Compila todo (21 módulos `.py`) | ✅ Sin errores |
| Imports en runtime | ✅ Todos cargan |
| Filtros de frescura (email/tel/cerrado) | ✅ Tests pasan |
| Resolución MX / verificación SMTP | ✅ Operativo (probado contra Gmail) |
| Embudo 3 etapas en real (Braga: 134→20→20) | ✅ Funciona |
| Priorización B2B sobre local | ✅ Agencias (score 84) por encima de barberías |
| XSS en `bandeja.html` / `panel.html` | ✅ Escapado (test con `<script>`/`<img onerror>`) |
| Prompt-injection en auto-responder | ✅ Mitigado |
| Mezcla de canal + tope WhatsApp | ✅ Respeta el límite siempre |
| Warm-up de email | ✅ 10 → +10/día → techo |
| Copy sin IA / sin precio | ✅ Verificado (falsos positivos: "ideias", "faria") |
| Simulación honesta | ✅ Realista alcanzable (105 de 162) |

**Cosas que dependen de ti, no del código** (ya avisado):
- Rotar las credenciales cuando quieras (dijiste que son temporales).
- Si usas Gmail personal, considera bajar `ENVIO_MAX_DIA_EMAIL` (150 es agresivo en frío).
- `duckduckgo_search` avisa que se renombró a `ddgs`; funciona igual, es solo un warning.

---

## 2) Comparación: bot nuevo (v2) vs bot anterior (backup)

### Métricas duras
| | Anterior | Nuevo (v2) |
|---|---|---|
| Módulos compartidos (`core_*`) | 0 | **7** |
| `print()` en archivos de envío | 55 | **0** (todo a `motor.log`) |
| Escritura de JSON | Directa (se corrompe si se corta) | **Atómica** (`.tmp` + replace) |
| Verificación de buzón de correo | ❌ No | ✅ **SMTP sin enviar** |
| Filtro de negocios cerrados | ❌ No | ✅ Tags OSM `disused/was/abandoned` |
| Nichos objetivo | 9 | **13** (con B2B de ~500€) |
| Ofertas | 6 (tope 199€) | **8** (hasta "desde 500€") |

### En qué es MEJOR el nuevo, punto por punto

**Scraper / calidad de leads**
- **Verifica que el buzón de correo existe** (ping SMTP sin enviar). El viejo escribía
  a cualquier email que encontrara, vivo o muerto. → *No más correos rebotados.*
- **Descarta negocios cerrados** por tags OSM. El viejo los contactaba igual.
- **Verifica que la web carga HOY con Scrapling** (navegador real anti-bot). El viejo
  usaba `urllib` plano → muchas webs tras Cloudflare salían "caídas" por error.
- **Harvesting de email B2B**: si una empresa tiene web sin email, visita su web para
  sacar el de contacto real. El viejo no lo hacía.
- **Limpia la basura**: emails genéricos (noreply, info@example) y teléfonos con
  formato inválido se descartan. El viejo los dejaba pasar.

**Clientes grandes (~500€)**
- Nuevos nichos: startups, software, agencias, consultoras, e-commerce, inmobiliaria
  premium, hoteles. El scoring los **prioriza** sobre los locales pequeños.
- Oferta "Plataforma a Medida desde 500€" → bajas las ventas necesarias de 21 a ~14/mes.

**Copy (el tono "amigo y vecino")**
- System prompt reescrito: cálido, vecino cercano, interés genuino, **cero precio**,
  **cero mención de IA jamás**, cierre con pregunta suave. El viejo era más "boutique
  premium / capacidad ilimitada" (más vendedor, menos cercano).

**Antibloqueo**
- Pausas **gaussianas** (irregulares) vs intervalos fijos del viejo (detectables).
- **Horario comercial** obligatorio (el viejo enviaba a cualquier hora).
- **Warm-up** de email (el viejo arrancaba a tope desde el día 1 → riesgo de spam).
- **Kill-switch**: para la tanda tras 3 fallos seguidos (el viejo seguía golpeando).
- WhatsApp: quité el `pyautogui.press("enter")` y el `Ctrl+W` a ciegas del viejo
  (cerraban ventanas al azar); ahora cierre controlado.

**Seguridad**
- XSS cerrado en los HTML generados (el viejo inyectaba el texto del cliente crudo).
- Prompt-injection mitigado en el auto-responder (el viejo metía el texto del cliente
  directo en el prompt de la IA que responde y envía sola).
- `secreto.py` lee de fuera del repo y usa `python-dotenv` (el viejo, parser frágil).

**Robustez / mantenibilidad**
- Logging real a fichero vs `print` que se pierden.
- JSON atómico: no se corrompe la campaña si el proceso muere a mitad.
- Sin duplicación: `core_red`/`core_io` reemplazan los `http_get`/`http_post` que
  estaban copiados (y divergían) en dos archivos. Adiós al `__import__("ia")`.

### En qué NO cambió (o el viejo ya estaba bien)
- La estructura del pipeline en 4 pasos es la misma (mantuve tu flujo).
- El scraper base de OSM (Nominatim + Overpass) ya era sólido; lo reusé.
- El panel y la bandeja HTML conservan tu diseño; solo se les añadió el escape.

### Lo único donde el viejo "hacía más" (a propósito lo quité/cambié)
- El viejo intentaba **publicar en Instagram** automáticamente. Lo dejaste desactivado
  por tu decisión, así que queda fuera (esos archivos no se tocaron).
- El viejo enviaba WhatsApp **sin límite ni horario**. Eso no es "hacer más", es
  "quemar el número más rápido"; el nuevo lo limita a propósito.

---

## Veredicto

El nuevo motor hace **lo mismo que el viejo y bastante más**, con dos diferencias que
importan para tu objetivo de ingresos:
1. **Leads más frescos y de mayor valor** (buzón verificado, no cerrados, B2B priorizado).
2. **Menos riesgo de quemar cuentas** (warm-up, horario, pausas humanas, kill-switch).

La única cosa que el viejo "hacía y el nuevo no" es enviar sin frenos — y eso era un
bug de seguridad disfrazado de feature.
