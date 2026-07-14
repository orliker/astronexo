# -*- coding: utf-8 -*-
"""
Politicas ANTIBLOQUEO reutilizables del Motor AstroNexo.

La causa #1 de baneo en automatizacion es el COMPORTAMIENTO ROBOTICO:
intervalos fijos, envios a cualquier hora, tipeo a velocidad constante, sin
limites. Este modulo centraliza la "humanizacion": pausas gaussianas (no
uniformes), respeto de horario comercial, limites diarios por canal, tipeo
humano y un control de fallos consecutivos (kill-switch).
"""
import random
import time
import datetime as _dt

from core_log import log

# --------------------------------------------------------------------------
# Horario de envio: LUNES A LUNES (7 dias). El bot trabaja todos los dias.
# La franja horaria sigue siendo de dia para que parezca humano (nadie escribe
# en frio a las 4 de la madrugada).
# --------------------------------------------------------------------------
HORA_INICIO = 9    # 09:00
HORA_FIN = 21      # 21:00
DIAS_LABORABLES = {0, 1, 2, 3, 4, 5, 6}  # lun-dom (0=lunes). Los 7 dias.


def en_horario_comercial(ahora=None):
    """True si es buen momento para enviar. Ahora opera los 7 dias de la semana."""
    ahora = ahora or _dt.datetime.now()
    return ahora.weekday() in DIAS_LABORABLES and HORA_INICIO <= ahora.hour < HORA_FIN


def es_fin_de_semana(ahora=None):
    """True si hoy es sabado o domingo. El scraper lo usa para priorizar negocios
    que ABREN en fin de semana (hosteleria, estetica, ocio) y evitar oficinas B2B
    que estan cerradas y no responderian hasta el lunes."""
    ahora = ahora or _dt.datetime.now()
    return ahora.weekday() in (5, 6)  # 5=sabado, 6=domingo


def pausa_humana(media=12.0, sigma=4.0, minimo=4.0, maximo=None):
    """Pausa gaussiana (no uniforme) para imitar el ritmo irregular de una persona.

    El antiguo `random.uniform(8,18)` es plano y detectable; una gaussiana
    centrada con cola se parece mas a un humano real.
    """
    espera = random.gauss(media, sigma)
    espera = max(minimo, espera)
    if maximo:
        espera = min(maximo, espera)
    time.sleep(espera)
    return espera


def pausa_entre_emails():
    """Pausa anti-spam entre correos (media ~13s, nunca menos de 6s)."""
    return pausa_humana(media=13.0, sigma=5.0, minimo=6.0, maximo=35.0)


def pausa_entre_whatsapps():
    """Pausa LARGA entre WhatsApps: este canal banea facil, vamos muy lentos.
    Media 90s, cola hasta varios minutos, nunca menos de 45s."""
    return pausa_humana(media=90.0, sigma=30.0, minimo=45.0, maximo=240.0)


def tecleo_humano(elemento, texto, min_delay=0.04, max_delay=0.18):
    """Escribe caracter a caracter con retardos variables (para Selenium).

    Evita el patron 'todo el texto aparece de golpe' que delata automatizacion.
    `elemento` debe tener .send_keys(char) (interfaz Selenium WebElement).
    """
    for ch in texto:
        elemento.send_keys(ch)
        time.sleep(random.uniform(min_delay, max_delay))
        # Pausa extra ocasional, como quien piensa o se distrae.
        if ch in ".!?\n" and random.random() < 0.3:
            time.sleep(random.uniform(0.3, 0.9))


class KillSwitch:
    """Corta una tanda si hay demasiados fallos seguidos (probable challenge/baneo).

    Uso:
        ks = KillSwitch(max_fallos=3, etiqueta="WhatsApp")
        ...
        if exito: ks.ok()
        else:     ks.fallo()  # lanza ParadaSeguridad al superar el umbral
    """

    class ParadaSeguridad(Exception):
        pass

    def __init__(self, max_fallos=3, etiqueta="canal"):
        self.max_fallos = max_fallos
        self.etiqueta = etiqueta
        self.consecutivos = 0

    def ok(self):
        self.consecutivos = 0

    def fallo(self):
        self.consecutivos += 1
        log.warning("[%s] fallo consecutivo %d/%d", self.etiqueta, self.consecutivos, self.max_fallos)
        if self.consecutivos >= self.max_fallos:
            raise self.ParadaSeguridad(
                f"{self.etiqueta}: {self.consecutivos} fallos seguidos. "
                f"Paro la tanda por seguridad (probable bloqueo/challenge). "
                f"Revisa la cuenta antes de reanudar."
            )
