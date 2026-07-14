import json
import time
from bs4 import BeautifulSoup
from DrissionPage import ChromiumPage, ChromiumOptions

def scrape_businesses():
    url = "https://www.yellowpages.com/search?search_terms=restaurants&geo_location_terms=San+Francisco%2C+CA"
    print(f"Scraping {url} using DrissionPage (Cloudflare bypass)...")
    
    co = ChromiumOptions()
    # We can use headless mode to be unobtrusive, but headful is better for bypass
    # We keep the default (headful) but automatically close it
    page = ChromiumPage(co)
    
    try:
        page.get(url)
        # Give it a few seconds to let Cloudflare and JS render
        time.sleep(5)
        html = page.html
    finally:
        page.quit()

    soup = BeautifulSoup(html, "html.parser")
    businesses = []

    # Yellowpages search results
    results_divs = soup.find_all("div", class_="result")
    
    for div in results_divs:
        name_tag = div.find("a", class_="business-name")
        if not name_tag:
            continue
        
        name = name_tag.text.strip()
        
        phone_tag = div.find("div", class_="phones")
        phone = phone_tag.text.strip() if phone_tag else "N/A"
        
        locality_tag = div.find("div", class_="locality")
        locality = locality_tag.text.strip() if locality_tag else "N/A"
        street_tag = div.find("div", class_="street-address")
        street = street_tag.text.strip() if street_tag else "N/A"
        
        businesses.append({
            "name": name,
            "phone": phone,
            "address": f"{street}, {locality}"
        })
        
        if len(businesses) >= 5:
            break

    return businesses

if __name__ == "__main__":
    data = scrape_businesses()
    if data:
        print(json.dumps(data, indent=2))
        with open("results.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print("\nSuccessfully extracted 5 businesses and saved to results.json")
    else:
        print("No businesses found.")
