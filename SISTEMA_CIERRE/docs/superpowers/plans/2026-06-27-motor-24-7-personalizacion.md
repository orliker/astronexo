# Motor 24/7 y Personalizacion Comercial Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hacer que AstroNexo descubra prospectos 24/7, seleccione negocios realmente disponibles el fin de semana y genere mensajes personalizados a partir de evidencia verificable, con respuestas y aprendizaje seguros.

**Architecture:** Separar disponibilidad, diagnostico/oferta, decisiones de respuesta y aprendizaje en modulos pequenos. El orquestador coordina descubrimiento continuo y contacto contextual; la tanda final conserva toda la evidencia y aplica los bloqueos antes de llegar al sender.

**Tech Stack:** Python 3.14, SQLite, unittest, JSON, Playwright existente, Telegram Bot API existente.

## Global Constraints

- No restaurantes en nuevas tandas.
- No afirmar problemas sin evidencia observada.
- No realizar envios reales durante pruebas o simulaciones.
- Una baja aplica globalmente a todos los canales.
- Precio, negociacion, llamada, reclamacion o baja confianza se escalan.
- Todo comportamiento nuevo se desarrolla con TDD.

---

### Task 1: Motor de disponibilidad conservador

**Files:**
- Create: `business_availability.py`
- Modify: `C:/Users/orlai/Desktop/AstroNexo_Business_Engine/00_Motor_de_Ventas/motor-astronexo/core_validacion.py`
- Modify: `C:/Users/orlai/Desktop/AstroNexo_Business_Engine/00_Motor_de_Ventas/motor-astronexo/1_buscar_leads.py`
- Test: `tests/test_business_availability.py`

**Interfaces:**
- Produces: `availability_for(opening_hours: str, when: datetime) -> AvailabilityResult`
- Produces: `enrich_availability(lead: dict, checked_at: datetime) -> dict`
- `AvailabilityResult.status` is `open`, `closed` or `unknown`; includes `reason`, `day_code` and `intervals`.

- [ ] Write tests for `Sa off`, `Su off`, `Mo-Sa`, `24/7`, split shifts, overnight shifts, absent and unsupported schedules.
- [ ] Run `python -m unittest tests.test_business_availability -v` and confirm missing-module failure.
- [ ] Implement token/range expansion and exact-day interval evaluation. Unsupported syntax must return `unknown`, never optimistic `open`.
- [ ] Make the scraper preserve `opening_hours_raw`, `hours_source`, `hours_checked_at`, `opens_saturday` and `opens_sunday`.
- [ ] Replace the old substring weekend check in `core_validacion.py` with the conservative result.
- [ ] Run the focal test and confirm all cases pass.

### Task 2: Diagnostico basado en evidencia y catalogo de servicios

**Files:**
- Create: `commercial_diagnosis.py`
- Modify: `service_intelligence.py`
- Modify: `message_guard.py`
- Test: `tests/test_commercial_diagnosis.py`
- Test: `tests/test_service_intelligence.py`
- Test: `tests/test_message_guard.py`

**Interfaces:**
- Produces: `diagnose_commercial_need(lead: dict) -> CommercialDiagnosis`
- `CommercialDiagnosis` contains `observed_evidence`, `pain_hypothesis`, `service_key`, `service_label`, `expected_outcome`, `decision_maker`, `confidence` and `claim_mode`.
- Produces: `validate_evidence_message(message: str, diagnosis: dict) -> list[str]` returning blocking reasons.

- [ ] Write failing tests for web, SEO/local presence, ecommerce, WhatsApp/Instagram, call automation, scraper/autoprospecting and application creation.
- [ ] Add tests proving unsupported claims are blocked and low confidence uses question language.
- [ ] Run the focal tests and verify expected failures.
- [ ] Implement deterministic evidence extraction and service selection; only combine services when two observed problems are causally linked.
- [ ] Expand the existing niche catalog and decision-maker targeting without addressing the web maintainer.
- [ ] Add the evidence guard and rerun focal tests.

### Task 3: Respuesta segura, Telegram confiable y supresion global

**Files:**
- Create: `contact_policy.py`
- Create: `suppression_store.py`
- Modify: `auto_responder_whatsapp.py`
- Modify: `auto_responder_ia.py`
- Modify: `notificador.py`
- Test: `tests/test_contact_policy.py`
- Test: `tests/test_responder_safety.py`

**Interfaces:**
- Produces: `decide_response(text: str, state: str, turns: int, confidence: float, now: datetime) -> ResponseDecision`.
- Decision action is `RESPONDER`, `ESPERAR`, `ESCALAR` or `NO_CONTACTAR`.
- Produces: `SuppressionStore.block(identity, reason)` and `SuppressionStore.is_blocked(lead) -> bool`.
- Telegram send functions return `True` only after an accepted API response.

