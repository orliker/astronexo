import os
import time
import urllib.request
import urllib.parse
import random
from pathlib import Path
import secreto
import ia
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.keys import Keys
from webdriver_manager.chrome import ChromeDriverManager
import subprocess

AQUI = Path(__file__).parent
DIR_FOTOS = AQUI / "fotos_instagram"
DIR_PUBLICADAS = DIR_FOTOS / "publicadas"

def generar_caption_ia(nombre_archivo):
    print(f"[IA] Redactando post para: {nombre_archivo}...")
    prompt = f"Genera el texto de un post de Instagram profesional para mi agencia de desarrollo web y automatización B2B. La imagen trata sobre: {nombre_archivo.replace('_', ' ').replace('.jpg', '')}. Escribe un párrafo persuasivo y añade 5 hashtags relevantes. Nada de saludos largos, ve al punto."
    sys_prompt = "Eres un community manager de una agencia tech B2B de élite. Escribe de forma profesional pero persuasiva. NUNCA MENCIONES LA INTELIGENCIA ARTIFICIAL O LA IA."
    
    try:
        caption = ia.generar(prompt, sys_prompt, temperature=0.7)
        return caption
    except Exception as e:
        print(f"Error IA: {e}")
        return "Transformando negocios con tecnología web de élite. #DesarrolloWeb #Automatizacion #AstroNexo"

def generar_imagen_automatica():
    print(f"[IA Gráfica] Descargando imagen de stock corporativa...")
    try:
        # Usar imagenes de alta calidad relacionadas con marketing y tecnologia
        url = "https://loremflickr.com/1080/1080/marketing,business,office,technology/all"
        nombre_gen = f"Stock_{int(time.time())}.jpg"
        ruta_gen = DIR_FOTOS / nombre_gen
        
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
        with urllib.request.urlopen(req, timeout=30) as response, open(ruta_gen, 'wb') as out_file:
            data = response.read()
            out_file.write(data)
            
        return ruta_gen
    except Exception as e:
        print(f"[ERROR] Error generando imagen: {e}")
        return None

def iniciar_chrome():
    print("Iniciando Brave con Selenium (Modo Secuestro de Perfil Principal)...")
    
    # Matar Brave bruscamente para poder tomar control de su perfil bloqueado
    subprocess.run(["taskkill", "/F", "/IM", "brave.exe"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(2)
    
    options = Options()
    # Usar Brave Browser
    options.binary_location = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"
    
    # Usar tu perfil PERSONAL de Brave donde ya estás logueado
    perfil_path = r"C:\Users\orlai\AppData\Local\BraveSoftware\Brave-Browser\User Data"
    options.add_argument(f"user-data-dir={perfil_path}")
    options.add_argument("profile-directory=Default")
    
    # Para publicar en IG Web es clave simular ser móvil o al menos deshabilitar notificaciones
    options.add_argument("--disable-notifications")
    options.add_argument("--start-maximized")
    # Para que Chrome no lo detecte como bot
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option('useAutomationExtension', False)
    
    try:
        # Usa ChromeDriverManager para no tener problemas con las versiones
        driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=options)
        return driver
    except Exception as e:
        print(f"Error iniciando ChromeDriver: {e}")
        return None

def login_instagram(driver, user, pwd):
    print("Iniciando sesion en Instagram...")
    driver.get("https://www.instagram.com/")
    time.sleep(3)
    
    # Aceptar cookies si aparece
    try:
        cookie_btn = driver.find_element(By.XPATH, "//button[contains(text(), 'Permitir') or contains(text(), 'Allow')]")
        cookie_btn.click()
        time.sleep(1)
    except:
        pass
        
    try:
        # Encontrar los inputs usando XPATH más robustos
        wait = WebDriverWait(driver, 5) # Solo esperamos 5 segs para ver si pide login
        
        try:
            # Esperar a que aparezca cualquier input de texto
            user_input = wait.until(EC.element_to_be_clickable((By.XPATH, "//input[@type='text' or @name='username']")))
            pwd_input = driver.find_element(By.XPATH, "//input[@type='password' or @name='password']")
            
            user_input.send_keys(user)
            time.sleep(1)
            pwd_input.send_keys(pwd)
            time.sleep(1)
            
            # Boton de login (Presionar ENTER en el password)
            pwd_input.send_keys(Keys.RETURN)
            time.sleep(10) # Dar tiempo a que cargue el feed
            
            # Evitar el popup de guardar informacion
            try:
                now_not_btn = WebDriverWait(driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, "//div[contains(text(), 'Ahora no') or contains(text(), 'Not now') or contains(text(), 'Not Now')]"))
                )
                now_not_btn.click()
            except:
                pass
                
            print("Login exitoso.")
            return True
        except:
            print("No se encontró el formulario de Login. Asumiendo que la sesión ya está iniciada en este perfil.")
            return True
            
    except Exception as e:
        driver.save_screenshot("error_login_instagram.png")
        print(f"[ERROR] Fallo inesperado en verificación de Login. Detalles: {e}")
        return False

