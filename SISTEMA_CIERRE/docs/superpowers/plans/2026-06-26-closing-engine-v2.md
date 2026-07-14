# Closing Engine V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make AstroNexo contact only real, reachable, high-intent businesses with a specific service offer, so the user's job is closing rather than filtering bad leads.

**Architecture:** Add a final `lead_intent` gate after identity/quality/scoring and before any outbound channel. Keep the existing scraper, verifier, scoring, and message generator, but require a closing grade and a detected commercial pain before selection. Adjust the orchestrator to run a disciplined 20-30 daily outreach volume instead of pushing broad email volume.

**Tech Stack:** Python 3, unittest, existing AstroNexo modules (`lead_quality.py`, `lead_scoring.py`, `service_intelligence.py`, `preparar_tanda_premium.py`, `enviar_email_directo.py`, `orquestador.py`).

## Global Constraints

- Do not send to leads with hard identity/contact blocks.
- Do not fill daily volume with weak leads; if fewer than the minimum qualify, fail closed and search/enrich more.
- Every outbound lead must have a specific service plan and a clear commercial pain.
- Daily cold outreach target: minimum 20, maximum 30 contacts.
- Sell the scraper/prospecting bot to agencies, consultancies, software companies, startups, freelancers and B2B lead-dependent businesses.
- Preserve existing safe copy guards: do not claim no website unless verified; do not send generic website-preview messages to businesses that already have a website.

---

### Task 1: Final Closing Intent Gate

**Files:**
- Create: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\lead_intent.py`
- Test: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\tests\test_lead_intent.py`

**Interfaces:**
- Consumes: `service_intelligence.diagnose_offer(lead: dict) -> dict`
- Produces:
  - `assess_closing_intent(lead: dict) -> dict`
  - `eligible_for_daily_outreach(lead: dict, channel: str = "whatsapp") -> bool`

- [ ] **Step 1: Write tests for A-grade, weak evidence, and scraper-offer leads**

```python
from lead_intent import assess_closing_intent, eligible_for_daily_outreach


def test_verified_clinic_with_pain_is_a_grade():
    lead = {
        "nombre": "Clinica Norte",
        "nicho": "clinica_medica",
        "telefono": "34611111111",
        "country": "ES",
        "contact_confidence": 0.9,
        "lead_quality_score": 78,
        "commercial_priority_score": 76,
        "web_status": "good",
        "web_confidence": 0.9,
        "tiene_social": True,
        "evidence": ["web_oficial:https://clinicanorte.es"],
        "blocks": [],
    }
    result = assess_closing_intent(lead)
    assert result["closing_grade"] in {"A+", "A"}
    assert result["commercial_pain"]
    assert eligible_for_daily_outreach(result)


def test_weak_unknown_lead_is_not_sendable_even_with_phone():
    lead = {
        "nombre": "Bar Ejemplo",
        "nicho": "restaurante",
        "telefono": "34611111111",
        "country": "ES",
        "contact_confidence": 0.75,
        "lead_quality_score": 38,
        "commercial_priority_score": 40,
        "web_status": "unknown",
        "web_confidence": 0.0,
        "evidence": [],
        "blocks": ["web_no_confirmada"],
    }
    result = assess_closing_intent(lead)
    assert result["closing_grade"] in {"C", "D"}
    assert not eligible_for_daily_outreach(result)


def test_consultancy_gets_scraper_offer():
    lead = {
        "nombre": "Growth Studio",
        "nicho": "consultora_negocio",
        "telefono": "34611111111",
        "country": "ES",
        "contact_confidence": 0.9,
        "lead_quality_score": 82,
        "commercial_priority_score": 78,
        "web_status": "good",
        "web_confidence": 0.9,
        "tiene_social": True,
        "evidence": ["web_oficial:https://growth.example"],
        "blocks": [],
    }
    result = assess_closing_intent(lead)
    assert result["service_key"] == "bot_prospeccion"
    assert "clientes" in result["commercial_pain"].lower() or "oportunidades" in result["commercial_pain"].lower()
    assert eligible_for_daily_outreach(result)
```

- [ ] **Step 2: Run tests and verify they fail before implementation**

