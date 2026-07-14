# -*- coding: utf-8 -*-
"""Simulacion de 3 leads para verificar el motor."""
import json
import mensajes
import config

leads_sim = [
    {"nombre": "Clinica Dental Sonrisa Perfecta", "nicho": "clinica_dental", "tiene_web": False, "tiene_tel": True, "tiene_social": True, "horario": "9-18", "web_estado": "sin_web", "ubicacion": "Porto, Portugal", "ciudad": "Porto", "email": ""},
    {"nombre": "BarberKings Madrid", "nicho": "barberia_peluqueria", "tiene_web": True, "tiene_tel": True, "tiene_social": False, "horario": "10-21", "web_estado": "mejorable", "ubicacion": "Madrid, Espana", "ciudad": "Madrid", "email": "contacto@ejemplo.com"},
    {"nombre": "Trattoria da Marco", "nicho": "restaurante", "tiene_web": False, "tiene_tel": True, "tiene_social": True, "horario": "12-23", "web_estado": "sin_web", "ubicacion": "Barcelona, Espana", "ciudad": "Barcelona", "email": ""},
]

print("=== SIMULACION DE 3 LEADS ===")
print()
for i, lead in enumerate(leads_sim):
    score, tier, motivos = mensajes.puntuar(lead)
    msg = mensajes.generar_mensaje(lead, i, config.SENDER)
    seguimiento = mensajes.generar_seguimiento(lead, config.SENDER)
    nombre = lead["nombre"]
    ciudad = lead["ciudad"]
    nicho = lead["nicho"]
    canal = "email" if lead.get("email") else "whatsapp"
    print(f"--- LEAD {i+1}: {nombre} ({ciudad}) ---")
    print(f"Nicho: {nicho}")
    print(f"Score: {score}/100 | Tier: {tier}")
    print(f"Canal: {canal}")
    print(f"Motivos: {motivos}")
    print(f"Mensaje generado: {msg}")
    print(f"Seguimiento: {seguimiento}")
    if lead.get("email"):
        asunto = mensajes.asunto_email(lead)
        cuerpo = mensajes.cuerpo_email(lead, config.SENDER)
        print(f"Email asunto: {asunto}")
        print(f"Email cuerpo (primeras 200 chars): {cuerpo[:200]}")
    print()
print("=== FIN SIMULACION ===")
print("Todos los modulos funcionan correctamente.")
