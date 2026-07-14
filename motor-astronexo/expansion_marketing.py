import time
import uuid
import urllib.parse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

def extraer_leads_gmaps(nicho, ciudad, max_resultados=5):
    """
    Scrapea Google Maps de forma invisible (headless) para encontrar leads B2B
    sin usar APIs de pago.
    Devuelve una lista de diccionarios compatibles con leads_raw.json.
    """
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")
    options.add_argument("--lang=es-ES")
    
    driver = webdriver.Chrome(options=options)
    leads = []
    
    try:
        query = f"{nicho} en {ciudad}"
        url = f"https://www.google.com/maps/search/{urllib.parse.quote(query)}"
        driver.get(url)
        time.sleep(3)
        
        # 1. Intentar rechazar o aceptar cookies
        try:
            buttons = driver.find_elements(By.TAG_NAME, "button")
            for b in buttons:
                texto = b.text.lower()
                if "rechazar" in texto or "reject" in texto or "aceptar" in texto or "accept" in texto:
                    b.click()
                    time.sleep(1)
                    break
        except Exception:
            pass

        # 2. Iterar por cada resultado extrayendo detalles
        intentos_scroll = 0
        enlaces_procesados = set()
        
        while len(leads) < max_resultados and intentos_scroll < 5:
            enlaces = driver.find_elements(By.CSS_SELECTOR, 'a[href*="/maps/place/"]')
            
            if not enlaces:
                intentos_scroll += 1
                time.sleep(2)
                continue
                
            # Procesaremos guardando los URLs en lugar de iterar por Webelements para evitar StaleElement
            urls_a_procesar = []
            for e in enlaces:
                try:
                    href = e.get_attribute("href")
                    if href and href not in enlaces_procesados:
                        urls_a_procesar.append(href)
                except Exception:
                    pass
            
            if not urls_a_procesar:
                # scroll down
                try:
                    driver.execute_script("arguments[0].scrollIntoView(true);", enlaces[-1])
                    time.sleep(2)
                except Exception:
                    pass
                intentos_scroll += 1
                continue
                
            for href in urls_a_procesar:
                if len(leads) >= max_resultados:
                    break
                    
                # Buscar el elemento de nuevo para evitar StaleElement
                try:
                    enlace = driver.find_element(By.CSS_SELECTOR, f'a[href="{href}"]')
                    nombre = enlace.get_attribute("aria-label") or ""
                except Exception:
                    continue
                    
                enlaces_procesados.add(href)
                
                if not nombre:
                    continue
                    
                # Click to load details
                try:
                    driver.execute_script("arguments[0].click();", enlace)
                    time.sleep(3)
                except Exception:
                    continue
                
                # Extract phone
                telefono = ""
                try:
                    phone_btns = driver.find_elements(By.CSS_SELECTOR, "button[data-item-id^='phone:tel:']")
                    if phone_btns:
                        telefono = phone_btns[0].get_attribute("data-item-id").replace("phone:tel:", "")
                except Exception:
                    pass
                    
                # Extract web
                web = ""
                try:
                    web_btns = driver.find_elements(By.CSS_SELECTOR, "a[data-item-id='authority']")
                    if web_btns:
                        web = web_btns[0].get_attribute("href")
                except Exception:
                    pass
                
                lead = {
                    "id": f"gmaps/{uuid.uuid4().hex[:8]}",
                    "nombre": nombre,
                    "nicho": nicho,
                    "telefono": telefono,
                    "telefono_visible": telefono,
                    "web": web,
                    "email": "",
                    "instagram": False,
                    "facebook": False,
                    "direccion": ciudad,
                    "lat": 0, "lon": 0,
                    "tiene_web": bool(web),
                    "tiene_tel": bool(telefono),
                    "tiene_social": False,
                    "horario": "",
                    "web_estado": "ok" if web else "sin_web",
                    "tiene_email": False,
                    "canal": "email" if web else ("whatsapp" if telefono else "ninguno"),
                    "ciudad": ciudad,
                    "ubicacion": ciudad,
                    "gmaps_url": href
                }
                leads.append(lead)
                
            intentos_scroll += 1

    except Exception as e:
        print(f"Error extrayendo leads de GMaps: {e}")
    finally:
        driver.quit()
        
    return leads
