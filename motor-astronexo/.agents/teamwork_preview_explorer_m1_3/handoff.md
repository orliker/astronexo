# Handoff Report: AstroNexo Expansion Strategy

## 1. Observation
- **Current Architecture**: The system uses `1_buscar_leads.py` which generates leads primarily through the Overpass API (OpenStreetMap) and basic DuckDuckGo queries (`duckduckgo_search`).
- **Dependencies**: The `selenium` package is already installed in the local environment (version 4.44.0).
- **Constraints**: `PROJECT.md` and `ORIGINAL_REQUEST.md` explicitly forbid the use of paid APIs and emphasize using zero-cost methods (like Selenium or scraping). It also strictly forbids the use of AI quota for tests in `verificar_expansion.py`.
- **Target Output**: The output must seamlessly integrate with the existing bot infrastructure, returning data matching the keys used in `leads_raw.json` (`id`, `nombre`, `nicho`, `telefono`, `web`, etc.).

## 2. Logic Chain
- To generate a high-impact, zero-cost lead generation channel, we need a source with superior data to OpenStreetMap.
- Google Maps contains the most comprehensive and up-to-date B2B directory, including phone numbers, websites, and review metrics (which are great for personalization).
- Since the Google Places API is paid, we can construct `expansion_marketing.py` using a Selenium Headless WebDriver to search Google Maps (e.g., `https://www.google.com/maps/search/restaurantes+madrid`).
- Google Maps results are dynamically loaded inside a scrollable `div` container. We can use `driver.execute_script()` to scroll this container and force more results to load.
- We extract the business name, phone number, and website from the loaded result cards or by clicking them. 
- For safe verification, `verificar_expansion.py` needs to be an automated integration test that boots up headless Chrome, visits Google Maps, extracts at least one element, and asserts its presence. This verifies the scraping logic without making any LLM/AI calls (satisfying the zero-AI-quota constraint).

## 3. Caveats
- **DOM Instability**: Google frequently changes its DOM structure and class names. Relying on strict CSS classes might break. XPath relying on `aria-label` or role attributes is generally more stable.
- **Anti-Bot Measures**: Google Maps might serve a CAPTCHA if it detects high-volume headless scraping. Adding random delays (`time.sleep()`), rotating User-Agents, or using undetected-chromedriver might be necessary if standard Selenium is blocked.
- **Cookie Consent**: The script must anticipate the "Accept All Cookies" modal (specifically in the EU) and either bypass it via URL parameters (e.g., `&hl=en` and specific cookies) or click the accept button before attempting to parse results.

## 4. Conclusion
The most optimal expansion is a **Google Maps B2B Extractor** built with Selenium. I have generated the requested `brainstorming_report.md` in the project root containing 3 ideas and selecting this one. 
The implementation should reside in `expansion_marketing.py` as a function `extraer_leads_gmaps(nicho, ciudad, max_resultados)` which returns a list of dictionaries matching the system's lead structure.

## 5. Verification Method
The implementer agent must:
1. Implement `expansion_marketing.py` using `selenium.webdriver`.
2. Write `verificar_expansion.py` which calls `extraer_leads_gmaps('pizzeria', 'Madrid', 3)` and asserts `len(resultados) > 0` and `resultados[0]['nombre'] != ""`.
3. Run `python verificar_expansion.py`. A successful execution (`exit code 0`) definitively proves the strategy works.
