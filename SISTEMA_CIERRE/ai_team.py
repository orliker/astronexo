# -*- coding: utf-8 -*-
"""Small, budget-aware AI team clients for AstroNexo.

Gemini is intended for production message drafting. GLM is intended for
developer-side analysis/simulation and must not be required for production runs.
"""

from __future__ import annotations

import json
import os
import time
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import date
from pathlib import Path


HERE = Path(__file__).resolve().parent
ENV_FILES = (HERE / ".env", HERE / "ai_team.env")
USAGE_FILE = HERE / "data" / "ai_team_usage.json"


def load_env() -> None:
    for path in ENV_FILES:
        if not path.exists():
            continue
        for raw in path.read_text(encoding="utf-8-sig").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env()


@dataclass
class AIResult:
    ok: bool
    text: str = ""
    provider: str = ""
    model: str = ""
    error: str = ""


def _usage() -> dict:
    try:
        data = json.loads(USAGE_FILE.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    today = date.today().isoformat()
    if data.get("date") != today:
        data = {"date": today, "gemini_calls": 0, "glm_calls": 0}
    data.setdefault("gemini_calls", 0)
    data.setdefault("glm_calls", 0)
    return data


def _save_usage(data: dict) -> None:
    USAGE_FILE.parent.mkdir(parents=True, exist_ok=True)
    temp = USAGE_FILE.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    temp.replace(USAGE_FILE)


def _allowed(provider: str) -> bool:
    data = _usage()
    key = f"{provider}_calls"
    limit = int(os.environ.get(f"AI_TEAM_{provider.upper()}_DAILY_CALL_LIMIT", "0") or 0)
    enabled = os.environ.get(f"AI_TEAM_{provider.upper()}_ENABLED", "1").strip() != "0"
    return enabled and (limit <= 0 or int(data.get(key, 0)) < limit)


def gemini_configured() -> bool:
    enabled = os.environ.get("AI_TEAM_GEMINI_ENABLED", "1").strip() != "0"
    return enabled and bool(os.environ.get("GEMINI_API_KEY", "").strip())


def gemini_ready() -> bool:
    """True when production copy can be attempted without spending an API call."""
    return gemini_configured() and _allowed("gemini")


def _mark(provider: str) -> None:
    data = _usage()
    key = f"{provider}_calls"
    data[key] = int(data.get(key, 0)) + 1
    _save_usage(data)


def _post_json(url: str, payload: dict, headers: dict | None = None, timeout: int = 45) -> dict:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    request = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json", **(headers or {})},
        method="POST",
    )
    context = None
    try:
        import certifi

        context = ssl.create_default_context(cafile=certifi.where())
    except Exception:
        context = None
    with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
        return json.loads(response.read().decode("utf-8"))


def gemini_generate(
    prompt: str,
    *,
    system: str = "",
    temperature: float = 0.55,
    max_output_tokens: int = 650,
    response_mime_type: str = "",
) -> AIResult:
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    model = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash").strip()
    if not api_key:
        return AIResult(False, provider="gemini", model=model, error="missing_api_key")
    if not _allowed("gemini"):
        return AIResult(False, provider="gemini", model=model, error="daily_limit_reached")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{model}:generateContent?key={api_key}"
    )
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "topP": 0.9,
            "maxOutputTokens": max_output_tokens,
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }
    if response_mime_type:
        payload["generationConfig"]["responseMimeType"] = response_mime_type
    if system:
        payload["systemInstruction"] = {"parts": [{"text": system}]}
    try:
        data = _post_json(url, payload, timeout=45)
        _mark("gemini")
        parts = data.get("candidates", [{}])[0].get("content", {}).get("parts", [])
        text = "\n".join(str(part.get("text", "")) for part in parts).strip()
        return AIResult(bool(text), text=text, provider="gemini", model=model)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:240]
        return AIResult(False, provider="gemini", model=model, error=f"http_{error.code}:{detail}")
    except Exception as error:
        return AIResult(False, provider="gemini", model=model, error=str(error)[:240])


def glm_chat(messages: list[dict], *, temperature: float = 0.25) -> AIResult:
    api_key = os.environ.get("GLM_API_KEY", "").strip()
    base_url = os.environ.get("GLM_BASE_URL", "https://open.bigmodel.cn/api/paas/v4").rstrip("/")
    model = os.environ.get("GLM_MODEL", "glm-5.2").strip()
    if not api_key:
        return AIResult(False, provider="glm", model=model, error="missing_api_key")
    if not _allowed("glm"):
        return AIResult(False, provider="glm", model=model, error="daily_limit_reached")
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": 1800,
    }
    try:
        data = _post_json(
            f"{base_url}/chat/completions",
            payload,
            headers={"Authorization": f"Bearer {api_key}"},
            timeout=75,
        )
        _mark("glm")
        text = data.get("choices", [{}])[0].get("message", {}).get("content", "")
        return AIResult(bool(text), text=str(text).strip(), provider="glm", model=model)
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:240]
        return AIResult(False, provider="glm", model=model, error=f"http_{error.code}:{detail}")
    except Exception as error:
        return AIResult(False, provider="glm", model=model, error=str(error)[:240])


def current_usage() -> dict:
    return _usage()


if __name__ == "__main__":
    print(json.dumps(current_usage(), indent=2))
