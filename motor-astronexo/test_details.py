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
        
    links = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/maps/place/"]')
    if links:
        link = links[0]
        print("Clicking:", link.get_attribute("aria-label"))
        # we can use execute_script to click because sometimes it's intercepted
        driver.execute_script("arguments[0].click();", link)
        time.sleep(3)
        
        # Phone?
        try:
            phone_btns = driver.find_elements(By.CSS_SELECTOR, "button[data-item-id^='phone:tel:']")
            if phone_btns:
                phone = phone_btns[0].get_attribute("data-item-id").replace("phone:tel:", "")
                print("Phone:", phone)
        except Exception as e:
            pass
            
        # Website?
        try:
            web_btns = driver.find_elements(By.CSS_SELECTOR, "a[data-item-id='authority']")
            if web_btns:
                web = web_btns[0].get_attribute("href")
                print("Web:", web)
        except Exception as e:
            pass
            
except Exception as e:
    print(e)
finally:
    driver.quit()
