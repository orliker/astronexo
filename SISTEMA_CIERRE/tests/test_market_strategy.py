from datetime import datetime, timezone
from datetime import date

import market_strategy
import enviar_email_directo as email_sender
import enviar_whatsapp_directo as whatsapp_sender


def test_detects_priority_international_markets():
    assert market_strategy.detect_country({"ubicacion": "Toronto, Canada"}) == "CA"
    assert market_strategy.detect_country({"ciudad": "London", "pais": "United Kingdom"}) == "GB"
    assert market_strategy.detect_country({"email": "hello@studio.co.uk"}) == "GB"
    assert market_strategy.detect_country({"telefono": "+1 212 555 0188", "ciudad": "New York"}) == "US"


def test_local_markets_keep_native_languages():
    assert market_strategy.language_for_country("ES", {}) == "Espanol"
    assert market_strategy.language_for_country("PT", {}) == "Portugues"
    assert market_strategy.language_for_country("US", {}) == "English"
    assert email_sender._idioma_por_ciudad({"ciudad": "", "ubicacion": ""}) == "English"


def test_us_market_hours_do_not_send_at_night():
    # 03:00 UTC is late evening/night in New York; should not be selected.
    assert not market_strategy.is_market_open("US", datetime(2026, 7, 9, 3, 0, tzinfo=timezone.utc))
    # 15:00 UTC is late morning in New York.
    assert market_strategy.is_market_open("US", datetime(2026, 7, 9, 15, 0, tzinfo=timezone.utc))
    assert not market_strategy.is_market_open("", datetime(2026, 7, 9, 15, 0, tzinfo=timezone.utc))


def test_english_email_copy_is_not_spanish_or_portuguese():
    subject, body = email_sender.deterministic_email(
        {
            "nombre": "North Clinic",
            "ciudad": "Toronto",
            "country": "CA",
            "idioma": "English",
            "nicho": "clinica_medica",
            "web_status": "needs_refresh",
        },
        when=datetime(2026, 7, 9).date(),
    )
    text = f"{subject}\n{body}".lower()
    assert "practical idea" in text
    assert "would you like" in text
    assert "hola" not in text
    assert "olá" not in text


def test_whatsapp_stays_spain_portugal_mobile_only():
    assert whatsapp_sender._es_movil("+34 612 345 678")
    assert whatsapp_sender._es_movil("+351 912 345 678")
    assert not whatsapp_sender._es_movil("+1 212 555 0188")
    assert not whatsapp_sender._es_movil("+44 7700 900123")


def test_international_rotation_always_covers_priority_markets():
    cities = market_strategy.international_cities_for_date(date(2026, 7, 13))
    countries = {
        market_strategy.detect_country({"ubicacion": city})
        for city in cities
    }
    assert {"US", "CA", "GB"} <= countries
