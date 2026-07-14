# Embudo Premium España–Portugal Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Construir y ejecutar un embudo diario verificable que seleccione los mejores 20 contactos de WhatsApp de España y Portugal, con mínimo seguro de 10, y reserve Gmail para tickets medio/alto.

**Architecture:** El motor actual seguirá descubriendo negocios, pero la selección comercial se moverá a módulos pequeños: identidad/deduplicación, verificación, scoring, calidad de mensaje y preparación de tanda. El enviador solo aceptará una tanda preparada y aprobada, con reserva atómica por teléfono para impedir duplicados incluso tras reinicios.

**Tech Stack:** Python 3.14, JSON, `urllib`, Playwright, Groq, `unittest`, fuentes públicas OSM/Overpass/DDG y los módulos existentes del motor AstroNexo.

## Global Constraints

- Mercado inicial: España y Portugal.
- WhatsApp: objetivo de 20 contactos diarios; mínimo operativo de 10 leads aprobados.
- Email: solamente leads de ticket medio o alto con señales comerciales fuertes.
- Ningún lead se envía cuando una contradicción crítica permanece sin resolver.
- Ningún mensaje afirma ausencia o fallo de web sin evidencia suficiente.
- Máximo cuatro líneas para WhatsApp; español o portugués correctos; sin placeholders.
- Un único primer canal por negocio.
- El proyecto no contiene repositorio Git; los checkpoints se demostrarán con pruebas y copias de seguridad fechadas, no con commits.

---

### Task 1: Identidad, deduplicación y bloqueos críticos

**Files:**
- Create: `lead_guard.py`
- Create: `tests/test_lead_guard.py`

**Interfaces:**
- Produces: `normalize_phone(value: str) -> str`
- Produces: `business_identity(lead: dict) -> tuple[str, str, str]`
- Produces: `deduplicate_leads(leads: list[dict]) -> tuple[list[dict], list[dict]]`
- Produces: `critical_blocks(lead: dict, contacted: set[str]) -> list[str]`

- [ ] **Step 1: Write failing tests**

```python
from lead_guard import deduplicate_leads, critical_blocks

def test_same_phone_never_survives_twice():
    leads = [
        {"nombre": "A", "telefono": "+34 611 763 411", "score": 80},
        {"nombre": "B", "telefono": "34611763411", "score": 92},
    ]
    kept, rejected = deduplicate_leads(leads)
    assert [x["nombre"] for x in kept] == ["B"]
    assert rejected[0]["rechazo"] == "telefono_duplicado"

def test_ambiguous_identity_is_blocked():
    lead = {"nombre": "A", "telefono": "", "email": "", "direccion": ""}
    assert "identidad_ambigua" in critical_blocks(lead, set())
```

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_lead_guard -v`

Expected: import failure because `lead_guard.py` does not exist.

- [ ] **Step 3: Implement deterministic identity rules**

```python
def deduplicate_leads(leads):
    ordered = sorted(leads, key=lambda x: x.get("score", 0), reverse=True)
    seen_phone, seen_email, seen_domain, kept, rejected = set(), set(), set(), [], []
    for lead in ordered:
        phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
        email = (lead.get("email") or "").strip().lower()
        domain = official_domain(lead)
        collision = phone and phone in seen_phone
        collision = collision or (email and email in seen_email)
        collision = collision or (domain and domain in seen_domain)
        if collision:
            rejected.append({**lead, "rechazo": "telefono_duplicado" if phone in seen_phone else "identidad_duplicada"})
            continue
        kept.append({**lead, "telefono": phone})
        if phone: seen_phone.add(phone)
        if email: seen_email.add(email)
        if domain: seen_domain.add(domain)
    return kept, rejected
```

- [ ] **Step 4: Run tests**

Run: `python -m unittest tests.test_lead_guard -v`

Expected: all Task 1 tests pass.

### Task 2: Verificación de web e identidad oficial

**Files:**
- Create: `lead_verifier.py`
- Modify: `verificar_web.py`
- Create: `tests/test_lead_verifier.py`

**Interfaces:**
- Consumes: `lead_guard.official_domain`
- Produces: `verify_lead(lead: dict) -> dict`
- Output fields: `web_status`, `web_url_verified`, `web_confidence`, `contact_confidence`, `evidence`, `blocks`

- [ ] **Step 1: Write failing tests for conservative web claims**

```python
from lead_verifier import classify_web

