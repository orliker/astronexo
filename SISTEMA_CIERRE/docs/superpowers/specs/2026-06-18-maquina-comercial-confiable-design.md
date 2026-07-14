# Máquina comercial confiable AstroNexo

## Objetivo operativo

- Objetivo diario: 20 WhatsApps confirmados.
- Mínimo diario aceptable: 15 WhatsApps confirmados.
- La tarea nunca termina con menos de 15 confirmados.
- Los números inválidos, mensajes rechazados, contradicciones web y fallos transitorios se sustituyen automáticamente.
- La calidad se maximiza priorizando intención, capacidad y evidencia; el volumen mínimo no se consigue inventando hechos ni repitiendo contactos.

## Arquitectura

SQLite en modo WAL será la fuente de verdad. Los JSON actuales quedarán como importación y exportación compatible. Cada campaña, candidato, intento y transición tendrá identificadores estables y constraints únicas.

Estados del contacto:

`discovered → verified → approved → reserved → browser_opened → submitted → confirmed`

Estados alternativos:

- `invalid_whatsapp`
- `rejected`
- `failed_retryable`
- `send_unknown`
- `manual_review`

Estados de campaña:

- `prepared`
- `canary_pending`
- `running`
- `completed` (20 confirmados)
- `completed_degraded` (15–19 confirmados y candidatos agotados con evidencia)
- `partial` (1–14 confirmados; debe continuar)
- `blocked`
- `failed`

## Selección comercial

El ranking deja de llamarse probabilidad hasta estar calibrado:

`ranking = intención 30 + capacidad 25 + dolor 20 + decisor 15 + evidencia 10 - penalizaciones`

Reglas:

- Alto: ranking ≥70, intención ≥12, capacidad ≥15 y dos fuentes.
- Medio: ranking ≥58, dolor verificado y contacto oficial.
- Bajo: campaña de reposición; nunca desplaza un alto/medio disponible.
- Instituciones, cadenas y contactos centrales se penalizan o separan.
- Un teléfono plausible significa contactable, no decisor.
- Web rota exige dos observaciones separadas y clasificación de HTTP/antibot.
- Web desconocida no puede sostener afirmaciones sobre ausencia o fallo.

## Evidencia y copy

Toda observación usada en copy debe guardar:

- `source_url`
- `observed_at`
- `evidence_text`
- `confidence`
- `observation_type`

No se permite “vi una mejora”, “detecté” o “analicé” sin evidencia concreta.

Tono:

- Alto: consultivo, preciso y sobrio.
- Medio: profesional, visual y orientado al proceso.
- Bajo: breve, cercano y fácil de responder.

El CTA depende de la evidencia:

- confirmar la web correcta;
- preguntar cómo gestionan reservas/citas;
- compartir una observación ya preparada;
- enviar captura o preview existente;
- pedir derivación al responsable.

## Envío y reposición

La preparación genera un pool de al menos 40 aprobados cuando sea posible, no solo 20. El sender recorre el pool hasta confirmar 20 o hasta agotar candidatos. Si termina con menos de 15, la campaña queda `partial` y el orquestador ejecuta nueva búsqueda y reposición.

Canary:

1. Health checks.
2. Un envío controlado.
3. Confirmación visual de burbuja saliente y registro.
4. Promoción `1 → 3 → 5 → resto`.
5. Circuit breaker ante sesión caída, duplicado, `send_unknown` o divergencia de contador.

## Health checks

- SQLite íntegro y escribible.
- Fuente fresca y esquema válido.
- Tanda aprobada, checksum válido y pool suficiente.
- Perfil WhatsApp, sesión y selectores.
- Locks con heartbeat.
- DNS/red.
- Groq opcional; nunca bloquea copy determinista ni revisión de respuestas.
- SMTP, IMAP y Telegram independientes.

## Criterio de finalización

- `completed`: exactamente 20 confirmados.
- `completed_degraded`: 15–19 confirmados y no quedan candidatos aprobables tras ampliar búsqueda.
- 0–14 confirmados nunca se marcan como hecho.
- Un estado incierto nunca se reintenta automáticamente sin reconciliación.

## Verificación

- Tests unitarios de ranking, copy, estados e idempotencia.
- Tests de integración con SQLite.
- Tests E2E con navegador simulado.
- Pruebas de caos: crash antes/después de Enter, dos procesos, lock viejo vivo, DNS caído, selector cambiado y registro corrupto.
- Canary real de un mensaje y confirmación visual antes de activar la campaña.

