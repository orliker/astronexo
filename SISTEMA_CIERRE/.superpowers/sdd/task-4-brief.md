# Task 4: Atribucion correcta y aprendizaje multidimensional

Project: `C:/Users/orlai/Desktop/ASTRONEXO_ULTIMATE/SISTEMA_CIERRE`

## Constraints
- TDD strict. Preserve existing campaign data via migrations.
- One response maps to one confirmed prior attempt.
- `manual_review`, `reserved`, `failed_retryable` are not sends.
- Do not revert others' changes.

## Files owned
- Modify `campaign_store.py`, `outreach_analytics.py`, `outreach_learning.py`.
- Modify focused tests only.

## Required model
- Attempt fields: `attempt_id`, candidate, service, contact source, variant, base score, UTC send time, timezone, local weekday/slot.
- Human feedback: attempt, label, note, confidence, timestamp.
- Separate bounded contributions for service, source and time slot.

## Behavior
- Duplicate phone across campaigns is attributed once to latest valid prior send.
- Ignore responses before send or outside window; rates <= 1.
- Wrong contact penalizes source, not service. Demo/call interest rewards offer/message.
- Small samples are smoothed; adjustments decay by recency and are bounded.

## Verification/report
- Record RED and GREEN evidence. Write `.superpowers/sdd/task-4-report.md`.
