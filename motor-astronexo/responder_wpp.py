# -*- coding: utf-8 -*-
"""
Helper que usa el bot de WhatsApp (bot.js) para responder con IA y filtrar.
Recibe: telefono y el texto del cliente. Devuelve JSON {intent, escalar, respuesta}.
Actualiza campana.json (compartida con el email) y regenera la bandeja caliente.
"""
import sys
import json
import time

import secreto
import auto_responder as ar


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"intent": "duda", "escalar": False, "respuesta": ""}))
        return
    phone = sys.argv[1]
    texto = sys.argv[2] if len(sys.argv) > 2 else ""
    d = secreto.cargar()

    camp = ar.cargar_campana()
    key = "tel:" + "".join(c for c in phone if c.isdigit())
    datos = camp.get(key) or {"nombre": "Cliente", "nicho": "", "ciudad": "",
                              "telefono": phone, "oferta": "", "estado": "enviado",
                              "canal": "whatsapp", "hilo": []}
    ahora = time.strftime("%Y-%m-%d %H:%M")
    datos.setdefault("hilo", []).append({"rol": "cliente", "texto": texto, "ts": ahora})

    if any(k in texto.lower() for k in ar.OPTOUT):
        datos["estado"] = "descartado"
        camp[key] = datos
        ar.guardar_campana(camp)
        print(json.dumps({"intent": "no", "escalar": False,
                          "respuesta": "Sem problema, nao volto a escrever. Obrigado!"}, ensure_ascii=False))
        return

    intent, escalar, resp = ar.gestionar(key, datos, texto, d)
    datos["hilo"].append({"rol": "auto", "texto": resp, "ts": ahora})
    gmail_ok = secreto.tiene_gmail(d)
    user = d.get("GMAIL_USER", "")
    app = d.get("GMAIL_APP_PASSWORD", "").replace(" ", "")
    if intent == "no":
        datos["estado"] = "descartado"
    elif escalar or intent == "interesado":
        datos["estado"] = "interesado"
        datos["interesado_en"] = ahora
        if gmail_ok:
            ar.notificar_alex(user, app, phone, datos)
    else:
        datos["estado"] = "conversando"
    # Aviso a Alex de CUALQUIER respuesta de WhatsApp (lo ve en el movil por Gmail)
    if gmail_ok and intent != "no":
        try:
            ar.enviar(user, app, user,
                      f"Respuesta WhatsApp: {datos.get('nombre','')}",
                      f"{datos.get('nombre','')} ({datos.get('ciudad','')}) respondio no WhatsApp:\n\n"
                      f"\"{texto[:400]}\"\n\nO sistema respondeu automaticamente:\n\"{resp}\"\n\n"
                      f"Estado: {datos['estado']}. Ve a bandeja.html.")
        except Exception:
            pass
    camp[key] = datos
    ar.guardar_campana(camp)
    ar.generar_bandeja(camp)
    print(json.dumps({"intent": intent, "escalar": escalar, "respuesta": resp}, ensure_ascii=False))


if __name__ == "__main__":
    main()
