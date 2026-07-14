# BANQA Method V6

Capa shadow y aislada para seleccionar leads y generar outreach basado en evidencia.

## Seguridad

- No envía emails, WhatsApps ni Instagram.
- No escribe en Google Sheets.
- No modifica V1–V5 ni Lead Radar V6.2.
- Solo escribe dentro del directorio indicado en `--output`.
- Elimina campos de secretos y tokens del resultado.

## Ejecutar

Desde `SISTEMA_CIERRE`:

```powershell
python BANQA_METHOD_V6\run_shadow.py BANQA_METHOD_V6\examples\sample_leads.json --limit 5
```

Salidas:

- `BANQA_METHOD_V6/output/banqa_shadow_results.json`
- `BANQA_METHOD_V6/output/banqa_shadow_results.csv`
- `BANQA_METHOD_V6/output/banqa_shadow_report.md`

## Tests

```powershell
python -m unittest discover -s BANQA_METHOD_V6\tests -v
python -m compileall BANQA_METHOD_V6
```

## Comparación con el sistema actual

1. Exportar una copia JSON/CSV de los candidatos actuales.
2. Ejecutar `run_shadow.py` sobre esa copia.
3. Comparar:
   - `banqa_fit_score` con `probability_score`;
   - `state` con la decisión actual;
   - evidencia realmente usada;
   - canal sugerido;
   - preview candidate;
   - calidad del mensaje.
4. No conectar V6 al sender hasta revisar manualmente respuestas y cierres durante al menos dos semanas.
