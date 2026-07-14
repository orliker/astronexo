# Task 2: Diagnostico basado en evidencia y catalogo de servicios

Project: `C:/Users/orlai/Desktop/ASTRONEXO_ULTIMATE/SISTEMA_CIERRE`

## Constraints
- TDD strict: observe RED before production code.
- Never fabricate business problems or evidence.
- Exclude restaurants from newly targeted offers.
- No real sends. Do not revert changes from others.

## Files owned
- Create `commercial_diagnosis.py`.
- Modify `service_intelligence.py` and `message_guard.py`.
- Create `tests/test_commercial_diagnosis.py`; extend existing focused tests.

## API
- `diagnose_commercial_need(lead: dict) -> CommercialDiagnosis`.
- Fields: `observed_evidence`, `pain_hypothesis`, `service_key`, `service_label`, `expected_outcome`, `decision_maker`, `confidence`, `claim_mode`.
- `validate_evidence_message(message: str, diagnosis: dict) -> list[str]`.

## Behavior
- Cover web/conversion, SEO/local, ecommerce, WhatsApp/Instagram, call automation, scraper/autoprospecting and application creation.
- Select one primary cure. Combine two only when two observed problems are causally linked.
- Address owner, management, commercial/operations/growth decision maker, never the web maintainer.
- Low confidence uses a question/conditional claim.
- Unsupported message claims are blocking.

## Verification/report
- Record RED and GREEN commands and output summaries.
- Write `.superpowers/sdd/task-2-report.md` with files, tests, concerns and self-review.

