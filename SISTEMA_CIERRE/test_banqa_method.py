# -*- coding: utf-8 -*-
"""
TESTS del BANQA Method (scoring + mensajes). Ejecuta: python test_banqa_method.py
Valida lo que pidió Alex: lead tipo BANQA puntúa alto, genérico bajo, mensaje con
evidencia real, WhatsApp más corto que email, CTA no agresivo, preview solo para alto fit.
"""
import sys
import banqa_method_scoring as bq
import banqa_message_generator as gen

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass

LEAD_BANQA = {"nicho": "mueble", "ciudad": "Barcelona", "tiene_web": True, "web_estado": "mejorable",
              "tiene_social": True, "instagram": "banqa", "email": "contacto@ejemplo.com", "score": 80,
              "web_titulo": "Banqa tienda y proyectos de interiorismo, nueva tienda en Costa Brava"}
LEAD_GENERICO = {"nicho": "restaurante", "ciudad": "Madrid", "tiene_web": False,
                 "web_estado": "sin_web", "telefono": "34600000000"}

ok = 0; fail = 0
def check(nombre, cond):
    global ok, fail
    if cond: ok += 1; print(f"  ✅ {nombre}")
    else: fail += 1; print(f"  ❌ {nombre}")

print("=== TESTS BANQA METHOD ===\n")

fb = bq.banqa_fit("BANQA", LEAD_BANQA)
fg = bq.banqa_fit("Pizzería Pepe", LEAD_GENERICO)

# 1. lead tipo BANQA puntúa alto
check("Lead tipo BANQA puntúa ALTO (>=70)", fb["banqa_fit_score"] >= 70)
# 2. lead genérico/bloqueado puntúa bajo
check("Lead genérico (restaurante) puntúa BAJO (<30)", fg["banqa_fit_score"] < 30)
# 3. BANQA detecta evidencia real (no vacía)
check("BANQA tiene evidencia real de personalización", len(fb["personalization_evidence"]) >= 2)
# 4. BANQA marcado como preview_candidate
check("BANQA es preview_candidate", fb["preview_candidate"] is True)
# 5. genérico NO es preview_candidate
check("Genérico NO es preview_candidate", fg["preview_candidate"] is False)
# 6. señales BANQA detectadas
check("Detecta expansión en BANQA", fb["expansion_signal"] is True)
check("Detecta web_mismatch en BANQA", fb["web_mismatch_signal"] is True)
# 7. canal premium -> email
check("BANQA premium -> canal email", fb["suggested_channel"] == "email")

# 8. mensaje WhatsApp más corto que email (estructura)
m_email = gen.primer_mensaje("Estudio Premium", {**LEAD_BANQA, "ciudad": "Barcelona"}, fb, canal="email")
m_wa = gen.primer_mensaje("Estudio Premium", {**LEAD_BANQA, "telefono": "34600000000"}, fb, canal="whatsapp")
len_email = len(m_email.get("texto", ""))
len_wa = len(m_wa.get("texto", ""))
check(f"WhatsApp ({len_wa}) más corto que email ({len_email})", len_wa <= len_email)
# 9. el mensaje incluye evidencia/ángulo real (no genérico vacío)
txt = m_wa.get("texto", "").lower()
check("Mensaje no es vacío y menciona oportunidad", len(txt) > 40 and ("web" in txt or "visual" in txt or "idea" in txt))
# 10. CTA no agresivo (sin urgencia/presión)
agresivo = any(p in txt for p in ("ahora mismo", "urgente", "última oportunidad", "no te lo pierdas", "responde ya"))
check("CTA NO agresivo", not agresivo)
# 11. cierre sin presión presente (en fallback/IA)
secu = gen.secuencia("BANQA", LEAD_BANQA, fb)
check("Hay secuencia de seguimientos + respuestas a objeciones", "precio" in secu["respuestas"] and "ya tenemos web" in secu["respuestas"])
# 12. respuesta a 'precio' NO da número (lo gestiona Alex)
resp_precio = secu["respuestas"]["precio"]
check("Respuesta a 'precio' escala a Alex (no da cifra)", "Alex" in resp_precio and not any(c in resp_precio for c in ("€", "euros")))

print(f"\n=== RESULTADO: {ok} OK, {fail} fallos ===")
sys.exit(1 if fail else 0)
