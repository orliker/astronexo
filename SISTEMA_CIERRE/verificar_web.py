# -*- coding: utf-8 -*-
"""Conservative official-website verifier used immediately before outreach."""

import re
import unicodedata

import lead_verifier


_GENERICOS = (
    "gmail",
    "hotmail",
    "outlook",
    "yahoo",
    "live.",
    "icloud",
    "sapo.pt",
    "clix.pt",
    "aol.",
    "gmx.",
    "protonmail",
    "telefonica",
    "movistar",
)
# Ciudades portuguesas (ampliado) para priorizar el TLD correcto y detectar país.
_CIUDADES_PT = (
    "lisboa", "porto", "oporto", "braga", "coimbra", "faro", "aveiro",
    "cascais", "sintra", "guimaraes", "funchal", "leiria", "setubal",
    "viseu", "evora", "portimao", "albufeira", "matosinhos", "amadora",
)
# Frases típicas de dominios aparcados/squatter: si el título es solo esto,
# NO es una web real del negocio (evita falsos positivos al adivinar dominios).
_TITULOS_PARKING = (
    "domain", "dominio", "parked", "aparcad", "for sale", "en venta",
    "buy this domain", "comprar este dominio", "godaddy", "sedo",
    "namecheap", "this domain", "default web page", "apache2",
    "index of", "coming soon", "em breve", "proximamente",
    "site not found", "website is parked",
)
_cache = {}


# FIABILIDAD: timeout explícito. 8s atrapa webs lentas reales sin colgar la tanda
# (cada lead solo hace 1 fetch fuerte por email; las adivinanzas se cortan pronto).
_TIMEOUT_FETCH = 8


def _es_titulo_parking(titulo):
    """True si el <title> parece un dominio aparcado/genérico, no un negocio real."""
    t = (titulo or "").strip().lower()
    if not t:
        return True
    return any(p in t for p in _TITULOS_PARKING)


def _identidad_fuerte(nombre, titulo, url):
    """Coincidencia de identidad MÁS ESTRICTA que la de lead_verifier (>=2 tokens
    o el único token del nombre). Se exige para dominios ADIVINADOS por nombre,
    donde el riesgo de falso positivo (web aparcada) es mayor."""
    lead = {"nombre": nombre}
    tokens = lead_verifier._identity_tokens(nombre)
    if not tokens:
        return False
    candidatos = lead_verifier._identity_tokens(
        f"{titulo} {lead_verifier.domain_from_url(url).replace('.', ' ')}"
    )
    overlap = tokens & candidatos
    # nombres de 1 token: basta ese token; nombres mayores: exige al menos 2
    return len(overlap) >= (1 if len(tokens) == 1 else 2)


def _slugs(nombre):
    """Return name-derived domains for discovery only, never as proof."""
    base = (
        unicodedata.normalize("NFKD", nombre or "")
        .encode("ascii", "ignore")
        .decode()
        .lower()
    )
    completo = re.sub(r"[^a-z0-9]", "", base)
    nucleo = re.sub(r"\b(restaurante|restaurant|bar|cafe|cafeteria|the|los|las)\b", "", base)
    reducido = re.sub(r"[^a-z0-9]", "", nucleo)
    candidatos = [completo, reducido]
    # variantes con tipo de negocio DELANTE o detrás (caso Souvenir -> restaurantesouvenir.com).
    nucleo_limpio = reducido or completo
    if nucleo_limpio:
        for tipo in ("restaurante", "restaurant", "cafe", "bar", "clinica", "estudio", "grupo"):
            if tipo not in completo:
                candidatos.append(tipo + nucleo_limpio)   # restaurante+souvenir
    return [v for v in dict.fromkeys(candidatos) if 4 <= len(v) <= 35]


def tiene_web_real(nombre, email="", ciudad=""):
    """Return a URL only when source, page content and business identity agree."""
    clave = (nombre or "").lower() + "|" + (email or "").lower()
    if clave in _cache:
        return _cache[clave]

    lead = {"nombre": nombre, "email": email, "ciudad": ciudad}
    fetched = {}
    guessed = []

    em = (email or "").lower().strip()
    email_domain = ""
    if "@" in em:
        domain = em.rsplit("@", 1)[1].strip()
        if domain and "." in domain and not any(x in domain for x in _GENERICOS):
            email_domain = domain
            url = lead_verifier.canonical_url(domain)
            # FIABILIDAD: timeout explícito para no colgar la tanda en webs muertas.
            fetched[url] = lead_verifier.fetch_web(url, timeout=_TIMEOUT_FETCH)

    # País: por ciudad O por TLD del email (negocio .pt). Mejora el orden de TLDs
    # (menos falsos negativos al probar primero el dominio correcto del país).
    portuguese = any(value in (ciudad or "").lower() for value in _CIUDADES_PT) or \
        email_domain.endswith(".pt")

    if not fetched:
        tlds = (".pt", ".com", ".es") if portuguese else (".es", ".com", ".pt")
        for slug in _slugs(nombre):
            for tld in tlds:
                url = lead_verifier.canonical_url(f"{slug}{tld}")
                guessed.append(url)
                page = lead_verifier.fetch_web(url, timeout=_TIMEOUT_FETCH)
                # ANTI FALSO POSITIVO: descarta páginas aparcadas/genéricas; un slug
                # que da 200 pero es un dominio en venta NO es la web del negocio.
                if page.get("ok") and not _es_titulo_parking(page.get("title", "")):
                    fetched[url] = page
                    break
            if fetched:
                break

    result = lead_verifier.classify_web(
        lead,
        fetched=fetched,
        guessed_urls=guessed,
        search_completed=False,
    )
    verified = (
        result.get("web_url_verified")
        if result.get("web_status") in {"good", "needs_refresh", "excellent"}
        and result.get("web_confidence", 0) >= 0.8
        else None
    )
    # ANTI FALSO POSITIVO: si la web verificada vino de un dominio ADIVINADO por
    # nombre (no del email), exige una coincidencia de identidad MÁS estricta. Así
    # evitamos decirle "ya tienes web" a quien solo comparte 1 palabra con un dominio
    # ajeno. Si no supera el filtro fuerte, preferimos "no sé" (None) y no bloquear.
    if verified and email_domain:
        verified_host = lead_verifier.domain_from_url(verified)
        email_host = lead_verifier.domain_from_url(email_domain) or email_domain
        from_email = verified_host and verified_host == email_host.removeprefix("www.")
    else:
        from_email = False
    if verified and not from_email:
        page = fetched.get(verified) or fetched.get(lead_verifier.canonical_url(verified))
        titulo = (page or {}).get("title", "") if isinstance(page, dict) else ""
        if not _identidad_fuerte(nombre, titulo, verified):
            verified = None

    _cache[clave] = verified
    return verified


if __name__ == "__main__":
    import sys

    for business_name in (
        sys.argv[1:] or ["Amor D Madre", "Tasca do Ze Inexistente 123"]
    ):
        print(f"  {business_name!r:40} -> {tiene_web_real(business_name)}")
