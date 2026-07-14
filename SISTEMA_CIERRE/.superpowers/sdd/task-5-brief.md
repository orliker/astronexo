# Task 5: Tanda weekend y personalizacion final

Project: `C:/Users/orlai/Desktop/ASTRONEXO_ULTIMATE/SISTEMA_CIERRE`

## Constraints
- TDD strict; no real sends.
- No restaurants, chains, suppressed contacts or confirmed-closed businesses.
- Every message must be traceable to observed evidence; one primary service and a natural question.
- Saturday and Sunday wording must be correct and low pressure.
- Do not revert others' changes.

## Files owned
- Modify `preparar_tanda_premium.py`, `lead_intent.py`, `lead_quality.py`, `health_check.py` and focused tests.

## Integration
- Consume `availability_for`, `diagnose_commercial_need`, global suppression and multidimensional learning.
- Persist `availability`, all diagnosis fields, `message_evidence`, `personalization_fingerprint`, learning contributions.

## Behavior
- Weekend batches select confirmed-open leads first; unknown can only be reserve, never claim open.
- Correct decision maker; do not address web maintainer.
- Block unsupported claims and duplicated message fingerprints/openings.
- Health check fails closed on missing evidence, wrong day or unavailable business.

## Report
- Record RED/GREEN and write `.superpowers/sdd/task-5-report.md`.

