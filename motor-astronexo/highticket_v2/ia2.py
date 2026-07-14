# -*- coding: utf-8 -*-
"""
CAPA IA v2 — sin desperdicio.

Mejoras sobre la v1:
  1. DETECTA el tipo de fallo. Un 429 de cuota DIARIA abre el circuito AL
     PRIMER fallo (en v1 cada lead quemaba ~30-40s de reintentos antes de
     rendirse). Un 429 de cuota por MINUTO espera lo que el servidor dice
     ("try again in 7s") y reintenta UNA vez. Otros errores: un reintento corto.
  2. max_tokens por tarea (en v1 siempre 1500 aunque fuera un WhatsApp de 40
     palabras): json_perfil=700, mensajes=500, propuesta=900.
  3. Fallback Gemini si Groq esta agotado de verdad.
Estado del circuito en memoria de proceso. Si esta abierto -> None inmediato
(el llamador usa plantilla, la ronda vuela en vez de arrastrarse).
"""
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

MOTOR = str(Path(__file__).resolve().parent.parent)
if MOTOR not in sys.path:
    sys.path.insert(0, MOTOR)

import secreto
from core_log import log

_CREDS = secreto.cargar()
_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

_abierto_hasta = 0.0     # circuito: si time.time() < esto, no se intenta IA


def disponible():
    return time.time() >= _abierto_hasta and bool(_CREDS.get("OPENAI_API_KEY")
                                                  or _CREDS.get("GEMINI_API_KEY"))


def _abrir_circuito(segundos, motivo):
    global _abierto_hasta
    _abierto_hasta = time.time() + segundos
    log.warning("IA circuito abierto %ds (%s). Plantillas mientras tanto; "
                "el flujo NO se para.", segundos, motivo)


def _parse_retry(texto):
    """Extrae los segundos de 'try again in 7m21s' / '12.3s'. None si no hay."""
    m = re.search(r"try again in (?:(\d+)m)?([\d.]+)s", texto)
    if not m:
        return None
    mins = int(m.group(1) or 0)
    return mins * 60 + float(m.group(2))


def _groq(prompt, system, temperature, max_tokens, is_json):
    key = _CREDS.get("OPENAI_API_KEY")
    if not key:
        return None, "sin_clave"
    msgs = ([{"role": "system", "content": system}] if system else []) + \
           [{"role": "user", "content": prompt}]
    body = {"model": _CREDS.get("OPENAI_MODEL", "llama-3.3-70b-versatile"),
            "messages": msgs, "temperature": temperature, "max_tokens": max_tokens}
    if is_json:
        body["response_format"] = {"type": "json_object"}
    req = urllib.request.Request(
        _CREDS.get("OPENAI_BASE_URL", "https://api.groq.com/openai/v1") + "/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key,
                 "User-Agent": _UA})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            data = json.loads(r.read().decode())
            return data["choices"][0]["message"]["content"].strip(), None
    except urllib.error.HTTPError as e:
        cuerpo = ""
        try:
            cuerpo = e.read().decode()
        except Exception:
            pass
        if e.code == 429:
            espera = _parse_retry(cuerpo)
            if "per day" in cuerpo.lower() or "tpd" in cuerpo.lower() or (espera or 0) > 120:
                return None, ("cuota_dia", espera or 1800)
            return None, ("cuota_min", espera or 20)
        return None, f"http_{e.code}"
    except Exception as e:
        return None, type(e).__name__


def _gemini(prompt, system, temperature, max_tokens):
    key = _CREDS.get("GEMINI_API_KEY")
    if not key:
        return None
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    for model in ("gemini-2.0-flash", "gemini-2.0-flash-lite"):
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=45) as r:
                data = json.loads(r.read().decode())
                return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception:
            continue
    return None


def generar(prompt, system="", temperature=0.7, max_tokens=500, is_json=False):
    """Genera texto. None = usa plantilla (circuito abierto o todo agotado)."""
    if time.time() < _abierto_hasta:
        return None
    out, err = _groq(prompt, system, temperature, max_tokens, is_json)
    if out:
        return out
    if isinstance(err, tuple):
        tipo, espera = err
        if tipo == "cuota_min":
            time.sleep(min(espera + 1, 30))
            out, err2 = _groq(prompt, system, temperature, max_tokens, is_json)
            if out:
                return out
            if isinstance(err2, tuple) and err2[0] == "cuota_dia":
                tipo, espera = err2
        if tipo == "cuota_dia":
            # cuota diaria muerta: Gemini de respaldo, y si no, circuito largo YA
            out = _gemini(prompt, system, temperature, max_tokens)
            if out:
                return out
            _abrir_circuito(min(espera, 1800), "cuota diaria Groq agotada, Gemini sin cupo")
            return None
    else:
        log.warning("IA Groq fallo (%s); pruebo Gemini.", err)
    out = _gemini(prompt, system, temperature, max_tokens)
    if out:
        return out
    _abrir_circuito(300, f"ambos proveedores fallan ({err})")
    return None


def generar_json(prompt, system="", temperature=0.3, max_tokens=700):
    out = generar(prompt, system, temperature, max_tokens, is_json=True)
    if not out:
        return None
    txt = out.strip()
    if "```" in txt:
        txt = txt.split("```")[1]
        if txt.startswith("json"):
            txt = txt[4:]
    try:
        return json.loads(txt.strip())
    except Exception:
        a, b = txt.find("{"), txt.rfind("}")
        if a >= 0 and b > a:
            try:
                return json.loads(txt[a:b + 1])
            except Exception:
                return None
        return None
