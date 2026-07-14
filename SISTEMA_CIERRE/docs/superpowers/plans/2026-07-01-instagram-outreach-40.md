# Instagram Outreach 40 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mejorar la investigación y personalización del bot y confirmar 40 DMs nuevos de Instagram en el día.

**Architecture:** Una etapa de enriquecimiento produce evidencias normalizadas; el diagnóstico determinista selecciona una oferta y el generador redacta un DM validado. El puente crea una cola deduplicada y el emisor mantiene un registro verificable de éxitos y fallos.

**Tech Stack:** Python 3.14, pytest, Node.js, Playwright, JSON.

## Global Constraints

- Exactamente 40 envíos nuevos confirmados hoy.
- No inventar problemas, métricas, experiencia personal ni resultados.
- Un servicio principal y un CTA por mensaje.
- Detenerse ante restricciones o advertencias de Instagram.

---

### Task 1: Modelo de investigación verificable

**Files:**
- Create: `instagram_research.py`
- Create: `tests/test_instagram_research.py`

**Interfaces:**
- Consumes: prospectos `dict` obtenidos por el scraper actual.
- Produces: `build_evidence(prospect: dict) -> dict` con `observed_evidence`, `evidence_details` y `research_completeness`.

- [ ] Escribir pruebas que exijan normalización de bio, web, reservas, CTA, teléfono y ubicación sin convertir ausencias desconocidas en hechos.
- [ ] Ejecutar `pytest tests/test_instagram_research.py -v` y confirmar el fallo inicial.
- [ ] Implementar `build_evidence` usando únicamente campos públicos presentes.
- [ ] Ejecutar la prueba y confirmar que pasa.

### Task 2: Diagnóstico y catálogo completo

**Files:**
- Modify: `commercial_diagnosis.py`
- Modify: `service_intelligence.py`
- Create: `tests/test_instagram_commercial_diagnosis.py`

**Interfaces:**
- Consumes: salida de `build_evidence`.
- Produces: `CommercialDiagnosis` con evidencia, dolor, servicio, resultado, decisor, confianza y modo de afirmación.

- [ ] Escribir casos para web, SEO, reservas, llamadas IA, bots, automatización, aplicaciones, leads y marketing.
- [ ] Confirmar que las pruebas fallan donde el catálogo actual no distingue señales.
- [ ] Añadir reglas basadas en evidencia y mantener `claim_mode="question"` por debajo de 0,70.
- [ ] Ejecutar `pytest tests/test_instagram_commercial_diagnosis.py -v`.

### Task 3: Generación y control del DM

**Files:**
- Modify: `cerebro_ia.py`
- Modify: `message_guard.py`
- Create: `tests/test_instagram_message_quality.py`

**Interfaces:**
- Consumes: lead enriquecido y diagnóstico.
- Produces: DM breve con observación, impacto probable, solución única y CTA.

- [ ] Escribir pruebas que rechacen diagnósticos sin evidencia, múltiples servicios, garantías, falsas visitas y mensajes genéricos.
- [ ] Ejecutar las pruebas y confirmar los fallos esperados.
- [ ] Añadir el prompt estructurado y validadores correspondientes.
- [ ] Ejecutar `pytest tests/test_instagram_message_quality.py -v`.

### Task 4: Cola auditable y deduplicada

**Files:**
- Modify: `instagram_bridge.py`
- Create: `tests/test_instagram_queue_quality.py`

**Interfaces:**
- Consumes: prospectos enriquecidos y handles enviados.
- Produces: `dm_queue.json` y `instagram_batch_report.json` con 40 registros aprobados.

- [ ] Probar exclusión de enviados, handles repetidos, mensajes repetidos y leads sin evidencia suficiente.
- [ ] Añadir persistencia del expediente de investigación y el motivo de rechazo.
- [ ] Ejecutar `pytest tests/test_instagram_queue_quality.py -v`.

### Task 5: Prueba integral y envío

**Files:**
- Modify: `send_dms.js` solo si la verificación revela un defecto.
- Inspect: `dm_queue.json`, `sent_dms.json` y el log de ejecución.

**Interfaces:**
- Consumes: cola de exactamente 40 aprobados.
- Produces: 40 confirmaciones nuevas o una cola conservada ante restricción externa.

- [ ] Ejecutar toda la suite con `pytest -q` y `node --check send_dms.js`.
- [ ] Construir y revisar el informe de 40 leads únicos.
- [ ] Registrar el conteo previo de `sent_dms.json`.
- [ ] Ejecutar `node send_dms.js 40`.
- [ ] Verificar 40 éxitos nuevos, cero duplicados y correspondencia exacta entre informe y registro.
