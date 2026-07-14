# Task 6: Orquestador 24/7 y demostracion sin envio

Project: `C:/Users/orlai/Desktop/ASTRONEXO_ULTIMATE/SISTEMA_CIERRE`

## Constraints
- TDD strict; simulation must never invoke senders.
- Discovery may run continuously; outbound remains contextual and guarded.
- Inbound monitoring remains active 24/7.
- Do not alter Windows tasks destructively; make script/config changes and report any OS-level limitation.
- Do not revert others' changes.

## Files owned
- Modify `orquestador.py`, `EJECUTAR_CICLO_PROGRAMADO.bat`.
- Create `simular_fin_de_semana.py`.
- Create focused tests.

## API/behavior
- `discovery_allowed(now) -> bool` always permits scheduled discovery.
- `outreach_allowed(now, batch) -> bool` checks local window, healthy batch and weekend open evidence.
- Simulation `--date YYYY-MM-DD --limit N` writes JSON and Markdown with business, schedule, evidence, pain, service, decision maker, message and score.
- Sunday requires healthy open-business batch.

## Report
- Record RED/GREEN, generated artifact paths and write `.superpowers/sdd/task-6-report.md`.
