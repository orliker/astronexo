import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

options = Options()
options.add_argument("--headless")
options.add_argument("--disable-gpu")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
driver = webdriver.Chrome(options=options)

try:
    url = "https://www.google.com/maps/search/pizzeria+en+Madrid"
    driver.get(url)
    time.sleep(4)
    
    # Reject cookies
    try:
        buttons = driver.find_elements(By.TAG_NAME, "button")
        for b in buttons:
            if "rechazar" in b.text.lower() or "reject" in b.text.lower():
                b.click()
                time.sleep(2)
                break
    except Exception:
        pass
        
    print("Looking for role='feed'...")
    feeds = driver.find_elements(By.CSS_SELECTOR, "div[role='feed']")
    print(f"Found {len(feeds)} feeds")
    
    # Find links
    links = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/maps/place/"]')
    print(f"Found {len(links)} links")
    for link in links[:3]:
        print("Link text:", link.text.replace('\n', ' | '))
        print("Aria:", link.get_attribute("aria-label"))
        
except Exception as e:
    print(e)
finally:
    driver.quit()
