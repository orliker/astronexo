# Máquina comercial confiable AstroNexo Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Garantizar 20 WhatsApps confirmados diarios, con mínimo operativo real de 15, reposición automática y selección basada en intención, capacidad y evidencia.

**Architecture:** SQLite WAL será la fuente de verdad para campañas, leads, intentos y eventos. El pipeline se separará en investigación, ranking, preparación con suplentes, health checks, envío canario y orquestación por estados estructurados.

**Tech Stack:** Python 3.14, SQLite 3/WAL, Playwright, unittest, JSON de compatibilidad.

## Global Constraints

- Objetivo 20 confirmados; mínimo 15.
- 0–14 nunca finaliza la tarea.
- Ningún duplicado por teléfono, identidad, canal y campaña.
- Ninguna afirmación comercial sin evidencia registrada.
- Alto y medio siempre preceden a bajo.
- Un crash después de Enter produce `send_unknown`, nunca reenvío automático.
- Los tests no escriben logs ni registros de producción.
- El envío real requiere canary confirmado.

---

### Task 1: Almacén transaccional y máquina de estados

**Files:**
- Create: `campaign_store.py`
- Create: `tests/test_campaign_store.py`

**Interfaces:**
- Produces: `CampaignStore(path)`
- Produces: `create_campaign(date, target=20, minimum=15) -> str`
- Produces: `upsert_candidate(campaign_id, lead) -> str`
- Produces: `transition(candidate_id, expected_state, new_state, evidence=None) -> bool`
- Produces: `campaign_summary(campaign_id) -> dict`

- [ ] Escribir tests que demuestren constraints únicas, transiciones válidas y concurrencia.
- [ ] Ejecutar los tests y confirmar fallo por módulo inexistente.
- [ ] Implementar SQLite WAL, claves únicas y journal de eventos.
- [ ] Verificar tests.

### Task 2: Resultado estructurado y criterio mínimo 15

**Files:**
- Create: `run_result.py`
- Modify: `orquestador.py`
- Test: `tests/test_orchestrator_completion.py`

**Interfaces:**
- Produces: `RunResult(status, target, minimum, confirmed, terminal, remaining, reason_code)`
- Produces: `is_complete() -> bool`

- [ ] Test: 1/20, 9/20 y 14/20 no completan.
- [ ] Test: 15/20 solo completa como degraded si el pool está agotado.
- [ ] Test: 20/20 completa.
- [ ] Sustituir parsing de `HECHO: N` por JSON estructurado.
- [ ] Verificar que el estado diario solo se marca en `completed` o `completed_degraded`.

### Task 3: Pool con suplentes y reposición automática

**Files:**
- Modify: `preparar_tanda_premium.py`
- Create: `replenishment.py`
- Test: `tests/test_replenishment.py`

**Interfaces:**
- Produces: `prepare_pool(objective=20, minimum=15, reserve=25) -> list[dict]`
- Produces: `needs_replenishment(summary) -> bool`

- [ ] Test: 20 candidatos con 6 inválidos deben buscar suplentes hasta lograr al menos 15.
- [ ] Test: el pool prioriza alto, después medio y finalmente bajo.
- [ ] Generar hasta 45 aprobados cuando las fuentes lo permitan.
- [ ] Si quedan <15 confirmados, relanzar descubrimiento fresco y añadir candidatos sin repetir.

### Task 4: Investigación y ranking verificable

**Files:**
- Create: `commercial_signals.py`
- Modify: `lead_scoring.py`
- Modify: `lead_verifier.py`
- Modify: `1_buscar_leads.py`
- Test: `tests/test_commercial_ranking.py`

**Interfaces:**
- Produces: `extract_signals(lead) -> list[dict]`
- Produces: `rank_lead(lead, signals) -> dict`

