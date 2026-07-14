# -*- coding: utf-8 -*-
"""
Script to automatically draft and publish content to Instagram using the official Graph API.
This requires an Instagram Professional account linked to a Facebook Page, and a Facebook Developer App.
"""
import os
import json
import urllib.request
import urllib.parse
import urllib.error
import time
import random

import ia
import secreto

# Graph API Version
API_VERSION = "v19.0"

def publish_to_instagram(image_url, caption, access_token, ig_user_id):
    """
    Publish an image to Instagram using the official Instagram Graph API.
    
    Step 1: Create a media object container.
    Step 2: Publish the container.
    """
    base_url = f"https://graph.facebook.com/{API_VERSION}/{ig_user_id}"
    
    # --- Step 1: Create media object container ---
    container_url = f"{base_url}/media"
    container_payload = {
        "image_url": image_url,
        "caption": caption,
        "access_token": access_token
    }
    
    data = urllib.parse.urlencode(container_payload).encode("utf-8")
    req = urllib.request.Request(container_url, data=data, method="POST")
    
    print("-> Creating media container...")
    try:
        with urllib.request.urlopen(req) as response:
            result = json.loads(response.read().decode("utf-8"))
            creation_id = result.get("id")
            if not creation_id:
                return False, f"Failed to get creation ID: {result}"
            print(f"   [+] Media container created. ID: {creation_id}")
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode("utf-8")
        return False, f"HTTP Error creating media container: {error_msg}"
    except Exception as e:
        return False, f"Error creating media container: {str(e)}"
        
    # Wait for the media to be ready on Instagram's servers before publishing
    # Facebook recommends waiting a few seconds
    time.sleep(5)
    
    # --- Step 2: Publish the media container ---
    publish_url = f"{base_url}/media_publish"
    publish_payload = {
        "creation_id": creation_id,
        "access_token": access_token
    }
    
    publish_data = urllib.parse.urlencode(publish_payload).encode("utf-8")
    publish_req = urllib.request.Request(publish_url, data=publish_data, method="POST")
    
    print("-> Publishing media...")
    try:
        with urllib.request.urlopen(publish_req) as response:
            publish_result = json.loads(response.read().decode("utf-8"))
            post_id = publish_result.get("id")
            if not post_id:
                return False, f"Failed to get published post ID: {publish_result}"
            return True, f"Successfully published to Instagram. Post ID: {post_id}"
    except urllib.error.HTTPError as e:
        error_msg = e.read().decode("utf-8")
        return False, f"HTTP Error publishing media: {error_msg}"
    except Exception as e:
        return False, f"Error publishing media: {str(e)}"

def draft_and_publish():
    """
    Generate an AI caption and publish to Instagram.
    """
    env = secreto.cargar()
    access_token = env.get("IG_ACCESS_TOKEN")
    ig_user_id = env.get("IG_USER_ID")
    
    if not access_token or not ig_user_id:
        print("[!] ERROR: Instagram credentials missing.")
        print("Please add 'IG_ACCESS_TOKEN' and 'IG_USER_ID' to 'secreto.env'.")
        return
        
    # Define rotation topics to keep content fresh
    topics = [
        "La importancia de tener un menú digital con QR para tu restaurante sin pagar comisiones en apps de delivery.",
        "Cómo la automatización de WhatsApp con IA ayuda a las clínicas y peluquerías a agendar más citas mientras duermen.",
        "El impacto de una página web profesional, rápida y moderna para convertir visitas en clientes.",
        "AstroNexo Studio: Un estudio de desarrollo en Oporto ayudando a negocios locales de toda Europa a vender más.",
        "Ahorra tiempo y no respondas más mensajes repetitivos a mano. Automatizamos tus ventas."
    ]
    topic = random.choice(topics)
    
    prompt = f"Escribe un post corto y persuasivo para Instagram sobre el siguiente tema: {topic}. Incluye hashtags relevantes para un público en Portugal y España. No uses emojis."
    system_prompt = "Eres un Community Manager experto para AstroNexo Studio, una agencia digital premium."
    
    print(f"-> Draft topic: {topic}")
    caption = ia.generar(prompt, system=system_prompt)
    
    if not caption:
        print("[!] ERROR: No se pudo generar el texto con la IA.")
        return
        
    print(f"\n--- CAPTION DRAFT ---\n{caption}\n---------------------\n")
    
    # Note: Instagram Graph API requires a PUBLICLY accessible URL for the image
    # In production, this can be an image hosted on the project's Vercel deployment
    image_url = "https://www.astronexo.com/logo-post.png"
    
    success, message = publish_to_instagram(image_url, caption, access_token, ig_user_id)
    print(f"Result: {message}")

if __name__ == "__main__":
    draft_and_publish()
