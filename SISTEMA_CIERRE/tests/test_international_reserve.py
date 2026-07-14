from preparar_reserva_internacional import build_reserve


def test_international_reserve_is_separate_deduplicated_and_english():
    reserve = build_reserve(
        [
            {"nombre": "Local", "email": "contacto@ejemplo.com", "country": "ES"},
            {"nombre": "US weak", "email": "contacto@ejemplo.com", "ubicacion": "New York", "probability_score": 60},
            {"nombre": "US strong", "email": "contacto@ejemplo.com", "ubicacion": "New York", "probability_score": 90},
            {"nombre": "UK", "email": "team@example.co.uk", "ubicacion": "London"},
        ]
    )
    # El orden cambia legítimamente con el mercado que esté abierto ahora.
    assert {lead["nombre"] for lead in reserve} == {"US strong", "UK"}
    assert "US weak" not in {lead["nombre"] for lead in reserve}
    assert all(lead["market_group"] == "international" for lead in reserve)
    assert all(lead["idioma"] == "English" for lead in reserve)
