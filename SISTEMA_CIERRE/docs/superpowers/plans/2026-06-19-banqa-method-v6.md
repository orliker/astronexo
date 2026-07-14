# BANQA Method V6 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construir una capa shadow aislada que enriquezca, puntúe y redacte outreach basado en evidencia siguiendo el patrón comercial de BANQA.

**Architecture:** Un paquete Python independiente lee snapshots JSON/CSV sin mutarlos, normaliza evidencia, calcula un score BANQA 0–100, asigna estados canónicos y genera copy específico por canal. Todas las salidas quedan dentro de la carpeta V6 y no existe código de envío.

**Tech Stack:** Python 3.14, biblioteca estándar, `unittest`, JSON, CSV, Markdown.

## Global Constraints

- No modificar V1–V5, Lead Radar V6.2 ni archivos operativos actuales.
- Todo archivo nuevo debe vivir en `BANQA_METHOD_V6`, salvo los documentos solicitados.
- Modo shadow obligatorio: lectura de snapshots y escritura solo en `BANQA_METHOD_V6/output`.
- No imprimir ni persistir secretos, tokens, credenciales o IDs sensibles.
- No enviar mensajes ni escribir en Google Sheets.
- Estados canónicos exactos: `ENVIAR_HOY`, `GUARDAR`, `DESCARTAR`.
- Todo claim de mensaje debe proceder de evidencia estructurada.

---

### Task 1: Contratos y fixtures

**Files:**
- Create: `BANQA_METHOD_V6/banqa_method/models.py`
- Create: `BANQA_METHOD_V6/tests/fixtures.py`
- Test: `BANQA_METHOD_V6/tests/test_models.py`

**Interfaces:**
- Produces: `Evidence`, `BanqaProfile`, `MessageDraft`, `ShadowResult`.

- [ ] Escribir tests de validación de evidencia y estados.
- [ ] Ejecutar tests y confirmar fallo por módulos inexistentes.
- [ ] Implementar dataclasses y serialización.
- [ ] Ejecutar tests y confirmar éxito.

### Task 2: Enriquecimiento basado en evidencia

**Files:**
- Create: `BANQA_METHOD_V6/banqa_method/enrichment.py`
- Test: `BANQA_METHOD_V6/tests/test_enrichment.py`

**Interfaces:**
- Consumes: `dict`.
- Produces: `enrich_lead(lead: dict) -> BanqaProfile`.

- [ ] Probar extracción de expansión, múltiples servicios, brecha web y evidencia.
- [ ] Confirmar RED.
- [ ] Implementar extracción conservadora sin alterar el input.
- [ ] Confirmar GREEN.

### Task 3: Scoring y estados

**Files:**
- Create: `BANQA_METHOD_V6/banqa_method/scoring.py`
- Test: `BANQA_METHOD_V6/tests/test_scoring.py`

**Interfaces:**
- Consumes: `BanqaProfile`.
- Produces: `score_profile(profile) -> BanqaProfile`.

- [ ] Probar BANQA alto, genérico bajo y atractivo no documentado en `GUARDAR`.
- [ ] Confirmar RED.
- [ ] Implementar pesos, penalizaciones y puerta de evidencia.
- [ ] Confirmar GREEN.

### Task 4: Generadores separados por canal

**Files:**
- Create: `BANQA_METHOD_V6/banqa_method/messaging.py`
- Test: `BANQA_METHOD_V6/tests/test_messaging.py`

**Interfaces:**
- Produces: `generate_email`, `generate_whatsapp`, `generate_instagram`.

- [ ] Probar evidencia, longitud, diferencias entre canales, CTA y preview.
- [ ] Confirmar RED.
- [ ] Implementar copy determinista y natural en ES/PT.
- [ ] Confirmar GREEN.

### Task 5: Validación anti-genérico

**Files:**
- Create: `BANQA_METHOD_V6/banqa_method/validation.py`
- Test: `BANQA_METHOD_V6/tests/test_validation.py`

**Interfaces:**
- Produces: `validate_draft(draft, profile) -> list[str]`.

- [ ] Probar placeholders, claims sin evidencia, lenguaje genérico y CTA agresivo.
- [ ] Confirmar RED.
- [ ] Implementar validadores.
- [ ] Confirmar GREEN.

### Task 6: Pipeline shadow y métricas

**Files:**
- Create: `BANQA_METHOD_V6/banqa_method/pipeline.py`
- Create: `BANQA_METHOD_V6/banqa_method/metrics.py`
- Create: `BANQA_METHOD_V6/run_shadow.py`
- Test: `BANQA_METHOD_V6/tests/test_pipeline.py`
- Test: `BANQA_METHOD_V6/tests/test_metrics.py`

**Interfaces:**
- Produces: lectura JSON/CSV, resultados JSON/CSV/Markdown y métricas de funnel.

- [ ] Probar que las fuentes no cambian y las salidas quedan en `output`.
- [ ] Confirmar RED.
- [ ] Implementar runner y agregados.
- [ ] Confirmar GREEN.

### Task 7: Documentación y ejemplos

**Files:**
- Create: `BANQA_METHOD_ANALYSIS.md`
- Create: `BANQA_METHOD_V6/README.md`
- Create: `BANQA_METHOD_V6/GOOGLE_SHEETS_SCHEMA.md`
- Create: `BANQA_METHOD_V6/examples/sample_leads.json`
- Create: `BANQA_METHOD_V6/examples/sample_shadow_output.json`

- [ ] Documentar auditoría, método, campaña, canales y “Qué debería hacer Alex mañana”.
- [ ] Ejecutar el ejemplo shadow.
- [ ] Revisar que no contenga secretos ni contactos reales.

### Task 8: Verificación final

**Files:**
- Test: `BANQA_METHOD_V6/tests/`
- Test: `tests/`

- [ ] Ejecutar `python -m unittest discover -s BANQA_METHOD_V6/tests -v`.
- [ ] Ejecutar la suite existente completa.
- [ ] Ejecutar `python -m compileall BANQA_METHOD_V6`.
- [ ] Ejecutar smoke test sobre fixtures.
- [ ] Confirmar que no hay imports o funciones de envío.