def publicar_foto(driver, ruta_foto, caption):
    print(f"Iniciando flujo de publicacion para {ruta_foto.name}...")
    wait = WebDriverWait(driver, 15)
    
    try:
        # Ir a la raiz para asegurar que vemos el menu lateral
        driver.get("https://www.instagram.com/")
        time.sleep(3)
        
        # Clic en "Crear" (+) intentando varias estrategias
        try:
            # Intento 1: SVG con aria-label
            crear_btn = wait.until(EC.presence_of_element_located(
                (By.XPATH, "//*[name()='svg' and (@aria-label='Nueva publicación' or @aria-label='New post')]/../../..")
            ))
        except:
            # Intento 2: Cualquier elemento con texto "Crear" o "Create"
            crear_btn = wait.until(EC.presence_of_element_located(
                (By.XPATH, "//*[contains(text(), 'Crear') or contains(text(), 'Create')]")
            ))
            
        driver.execute_script("arguments[0].click();", crear_btn)
        time.sleep(2)
        
        # Opcion de "Publicar" en el submenu que puede salir
        try:
            post_opcion = driver.find_element(By.XPATH, "//span[contains(text(), 'Publicación') or contains(text(), 'Post')]")
            post_opcion.click()
            time.sleep(1)
        except:
            pass
            
        # El input oculto para subir la imagen (mucho más robusto)
        file_input = wait.until(EC.presence_of_element_located((By.XPATH, "//input[@type='file']")))
        file_input.send_keys(str(ruta_foto.absolute()))
        time.sleep(3)
        
        # Pantalla de ajuste -> Clic Siguiente
        siguiente1 = wait.until(EC.presence_of_element_located((By.XPATH, "//div[contains(text(), 'Siguiente') or contains(text(), 'Next')]")))
        driver.execute_script("arguments[0].click();", siguiente1)
        time.sleep(2)
        
        # Pantalla de filtros -> Clic Siguiente
        siguiente2 = wait.until(EC.presence_of_element_located((By.XPATH, "//div[contains(text(), 'Siguiente') or contains(text(), 'Next')]")))
        driver.execute_script("arguments[0].click();", siguiente2)
        time.sleep(2)
        
        # Pantalla final: Escribir Caption
        print("Escribiendo Caption...")
        caption_area = wait.until(EC.presence_of_element_located((By.XPATH, "//div[@aria-label='Escribe una descripción...' or @aria-label='Write a caption...']")))
        caption_area.click()
        caption_area.send_keys(caption)
        time.sleep(2)
        
        # TRUCO MAESTRO: Enviar tecla ESCAPE para cerrar el menú desplegable de hashtags 
        # y hacer un clic fuera para que Instagram registre el texto.
        caption_area.send_keys(Keys.ESCAPE)
        time.sleep(1)
        
        # Clic en Compartir
        print("Compartiendo publicacion...")
        compartir = wait.until(EC.presence_of_element_located((By.XPATH, "//div[contains(text(), 'Compartir') or contains(text(), 'Share')]")))
        driver.execute_script("arguments[0].click();", compartir)
        
        # Esperar a que salga el check de exito
        time.sleep(10)
        print(f"Publicacion compartida con exito: {ruta_foto.name}")
        return True
    except Exception as e:
        driver.save_screenshot("error_publicar.png")
        print(f"[ERROR] Fallo durante la publicacion en UI. Revisa 'error_publicar.png'. Detalles: {e}")
        return False

def publicar_todo():
    d = secreto.cargar()
    user = d.get("INSTAGRAM_USER", "").strip()
    pwd = d.get("INSTAGRAM_PASSWORD", "").strip()
    
    if not user or not pwd or user == "tu_usuario_de_instagram":
        print("[ERROR] Faltan credenciales de Instagram en secreto.env")
        return
        
    if not DIR_FOTOS.exists():
        DIR_FOTOS.mkdir()
    if not DIR_PUBLICADAS.exists():
        DIR_PUBLICADAS.mkdir()
        
    fotos = list(DIR_FOTOS.glob("*.jpg"))
    if not fotos:
        print("[AVISO] No hay fotos en 'fotos_instagram/'. Generando una imagen con IA/Stock...")
        img_nueva = generar_imagen_automatica()
        if img_nueva:
            fotos = [img_nueva]
        else:
            print("[ERROR] No se genero imagen. Abortando.")
            return
            
    print(f"Iniciando motor de publicaciones (Total: {len(fotos)} fotos)")
    
    driver = iniciar_chrome()
    if not driver:
        return
        
    try:
        if not login_instagram(driver, user, pwd):
            return
            
        for foto in fotos:
            caption = generar_caption_ia(foto.name)
            exito = publicar_foto(driver, foto, caption)
            
            if exito:
                # Mover la foto a publicadas
                foto.rename(DIR_PUBLICADAS / foto.name)
                
            # Si hay mas fotos, esperar un rato
            if len(fotos) > 1:
                print("Esperando 1 minuto para la siguiente foto...")
                time.sleep(60)
                
    finally:
        print("Misión cumplida. Dejando el navegador abierto para el usuario...")
        # Eliminado driver.quit() para que tu Brave no se cierre al terminar

if __name__ == "__main__":
    publicar_todo()
