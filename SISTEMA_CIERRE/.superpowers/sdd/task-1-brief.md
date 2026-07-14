# Task 1: Motor de disponibilidad conservador

Project: `C:/Users/orlai/Desktop/ASTRONEXO_ULTIMATE/SISTEMA_CIERRE`

Also modifies scraper project: `C:/Users/orlai/Desktop/AstroNexo_Business_Engine/00_Motor_de_Ventas/motor-astronexo`

## Global constraints

- No restaurantes en nuevas tandas.
- No afirmar problemas sin evidencia observada.
- No realizar envios reales durante pruebas o simulaciones.
- Todo comportamiento nuevo se desarrolla con TDD: write a failing test and run it before production code.
- This directory is not a Git repository. Do not run destructive Git commands.
- Other agents and the user may have changes. Never revert edits you did not make.

## Files owned

- Create `business_availability.py`.
- Modify scraper `core_validacion.py` and `1_buscar_leads.py` only where required for availability metadata.
- Create `tests/test_business_availability.py`.

## Required API

- `availability_for(opening_hours: str, when: datetime) -> AvailabilityResult`.
- `enrich_availability(lead: dict, checked_at: datetime) -> dict`.
- Result fields: `status` (`open`, `closed`, `unknown`), `reason`, `day_code`, `intervals`.

## Required behavior

- Correctly handle `Sa off`, `Su off`, `Mo-Sa`, `24/7`, split shifts and overnight shifts.
- Empty or unsupported syntax returns `unknown`, never optimistic `open`.
- The scraper preserves `opening_hours_raw`, `hours_source`, `hours_checked_at`, `opens_saturday`, `opens_sunday`.
- Replace the old substring weekend check in `core_validacion.py` with conservative behavior. Avoid fragile cross-project imports; a small compatible adapter is acceptable, but do not duplicate the full parser.

## Verification

1. Run the new focal test in RED state and record the expected failure.
2. Implement the minimum required behavior.
3. Run `python -m unittest tests.test_business_availability -v` from SISTEMA_CIERRE.
4. Run existing relevant tests if imports are affected.
5. Write a report to `.superpowers/sdd/task-1-report.md` containing changed files, RED evidence, GREEN evidence, concerns and a short self-review.
