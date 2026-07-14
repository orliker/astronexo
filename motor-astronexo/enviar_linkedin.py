import os
from linkedin_api import Linkedin
import secreto

def login_linkedin():
    d = secreto.cargar()
    user = d.get("LINKEDIN_USER", "").strip()
    pw = d.get("LINKEDIN_PASSWORD", "").strip()
    
    if not user or not pw or user == "tu_correo_de_linkedin":
        print("❌ Faltan credenciales de LinkedIn en secreto.env")
        return None
        
    try:
        api = Linkedin(user, pw)
        print("[LinkedIn] Sesión iniciada con éxito.")
        return api
    except Exception as e:
        print(f"❌ Error iniciando sesión en LinkedIn: {e}")
        return None

def enviar_mensaje_linkedin(api, profile_urn_or_public_id, mensaje):
    if not api:
        return False
        
    try:
        print(f"[LinkedIn] Enviando mensaje a {profile_urn_or_public_id}...")
        # Nota: enviar mensajes a no-contactos puede requerir InMail
        api.send_message(message_body=mensaje, recipients=[profile_urn_or_public_id])
        print(f"✅ Mensaje de LinkedIn enviado a {profile_urn_or_public_id}.")
        return True
    except Exception as e:
        print(f"❌ Error enviando mensaje a {profile_urn_or_public_id}: {e}")
        return False

if __name__ == "__main__":
    print("Módulo de LinkedIn Automático Listo.")
