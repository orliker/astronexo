# AstroNexo Business Engine - Lead Engine Scope

## Architecture
- **motor_scraper**: Recolecta datos de empresas evadiendo protecciones.
- **motor_validation**: Verifica emails y teléfonos (SMTP, regex, WhatsApp checks).
- **motor_simulator**: Simula conversiones A/B/C en frío.

## Milestones
| # | Name | Scope | Dependencies | Status |
|---|------|-------|-------------|--------|
| 1 | Scraping/Bypass | Script de extracción | none | DONE |
| 2 | Validation | Validación SMTP y formato/regex WhatsApp | none | DONE |
| 3 | Simulator | Simulador IA para evaluar A/B/C win rates | none | DONE |

## Code Layout
- `scraper/`
- `validation/`
- `simulator/`
- `tests/`
