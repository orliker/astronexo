import json

with open('cola_leads.json', 'r', encoding='utf-8') as f:
    cola = json.load(f)

with open('contactos.json', 'r', encoding='utf-8') as f:
    contactos = json.load(f)

with open('campana.json', 'r', encoding='utf-8') as f:
    campana = json.load(f)

contacted_emails = set()
for k, v in contactos.items():
    if v.get('email'):
        contacted_emails.add(v['email'].lower())
for k, v in campana.items():
    if k != '_meta' and '@' in k:
        contacted_emails.add(k.lower())

fresh = []
for lead in cola.get('leads', []):
    email = lead.get('email', '').strip()
    if email and '@' in email and email.lower() not in contacted_emails and not lead.get('tiene_web'):
        fresh.append(lead)

print(f'Total fresh leads with email: {len(fresh)}')
for l in fresh[:30]:
    name = l.get('nombre', '')
    em = l.get('email', '')
    city = l.get('ciudad', '')
    nicho = l.get('nicho', '')
    score = l.get('score', 0)
    phone = l.get('telefono', '')
    print(f'{name} | {em} | {city} | {nicho} | score={score} | phone={phone}')