def test_name_domain_guess_is_not_enough_to_claim_official_web():
    result = classify_web({"nombre": "La Pizza", "web": "", "email": ""}, guessed_urls=["https://lapizza.com"])
    assert result["web_status"] == "unknown"
    assert result["web_confidence"] < 0.8

def test_email_domain_and_matching_title_confirm_official_web():
    result = classify_web(
        {"nombre": "Clínica Norte", "email": "contacto@ejemplo.com"},
        fetched={"https://clinicanorte.es": {"ok": True, "title": "Clínica Norte", "mobile": True}},
    )
    assert result["web_status"] in {"good", "needs_refresh"}
    assert result["web_confidence"] >= 0.8
```

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_lead_verifier -v`

Expected: import failure.

- [ ] **Step 3: Implement evidence-based classification**

The verifier must:

```python
WEB_STATES = {"none", "broken", "needs_refresh", "good", "excellent", "unknown"}

def classify_web(lead, fetched=None, guessed_urls=None):
    fetched = fetched or {}
    explicit = (lead.get("web") or "").strip()
    email_domain = domain_from_email(lead.get("email", ""))
    candidates = [x for x in (explicit, email_domain and f"https://{email_domain}") if x]
    matches = [url for url in candidates if fetched.get(url, {}).get("identity_match")]
    if not matches:
        return {"web_status": "unknown", "web_confidence": 0.0, "blocks": ["web_no_confirmada"]}
    page = fetched[matches[0]]
    status = "broken" if not page.get("ok") else (
        "needs_refresh" if page.get("slow") or not page.get("mobile") else "good"
    )
    return {"web_status": status, "web_confidence": 0.9, "web_url_verified": matches[0], "blocks": []}
```

`verificar_web.tiene_web_real()` must stop returning an untested email domain as verified and must stop treating a matching slug alone as authoritative.

- [ ] **Step 4: Test all web states**

Run: `python -m unittest tests.test_lead_verifier -v`

Expected: all Task 2 tests pass.

### Task 3: Commercial scoring and channel eligibility

**Files:**
- Create: `lead_scoring.py`
- Create: `tests/test_lead_scoring.py`
- Modify: `cualificador.py`

**Interfaces:**
- Produces: `score_lead(lead: dict) -> dict`
- Output fields: `ability_score`, `need_score`, `timing_score`, `decision_maker_score`, `probability_score`, `ticket`, `recommended_offer`, `score_reasons`
- Produces: `eligible_for_whatsapp(scored: dict) -> bool`
- Produces: `eligible_for_email(scored: dict) -> bool`

- [ ] **Step 1: Write failing tests**

```python
from lead_scoring import score_lead, eligible_for_email

def test_growth_and_bad_web_outrank_low_signal_restaurant():
    premium = score_lead({
        "nicho": "hotel_alojamiento",
        "web_status": "needs_refresh",
        "review_count": 420,
        "growth_signals": ["nueva_sede"],
        "owner_contact": True,
    })
    weak = score_lead({
        "nicho": "restaurante",
        "web_status": "none",
        "review_count": 3,
        "growth_signals": [],
        "owner_contact": False,
    })
    assert premium["probability_score"] > weak["probability_score"]

def test_low_ticket_never_enters_email():
    scored = score_lead({"nicho": "barberia_peluqueria", "web_status": "none"})
    assert eligible_for_email(scored) is False
```

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_lead_scoring -v`

Expected: import failure.

- [ ] **Step 3: Implement four 0–25 dimensions**

Use explicit mappings for:

```python
ABILITY_BY_NICHE = {
    "hotel_alojamiento": 22,
    "clinica_medica": 22,
    "inmobiliaria_premium": 23,
    "consultora_negocio": 21,
    "restaurante": 12,
    "barberia_peluqueria": 9,
}
```

Add evidence bonuses with caps, assign ticket from the final ability/offer combination, and require `ticket in {"medio", "alto"}` plus strong email/contact confidence for Gmail.

- [ ] **Step 4: Run scoring tests**

Run: `python -m unittest tests.test_lead_scoring -v`

Expected: all Task 3 tests pass.

### Task 4: Message generation quality gate

**Files:**
- Create: `message_guard.py`
- Create: `tests/test_message_guard.py`
- Modify: `cerebro_ia.py`
- Modify: `generar_instagram_excel.py`

**Interfaces:**
- Produces: `validate_message(text: str, lead: dict) -> list[str]`
- Produces: `normalize_message(text: str) -> str`
- Produces: `message_fingerprint(text: str) -> str`

- [ ] **Step 1: Write failing tests**

```python
from message_guard import validate_message

