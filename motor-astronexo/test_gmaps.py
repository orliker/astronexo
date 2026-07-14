import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

def test():
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    
    driver = webdriver.Chrome(options=options)
    try:
        url = "https://www.google.com/maps/search/pizzeria+en+Madrid"
        print(f"Loading {url}")
        driver.get(url)
        time.sleep(3)
        print("Title:", driver.title)
        
        # Try to reject cookies if presented
        try:
            buttons = driver.find_elements(By.TAG_NAME, "button")
            for b in buttons:
                if "Rechazar" in b.text or "Reject" in b.text:
                    b.click()
                    print("Clicked reject cookies")
                    time.sleep(2)
                    break
        except Exception as e:
            print("No cookie button found or clicked")

        # Get elements
        # Usually results are in 'a' tags with href containing '/maps/place/'
        # Wait until at least one link is found
        links = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/maps/place/"]')
        print(f"Found {len(links)} place links initially")
        
        # Let's see the aria-labels of the links
        for link in links[:5]:
            print(link.get_attribute("aria-label"))
            
    finally:
        driver.quit()

if __name__ == "__main__":
    test()
