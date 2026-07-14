import os
from instagrapi import Client
from instagrapi.mixins.challenge import ChallengeChoice
from pathlib import Path
import secreto

def challenge_code_handler(username, choice):
    if choice == getattr(ChallengeChoice, "SMS", 0):
        print(f"\n[!] INSTAGRAM SEGURIDAD: Instagram ha enviado un código por SMS al teléfono de {username}.")
    elif choice == getattr(ChallengeChoice, "EMAIL", 1):
        print(f"\n[!] INSTAGRAM SEGURIDAD: Instagram ha enviado un código al correo de {username}.")
    else:
        print(f"\n[!] INSTAGRAM SEGURIDAD: Instagram requiere verificación para {username}.")
        
    return input(">>> Introduce el código de 6 dígitos que te enviaron: ").strip()

def login_instagram():
    d = secreto.cargar()
    user = d.get("INSTAGRAM_USER", "").strip()
    pw = d.get("INSTAGRAM_PASSWORD", "").strip()
    
    if not user or not pw or user == "tu_usuario_de_instagram":
        print("[ERROR] Faltan credenciales de Instagram en secreto.env")
        return None
        
    cl = Client()
    cl.challenge_code_handler = challenge_code_handler
    
    # Recomendado: añadir proxy aquí si hay bloqueos masivos
    # cl.set_proxy("http://ip:port")
    try:
        # Cache de sesión para evitar baneos
        session_file = Path("instagram_session.json")
        if session_file.exists():
            cl.load_settings(session_file)
        
        cl.login(user, pw)
        cl.dump_settings(session_file)
        print("[Instagram] Sesión iniciada con éxito.")
        return cl
    except Exception as e:
        print(f"[ERROR] Error iniciando sesión en Instagram: {e}")
        return None

def enviar_dm_instagram(cl, username, mensaje):
    if not cl:
        return False
        
    try:
        username = username.replace("https://instagram.com/", "").replace("/", "").replace("@", "")
        print(f"[Instagram] Buscando a {username}...")
        user_id = cl.user_id_from_username(username)
        print(f"[Instagram] Enviando DM a {username} ({user_id})...")
        cl.direct_send(mensaje, user_ids=[user_id])
        print(f"[EXITO] DM enviado a {username}.")
        return True
    except Exception as e:
        print(f"[ERROR] Error enviando DM a {username}: {e}")
        return False

if __name__ == "__main__":
    print("Módulo de Instagram Automático Listo.")
