# -*- coding: utf-8 -*-
"""Envia UN email de prueba a TI MISMO (contacto@ejemplo.com) para demostrar que el
motor de envio funciona end-to-end. No contacta a terceros: remitente = destinatario."""
import json
import smtplib
from email.mime.text import MIMEText
from email.utils import formataddr
import secreto

d = secreto.cargar()
user = d["GMAIL_USER"]
app = d["GMAIL_APP_PASSWORD"].replace(" ", "")

# muestra de un mensaje real que recibiria un lead
try:
    leads = json.load(open("leads.json", encoding="utf-8"))
    ejemplo = next((l for l in leads if l.get("canal") == "email"), leads[0])
    muestra = ejemplo.get("email_cuerpo") or ejemplo.get("mensaje", "")
    nombre_ej = ejemplo.get("nombre", "")
except Exception:
    muestra, nombre_ej = "(sin ejemplo)", ""

cuerpo = (
    "PRUEBA DE SISTEMA - AstroNexo Motor\n\n"
    "Si lees esto, el motor de envio de emails funciona al 100% (SMTP Gmail OK).\n\n"
    "Asi se ve un mensaje real que recibe un lead (ejemplo: " + nombre_ej + "):\n"
    "----------------------------------------\n" + muestra + "\n"
    "----------------------------------------\n\n"
    "Cuando un negocio responda, te llegara aqui un correo 'CLIENTE INTERESADO: ...'.\n"
    "- AstroNexo"
)
msg = MIMEText(cuerpo, "plain", "utf-8")
msg["Subject"] = "AstroNexo - prueba de sistema OK (motor de envio funciona)"
msg["From"] = formataddr(("AstroNexo Studio", user))
msg["To"] = user
with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as s:
    s.login(user, app)
    s.sendmail(user, [user], msg.as_string())
print("ENVIADO: email de prueba a", user, "-> revisa tu bandeja de entrada.")
