# -*- coding: utf-8 -*-
# Tanda extra de 14 WhatsApp hoy (sube tope a 34, continúa desde 20). Usuario asume riesgo.
import enviar_whatsapp_directo as wa
wa.TOPE_DIA = 34
wa.enviar_tanda("enviar", 14)
