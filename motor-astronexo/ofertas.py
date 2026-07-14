# -*- coding: utf-8 -*-
"""
Catalogo de ofertas productizadas de AstroNexo + posicionamiento competitivo.
El sistema elige la mejor oferta para cada negocio segun su nicho y si ya tiene web.
Todo pensado para ser un "si" facil: precio shock, entrega rapida, riesgo cero,
y SIEMPRE mejor que la competencia (precio/tiempo/garantia).
"""

# Cada oferta: nombre, incluye, precio, entrega, garantia, gancho de demanda,
# y la comparativa con la competencia tipica del mercado PT.
OFERTAS = {
    "web_express": {
        "nombre": "Site Express 48h",
        "incluye": "pagina profissional (1 pagina), ficha Google e botao de WhatsApp",
        "precio": "149€",
        "precio_num": 149,
        "entrega": "48 horas",
        "garantia": "ve a demo gratis primeiro e so paga se gostar",
        "gancho": "ter um site profissional que transmite confianca e capta clientes",
        "vs": "A maioria cobra 500-1500€ e demora semanas. Nos: 149€, 48h e so paga se gostar.",
    },
    "google_local": {
        "nombre": "Pack Apareca no Google",
        "incluye": "ficha Google Business otimizada, mini-site e estrategia de avaliacoes",
        "precio": "99€",
        "precio_num": 99,
        "entrega": "48-72 horas",
        "garantia": "se nao melhorar a sua presenca no Google, devolvemos",
        "gancho": "aparecer no topo quando procuram o seu servico perto de si",
        "vs": "Outros cobram 300€+ por isto. Nos: 99€, em 2-3 dias e com garantia.",
    },
    "agente_wpp": {
        "nombre": "Assistente WhatsApp 24/7",
        "incluye": "respostas automaticas e agendamento de marcacoes pelo WhatsApp",
        "precio": "199€ + 25€/mes",
        "precio_num": 199,
        "entrega": "3-5 dias",
        "garantia": "1 mes de teste; se nao poupar tempo, cancela sem custo",
        "gancho": "nunca mais perder um cliente por nao responder a tempo",
        "vs": "As agencias pedem 500€+ de setup. Nos: 199€ e a funcionar em dias.",
    },
    "menu_qr": {
        "nombre": "Menu Digital QR",
        "incluye": "menu digital com QR para as mesas e pedidos por WhatsApp",
        "precio": "79€",
        "precio_num": 79,
        "entrega": "24 horas",
        "garantia": "demo gratis com o vosso menu antes de pagar",
        "gancho": "menu sempre atualizado, sem papel e sem comissoes de apps",
        "vs": "As plataformas cobram mensalidade para sempre. Nos: 79€, uma vez, e e vosso.",
    },
    "reservas": {
        "nombre": "Pagina com Marcacoes",
        "incluye": "pagina profissional com agendamento e lembretes por WhatsApp",
        "precio": "169€",
        "precio_num": 169,
        "entrega": "48 horas",
        "garantia": "demo gratis primeiro, so paga se gostar",
        "gancho": "encher a agenda sem chamadas nem trabalho manual",
        "vs": "Os softwares de marcacoes custam 30-50€/mes. Nos: pagamento unico de 169€.",
    },
    "facturacion": {
        "nombre": "Automatizacao de Faturas",
        "incluye": "faturas e orcamentos automaticos, sem trabalho manual",
        "precio": "149€",
        "precio_num": 149,
        "entrega": "3-4 dias",
        "garantia": "1 semana de teste sem compromisso",
        "gancho": "poupar horas de papelada todas as semanas",
        "vs": "Software de faturacao cobra mensalidade. Nos: montamos a sua, a medida, uma vez.",
    },
    # --- TICKET ALTO (B2B, ~500€): plataformas y sistemas a medida ---
    "plataforma_medida": {
        "nombre": "Plataforma Digital a Medida",
        "incluye": "plataforma, portal de cliente o sistema interno desarrollado a medida segun la vision del negocio",
        "precio": "desde 500€",
        "precio_num": 500,
        "entrega": "1-3 semanas segun alcance",
        "garantia": "empezamos con un prototipo gratis para que veas la direccion antes de comprometerte",
        "gancho": "tener un sistema propio, rapido y seguro, que escale con el negocio sin ataduras a plataformas de terceros",
        "vs": "Las agencias cobran miles y tardan meses. Nosotros: a medida, en dias/semanas y con prototipo previo.",
    },
    "ecommerce_pro": {
        "nombre": "Loja Online Profissional",
        "incluye": "tienda online a medida, rapida, segura y sin comisiones por venta",
        "precio": "desde 390€",
        "precio_num": 390,
        "entrega": "1-2 semanas",
        "garantia": "demo de tu tienda con tus productos antes de pagar",
        "gancho": "vender online sin pagar comisiones eternas a plataformas",
        "vs": "Las plataformas cobran % de cada venta para siempre. La tuya es tuya, pago unico.",
    },
}

# Que oferta liderar segun el nicho. Si ya tiene web, lideramos con servicios
# de captacion/automatizacion (no le vendemos "una web" porque ya la tiene).
PRIMARIA_POR_NICHO = {
    # Ticket grande (B2B, ~500€): plataforma/sistema a medida como ancla.
    "startup_tecnologica": "plataforma_medida",
    "empresa_software": "plataforma_medida",
    "agencia_marketing": "plataforma_medida",
    "consultora_negocio": "plataforma_medida",
    "ecommerce_tienda": "ecommerce_pro",
    "inmobiliaria_premium": "plataforma_medida",
    "hotel_alojamiento": "reservas",
    "inmobiliaria": "web_express",
    # Ticket pequeno/medio (B2C local)
    "restaurante": "menu_qr",
    "cafe_bar": "menu_qr",
    "barberia_peluqueria": "reservas",
    "estetica_belleza": "reservas",
    "tatuaje": "web_express",
    "clinica_dental": "reservas",
    "clinica_medica": "reservas",
    "fisio_estetica_avanzada": "reservas",
    "gimnasio_academia": "web_express",
    "autoescuela_academia": "web_express",
    "veterinaria": "reservas",
    "taller_lavado_coches": "google_local",
    "panaderia_floristeria": "menu_qr",
}


_NICHOS_B2B = ("startup_tecnologica", "empresa_software", "agencia_marketing",
               "consultora_negocio", "ecommerce_tienda", "inmobiliaria_premium")


def mejor_oferta(nicho, tiene_web):
    """Devuelve (clave, dict) de la oferta a liderar para este negocio."""
    if nicho in _NICHOS_B2B:
        # B2B de ticket grande: plataforma/sistema a medida (~500€), tengan web o
        # no. Nunca les ofrecemos "una web de 149".
        clave = PRIMARIA_POR_NICHO.get(nicho, "plataforma_medida")
    elif tiene_web:
        # Ya tiene web: vendemos captacion/automatizacion, no otra web.
        if nicho in ("restaurante", "cafe_bar", "barberia_peluqueria", "estetica_belleza",
                     "clinica_dental", "clinica_medica", "veterinaria", "fisio_estetica_avanzada"):
            clave = "agente_wpp"
        else:
            clave = "google_local"
    else:
        clave = PRIMARIA_POR_NICHO.get(nicho, "web_express")
    return clave, OFERTAS[clave]


def upsells(clave_principal):
    """Servicios complementarios para subir el ticket una vez dentro."""
    todos = ["web_express", "google_local", "agente_wpp", "menu_qr", "reservas", "facturacion"]
    return [OFERTAS[k]["nombre"] for k in todos if k != clave_principal][:3]
