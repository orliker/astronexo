# -*- coding: utf-8 -*-
"""Market, language, quota and work-hour rules for international outreach."""

from __future__ import annotations

import os
import re
from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


LOCAL_COUNTRIES = {"ES", "PT"}
PRIORITY_INTERNATIONAL = {"US", "CA", "GB"}
SUPPORTED_INTERNATIONAL = PRIORITY_INTERNATIONAL | {"IE", "AU", "NZ", "NL", "BE", "DE", "FR", "CH"}

INTERNATIONAL_CITY_ROTATION = (
    ("New York, United States", "Toronto, Canada", "London, United Kingdom", "Miami, United States"),
    ("Los Angeles, United States", "Vancouver, Canada", "Manchester, United Kingdom", "Austin, United States"),
    ("Chicago, United States", "Montreal, Canada", "Birmingham, United Kingdom", "Seattle, United States"),
    ("Houston, United States", "Calgary, Canada", "Edinburgh, United Kingdom", "San Francisco, United States"),
)

COUNTRY_ALIASES = {
    "united states": "US",
    "usa": "US",
    "u.s.": "US",
    "us": "US",
    "canada": "CA",
    "united kingdom": "GB",
    "uk": "GB",
    "england": "GB",
    "scotland": "GB",
    "wales": "GB",
    "northern ireland": "GB",
    "ireland": "IE",
    "new zealand": "NZ",
    "aotearoa": "NZ",
    "australia": "AU",
    "netherlands": "NL",
    "nederland": "NL",
    "holland": "NL",
    "belgium": "BE",
    "belgie": "BE",
    "belgium": "BE",
    "germany": "DE",
    "deutschland": "DE",
    "france": "FR",
    "switzerland": "CH",
    "espana": "ES",
    "españa": "ES",
    "spain": "ES",
    "portugal": "PT",
}

CITY_COUNTRY_HINTS = {
    "new york": "US",
    "los angeles": "US",
    "miami": "US",
    "chicago": "US",
    "houston": "US",
    "dallas": "US",
    "austin": "US",
    "san francisco": "US",
    "seattle": "US",
    "toronto": "CA",
    "vancouver": "CA",
    "montreal": "CA",
    "calgary": "CA",
    "ottawa": "CA",
    "london": "GB",
    "manchester": "GB",
    "birmingham": "GB",
    "edinburgh": "GB",
    "glasgow": "GB",
    "dublin": "IE",
    "auckland": "NZ",
    "wellington": "NZ",
    "sydney": "AU",
    "melbourne": "AU",
    "amsterdam": "NL",
    "rotterdam": "NL",
    "utrecht": "NL",
    "madrid": "ES",
    "barcelona": "ES",
    "valencia": "ES",
    "lisboa": "PT",
    "lisbon": "PT",
    "porto": "PT",
    "braga": "PT",
}

PHONE_PREFIXES = {
    "1": "US",  # US/Canada: ambiguous; kept in international English.
    "44": "GB",
    "353": "IE",
    "61": "AU",
    "64": "NZ",
    "31": "NL",
    "32": "BE",
    "49": "DE",
    "33": "FR",
    "41": "CH",
    "34": "ES",
    "351": "PT",
}

TLD_COUNTRIES = {
    "us": "US",
    "ca": "CA",
    "uk": "GB",
    "co.uk": "GB",
    "ie": "IE",
    "nz": "NZ",
    "co.nz": "NZ",
    "au": "AU",
    "com.au": "AU",
    "nl": "NL",
    "be": "BE",
    "de": "DE",
    "fr": "FR",
    "ch": "CH",
    "es": "ES",
    "pt": "PT",
}

MARKET_TZ = {
    "ES": "Europe/Madrid",
    "PT": "Europe/Lisbon",
    "GB": "Europe/London",
    "IE": "Europe/Dublin",
    "US": "America/New_York",
    "CA": "America/Toronto",
    "NZ": "Pacific/Auckland",
    "AU": "Australia/Sydney",
    "NL": "Europe/Amsterdam",
    "BE": "Europe/Brussels",
    "DE": "Europe/Berlin",
    "FR": "Europe/Paris",
    "CH": "Europe/Zurich",
}

FALLBACK_UTC_OFFSETS = {
    "ES": 2,
    "PT": 1,
    "GB": 1,
    "IE": 1,
    "US": -4,
    "CA": -4,
    "NZ": 12,
    "AU": 10,
    "NL": 2,
    "BE": 2,
    "DE": 2,
    "FR": 2,
    "CH": 2,
}


