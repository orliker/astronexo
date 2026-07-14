# -*- coding: utf-8 -*-
"""Diagnostico rapido: ¿la IA de Groq ya responde, o sigue bloqueada por Cloudflare?
Hace 3 llamadas de prueba y dice si se puede generar con IA o hay que esperar."""
import time
import ia
import secreto

d = secreto.cargar()
ok = 0
for i in range(3):
    r = ia.generar("Responde solo: FUNCIONA", temperature=0, d=d)
    estado = "OK (responde)" if r else "BLOQUEADO"
    print(f"  intento {i + 1}: {estado}")
    if r:
        ok += 1
    time.sleep(3)

print()
if ok >= 2:
    print("=> La IA YA FUNCIONA. Ejecuta: python 2_generar_mensajes_y_panel.py")
    print("   (o el ejecutable INICIAR_ASTRONEXO.bat) para personalizar con IA.")
elif ok == 1:
    print("=> IA INTERMITENTE (1 de 3). Puedes intentar generar, pero muchos")
    print("   leads caeran a plantilla. Mejor esperar un poco mas.")
else:
    print("=> IA SIGUE BLOQUEADA por Groq/Cloudflare. Espera unas horas y reintenta,")
    print("   o usa plantillas (ya validas) / configura Gemini como alternativa.")
