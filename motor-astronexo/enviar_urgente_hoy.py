#!/usr/bin/env python3
"""Envio urgente de emails a leads frescos sin web."""
import json, smtplib, ssl, time
from pathlib import Path
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

AQUI = Path(__file__).resolve().parent
EMAIL_PAUSE = AQUI.parent / "LEGACY_EMAIL_DISABLED.flag"
if EMAIL_PAUSE.exists():
    raise SystemExit(f"EMAIL PAUSADO: envio urgente bloqueado por {EMAIL_PAUSE}")

# Las credenciales nunca deben vivir dentro del codigo.
import secreto
_secret = secreto.cargar()
GMAIL_USER = _secret.get("GMAIL_USER", "")
GMAIL_PASS = _secret.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
if not GMAIL_USER or not GMAIL_PASS:
    raise SystemExit("Faltan credenciales Gmail en secreto.env")

# Cargar leads
with open("cola_leads.json", "r", encoding="utf-8") as f:
    cola = json.load(f)
with open("contactos.json", "r", encoding="utf-8") as f:
    contactos = json.load(f)
with open("campana.json", "r", encoding="utf-8") as f:
    campana = json.load(f)

contacted = set()
for k, v in contactos.items():
    if v.get("email"):
        contacted.add(v["email"].lower())
for k, v in campana.items():
    if k != "_meta" and "@" in k:
        contacted.add(k.lower())

# Fresh unique leads con email, ordenados por score
fresh = []
seen = set()
for lead in cola.get("leads", []):
    email = lead.get("email", "").strip()
    if (email and "@" in email and 
        email.lower() not in contacted and 
        email.lower() not in seen and 
        not lead.get("tiene_web")):
        fresh.append(lead)
        seen.add(email.lower())

fresh.sort(key=lambda x: x.get("score", 0), reverse=True)

# Top 30 leads
targets = fresh[:30]
print(f"Enviando a {len(targets)} leads frescos (top score, sin web, sin contacto previo)...")

context = ssl.create_default_context()
sent_count = 0
failed = []

for lead in targets:
    nombre = lead.get("nombre", "")
    email = lead.get("email", "")
    ciudad = lead.get("ciudad", "")
    nicho = lead.get("nicho", "")
    score = lead.get("score", 0)

    # Personalizar asunto y mensaje
    if nicho == "barberia_peluqueria":
        asunto = f"{nombre} - paginas de marcacoes que perdem clientes"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei o {nombre} em {ciudad} e reparei que ainda nao tem pagina web para os clientes marcarem corte online.

Criei uma pagina express com sistema de marcacoes que fica pronta em 2 horas por apenas 79 euros. Os clientes podem marcar directamente pelo telemovel sem telefonar.

Querem ver uma demonstracao gratuita personalizada para o {nombre}?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""
    elif nicho == "restaurante":
        asunto = f"Uma pergunta sobre o {nombre}"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei o {nombre} em {ciudad} e gostei muito do que fazem - mas reparei que nao tem pagina web com o menu digital.

Desenvolvi uma pagina web express com menu QR interativo que fica pronta em 2 horas por 79 euros. Os clientes podem ver o menu e pedir directamente pelo WhatsApp.

Faz sentido trocarmos duas ideias?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""
    elif nicho == "tatuaje":
        asunto = f"Uma pergunta sobre o {nombre}"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei o {nombre} em {ciudad} e reparei que nao tem portfolio online para os clientes verem o vosso trabalho.

Criei uma pagina web express que mostra o vosso portfolio e permite marcacoes por WhatsApp. Pronta em 2 horas por 79 euros.

Interessa-vos ver como ficaria?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""
    elif nicho == "optica":
        asunto = f"Uma pergunta sobre a {nombre}"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei a {nombre} em {ciudad} e reparei que nao tem pagina web propria.

Desenvolvi uma solucao express que inclui pagina web, recordatorios automaticos de revisao anual e recompra de lentilhas por WhatsApp. Pronta em 2 horas por 79 euros.

