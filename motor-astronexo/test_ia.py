import sys
import os

# Add the directory to the python path
sys.path.append(r"C:\Users\orlai\Desktop\AstroNexo_Business_Engine\00_Motor_de_Ventas\motor-astronexo")

import ia
import secreto

d = secreto.cargar()
print("Clave Gemini cargada:", d.get("GEMINI_API_KEY"))

print("Llamando a la IA (Gemini)...")
res = ia.generar("Escribe una linea saludando.", temperature=0.5, d=d)
print("Respuesta:", res)
