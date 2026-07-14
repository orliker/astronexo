# Original User Request

## Initial Request — 2026-06-07T05:22:17+01:00

Realizar una optimización final del "AstroNexo Business Engine" para elevar la calidad del código de un 4/5 a un 5/5 perfecto. Se acaba de completar una auditoría independiente exhaustiva que identificó los puntos débiles exactos. El equipo debe corregir TODOS los problemas encontrados, mejorar la búsqueda y clasificación de leads, y dejar el motor listo para producción sin un solo defecto.

Working directory: C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo
Integrity mode: development

## Context from Independent Audit

The following issues were identified by two independent auditor agents. All must be addressed:

### CRITICAL Security
- `secreto.env` contains LIVE credentials (Gmail password, API keys, Instagram password) inside the project directory. Must be MOVED to `C:\Users\orlai\.astronexo\secreto.env` and deleted from project dir.
- `ia.py` sends Gemini API key as URL parameter (`?key=xxx`). Must be moved to HTTP headers.
- `config.py` has personal phone/email hardcoded in source. Must read from `secreto.env`.

### HIGH Priority Bugs
- `ENVIO_MAX_DIA=25` in `secreto.env` is IGNORED. `config.py` uses `ENVIO_MAX_DIA_EMAIL=150`. Must honor the env value as the override.
- `EMAIL_RE` regex is defined in 3 separate files (`core_fuentes.py`, `core_scraper.py`, `1_buscar_leads.py`). Must be unified in `core_validacion.py`.
- `EMAIL_BASURA` junk list exists in both `core_scraper.py` and `core_validacion.py` with different entries. Must be unified.
- `extra_whatsapp.py` line 72: `json.loads(resp)` has no try/except for malformed Overpass response.
- `personalizar.py` still has wrapper functions `idioma_de()` and `directiva_de()` that just delegate to `core_idioma`. Remove them and import directly.
- Race condition on `campana.json`: Add file locking or a check to prevent concurrent writes.

### MEDIUM Improvements for Better Search & Classification
- Lead scoring should incorporate email validation results (verified email = higher score).
- Lead scoring should factor in whether the business has a phone number AND email (multi-channel = higher value).
- Add duplicate lead detection across runs (same business name + city = skip).
- The web verification (`core_scraper.py`) truncates HTML at 300,000 bytes but doesn't handle encoding errors gracefully.
- `auto_responder.py` should have a daily response cap to prevent abuse.
- Weekend business filter `abre_en_finde()` uses case-insensitive "sa"/"su" matching which could false-match words like "massage". Use proper OSM format `Sa`/`Su`.

### LOW Polish
- `PyAutoGUI` is in `requirements.txt` but never imported in current code — clean up.
- Add type hints to all `core_*` module public functions.
- Normalize email addresses (handle Gmail dots and `+tag` aliases as duplicates).

## Requirements

### R1. Fix All Security Vulnerabilities
Resolve every CRITICAL and HIGH security issue listed in the audit context above. The codebase must not contain any plaintext credentials, hardcoded personal data, or API keys in URLs after this pass.

### R2. Improve Search Quality and Lead Classification
Enhance the lead scoring algorithm to produce higher-quality, better-ranked prospects. Eliminate duplicate leads across runs. Ensure the validation pipeline (email DNS, phone format, closed-business detection) feeds back into the scoring so that fully-verified, multi-channel leads rank highest.

### R3. Harden Reliability and Code Quality
Fix all remaining bugs from the audit (race conditions, missing error handling, duplicated constants). Add type hints to core modules. Clean up dead dependencies. The codebase should pass `python -m compileall .` with zero errors and have zero duplicated utility definitions.

## Acceptance Criteria

### Security
- [ ] `secreto.env` does NOT exist in the project directory. It exists ONLY at `C:\Users\orlai\.astronexo\secreto.env`.
- [ ] `ia.py` sends the Gemini API key via HTTP headers, not URL parameters.
- [ ] `config.py` reads personal phone/email from `secreto.env`, not hardcoded.

### Search & Classification Quality
- [ ] Running `python 1_buscar_leads.py` with a test config produces leads sorted by a scoring algorithm that weights: email verification status, phone availability, web status, and multi-channel reachability.
- [ ] Running the search twice for the same city does not produce duplicate leads in `leads_raw.json` (deduplication by business name + city).

### Code Integrity
- [ ] `python -m compileall .` reports zero errors.
- [ ] `EMAIL_RE` is defined in exactly ONE file (`core_validacion.py`) and imported elsewhere.
- [ ] `EMAIL_BASURA` is defined in exactly ONE file and imported elsewhere.
- [ ] No wrapper functions exist that simply delegate to `core_idioma` — direct imports only.
- [ ] `requirements.txt` contains only actually-used dependencies.
