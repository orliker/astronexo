# -*- coding: utf-8 -*-
"""
DETECCION DE IDIOMA del lead (regla de oro: escribir SIEMPRE en su idioma).

Nunca enviar portugues a un holandes, ni espanol a un italiano. Esta deteccion
es la unica fuente de verdad para todo el motor (personalizar.py y mensajes.py).

Prioridad de senales (de mas fiable a menos):
  1) Prefijo telefonico internacional (+31 = Holanda, +49 = Alemania...).
  2) Pais/ciudad en el texto de ubicacion.
  3) Por defecto: portugues de Portugal (mercado base de Alex).

Devuelve un "codigo" corto estable (pt, es, en, it, fr, de, nl) y un nombre
legible. La directiva da la orden de idioma EN ESE PROPIO IDIOMA (ancla mejor a
la IA y reduce que se equivoque de lengua).
"""

# codigo -> nombre legible para el prompt
IDIOMAS = {
    "pt": "portugues de Portugal",
    "es": "espanol",
    "en": "ingles",
    "it": "italiano",
    "fr": "frances",
    "de": "aleman",
    "nl": "neerlandes (holandes)",
}

# Prefijo telefonico -> codigo de idioma (lo mas fiable).
PREFIJO_IDIOMA = [
    ("+351", "pt"),
    ("+34", "es"),
    ("+39", "it"),
    ("+33", "fr"),
    ("+49", "de"), ("+43", "de"),            # Alemania, Austria
    ("+31", "nl"), ("+32", "nl"),            # Holanda, Belgica (flamenco)
    ("+44", "en"), ("+353", "en"), ("+1", "en"),
]

# Palabras de pais/ciudad -> codigo de idioma. Orden: especifico primero.
PAIS_IDIOMA = [
    ("portugal", "pt"), ("porto", "pt"), ("lisboa", "pt"), ("braga", "pt"),
    ("gaia", "pt"), ("matosinhos", "pt"), ("faro", "pt"),
    ("espana", "es"), ("españa", "es"), ("spain", "es"), ("madrid", "es"),
    ("barcelona", "es"), ("valencia", "es"), ("sevilla", "es"), ("malaga", "es"),
    ("bilbao", "es"),
    ("mexico", "es"), ("colombia", "es"), ("argentina", "es"), ("chile", "es"),
    ("peru", "es"), ("bogota", "es"), ("medellin", "es"), ("lima", "es"),
    ("santiago", "es"), ("buenos aires", "es"),
    ("italia", "it"), ("italy", "it"), ("milano", "it"), ("milan", "it"),
    ("roma", "it"), ("torino", "it"),
    ("france", "fr"), ("francia", "fr"), ("lyon", "fr"), ("paris", "fr"),
    ("marseille", "fr"),
    ("netherlands", "nl"), ("holanda", "nl"), ("amsterdam", "nl"),
    ("rotterdam", "nl"), ("nederland", "nl"),
    ("germany", "de"), ("alemania", "de"), ("deutschland", "de"),
    ("berlin", "de"), ("munich", "de"), ("munchen", "de"),
    ("uk", "en"), ("united kingdom", "en"), ("england", "en"), ("london", "en"),
    ("manchester", "en"), ("birmingham", "en"), ("ireland", "en"), ("dublin", "en"),
    ("usa", "en"), ("united states", "en"), ("texas", "en"), ("florida", "en"),
    ("miami", "en"), ("austin", "en"), ("denver", "en"), ("phoenix", "en"),
    ("new york", "en"),
]


def codigo_idioma(ciudad="", telefono=""):
    """Devuelve el codigo de idioma (pt/es/en/it/fr/de/nl) del lead."""
    t = str(telefono or "").strip()
    if not t.startswith("+") and t:
        t = "+" + t  # normaliza para comparar prefijos
    for pref, cod in PREFIJO_IDIOMA:
        if t.startswith(pref):
            return cod
    c = (ciudad or "").lower()
    for clave, cod in PAIS_IDIOMA:
        if clave in c:
            return cod
    return "pt"  # mercado base


def nombre_idioma(ciudad="", telefono=""):
    """Nombre legible del idioma, para meter en el prompt."""
    return IDIOMAS[codigo_idioma(ciudad, telefono)]


def directiva(ciudad="", telefono=""):
    """Orden tajante de idioma EN EL PROPIO IDIOMA (ancla la salida de la IA)."""
    cod = codigo_idioma(ciudad, telefono)
    return {
        "pt": "ESCREVE ABSOLUTAMENTE TUDO EM PORTUGUES DE PORTUGAL (nao do Brasil).",
        "es": "ESCRIBE ABSOLUTAMENTE TODO EN ESPANOL.",
        "en": "WRITE ABSOLUTELY EVERYTHING IN ENGLISH ONLY.",
        "it": "SCRIVI ASSOLUTAMENTE TUTTO IN ITALIANO.",
        "fr": "ECRIS ABSOLUMENT TOUT EN FRANCAIS.",
        "de": "SCHREIBE ABSOLUT ALLES AUF DEUTSCH.",
        "nl": "SCHRIJF ABSOLUUT ALLES IN HET NEDERLANDS.",
    }[cod]