- [ ] Write failing tests for opt-out, wrong contact, price, requested call, low confidence, more than three turns and weekend handling.
- [ ] Write tests proving only confirmed sends enter the WhatsApp whitelist and that pagination can inspect all confirmed contacts.
- [ ] Write tests for escaped Telegram HTML and failed-delivery behavior.
- [ ] Implement global suppression and deterministic high-risk rules before IA classification.
- [ ] Make Telegram delivery explicit and prevent `AVISADO` from being saved on failure.
- [ ] Escalate the fourth turn and use `message_guard` for generated replies.
- [ ] Rerun focal tests.

### Task 4: Atribucion correcta y aprendizaje multidimensional

**Files:**
- Modify: `campaign_store.py`
- Modify: `outreach_analytics.py`
- Modify: `outreach_learning.py`
- Test: `tests/test_campaign_store.py`
- Test: `tests/test_outreach_analytics.py`
- Test: `tests/test_outreach_learning.py`

**Interfaces:**
- Produces attempt records with `attempt_id`, `candidate_id`, `service_key`, `contact_source`, `message_variant`, `sent_at_utc`, `timezone`, `local_weekday` and `local_slot`.
- Produces human-feedback records with `attempt_id`, `label`, `note`, `confidence` and timestamp.
- `learning_adjustments(...)` returns separate contributions for service, source and time slot.

- [ ] Write failing tests that one response maps to one prior confirmed attempt and never to reserved/manual-review candidates.
- [ ] Add tests for duplicate phones, response before send, stale response, rates bounded to one and timezone conversion.
- [ ] Add tests proving wrong-contact feedback penalizes source while demo/call interest rewards offer/message.
- [ ] Implement schema migration and legacy attribution to the latest valid prior attempt.
- [ ] Implement smoothed, bounded, recent-window adjustments and human-label override.
- [ ] Rerun focal tests and existing analytics tests.

### Task 5: Tanda weekend y personalizacion final

**Files:**
- Modify: `preparar_tanda_premium.py`
- Modify: `lead_intent.py`
- Modify: `lead_quality.py`
- Modify: `health_check.py`
- Test: `tests/test_preparar_tanda.py`
- Test: `tests/test_lead_intent.py`
- Test: `tests/test_health_check.py`

**Interfaces:**
- Consumes `availability_for`, `diagnose_commercial_need`, suppression and multidimensional adjustments.
- Produces each selected lead with `availability`, diagnosis fields, `message_evidence`, `personalization_fingerprint` and learned score contributions.

- [ ] Write failing tests that Saturday and Sunday select only confirmed-open leads, exclude restaurants/chains/suppressed contacts and render the correct day.
- [ ] Add tests that every message contains one evidence-backed observation, one specific service and one natural question.
- [ ] Add diversity tests preventing repeated openings and identical message fingerprints in the same batch.
- [ ] Integrate availability before ranking, then diagnosis, evidence validation and learned ranking.
- [ ] Make `health_check` fail closed for missing evidence, unsupported claims, wrong-day copy or unavailable business.
- [ ] Rerun focal tests.

### Task 6: Orquestador 24/7 y demostracion sin envio

**Files:**
- Modify: `orquestador.py`
- Modify: `EJECUTAR_CICLO_PROGRAMADO.bat`
- Create: `simular_fin_de_semana.py`
- Test: `tests/test_orchestrator_weekend.py`
- Test: `tests/test_weekend_simulation.py`

**Interfaces:**
- Produces `discovery_allowed(now) -> bool` and `outreach_allowed(now, batch) -> bool`.
- Simulation accepts `--date YYYY-MM-DD --limit N` and writes JSON/Markdown without contacting external messaging services.

- [ ] Write failing tests proving discovery runs outside outreach hours and Sunday outreach requires a healthy open-business batch.
- [ ] Add tests that inbound monitoring remains active and no sender is called by simulation.
- [ ] Split discovery from outreach and add weekend-specific preparation.
- [ ] Add the simulation report with business, schedule, evidence, pain, service, decision maker, message and score.
- [ ] Run simulation for Saturday and Sunday and inspect output.
- [ ] Run `python -m unittest discover -s tests -v` and require a clean pass.

### Task 7: Integration review

**Files:**
- Review all files changed by Tasks 1-6.

- [ ] Run syntax compilation for changed Python files.
- [ ] Run the full unit suite twice to detect state leakage.
- [ ] Inspect generated weekend report for fabricated claims, restaurants, duplicate phones and wrong-day wording.
- [ ] Confirm sender logs and registries did not change during tests.
- [ ] Summarize before/after behavior and remaining operational dependencies.
