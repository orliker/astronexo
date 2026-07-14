# -*- coding: utf-8 -*-
"""
Interfaz unica de IA, sin librerias externas. Prueba en este orden:
  1) LM Studio / servidor local (gratis, ilimitado, sin clave)  <-- recomendado
  2) Gemini (si hay GEMINI_API_KEY y queda cuota)
  3) Cualquier proveedor compatible OpenAI (Groq, OpenRouter, OpenAI...) via OPENAI_*
  4) Anthropic (Claude)
Si nada responde, generar() devuelve None y el sistema usa plantillas (plan B).
"""
import json
import time
import urllib.request
import urllib.error

import secreto

GEMINI_MODELS = ["gemini-2.0-flash", "gemini-2.0-flash-001", "gemini-2.0-flash-lite"]
ANTHROPIC_MODEL = "claude-3-5-haiku-latest"
LOCAL_URL_DEFAULT = "http://localhost:1234/v1"


_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def _req(url, body=None, headers=None, timeout=40, method=None):
    data = json.dumps(body).encode("utf-8") if body is not None else None
    m = method or ("POST" if data else "GET")
    h = dict(headers or {})
    h.setdefault("User-Agent", _UA)  # evita bloqueo Cloudflare 1010 (Groq)
    req = urllib.request.Request(url, data=data, headers=h, method=m)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


# ---------------- Local (LM Studio / Ollama / cualquier OpenAI-compatible) ----------------
def _local_url(d):
    return (d.get("LOCAL_URL") or LOCAL_URL_DEFAULT).rstrip("/")


_LOCAL_CACHE = "sin_probar"  # se prueba una sola vez por proceso


def local_disponible(d=None):
    global _LOCAL_CACHE
    if _LOCAL_CACHE != "sin_probar":
        return _LOCAL_CACHE
    d = d or secreto.cargar()
    if d.get("USAR_LOCAL", "1") in ("0", "false", "no"):
        _LOCAL_CACHE = None
        return None
    base = _local_url(d)
    preferido = d.get("LOCAL_MODEL", "").strip()
    try:
        info = _req(base + "/models", timeout=3)
        ids = [m.get("id", "") for m in info.get("data", [])]
        ids = [i for i in ids if i and "embed" not in i.lower()]
        if preferido and preferido in ids:
            _LOCAL_CACHE = preferido
        elif preferido:
            _LOCAL_CACHE = preferido  # se cargara por JIT aunque no este en la lista
        elif ids:
            _LOCAL_CACHE = ids[0]
        else:
            _LOCAL_CACHE = "local-model"
    except Exception:
        _LOCAL_CACHE = None
    return _LOCAL_CACHE


def _openai_chat(base, key, model, prompt, system, temperature, is_json=False):
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": prompt})
    body = {"model": model, "messages": msgs, "temperature": temperature, "max_tokens": 1500}
    if is_json:
        body["response_format"] = {"type": "json_object"}
    headers = {"Content-Type": "application/json"}
    if key:
        headers["Authorization"] = "Bearer " + key
    url = base.rstrip("/") + "/chat/completions"
    # Solo 2 intentos con espera CORTA. Si Cloudflare bloquea (403/1010), NO nos
    # quedamos 60s reintentando: fallamos rapido y el lead cae a plantilla. Asi una
    # tanda de 85 tarda minutos, no horas. Mejor 85 rapido (con algunos en plantilla)
    # que 170 perfectos en 2 horas.
    for intento in range(2):
        try:
            data = _req(url, body, headers)
            return data["choices"][0]["message"]["content"].strip()
        except urllib.error.HTTPError as e:
            if e.code in (429, 403) and intento < 1:
                time.sleep(3)
                continue
            raise
    return ""


def _gemini(prompt, system, key, temperature):
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": temperature, "maxOutputTokens": 1500}}
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}
    for model in GEMINI_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        try:
            data = _req(url, body, {"Content-Type": "application/json", "x-goog-api-key": key})
            return data["candidates"][0]["content"]["parts"][0]["text"].strip()
        except Exception:
            continue
    return None


def _anthropic(prompt, system, key, temperature):
    body = {"model": ANTHROPIC_MODEL, "max_tokens": 1500, "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}]}
    if system:
        body["system"] = system
    headers = {"Content-Type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"}
    try:
        data = _req("https://api.anthropic.com/v1/messages", body, headers)
        return data["content"][0]["text"].strip()
    except Exception:
        return None


def generar(prompt, system="", temperature=0.8, d=None, is_json=False):
    d = d or secreto.cargar()
    # 1) Local
    modelo_local = local_disponible(d)
    if modelo_local:
        try:
            return _openai_chat(_local_url(d), None, modelo_local, prompt, system, temperature, is_json)
        except Exception:
            pass
    # 2) Gemini
    if d.get("GEMINI_API_KEY"):
        out = _gemini(prompt, system, d["GEMINI_API_KEY"], temperature)
        if out:
            return out
    # 3) OpenAI-compatible (Groq / OpenRouter / OpenAI / DeepSeek...)
    if d.get("OPENAI_API_KEY"):
        base = d.get("OPENAI_BASE_URL", "https://api.openai.com/v1")
        model = d.get("OPENAI_MODEL", "gpt-4o-mini")
        try:
            return _openai_chat(base, d["OPENAI_API_KEY"], model, prompt, system, temperature, is_json)
        except Exception:
            pass
    # 4) Anthropic
    if d.get("ANTHROPIC_API_KEY"):
        out = _anthropic(prompt, system, d["ANTHROPIC_API_KEY"], temperature)
        if out:
            return out
    return None


def generar_json(prompt, system="", temperature=0.5, d=None):
    out = generar(prompt, system, temperature, d, is_json=True)
    if not out:
        return None
    txt = out.strip()
    if "```" in txt:
        txt = txt.split("```")[1]
        if txt.startswith("json"):
            txt = txt[4:]
    txt = txt.strip()
    try:
        return json.loads(txt)
    except Exception:
        a, b = txt.find("{"), txt.rfind("}")
        if a >= 0 and b > a:
            try:
                return json.loads(txt[a:b + 1])
            except Exception:
                return None
        return None