def test_rejects_truncated_message():
    assert "truncado" in validate_message("Hola, vi vuestro restaurante y", {"idioma": "Espanol"})

def test_rejects_language_mix():
    errors = validate_message("Olá, equipo de La Plaza, me gustó encontraros.", {"idioma": "Espanol"})
    assert "idioma_mezclado" in errors

def test_rejects_more_than_four_lines():
    errors = validate_message("1\n2\n3\n4\n5", {"idioma": "Espanol"})
    assert "demasiadas_lineas" in errors
```

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_message_guard -v`

Expected: import failure.

- [ ] **Step 3: Implement deterministic validation**

Reject:

```python
ERROR_RULES = {
    "truncado": not text.rstrip().endswith((".", "?", "!", "…")),
    "demasiadas_lineas": len([x for x in text.splitlines() if x.strip()]) > 4,
    "demasiado_largo": len(text) > 420,
    "placeholder": bool(re.search(r"\[[^\]]+\]|<[^>]+>|XXX|PENDIENTE", text, re.I)),
    "afirmacion_web_insegura": lead["web_status"] in {"unknown", "good", "excellent"} and claims_no_web(text),
}
```

Update `cerebro_ia.mensaje_whatsapp()` to regenerate when the gate fails and abort instead of silently accepting a low-quality fallback in real-send mode.

- [ ] **Step 4: Run tests**

Run: `python -m unittest tests.test_message_guard -v`

Expected: all Task 4 tests pass.

### Task 5: Fresh daily premium batch builder

**Files:**
- Create: `preparar_tanda_premium.py`
- Create: `tests/test_preparar_tanda.py`
- Modify: `C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo\config.py`
- Modify: `C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo\1_buscar_leads.py`

**Interfaces:**
- Consumes: fresh `leads_raw.json`
- Produces: `tandas/tanda_whatsapp_YYYY-MM-DD.json`
- Produces: `tandas/reporte_YYYY-MM-DD.md`
- CLI: `python preparar_tanda_premium.py --objetivo 20 --minimo 10`

- [ ] **Step 1: Write failing selection tests**

```python
from preparar_tanda_premium import select_batch

def test_batch_is_unique_and_sorted():
    selected, rejected = select_batch(sample_scored_leads(), objective=20, minimum=10)
    phones = [x["telefono"] for x in selected]
    assert len(phones) == len(set(phones))
    assert phones
    assert [x["probability_score"] for x in selected] == sorted(
        [x["probability_score"] for x in selected], reverse=True
    )
```

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_preparar_tanda -v`

Expected: import failure.

- [ ] **Step 3: Restrict discovery to Spain and Portugal**

`config.CIUDADES_MUNDIAL` must contain only Spain/Portugal for this version, with a balanced rotation through major and secondary cities. `1_buscar_leads.py` must perform fresh discovery before consuming queue entries; queue leads may only be fallback candidates after live re-verification.

- [ ] **Step 4: Implement batch preparation**

The builder must:

```python
def select_batch(leads, objective=20, minimum=10):
    verified = [verify_lead(x) for x in leads]
    scored = [score_lead(x) for x in verified if not x["blocks"]]
    unique, duplicate_rejections = deduplicate_leads(scored)
    eligible = [x for x in unique if eligible_for_whatsapp(x)]
    eligible.sort(key=lambda x: x["probability_score"], reverse=True)
    return eligible[:objective], duplicate_rejections + [x for x in scored if not eligible_for_whatsapp(x)]
```

Generate each message, validate it, store its evidence, score, selected offer and fingerprint, and refuse to produce an approved batch below 10.

- [ ] **Step 5: Run tests**

Run: `python -m unittest tests.test_preparar_tanda -v`

Expected: all Task 5 tests pass.

### Task 6: Atomic sender integration and restart safety

**Files:**
- Modify: `enviar_whatsapp_directo.py`
- Modify: `wa_lock.py`
- Create: `tests/test_sender_safety.py`

**Interfaces:**
- Sender consumes only `tandas/tanda_whatsapp_YYYY-MM-DD.json`.
- New registry states: `reserved`, `sent`, `invalid_whatsapp`, `failed`, `skipped_changed`.

- [ ] **Step 1: Write failing restart-safety tests**

```python
from enviar_whatsapp_directo import reserve_contact

