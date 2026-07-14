# -*- coding: utf-8 -*-
"""Conservative evidence-based verification for outreach leads."""

from __future__ import annotations

import re
import time
import urllib.error
import urllib.request
from urllib.parse import urlparse

from lead_guard import (
    critical_blocks,
    domain_from_email,
    domain_from_url,
    normalize_phone,
    normalize_text,
)


USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AstroNexo-Research/2.0"
WEB_STATES = {"none", "broken", "needs_refresh", "good", "excellent", "unknown"}
STOP_WORDS = {
    "bar",
    "cafe",
    "cafeteria",
    "clinica",
    "hotel",
    "restaurante",
    "restaurant",
    "the",
    "de",
    "del",
    "la",
    "las",
    "el",
    "los",
    "do",
    "da",
    "dos",
    "das",
}


def canonical_url(value: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    host = (parsed.netloc or "").lower().split(":", 1)[0].removeprefix("www.")
    return f"https://{host}" if host else ""


def _identity_tokens(value: str) -> set[str]:
    return {
        token
        for token in normalize_text(value).split()
        if len(token) >= 3 and token not in STOP_WORDS
    }


def identity_matches(lead: dict, title: str, url: str = "") -> bool:
    name_tokens = _identity_tokens(lead.get("nombre", ""))
    candidate_tokens = _identity_tokens(f"{title} {domain_from_url(url).replace('.', ' ')}")
    if not name_tokens:
        return False
    overlap = name_tokens & candidate_tokens
    return len(overlap) >= max(1, min(2, len(name_tokens)))


def fetch_web(url: str, timeout: int = 8) -> dict:
    canonical = canonical_url(url)
    if not canonical:
        return {"ok": False, "title": "", "mobile": False, "slow": False, "url": ""}
    started = time.monotonic()
    for candidate in (canonical, canonical.replace("https://", "http://", 1)):
        try:
            request = urllib.request.Request(candidate, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                html = response.read(400_000).decode("utf-8", errors="replace")
                elapsed = time.monotonic() - started
                title_match = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
                title = re.sub(r"\s+", " ", title_match.group(1)).strip() if title_match else ""
                lower = html.lower()
                return {
                    "ok": getattr(response, "status", 200) < 400,
                    "title": title[:180],
                    "mobile": "name=\"viewport\"" in lower or "name='viewport'" in lower,
                    "slow": elapsed > 4.0,
                    "url": canonical_url(response.geturl()) or canonical,
                    "failure_confirmed": False,
                    **extract_conversion_signals(html),
                }
        except (urllib.error.URLError, ValueError, TimeoutError, OSError):
            continue
    return {
        "ok": False,
        "title": "",
        "mobile": False,
        "slow": False,
        "url": canonical,
        "failure_confirmed": False,
    }


def extract_conversion_signals(html: str) -> dict:
    """Extract only observable conversion links from an official page."""
    lower = str(html or "").lower()
    booking_markers = (
        "calendly.com",
        "booksy.com",
        "treatwell.",
        "reservar",
        "reserva online",
        "marcar cita",
        "pedir cita",
        "agendar",
        "booking-widget",
    )
    return {
        "has_booking_flow": any(marker in lower for marker in booking_markers),
        "has_whatsapp_link": "wa.me/" in lower or "api.whatsapp.com" in lower,
        "has_instagram_link": "instagram.com/" in lower,
    }


def classify_web(
    lead: dict,
    fetched: dict[str, dict] | None = None,
    guessed_urls: list[str] | None = None,
    search_completed: bool = False,
) -> dict:
    """Classify a web only when identity and source evidence agree."""
    fetched = fetched or {}
    guessed_urls = guessed_urls or []
    explicit_url = canonical_url(lead.get("web", ""))
    email_domain = domain_from_email(lead.get("email", ""))
    email_url = canonical_url(email_domain) if email_domain else ""
    strong_candidates = list(dict.fromkeys(x for x in (explicit_url, email_url) if x))
    discovery_candidates = list(
        dict.fromkeys(canonical_url(x) for x in guessed_urls if canonical_url(x))
    )

    for url in strong_candidates + discovery_candidates:
        page = fetched.get(url)
        if page is None:
            continue
        is_strong_source = url in strong_candidates
        if not page.get("ok"):
            if is_strong_source and page.get("failure_confirmed") is True:
                return {
                    "web_status": "broken",
                    "web_confidence": 0.9,
                    "web_url_verified": url,
                    "evidence": [f"web_no_carga:{url}"],
                    "blocks": [],
                }
            if is_strong_source:
                return {
                    "web_status": "unknown",
                    "web_confidence": 0.25,
                    "web_url_verified": url,
                    "evidence": [f"web_error_temporal:{url}"],
                    "blocks": ["web_no_confirmada"],
                }
            continue
        if not identity_matches(lead, page.get("title", ""), url):
            if is_strong_source:
                return {
                    "web_status": "unknown",
                    "web_confidence": 0.2,
                    "web_url_verified": "",
                    "evidence": [f"titulo_no_coincide:{page.get('title', '')}"],
                    "blocks": ["web_identidad_contradictoria"],
                }
            continue
        status = "needs_refresh" if page.get("slow") or not page.get("mobile") else "good"
        return {
            "web_status": status,
            "web_confidence": 0.92 if is_strong_source else 0.82,
            "web_url_verified": page.get("url") or url,
            "evidence": [
                f"web_oficial:{url}",
                f"titulo:{page.get('title', '')}",
                f"mobile:{bool(page.get('mobile'))}",
                f"slow:{bool(page.get('slow'))}",
            ],
            "blocks": [],
        }

    if search_completed and not strong_candidates:
        return {
            "web_status": "none",
            "web_confidence": 0.85,
            "web_url_verified": "",
            "evidence": ["busqueda_web_completada_sin_coincidencia"],
            "blocks": [],
        }

    return {
        "web_status": "unknown",
        "web_confidence": 0.0,
        "web_url_verified": "",
        "evidence": [],
        "blocks": ["web_no_confirmada"],
    }


def verify_lead(
    lead: dict,
    contacted: set[str] | None = None,
    fetched: dict[str, dict] | None = None,
    guessed_urls: list[str] | None = None,
    search_completed: bool = False,
) -> dict:
    result = dict(lead)
    explicit = canonical_url(result.get("web", ""))
    email_domain = domain_from_email(result.get("email", ""))
    candidates = list(dict.fromkeys(x for x in (explicit, canonical_url(email_domain)) if x))
    page_data = dict(fetched or {})
    for url in candidates:
        if url not in page_data:
            page_data[url] = fetch_web(url)

    web = classify_web(
        result,
        fetched=page_data,
        guessed_urls=guessed_urls,
        search_completed=search_completed,
    )
    result.update(web)
    result["telefono"] = normalize_phone(
        result.get("telefono") or result.get("telefono_visible")
    )
    result["contact_confidence"] = _contact_confidence(result)
    result["country"] = _country(result)
    result["idioma"] = "Portugues" if result["country"] == "PT" else "Espanol"
    result["blocks"] = list(
        dict.fromkeys(web.get("blocks", []) + critical_blocks(result, contacted))
    )
    return result


def _contact_confidence(lead: dict) -> float:
    phone = normalize_phone(lead.get("telefono"))
    email = str(lead.get("email") or "").strip().lower()
    confidence = 0.0
    if phone.startswith(("34", "351")) and 11 <= len(phone) <= 12:
        confidence = max(confidence, 0.75)
    if email and "@" in email:
        confidence = max(confidence, 0.7)
    if lead.get("owner_contact"):
        confidence = min(1.0, confidence + 0.2)
    if lead.get("contact_source") in {"official_site", "official_instagram", "google_business"}:
        confidence = min(1.0, confidence + 0.1)
    return confidence


def _country(lead: dict) -> str:
    location = normalize_text(
        f"{lead.get('ubicacion', '')} {lead.get('ciudad', '')} {lead.get('pais', '')}"
    )
    phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
    if "portugal" in location or phone.startswith("351"):
        return "PT"
    return "ES"
