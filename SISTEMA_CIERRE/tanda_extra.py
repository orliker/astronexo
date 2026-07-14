# -*- coding: utf-8 -*-
# Tanda EXTRA de WhatsApp (hoy): sube el tope a 40 para permitir 20 más, a leads NUEVOS.
# El usuario lo pidió asumiendo más riesgo de baneo. Ritmo humano + ventana fuera de pantalla.
import enviar_whatsapp_directo as wa
wa.TOPE_DIA = 40
wa.enviar_tanda("enviar", 20)
