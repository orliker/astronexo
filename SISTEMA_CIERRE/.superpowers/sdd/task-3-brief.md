# Task 3: Respuesta segura, Telegram confiable y supresion global

Project: `C:/Users/orlai/Desktop/ASTRONEXO_ULTIMATE/SISTEMA_CIERRE`

## Constraints
- TDD strict. No real Telegram, email or WhatsApp sends in tests.
- Opt-out blocks all channels immediately.
- Price, negotiation, requested calls, complaints, sensitive data, low confidence or more than three turns escalate.
- Do not revert changes from others.

## Files owned
- Create `contact_policy.py` and `suppression_store.py`.
- Modify `auto_responder_whatsapp.py`, `auto_responder_ia.py`, `notificador.py`.
- Create `tests/test_contact_policy.py`, `tests/test_responder_safety.py`.

## API
- `decide_response(text, state, turns, confidence, now) -> ResponseDecision` with action `RESPONDER`, `ESPERAR`, `ESCALAR`, `NO_CONTACTAR`.
- `SuppressionStore.block(identity, reason)` and `is_blocked(lead) -> bool`.
- Telegram send returns True only on accepted API response and escapes HTML.

## Behavior
- Only confirmed sends enter WhatsApp whitelist.
- Inspect all confirmed contacts through deterministic pagination, not only latest 30.
- Telegram failure cannot mark a lead AVISADO.
- Generated replies pass message guard.

## Verification/report
- Record RED and GREEN evidence. Write `.superpowers/sdd/task-3-report.md`.

