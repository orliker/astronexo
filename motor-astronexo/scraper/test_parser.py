import json
from bs4 import BeautifulSoup

def parse_html():
    with open("page.html", "r", encoding="utf-8") as f:
        html = f.read()

    soup = BeautifulSoup(html, "html.parser")
    businesses = []

    # Yellowpages search results
    results_divs = soup.find_all("div", class_="result")
    print(f"Found {len(results_divs)} result divs")
    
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
    data = parse_html()
    if data:
        print(json.dumps(data, indent=2))
        with open("results.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        print("\nSuccessfully extracted 5 businesses and saved to results.json")
    else:
        print("No businesses found.")
