import sys
sys.path.append(r"C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo")

from duckduckgo_search import DDGS
import re

ciudad = "Madrid"
dorks = [
    f'(site:instagram.com OR site:linkedin.com/company) "{ciudad}" ("restaurante" OR "clinica" OR "barberia" OR "agencia") "@gmail.com"',
]

print("Iniciando DDGS test...")
with DDGS() as ddgs:
    for q in dorks:
        print(f"Buscando: {q}")
        resultados = ddgs.text(q, max_results=5)
        for r in resultados:
            texto = r.get("body", "") + " " + r.get("title", "")
            m_email = re.search(r"[\w\.-]+@[\w\.-]+\.\w+", texto)
            print(f"Encontrado: {r.get('title')[:50]}... -> Email: {m_email.group(0) if m_email else 'NO'}")
