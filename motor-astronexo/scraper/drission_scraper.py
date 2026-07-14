import json
import time
from DrissionPage import ChromiumPage, ChromiumOptions

def scrape_businesses():
    co = ChromiumOptions()
    page = ChromiumPage(co)
    
    url = "https://www.yellowpages.com/search?search_terms=restaurants&geo_location_terms=San+Francisco%2C+CA"
    print(f"Scraping {url} with DrissionPage...")
    
    page.get(url)
    time.sleep(5)
    
    html = page.html
    with open("page.html", "w", encoding="utf-8") as f:
        f.write(html)
    
    businesses = []
    
    # Try different selectors based on standard YP layout
    results = page.eles('.result')
    if not results:
        results = page.eles('.search-result')
        
    for result in results:
        try:
            name_ele = result.ele('.business-name')
            if not name_ele:
                name_ele = result.ele('h2')
            name = name_ele.text if name_ele else "N/A"
            
            phone_ele = result.ele('.phones')
            phone = phone_ele.text if phone_ele else "N/A"
            
            locality_ele = result.ele('.locality')
            locality = locality_ele.text if locality_ele else "N/A"
            
            street_ele = result.ele('.street-address')
            street = street_ele.text if street_ele else "N/A"
            
            if name != "N/A":
                businesses.append({
                    "name": name,
                    "phone": phone,
                    "address": f"{street}, {locality}"
                })
        except Exception as e:
            print(f"Error parsing result: {e}")
            continue
            
        if len(businesses) >= 5:
            break
            
    page.quit()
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