- [ ] Añadir fixtures comparativos: clínica en expansión > restaurante sin señales.
- [ ] Separar contactabilidad, decisor e intención.
- [ ] Añadir crecimiento, sedes, contratación, actividad, precios, reseñas, forma societaria y fuente de contacto.
- [ ] Exigir evidencia por señal.
- [ ] Implementar penalizaciones para instituciones, cadenas y contacto central.
- [ ] Verificar ranking por pares y desglose de puntos.

### Task 5: Verificación web robusta

**Files:**
- Modify: `lead_verifier.py`
- Test: `tests/test_web_evidence.py`

**Interfaces:**
- Produces: `verify_web(url, attempts=2) -> dict`

- [ ] Test: 403/antibot no equivale a web rota.
- [ ] Test: timeout único no equivale a web rota.
- [ ] Test: dos fallos separados confirman `broken`.
- [ ] Conservar rutas relevantes y distinguir portada/sucursal.
- [ ] Registrar método, timestamp, HTTP y evidencia.

### Task 6: Copy basado en evidencia y ticket

**Files:**
- Create: `outreach_copy.py`
- Modify: `message_guard.py`
- Modify: `preparar_tanda_premium.py`
- Test: `tests/test_outreach_copy.py`

**Interfaces:**
- Produces: `compose_message(lead, evidence, variant) -> dict`

- [ ] Test: `unknown` sin segunda señal usa pregunta exploratoria.
- [ ] Test: alto, medio y bajo producen tonos distintos.
- [ ] Rechazar falsa especificidad y beneficios garantizados.
- [ ] Vincular cada frase factual a evidencia.
- [ ] Variar CTA entre diagnóstico, confirmación, captura, preview y derivación.

### Task 7: Sender idempotente, confirmación y estados inciertos

**Files:**
- Modify: `enviar_whatsapp_directo.py`
- Modify: `wa_lock.py`
- Test: `tests/test_whatsapp_state_machine.py`

**Interfaces:**
- Produces: `send_candidate(store, candidate_id, page) -> RunResult`

- [ ] Test: crash antes de Enter libera/reintenta con seguridad.
- [ ] Test: crash después de Enter crea `send_unknown`.
- [ ] Test: burbuja saliente confirmada crea `confirmed`.
- [ ] Test: dos senders no pueden reservar el mismo candidato.
- [ ] Añadir heartbeat al lock.
- [ ] Sustituir snapshots JSON por transiciones SQLite.

### Task 8: Health checks, canary y circuit breaker

**Files:**
- Create: `health_checks.py`
- Create: `canary.py`
- Test: `tests/test_health_and_canary.py`

**Interfaces:**
- Produces: `run_health_checks() -> dict`
- Produces: `run_canary(candidate_id) -> RunResult`

- [ ] Test de sesión, selectores, DB, batch, red y locks.
- [ ] Enviar canary y confirmar visualmente.
- [ ] Promover `1 → 3 → 5 → resto`.
- [ ] Abrir circuit breaker ante error crítico.

### Task 9: Email y alertas con la misma idempotencia

**Files:**
- Modify: `enviar_email_directo.py`
- Modify: `auto_responder_ia.py`
- Test: `tests/test_email_idempotency.py`

- [ ] Impedir doble SMTP mediante reserva transaccional.
- [ ] Registrar `notification_pending` y `notification_confirmed`.
- [ ] Separar salud de Groq, IMAP y Telegram.

### Task 10: E2E, caos, migración y envío real canario

**Files:**
- Create: `migrate_legacy_state.py`
- Create: `tests/test_end_to_end_campaign.py`
- Create: `tests/test_chaos_recovery.py`

- [ ] Migrar JSON actuales a SQLite con copia de seguridad.
- [ ] Ejecutar suite completa y compileall.
- [ ] Ejecutar dry-run con pool ≥40.
- [ ] Probar crash, concurrencia, DNS, selector y lock.
- [ ] Ejecutar un canary real a un contacto aprobado.
- [ ] Confirmar burbuja saliente, estado `confirmed` y ausencia de duplicados.
- [ ] Arrancar orquestador solamente después del canary.