Run: `python -m unittest tests.test_lead_intent -v`

- [ ] **Step 3: Implement `lead_intent.py`**

`assess_closing_intent` must combine hard blocks, local quality, commercial priority, evidence strength, contact confidence, web status, social/review signals and service diagnosis into `closing_score`, `closing_grade`, `commercial_pain`, `service_key`, `service_label`, `closing_reasons`, and `closing_blocks`.

- [ ] **Step 4: Run tests and verify pass**

Run: `python -m unittest tests.test_lead_intent -v`

### Task 2: Use Closing Intent In WhatsApp Batch Selection

**Files:**
- Modify: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\lead_scoring.py`
- Modify: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\preparar_tanda_premium.py`
- Test: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\tests\test_preparar_tanda.py`

**Interfaces:**
- Consumes: `lead_intent.assess_closing_intent`, `lead_intent.eligible_for_daily_outreach`
- Produces: batch approvals that include only `closing_grade` A+, A, or B with `closing_sendable == True`.

- [ ] **Step 1:** Add tests that a high phone/probability lead with no evidence is rejected from `build_batch`.
- [ ] **Step 2:** Enrich every verified lead with `assess_closing_intent` immediately after `score_lead`.
- [ ] **Step 3:** Make `eligible_for_whatsapp` require `eligible_for_daily_outreach(lead, "whatsapp")`.
- [ ] **Step 4:** Sort batch candidates by `closing_score`, then `commercial_priority_score`, then `probability_score`.
- [ ] **Step 5:** Add closing grade, pain, and service to the markdown report.
- [ ] **Step 6:** Run `python -m unittest tests.test_lead_intent tests.test_lead_scoring tests.test_preparar_tanda -v`.

### Task 3: Better Offer And Message Hooks

**Files:**
- Modify: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\service_intelligence.py`
- Modify: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\preparar_tanda_premium.py`
- Modify: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\enviar_email_directo.py`

**Interfaces:**
- Produces messages that mention the specific service and commercial pain without overclaiming.

- [ ] **Step 1:** Add freelancer/B2B lead-dependent niches to the prospecting bot offer where available.
- [ ] **Step 2:** Make deterministic messages prefer `lead["commercial_pain"]` and `lead["service_label"]`.
- [ ] **Step 3:** Add tests preventing generic “presencia online” copy for email and WhatsApp.

### Task 4: Daily Volume Discipline

**Files:**
- Modify: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\orquestador.py`
- Modify: `C:\Users\orlai\Desktop\ASTRONEXO_ULTIMATE\SISTEMA_CIERRE\preparar_tanda_premium.py`

**Interfaces:**
- Produces daily cold outreach target of 25 primary contacts with max 30 total cold contacts.

- [ ] **Step 1:** Change WhatsApp daily target from 20 to 25.
- [ ] **Step 2:** Reduce or gate email volume so the system does not blast 60 cold emails when WhatsApp already reached the daily quota.
- [ ] **Step 3:** Update preparation objective/minimum to target 25 and minimum 20.
- [ ] **Step 4:** Add log copy that says when the system refuses to send because not enough A/B leads exist.

### Task 5: Verification

**Files:**
- Test suite only.

- [ ] **Step 1:** Run focused tests.

Run: `python -m unittest tests.test_lead_intent tests.test_lead_quality tests.test_lead_scoring tests.test_message_guard tests.test_preparar_tanda tests.test_email_copy tests.test_email_gate -v`

- [ ] **Step 2:** Run full suite.

Run: `python -m unittest discover -s tests -v`

- [ ] **Step 3:** Run a dry preparation with no sending.

Run: `python preparar_tanda_premium.py --objetivo 25 --minimo 20 --reservas 25 --max-verify 120`

Expected: either approved with 20+ high-intent leads, or blocked with a clear “not enough qualified leads” reason.

## Self-Review

- Spec coverage: scraper quality, chatbot/outreach messages, service-specific offers, prospecting bot offer, daily 20-30 volume, and fail-closed behavior are covered.
- Placeholder scan: no TBD/TODO/fill-later placeholders remain.
- Type consistency: `assess_closing_intent` and `eligible_for_daily_outreach` are the central interfaces used by scoring and batching.
