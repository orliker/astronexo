# BANQA Method V6 — Diseño técnico

## Objetivo

Crear una capa comercial aislada que identifique negocios con un patrón parecido a BANQA, documente la evidencia que justifica el contacto, los clasifique como `ENVIAR_HOY`, `GUARDAR` o `DESCARTAR` y redacte mensajes distintos para email, WhatsApp e Instagram.

V6 trabajará únicamente en modo shadow. Podrá leer snapshots JSON o CSV existentes, pero no enviará mensajes, no escribirá en Google Sheets y no modificará los motores V1–V5, Lead Radar V6.2 ni `SISTEMA_CIERRE`.

## Límites de seguridad

- Todo el código nuevo vivirá en `BANQA_METHOD_V6`.
- No habrá imports de SMTP, IMAP, Playwright, WhatsApp Web, Gmail ni APIs de escritura.
- Las salidas se escribirán exclusivamente dentro de `BANQA_METHOD_V6/output`.
- Ningún secreto, token, ID sensible o credencial formará parte de logs o resultados.
- Los datos de entrada no se modificarán en memoria ni en disco.
- Las afirmaciones comerciales deberán estar respaldadas por evidencia estructurada.
- Un lead sin evidencia suficiente nunca será `ENVIAR_HOY`.

## Arquitectura

```text
snapshot JSON/CSV (solo lectura)
          |
          v
normalización + redacción de campos sensibles
          |
          v
enriquecimiento BANQA
  - evidencia
  - señales premium
  - expansión
  - múltiples servicios
  - brecha marca/web
  - confianza y conversión
          |
          v
scoring 0–100 + estados canónicos
          |
          +--> DESCARTAR
          +--> GUARDAR
          +--> ENVIAR_HOY
                     |
                     v
generadores por canal
  - email
  - WhatsApp
  - Instagram
                     |
                     v
validador anti-genérico y anti-afirmaciones
                     |
                     v
output shadow JSON/CSV/Markdown
```

## Modelo de evidencia

Cada evidencia tendrá:

- `evidence_id`
- `kind`
- `text`
- `safe_claim`
- `source_url`
- `confidence`
- `observed_at`

La evidencia puede proceder de una web oficial, Instagram oficial, perfil empresarial, comprobación técnica o campo explícito ya presente en el snapshot. Una inferencia comercial podrá influir en el score, pero no podrá convertirse en una afirmación del mensaje.

## Scoring BANQA

El score total tendrá 100 puntos:

| Dimensión | Máximo |
|---|---:|
| Potencial económico | 20 |
| Encaje premium/visual | 15 |
| Brecha entre marca y web | 15 |
| Expansión o momento comercial | 15 |
| Múltiples servicios/líneas | 10 |
| Necesidad de confianza | 10 |
| Oportunidad de conversión | 10 |
| Acceso al decisor | 5 |

La calidad de evidencia funciona como multiplicador y como puerta de seguridad:

- `ENVIAR_HOY`: score ≥ 75, evidencia ≥ 0,70, al menos dos evidencias utilizables y un ángulo específico.
- `GUARDAR`: score 50–74, o score alto con evidencia todavía insuficiente.
- `DESCARTAR`: score < 50, bloqueo crítico o ausencia total de ángulo específico.

La preview solo se recomendará con score ≥ 80, evidencia ≥ 0,75, al menos dos evidencias y una señal de brecha web, expansión o complejidad de servicios.

## Generación de mensajes

Todos los mensajes consumirán un `MessageBrief` ya validado. Ningún generador investigará ni inventará hechos.

### Email

- 70–120 palabras.
- Observación específica.
- Oportunidad estratégica.
- Presentación breve de AstroNexo.
- Preview o conversación breve.
- Salida sin presión.

### WhatsApp

- Máximo 300 caracteres y cuatro líneas.
- Una observación.
- Una oportunidad.
- Una sola pregunta fácil de responder.

### Instagram

- 180–320 caracteres.
- Referencia al perfil o contraste visual web/Instagram.
- Lenguaje cercano, no reciclado desde WhatsApp.

## Validador

Bloqueará:

- Mensajes sin referencia a evidencia.
- Claims que no aparecen en `safe_claim`.
- Placeholders.
- Frases de IA o marketing genérico.
- CTA agresivo.
- Exceso de longitud.
- Reutilización del mismo texto entre canales.
- Preview en leads no aptos.

## Métricas

El esquema shadow incluirá:

- `sent_at`
- `response_at`
- `conversation_started`
- `call_booked`
- `proposal_sent`
- `closed_won`
- `closed_value`
- `response_rate`
- `conversation_rate`
- `call_rate`
- `proposal_rate`
- `close_rate`

V6 no actualizará estas métricas automáticamente; generará el esquema y calculará agregados sobre snapshots separados.

## Comparación con el sistema actual

El comparador shadow aceptará un snapshot y producirá:

- ranking BANQA;
- estado canónico;
- canal sugerido;
- mensaje validado;
- razones de selección;
- diferencias frente a `probability_score` y `commercial_priority_score` cuando existan.

No escribirá los resultados de vuelta a las fuentes.

## Criterios de aceptación

- BANQA de referencia obtiene score alto y `ENVIAR_HOY`.
- Un negocio genérico sin evidencia obtiene `DESCARTAR`.
- Un lead atractivo pero poco documentado obtiene `GUARDAR`.
- Ningún mensaje puede generarse sin evidencia utilizable.
- WhatsApp es más corto que email.
- Los tres canales producen textos distintos.
- El CTA es suave.
- La preview solo aparece en leads de alto fit.
- La suite existente continúa pasando sin cambios.

