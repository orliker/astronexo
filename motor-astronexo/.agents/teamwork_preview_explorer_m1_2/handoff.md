# Handoff Report: Expansion Channel Strategy

## 1. Observation
- Read `ORIGINAL_REQUEST.md` (lines 12-28): Requires a `brainstorming_report.md` analyzing 3 high-impact expansion ideas, selecting the best one, and implementing it in `expansion_marketing.py` using strictly zero-cost APIs (e.g., Selenium). Requires a test script `verificar_expansion.py` that doesn't consume AI quota.
- Explored `1_buscar_leads.py` (lines 13-332): The current lead generation relies on `Nominatim` and `Overpass` (OpenStreetMap) along with `duckduckgo_search`. OpenStreetMap is great for physical stores but often lacks data on digital businesses.
- Explored `config.py` (lines 75-100): The system targets high-ticket niches like `startup_tecnologica`, `empresa_software`, and `agencia_marketing`. 

## 2. Logic Chain
- To effectively target high-ticket B2B niches, we need a source with high density, updated contact information, and quality signals (like reviews or lack of a website).
- OpenStreetMap lacks this density for B2B. Google Maps is the best repository but the API is paid.
- Using Selenium to scrape Google Maps fulfills the "strictly no paid APIs" requirement while providing access to massive amounts of high-quality local B2B leads.
- The `brainstorming_report.md` was generated locally, presenting 3 ideas (Google Maps Scraper, LinkedIn Scraper, Automated SEO). The Google Maps scraper was selected because it's technically feasible without user logins (avoiding immediate bans) and provides immediate, actionable leads that fit directly into the existing pipeline.

## 3. Caveats
- The implementation will require `selenium` to be installed in the environment (`pip install selenium`).
- It relies on Chrome being installed locally to use `webdriver.Chrome()`.
- Google Maps DOM structure uses obfuscated classes (e.g., `hfpxzc` for links). The implementer should try to use robust selectors (like `a` tags within `div[role="feed"]` or checking `aria-label`) to ensure long-term stability.

## 4. Conclusion
**Selected Idea**: Extracción de B2B en Google Maps mediante Selenium.
*Note: I have generated `brainstorming_report.md` locally in my `.agents/teamwork_preview_explorer_m1_2` folder. The implementer should copy or recreate it in the project root.*

**Implementation Strategy for `expansion_marketing.py`:**
1. Import `selenium.webdriver` and use Chrome in `--headless` mode to avoid popping up windows.
2. Create a function `buscar_leads_google_maps(termino_busqueda, max_resultados=10)`.
3. Target URL format: `https://www.google.com/maps/search/{termino_busqueda.replace(' ', '+')}/`.
4. Wait for the side panel (`div[role="feed"]`) to load using `WebDriverWait`.
5. Inject Javascript to scroll the feed: `driver.execute_script("arguments[0].scrollBy(0, 1000);", feed_element)`. Repeat this in a loop until enough results load.
6. Extract the anchor tags that represent businesses. Extract the business name (often the `aria-label` of the link). 
7. Return a list of dictionaries matching the system's standard (e.g., `{"nombre": nombre, "url_mapa": href, "canal": "whatsapp"}`). 

**Test Strategy for `verificar_expansion.py`:**
1. Import the function from `expansion_marketing.py`.
2. Run a fast, narrow test: `resultados = buscar_leads_google_maps("pizzeria en centro madrid", max_resultados=3)`.
3. Check results: `assert len(resultados) > 0`, and `assert "nombre" in resultados[0]`.
4. Print a success message and exit with code 0 (`sys.exit(0)`).
5. This completely avoids triggering any AI capabilities (like generating messages or sending prompts), costing zero quota.

## 5. Verification Method
After the implementer writes the code:
1. Run `python verificar_expansion.py`
2. If the terminal prints the success message and finishes without errors (Exit Code 0), the scraping logic is correctly bypassing blocks and extracting data at zero cost.