Faz sentido trocarmos duas ideias?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""
    elif nicho == "hotel_alojamento":
        asunto = f"Uma pergunta sobre o {nombre}"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei o {nombre} em {ciudad} e reparei que nao tem pagina web propria para receber reservas directas.

Criei uma pagina web express com motor de reservas proprio (sem comissoes de plataformas) que fica pronta em 48 horas por 149 euros.

Interessa-vos ver uma demonstracao?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""
    elif nicho == "gimnasio_academia":
        asunto = f"Uma pergunta sobre o {nombre}"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei o {nombre} em {ciudad} e reparei que nao tem plataforma online para gestao de socios e reservas de aulas.

Desenvolvi uma solucao express com pagina web, reservas de aulas online e pagamentos recorrentes automatizados. Desde 149 euros, pronta em 48 horas.

Faz sentido trocarmos duas ideias?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""
    elif nicho == "consultora_negocio":
        asunto = f"Uma pergunta sobre {nombre}"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei o vosso escritorio em {ciudad} e reparei que nao tem portal de cliente ou plataforma online propria.

Desenvolvo plataformas a medida que automatizam documentos, qualificam casos 24/7 por WhatsApp e gerem agendas de consulta. Desde 149 euros.

Faz sentido trocarmos duas ideias?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""
    elif nicho == "autoescuela":
        asunto = f"Uma pergunta sobre a {nombre}"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei a {nombre} em {ciudad} e reparei que nao tem bot de WhatsApp para informar precos, gerir aulas praticas e lembrar exames.

Criei uma solucao express que faz tudo isto automaticamente. Desde 149 euros, pronta em 48 horas.

Interessa-vos?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""
    else:
        asunto = f"Uma pergunta sobre o {nombre}"
        cuerpo = f"""Ola,

Sou o Alex, do AstroNexo Studio. Encontrei o {nombre} em {ciudad} e reparei que nao tem pagina web propria.

Criei uma pagina web express que fica pronta em 2 horas por apenas 79 euros. Os clientes podem encontrar-vos online e contactar directamente.

Faz sentido trocarmos duas ideias?

Cumprimentos,
Alex
AstroNexo Studio
https://www.astronexo.com

(Se preferirem nao receber mais mensagens, respondam 'remover'.)"""

    msg = MIMEMultipart()
    msg["From"] = f"AstroNexo Studio <{GMAIL_USER}>"
    msg["To"] = email
    msg["Subject"] = asunto
    msg.attach(MIMEText(cuerpo, "plain", "utf-8"))

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, context=context) as server:
            server.login(GMAIL_USER, GMAIL_PASS)
            server.sendmail(GMAIL_USER, email, msg.as_string())
        sent_count += 1
        print(f"[OK] {sent_count}/{len(targets)} -> {nombre} ({email}) | score={score} | {nicho}")
        
        # Registrar en campana.json
        campana[email] = {
            "nombre": nombre,
            "nicho": nicho,
            "ciudad": ciudad,
            "oferta": "Web Express / Menu QR",
            "asunto": asunto,
            "enviado_en": time.strftime("%Y-%m-%d %H:%M"),
            "estado": "enviado",
            "telefono": lead.get("telefono", ""),
        }
        
        # Pausa anti-spam: 8-15 segundos entre envios
        time.sleep(8 + (sent_count % 3) * 3)
    except Exception as e:
        failed.append(f"{nombre} ({email}): {e}")
        print(f"[FAIL] {nombre} ({email}): {e}")

# Guardar campana actualizada
with open("campana.json", "w", encoding="utf-8") as f:
    json.dump(campana, f, ensure_ascii=False, indent=2)

print(f"\n=== RESUMEN ===")
print(f"Enviados: {sent_count}")
print(f"Fallidos: {len(failed)}")
if failed:
    print("Fallos:")
    for f in failed:
        print(f"  - {f}")