def test_contact_is_reserved_before_navigation(tmp_path):
    registry = tmp_path / "sent.json"
    assert reserve_contact(registry, "34611763411", "Lead A") is True
    assert reserve_contact(registry, "34611763411", "Lead B") is False
```

- [ ] **Step 2: Run tests and confirm failure**

Run: `python -m unittest tests.test_sender_safety -v`

Expected: failure because `reserve_contact` does not exist.

- [ ] **Step 3: Implement atomic reservation**

Before opening the WhatsApp URL:

```python
if not reserve_contact(ENVIADOS, tel, nombre):
    reg(f"[salto] {nombre}: contacto ya reservado/enviado.")
    continue
```

After navigation, revalidate message and web evidence. If live evidence changed, mark `skipped_changed` and do not send.

- [ ] **Step 4: Run tests**

Run: `python -m unittest tests.test_sender_safety -v`

Expected: all Task 6 tests pass.

### Task 7: Gmail medium/high-ticket gate

**Files:**
- Modify: `enviar_email_directo.py`
- Create: `tests/test_email_gate.py`

**Interfaces:**
- Email selection consumes scored leads and calls `eligible_for_email`.

- [ ] **Step 1: Write failing test**

```python
from enviar_email_directo import email_candidate

def test_email_rejects_low_ticket():
    assert email_candidate({"ticket": "bajo", "probability_score": 95}) is False
```

- [ ] **Step 2: Run test and confirm failure**

Run: `python -m unittest tests.test_email_gate -v`

Expected: failure because `email_candidate` does not exist.

- [ ] **Step 3: Add strict email gate**

Require:

```python
return (
    lead.get("ticket") in {"medio", "alto"}
    and lead.get("probability_score", 0) >= 72
    and lead.get("contact_confidence", 0) >= 0.8
    and not lead.get("blocks")
)
```

- [ ] **Step 4: Run test**

Run: `python -m unittest tests.test_email_gate -v`

Expected: all Task 7 tests pass.

### Task 8: Full verification, fresh scrape and today’s send

**Files:**
- Verify: all files above
- Produce: `tandas/tanda_whatsapp_2026-06-18.json`
- Produce: `tandas/reporte_2026-06-18.md`

- [ ] **Step 1: Run complete test suite**

Run: `python -m unittest discover -s tests -v`

Expected: zero failures and zero errors.

- [ ] **Step 2: Compile Python files**

Run: `python -m compileall .`

Expected: exit code 0.

- [ ] **Step 3: Execute fresh Spain–Portugal discovery**

Run from the motor directory:

`python 1_buscar_leads.py`

Expected: fresh source log, not an immediate “cupo cubierto con la COLA”.

- [ ] **Step 4: Build premium batch**

Run:

`python preparar_tanda_premium.py --objetivo 20 --minimo 10`

Expected: 20 approved candidates when available; otherwise 10–19 with an evidence-backed shortage report.

- [ ] **Step 5: Inspect all candidates**

Verify every selected row has:

- unique phone;
- verified business identity;
- web evidence and status;
- correct language;
- score explanation;
- relevant offer;
- valid message;
- no previous contact.

- [ ] **Step 6: Dry run**

Run:

`python enviar_whatsapp_directo.py --dry 20`

Expected: exact prepared batch, no generic fallback, no validation errors.

- [ ] **Step 7: Verify session and daily allowance**

Run a non-sending login/session check and inspect `por_dia` before sending.

Expected: active session and at least 20 available daily slots, or adjust today’s count without resetting historical records.

- [ ] **Step 8: Send today’s approved batch**

Run:

`python enviar_whatsapp_directo.py --enviar 20`

Expected: up to 20 successful sends, minimum 10; no duplicate phone, no low-quality message, no contradiction with live web evidence.

- [ ] **Step 9: Verify final state**

Inspect:

- process list;
- sender log;
- atomic registry;
- count sent today;
- invalid WhatsApp count;
- batch/report consistency.

Expected: all successful sends trace back to an approved batch row and every non-send has a recorded reason.
