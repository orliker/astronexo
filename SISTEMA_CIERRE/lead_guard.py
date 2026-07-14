# -*- coding: utf-8 -*-
"""Identity, deduplication and critical safety gates for outreach leads."""

from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlparse


GENERIC_EMAIL_DOMAINS = {
    "gmail.com",
    "hotmail.com",
    "hotmail.es",
    "outlook.com",
    "yahoo.com",
    "icloud.com",
    "sapo.pt",
    "clix.pt",
    "protonmail.com",
}


def normalize_text(value: str) -> str:
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9]+", " ", text)).strip()


def normalize_phone(value: str) -> str:
    return re.sub(r"\D", "", str(value or ""))


def normalize_email(value: str) -> str:
    return str(value or "").strip().lower()


def domain_from_email(value: str) -> str:
    email = normalize_email(value)
    if "@" not in email:
        return ""
    domain = email.rsplit("@", 1)[1].strip(".")
    return "" if domain in GENERIC_EMAIL_DOMAINS else domain


def domain_from_url(value: str) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw if "://" in raw else f"https://{raw}")
    return (parsed.netloc or "").lower().split(":", 1)[0].removeprefix("www.")


def official_domain(lead: dict) -> str:
    """Return only an explicit domain, never a domain guessed from the name."""
    return domain_from_url(lead.get("web")) or domain_from_email(lead.get("email"))


def business_identity(lead: dict) -> tuple[str, str, str]:
    name_city = "|".join(
        part
        for part in (
            normalize_text(lead.get("nombre")),
            normalize_text(lead.get("ciudad") or lead.get("ubicacion")),
        )
        if part
    )
    phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
    email = normalize_email(lead.get("email"))
    return name_city, phone, email


def _rank(lead: dict) -> tuple[float, int, int]:
    score = float(lead.get("probability_score", lead.get("score", 0)) or 0)
    evidence = len(lead.get("evidence") or lead.get("evidencias") or [])
    completeness = sum(
        bool(lead.get(key))
        for key in ("telefono", "email", "web", "direccion", "instagram")
    )
    return score, evidence, completeness


def deduplicate_leads(leads: list[dict]) -> tuple[list[dict], list[dict]]:
    """Keep the strongest representation of a business/contact."""
    ordered = sorted((dict(lead) for lead in leads), key=_rank, reverse=True)
    seen_phones: set[str] = set()
    seen_emails: set[str] = set()
    seen_domains: set[str] = set()
    seen_names: set[str] = set()
    kept: list[dict] = []
    rejected: list[dict] = []

    for lead in ordered:
        name_city, phone, email = business_identity(lead)
        domain = official_domain(lead)
        rejection = ""
        if phone and phone in seen_phones:
            rejection = "telefono_duplicado"
        elif email and email in seen_emails:
            rejection = "email_duplicado"
        elif domain and domain in seen_domains:
            rejection = "dominio_duplicado"
        elif name_city and name_city in seen_names:
            rejection = "negocio_duplicado"

        if rejection:
            rejected.append({**lead, "rechazo": rejection})
            continue

        lead["telefono"] = phone
        if email:
            lead["email"] = email
        kept.append(lead)
        if phone:
            seen_phones.add(phone)
        if email:
            seen_emails.add(email)
        if domain:
            seen_domains.add(domain)
        if name_city:
            seen_names.add(name_city)

    return kept, rejected


def critical_blocks(lead: dict, contacted: set[str] | None = None) -> list[str]:
    contacted = contacted or set()
    blocks = list(lead.get("blocks") or [])
    name_city, phone, email = business_identity(lead)

    if not name_city or not (phone or email or official_domain(lead) or lead.get("direccion")):
        blocks.append("identidad_ambigua")
    if phone and phone in contacted:
        blocks.append("contactado_previamente")
    if email and email in contacted:
        blocks.append("contactado_previamente")
    if lead.get("cerrado") or lead.get("business_status") == "closed":
        blocks.append("negocio_cerrado")
    if lead.get("identity_conflict"):
        blocks.append("identidad_contradictoria")

    return list(dict.fromkeys(blocks))