def detect_country(lead: dict) -> str:
    explicit = str(lead.get("country") or lead.get("pais_iso") or "").strip().upper()
    if explicit in LOCAL_COUNTRIES | SUPPORTED_INTERNATIONAL:
        return explicit
    text = " ".join(
        str(lead.get(key) or "")
        for key in ("pais", "country_name", "ubicacion", "ciudad", "direccion", "address")
    ).lower()
    for needle, country in COUNTRY_ALIASES.items():
        if needle in text:
            return country
    for city, country in CITY_COUNTRY_HINTS.items():
        if city in text:
            return country
    phone = re.sub(r"\D", "", str(lead.get("telefono") or lead.get("phone") or lead.get("telefono_visible") or ""))
    for prefix, country in sorted(PHONE_PREFIXES.items(), key=lambda item: len(item[0]), reverse=True):
        if phone.startswith(prefix):
            return country
    email = str(lead.get("email") or "").lower()
    domain = email.rsplit("@", 1)[-1] if "@" in email else str(lead.get("web") or "").lower()
    labels = domain.split(".")
    if len(labels) >= 3:
        compound = ".".join(labels[-2:])
        if compound in TLD_COUNTRIES:
            return TLD_COUNTRIES[compound]
    if labels and labels[-1] in TLD_COUNTRIES:
        return TLD_COUNTRIES[labels[-1]]
    return ""


def market_group(country: str) -> str:
    country = str(country or "").upper()
    if country in LOCAL_COUNTRIES:
        return "local"
    if country in SUPPORTED_INTERNATIONAL:
        return "international"
    return "unknown"


def international_cities_for_date(day=None) -> tuple[str, ...]:
    """Rotación estable que siempre cubre US, Canada y Reino Unido."""
    day = day or datetime.now(timezone.utc).date()
    return INTERNATIONAL_CITY_ROTATION[day.toordinal() % len(INTERNATIONAL_CITY_ROTATION)]


def language_for_country(country: str, lead: dict | None = None) -> str:
    raw = str((lead or {}).get("idioma") or "").lower()
    if raw.startswith("port"):
        return "Portugues"
    if raw.startswith(("esp", "span")):
        return "Espanol"
    country = str(country or "").upper()
    if country == "PT":
        return "Portugues"
    if country == "ES":
        return "Espanol"
    if country in {"NL", "BE"}:
        return "English"  # safer for first contact than weak Dutch.
    return "English"


def local_window(country: str) -> tuple[int, int]:
    country = str(country or "").upper()
    if country in {"US", "CA"}:
        return (9, 16)
    if country in {"NZ", "AU"}:
        return (9, 15)
    return (9, 18)


def is_market_open(country: str, now: datetime | None = None) -> bool:
    country = str(country or "").upper()
    if not country:
        return False
    tz_name = MARKET_TZ.get(country)
    if not tz_name:
        return False
    now = now or datetime.now(timezone.utc)
    try:
        local = now.astimezone(ZoneInfo(tz_name))
    except ZoneInfoNotFoundError:
        from datetime import timedelta

        local = now + timedelta(hours=FALLBACK_UTC_OFFSETS.get(country, 0))
    if local.weekday() >= 5:
        return False
    start, end = local_window(country)
    return time(start, 0) <= local.time() <= time(end, 30)


def market_date(country: str, now: datetime | None = None) -> str:
    country = str(country or "").upper()
    now = now or datetime.now(timezone.utc)
    tz_name = MARKET_TZ.get(country)
    if not tz_name:
        return now.date().isoformat()
    try:
        local = now.astimezone(ZoneInfo(tz_name))
    except ZoneInfoNotFoundError:
        from datetime import timedelta

        local = now + timedelta(hours=FALLBACK_UTC_OFFSETS.get(country, 0))
    return local.date().isoformat()


def enrich_lead(lead: dict) -> dict:
    result = dict(lead)
    country = detect_country(result)
    if country:
        result["country"] = country
    result["market_group"] = market_group(country)
    result["idioma"] = language_for_country(country, result)
    result["market_open"] = is_market_open(country)
    return result


def email_quotas(total: int) -> tuple[int, int]:
    local = int(os.environ.get("ASTRONEXO_EMAIL_LOCAL_DIA", "50") or "50")
    intl = int(os.environ.get("ASTRONEXO_EMAIL_INTL_DIA", str(max(0, total - local))) or "0")
    if local + intl <= 0:
        return total, 0
    if local + intl > total:
        intl = max(0, total - local)
    return max(0, local), max(0, intl)


def instagram_quotas(total: int) -> tuple[int, int]:
    local_pct = float(os.environ.get("ASTRONEXO_IG_LOCAL_RATIO", "0.6") or "0.6")
    local = max(0, min(total, round(total * local_pct)))
    return local, max(0, total - local)


def market_rank(lead: dict) -> tuple[int, int, int]:
    country = str(lead.get("country") or "").upper()
    priority = 2 if country in PRIORITY_INTERNATIONAL else 1 if country in SUPPORTED_INTERNATIONAL else 0
    score = int(lead.get("_prob") or lead.get("commercial_priority_score") or lead.get("probability_score") or 0)
    open_now = 1 if lead.get("market_open", True) else 0
    return (open_now, priority, score)
