import os
import time
from pathlib import Path
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import ia

DIR_BASE = Path(__file__).parent
DIR_FOTOS = DIR_BASE / "Instagram_Photos"

def iniciar_chrome():
    options = Options()
    options.binary_location = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
    
    perfil_path = DIR_FOTOS.parent / "Perfil_Bot"
    options.add_argument(f"user-data-dir={perfil_path}")
    options.add_argument("--disable-notifications")
    
    driver = webdriver.Chrome(options=options)
    driver.implicitly_wait(10)
    return driver

def auditar_perfil():
    print("Iniciando auditoria de Instagram...")
    driver = iniciar_chrome()
    wait = WebDriverWait(driver, 15)
    
    try:
        driver.get("https://www.instagram.com/astronexostudio/")
        time.sleep(5)
        
        # Extraer biografia
        try:
            bio_element = wait.until(EC.presence_of_element_located((By.XPATH, "//h1[contains(@dir, 'auto')]")))
            bio_texto = bio_element.text
        except:
            bio_texto = "No se pudo extraer la biografia."
            
        # Extraer seguidores
        try:
            seguidores_elem = driver.find_elements(By.XPATH, "//span[contains(@class, 'html-span')]")
            estadisticas = [elem.text for elem in seguidores_elem if elem.text.isdigit() or 'K' in elem.text or 'M' in elem.text]
        except:
            estadisticas = []

        print("\n--- DATOS EXTRAIDOS ---")
        print(f"Biografia actual:\n{bio_texto}")
        print(f"Estadisticas base: {estadisticas}")
        print("-----------------------\n")
        
        print("Enviando datos a la IA para Auditoria...")
        
        prompt = f"""
        Actua como un experto en Marketing Digital y SEO para Instagram de Alto Nivel.
        Acabo de extraer la biografia de una Agencia de Marketing llamada AstroNexo Studio.
        
        Biografia actual encontrada:
        "{bio_texto}"
        
        Tu tarea:
        1. Critica duramente la biografia actual si no suena como un negocio B2B de alto ticket (3000 euros/mes).
        2. Dame 2 opciones de Biografia Optimizada (max 150 caracteres) que incluyan:
           - Un gancho claro (Qué hacemos).
           - Autoridad (Para quién lo hacemos).
           - Call to Action (Enlace).
        3. Dame 3 consejos de SEO para Instagram (Nombres de usuario, palabras clave, etc) para AstroNexo.
        """
        
        reporte = ia.generar_texto(prompt)
        
        with open("AUDITORIA_MARKETING.md", "w", encoding="utf-8") as f:
            f.write("# Auditoría de Marketing SEO - AstroNexo Studio\n\n")
            f.write(reporte)
            
        print("Auditoria guardada en AUDITORIA_MARKETING.md")
        
    except Exception as e:
        print(f"Error durante auditoria: {e}")
    finally:
        driver.quit()

if __name__ == "__main__":
    auditar_perfil()
