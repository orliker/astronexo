# Motor AstroNexo — Guía del sistema (v2)

Motor de prospección B2B/B2C: **busca** negocios, los **filtra** por un embudo de
calidad, **personaliza** mensajes y **contacta** por email y WhatsApp. Tú solo
cierras las ventas de los que respondan interesados.

> **Lo primero (seguridad).** Antes de usar nada, lee la sección [Seguridad](#seguridad-haz-esto-hoy).

---

## Cómo arrancar (lo único que necesitas)

**Doble clic en `INICIAR_ASTRONEXO.bat`.** Eso es todo. Ese ejecutable:
1. Detecta el Python correcto de tu PC (evita el stub roto de Microsoft Store que da "Permission denied").
2. La primera vez, instala solo las dependencias necesarias.
3. Corre el ciclo completo: buscar clientes → escribir mensajes → enviar emails → enviar WhatsApp.
4. Te abre `panel.html` y `bandeja.html` al terminar.

Para las 2 tandas automáticas (10:00 y 16:30), programa `autopiloto_diario.bat` en el
Programador de tareas de Windows (corre en silencio y registra todo en `autopiloto.log`).

> Nota técnica: tu PC tiene el alias roto de Python de Microsoft Store primero en el PATH.
> Por eso los `.bat` detectan el Python real en `%LOCALAPPDATA%\Python\bin`. Si algún día
> reinstalas Python, no hace falta tocar nada: la detección lo encuentra solo.

## Flujo en 4 pasos

```
1_buscar_leads.py            ->  leads_raw.json    (scraper + embudo 5000→100→top-N)
2_generar_mensajes_y_panel.py->  leads.json + panel.html  (scoring + IA + mensajes)
enviar_emails.py             ->  envía emails (warm-up, límites, anti-spam)
3_enviar_automatico.py       ->  envía WhatsApp (humanizado, límites, kill-switch)
auto_responder.py            ->  lee respuestas, contesta con IA, escala "calientes" a bandeja.html
```

### El embudo de calidad (lo que pediste)
El scraper trae muchos negocios y los reduce en 3 etapas, **mostrando los descartes**:
- **Etapa 1 — Crudo:** todo lo encontrado en las ciudades del día.
- **Etapa 2 — Útiles:** filtro duro (con nombre, contactable, nicho válido, no repetido).
- **Etapa 3 — Excelentes:** los de mayor *score* (top-N configurable). Son los que se contactan.

### Mezcla de canal 70/30 (con WhatsApp garantizado)
El embudo reparte **~70% email / ~30% WhatsApp**, reservando WhatsApp a los leads
de mayor score (convierte más). Si falta de un canal, se rellena con el otro: no se
descartan buenos leads. Ajustable en `config.py` (`RATIO_EMAIL`, `RATIO_WHATSAPP`).

### Tickets pequeños → grandes (de 79€ a ~500€)
El scoring **prioriza los clientes de ticket alto** (startups, software, agencias,
consultoras, e-commerce, inmobiliarias premium → oferta "Plataforma a Medida desde
500€") por encima de los locales pequeños (restaurante, tatuaje, barbería → 79-169€).
Así el embudo te trae primero los clientes que dejan más dinero, sin renunciar a los
pequeños. Los nichos y sus ofertas están en `config.py` (`NICHOS`) y `ofertas.py`.

### Memoria: cola de leads + registro de contactos
- **Cola (`cola_leads.json`):** el scraper verifica más leads buenos de los que caben
  en el cupo diario. Los que sobran (ya verificados) se guardan y la **siguiente ronda
  los usa primero**, sin re-scrapear ni re-verificar → arranca más rápido. Caducan a los
  5 días (su web pudo cambiar). Si la cola llena el cupo, ese día no scrapea: envía directo.
- **Registro (`contactos.json`):** historial **permanente** de a quién se contactó de
  verdad (email/WhatsApp), por qué canal, cuándo, y su estado (contactado → respondió →
  interesado / descartado). Sirve para **no repetir contacto nunca** y saber qué negocios
  funcionan. El auto-responder actualiza el estado solo cuando responden.

### Velocidad
La verificación de webs usa método rápido en paralelo (24 hilos) y verifica hasta
`MAX_VERIFICAR_WEBS` (600) priorizando los de más valor. Una ronda completa tarda
minutos, no horas. La consola sale limpia (warnings técnicos silenciados).

### Lunes a lunes (7 días) con detección de fin de semana
El bot opera **los 7 días**. En **sábado y domingo** el scraper filtra automáticamente
para quedarse solo con negocios que **abren/responden en finde** (hostelería, estética,
ocio, tatuaje…) y excluye las oficinas B2B cerradas que no leerían hasta el lunes.
Lógica en `core_throttle.es_fin_de_semana` + `core_validacion.abre_en_finde`.

### Idioma correcto SIEMPRE (nunca portugués a un holandés)
`core_idioma.py` detecta el idioma por **prefijo telefónico** (+31→holandés, +49→alemán…)
y por **país/ciudad**. Cubre pt, es, en, it, fr, de, nl. El mensaje se escribe en el
idioma del lead; si no hay plantilla sin-IA para ese idioma, cae a inglés (nunca a
portugués/español por error). La IA recibe una orden tajante en el propio idioma.

### Estrategia según el tamaño del cliente
- **Negocio local pequeño/mediano** → tono **cercano**, "amigo del barrio que sabe de esto".
- **Empresa B2B grande** (startup, software, agencia, consultora, inmobiliaria premium)
  → tono **profesional y de autoridad**, de socio técnico a socio.
- **Previews/demos**: solo se ofrecen cuando **conviene** (negocio sin web / web caída, o
  local visual). A B2B grande **no** se le ofrece demo en el primer mensaje (esperan
  conversación, no una demo genérica que quizá ni miran).
- **Dinero**: jamás en el primer contacto. **IA**: jamás mencionada, en ningún caso.
- Cada mensaje es **único y 100% personalizado** (imposible que dos sean iguales).

Todo esto está en `personalizar.py` (`_registro_de`, `_conviene_preview`) y documentado
en `ESTRATEGIA_MERCADO.md` (análisis de competencia + nuestra identidad diferencial).

### Frescura y anti-basura (nada de negocios cerrados ni contactos muertos)
Cada lead pasa por `core_validacion.py` antes de contactarlo:
- **Negocio cerrado** (tags OSM `disused:`/`was:`/`abandoned:`) → descartado.
- **Web viva HOY**: se verifica con Scrapling que carga de verdad (no un dominio caído).
- **Email**: formato válido + se descartan genéricos inútiles (noreply, info@example…)
  + **verificación DNS** de que el dominio recibe correo (MX/A). Si el dominio está
  muerto y hay teléfono, el lead se reasigna a WhatsApp. (No se sondea el buzón concreto
  por SMTP a propósito: da falsos negativos y tiraría leads buenos.)
- **Teléfono**: formato E.164 plausible; los inválidos se limpian.
- **Email B2B**: si una empresa tiene web pero no email, `core_fuentes.py` visita su
  web (home + páginas de contacto) para sacar su email real.

---

## Las 2 tandas diarias (automatización)

Horas recomendadas: **10:00** (media mañana, ya pasaron el inbox urgente) y
**16:30** (bajón post-comida). Programa con el **Programador de tareas de Windows**
(Task Scheduler), un `.bat` por tanda:

**Tanda mañana (10:00)** — buscar + preparar + primer envío:
```bat
cd /d "C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo"
python 1_buscar_leads.py
python 2_generar_mensajes_y_panel.py
python enviar_emails.py
python 3_enviar_automatico.py
```

**Tanda tarde (16:30)** — segundo envío + gestionar respuestas:
```bat
cd /d "C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo"
python enviar_emails.py
python 3_enviar_automatico.py
python auto_responder.py
```

> El tope diario se acumula entre las dos tandas: si la mañana ya envió parte del
> cupo, la tarde solo envía lo que falta. Nunca pasa del límite diario.

> Los envíos **respetan horario comercial (9–21h, lun–sáb)** y los **límites diarios**
> aunque ejecutes varias veces: nunca pasan del tope, así que es seguro repetir.

`auto_responder.py` conviene correrlo también cada cierto tiempo (p. ej. cada hora)
para responder rápido a quien conteste.

---

## Límites y antibloqueo (config.py)

| Parámetro | Valor por defecto | Qué hace |
|-----------|-------------------|----------|
| `OBJETIVO_DIARIO_TOTAL` | 162 | Meta de comunicaciones/día (email + WhatsApp) |
| `ENVIO_MAX_DIA_EMAIL` | 150 | Tope de emails/día (el warm-up lo limita al principio) |
| `EMAIL_WARMUP` | True | Empieza en 10/día y sube +10/día (Gmail no sospecha) |
| `WHATSAPP_MAX_DIA` | 12 | Tope de WhatsApp/día (canal sensible) |
| `RATIO_EMAIL / RATIO_WHATSAPP` | 0.70 / 0.30 | Mezcla de canal objetivo |
| `TOP_N_EXCELENTES` | 170 | Cuántos "excelentes" selecciona el embudo |
| `COOLDOWN_CIUDAD_DIAS` | 7 | No re-rascar una ciudad hasta pasados N días |

> **AVISO sobre 162 emails/día:** desde una **Gmail personal** y en frío, ese
> volumen es agresivo: Gmail puede mandarte a spam o suspender la cuenta. El
> warm-up sube poco a poco para amortiguarlo, pero para sostener 150/día de verdad
> necesitas un **dominio propio** con SPF/DKIM/DMARC (ej. `contacto@ejemplo.com`).
> Mientras uses Gmail, considera bajar `ENVIO_MAX_DIA_EMAIL` a ~40-50.

**Cómo funciona el antibloqueo** (módulo `core_throttle.py`):
- Pausas **gaussianas** (irregulares como un humano), no intervalos fijos.
- **Horario comercial** obligatorio.
- **Warm-up** de email gradual.
- **Kill-switch**: si hay 3 fallos seguidos, para la tanda (probable challenge) y avisa.
- WhatsApp con pausas largas (media ~90s) y tope bajo.

> **Honestidad sobre WhatsApp:** automatizar WhatsApp en frío va contra sus términos y
> **ningún** método lo hace 100% seguro. Esto reduce mucho el riesgo, pero usa un número
> que no te importe perder. Si ves un "challenge", el kill-switch ya habrá parado.

---

## Seguridad (haz esto HOY)

1. **Rota las credenciales** que estaban en texto plano (asume comprometidas):
   - App Password de Gmail → https://myaccount.google.com/apppasswords (borra y crea nueva).
   - API key de Groq → consola de Groq, regenera.
   - Contraseña de Instagram → cámbiala y activa 2FA.
2. **Mueve `secreto.env` fuera del repo** a `C:\Users\orlai\.astronexo\secreto.env`.
   El motor lo lee de ahí automáticamente. Luego borra el `secreto.env` local.
3. **Borra `Perfil_Bot/`** del proyecto (contiene cookies/sesiones). Ya está en `.gitignore`.
4. El `.gitignore` ya excluye credenciales, datos de leads y el perfil. No subas nada sin él.

Mejoras de seguridad ya aplicadas en el código: XSS escapado en `panel.html`/`bandeja.html`,
mitigación de *prompt-injection* en el auto-responder, escritura **atómica** de JSON
(no se corrompe la campaña si se corta), y logging real (`motor.log`) en vez de errores tragados.

---

## La simulación (¿3.000 €/mes?)

```
python simulador.py        ->  simulacion_resultado.md
```

**Importante y honesto:** ninguna simulación puede *garantizar* 3.000 €/mes. Lo que hace
`simulador.py` es **calcular qué condiciones harían falta** (cuántos envíos/día, qué % de
respuesta, interés y cierre) y decirte si es realista con 70 o 140 envíos/día. También
**compara variantes de copy (A/B)** y te da la mejor como punto de partida.

El motor controla **volumen y calidad de lead**. El **cierre depende de ti**.

---

## Ideas para subir el win-rate (mejoras futuras opcionales)

- **Seguimiento automático (follow-up):** quien no responde en 2–3 días recibe el
  `seguimiento` (ya generado en `leads.json`). Hoy se prepara pero no se envía solo:
  un script `seguir.py` que lo dispare subiría respuestas notablemente.
- **A/B real en producción:** enviar 2 variantes de copy a partes iguales y medir
  respuestas reales en `campana.json` para quedarte con la ganadora de verdad.
- **Enriquecer el lead con su web:** ya detectamos "sin web/caída/lenta"; mencionar el
  detalle concreto (título de su web, su ciudad) sube la personalización y el reply-rate.
- **Dominio propio para email** (`contacto@ejemplo.com` con SPF/DKIM/DMARC): mejor
  entregabilidad que Gmail y elimina el riesgo de suspender tu cuenta personal.
- **Métricas:** un pequeño panel que lea `campana.json` y muestre reply-rate, interesados
  y "coste por interesado" por nicho/ciudad, para enfocar el scraper donde más convierte.
- **Prueba social en el copy:** la variante `C_prueba_social` ganó en el A/B simulado;
  cuando tengas 1–2 casos reales, mételos en los mensajes.
