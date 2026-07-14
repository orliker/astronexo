# -*- coding: utf-8 -*-
"""
Configuracion central del Motor AstroNexo.
Edita aqui ciudades, nichos y tus datos de contacto. No necesita ninguna API key.
"""

import os

import secreto
_creds = secreto.cargar()

# ---------------------------------------------------------------------------
# TUS DATOS (aparecen en los mensajes y el panel). Cambialos si hace falta.
# ---------------------------------------------------------------------------
SENDER = {
    "nombre": _creds.get("SENDER_NOMBRE", "Alex"),
    "marca": _creds.get("SENDER_MARCA", "AstroNexo Studio"),
    "telefono": _creds.get("TELEFONO_REMITENTE", "+351900000000"),          # tu WhatsApp (para tu firma, no se usa para enviar)
    "email": _creds.get("GMAIL_USER", "contacto@ejemplo.com"),
    "web": _creds.get("SENDER_WEB", "https://www.astronexo.com"),     # tu web en vivo (desplegada en Vercel)
}

# ---------------------------------------------------------------------------
# DONDE BUSCAR. Puedes poner varias ciudades. Se geocodifican gratis (Nominatim).
# Empieza por tu zona (Porto) que es donde mas facil cierras por cercania.
# ---------------------------------------------------------------------------
CIUDADES = [
    "Porto, Portugal",
    "Vila Nova de Gaia, Portugal",
    "Matosinhos, Portugal",
]

# Operamos en todo el mundo. El sistema ROTA un grupo distinto cada dia para
# traer negocios frescos y no repetir. (Edita / amplia libremente.)
USAR_ROTACION_MUNDIAL = True
# Orden: PRIMERO tu mercado (Portugal/Espana, mas facil de cerrar), luego el mundo.
CIUDADES_MUNDIAL = [
    # FOCO: EUROPA, principalmente PORTUGAL y ESPANA (tu base, mas facil de cerrar).
    # Luego resto de Europa con poder adquisitivo. Latam como COMPLEMENTO menor.
    # USA/Canada EXCLUIDOS (alli WhatsApp es raro).

    # --- Portugal (PRINCIPAL) ---
    "Porto, Portugal", "Lisboa, Portugal", "Braga, Portugal", "Vila Nova de Gaia, Portugal",
    "Faro, Portugal", "Matosinhos, Portugal", "Coimbra, Portugal", "Cascais, Portugal",
    "Guimaraes, Portugal", "Aveiro, Portugal", "Funchal, Portugal", "Setubal, Portugal",
    # --- Espana (PRINCIPAL) ---
    "Madrid, Espana", "Barcelona, Espana", "Valencia, Espana", "Sevilla, Espana",
    "Malaga, Espana", "Bilbao, Espana", "Zaragoza, Espana", "Palma, Espana",
    "Murcia, Espana", "Alicante, Espana", "Vigo, Espana", "Granada, Espana",
    # Primera versión premium: solo España y Portugal para maximizar precisión,
    # idioma, uso de WhatsApp y capacidad de verificar al decisor.
]
# Cuantas ciudades por dia (rotando) y objetivo de leads buenos por dia.
CIUDADES_POR_DIA = 4
# TARGET_DIARIO = leads EXCELENTES que selecciona el embudo POR TANDA (no al dia).
# El archivo se abre 2 veces/dia (manana y tarde). Cada apertura procesa UNA tanda
# de ~85, NO 170 de golpe. Asi: (a) la API no se sobrecarga, (b) personaliza y
# envia rapido, (c) 85 + 85 = ~170 al dia repartido en las 2 tandas.
TARGET_DIARIO = int(os.environ.get("ASTRONEXO_TARGET_DIARIO", "85") or "85")
# Dia base de arranque: el dia 1 empieza por Portugal (indice 0).
import datetime as _dt
_BASE = _dt.date(2026, 6, 2).toordinal()

# Cuantos leads como maximo por ejecucion (tope de seguridad anti-explosion de RAM).
MAX_LEADS = 2000

# ---------------------------------------------------------------------------
# EMBUDO DE CALIDAD (5000 crudos -> ~100 utiles -> ~20-140 excelentes).
# El scraper trae muchos, filtra duro, y se queda solo con los mejores por score.
# ---------------------------------------------------------------------------
TOP_N_EXCELENTES = TARGET_DIARIO   # cuantos "excelentes" seleccionar al final
SCORE_MINIMO_UTIL = 40             # por debajo de esto, ni se considera "util"
# Cuantas webs verificar de verdad (carga/mobile). Verificar miles es lento e
# innecesario: con esto llenamos el embudo con margen. Se priorizan las de mas valor.
MAX_VERIFICAR_WEBS = int(os.environ.get("ASTRONEXO_MAX_VERIFY_WEBS", "600") or "600")

# ---------------------------------------------------------------------------
# MEZCLA DE CANAL (decision de negocio): priorizar email pero SIEMPRE enviar
# WhatsApp porque convierte mas. WhatsApp se reserva a los de MAYOR score.
# ---------------------------------------------------------------------------
RATIO_EMAIL = 0.70       # ~70% del cupo diario por email
RATIO_WHATSAPP = 0.30    # ~30% por WhatsApp (a los mejores leads contactables)
# NOTA: el 30% de WhatsApp se cumple mientras 0.30 * TOP_N <= WHATSAPP_MAX_DIA.
# Si subes mucho TOP_N (p.ej. 140), el tope WHATSAPP_MAX_DIA (15, conservador
# anti-baneo) manda y el % de WhatsApp baja. Es intencionado: protege la cuenta.
# Para mantener 70/30 exacto con mas volumen, sube WHATSAPP_MAX_DIA con cuidado.

# ---------------------------------------------------------------------------
# VOLUMEN DIARIO EN 2 TANDAS (manana 10:00 / tarde 16:30).
# Objetivo: ~75 emails + ~20 WhatsApp al DIA (95 total), repartido en 2 tandas.
# El TOPE es diario y se acumula: si la tanda de la manana ya envio parte, la de
# la tarde solo completa lo que falta. NUNCA se pasa del tope -> seguro repetir.
#   - Email ~75/dia (warm-up sube gradual los primeros dias).
#   - WhatsApp ~20/dia (10 por tanda; canal sensible, pausas largas).
# ---------------------------------------------------------------------------
OBJETIVO_DIARIO_TOTAL = int(_creds.get("OBJETIVO_DIARIO_TOTAL", 95))
ENVIO_MAX_DIA_EMAIL = int(_creds.get("ENVIO_MAX_DIA", 75))
WHATSAPP_MAX_DIA = int(_creds.get("WHATSAPP_MAX_DIA", 20))
EMAIL_WARMUP = True            # arranca prudente y sube gradualmente (clave anti-spam)
EMAIL_WARMUP_INICIO = 30       # emails permitidos el dia 1
EMAIL_WARMUP_INCREMENTO = 15   # +15 cada dia hasta llegar a ENVIO_MAX_DIA_EMAIL

# Reparto del cupo diario entre las 2 fases (manana / tarde).
FASES_HORAS = (10, 16)         # 10:00 y 16:30 aprox (informativo; lo fija el .bat/cron)
REPARTO_FASES = (0.5, 0.5)     # mitad por la manana, mitad por la tarde
# Tope POR TANDA (para no enviar todo de golpe): la mitad del diario, redondeado.
EMAIL_MAX_POR_TANDA = (ENVIO_MAX_DIA_EMAIL + 1) // 2     # ~38
WHATSAPP_MAX_POR_TANDA = (WHATSAPP_MAX_DIA + 1) // 2     # ~10

# ---------------------------------------------------------------------------
# ANTI-AGOTAMIENTO: no re-rascar la misma ciudad hasta pasados N dias. Asi el
# motor cubre mas geografia y no agota una ciudad en una semana.
# ---------------------------------------------------------------------------
COOLDOWN_CIUDAD_DIAS = 7


def ciudades_de_hoy(fecha=None):
    """Grupo de ciudades a rascar hoy. Empieza por Portugal/Espana y avanza por el mundo."""
    override = [
        item.strip()
        for item in os.environ.get("ASTRONEXO_CITIES", "").split("|")
        if item.strip()
    ]
    if override:
        return override
    if not USAR_ROTACION_MUNDIAL:
        return CIUDADES
    fecha = fecha or _dt.date.today()
    dia = max(0, fecha.toordinal() - _BASE)
    n = len(CIUDADES_MUNDIAL)
    inicio = (dia * CIUDADES_POR_DIA) % n
    return [CIUDADES_MUNDIAL[(inicio + i) % n] for i in range(CIUDADES_POR_DIA)]

# ---------------------------------------------------------------------------
# NICHOS objetivo. weight = prioridad comercial (cuanto mas alto, mas valor/urgencia).
# osm = lista de tags OpenStreetMap (key=value) que identifican ese tipo de negocio.
# angulo = gancho concreto del problema que tipicamente tienen, para el mensaje.
# ---------------------------------------------------------------------------
NICHOS = {
    # --- PERFIL BANQA (premium visual + multi-servicio: el cliente que SÍ cerró) ---
    # Negocios visuales/premium cuya web suele quedarse por debajo de su marca real.
    "interiorismo_decoracion": {
        "weight": 10,
        "osm": ["shop=interior_decoration", "office=interior_design", "craft=interior_work"],
        "label_pt": "design de interiores / decoração",
        "angulo": "ordenar servicios, proyectos e interiorismo en una experiencia visual que convierta visitas en consultas reales",
    },
    "mueble_cocina": {
        "weight": 9,
        "osm": ["shop=furniture", "shop=kitchen", "shop=bed", "shop=houseware"],
        "label_pt": "mobiliário e cozinhas",
        "angulo": "una tienda/experiencia digital premium que presente bien el catálogo y los proyectos y capte consultas",
    },
    "arquitectura": {
        "weight": 10,
        "osm": ["office=architect"],
        "label_pt": "arquitetura / estudio",
        "angulo": "presentar mejor proyectos y estudio en una web a la altura, orientada a captar encargos de valor",
    },
    "joyeria": {
        "weight": 9,
        "osm": ["shop=jewelry", "shop=watches"],
        "label_pt": "joalharia / relojoaria",
        "angulo": "experiencia digital premium que transmita el valor de marca y convierta visitas en compras/citas",
    },
    "fotografia_pro": {
        "weight": 7,
        "osm": ["shop=photo", "craft=photographer"],
        "label_pt": "estúdio de fotografia",
        "angulo": "un portfolio web que esté al nivel del trabajo y guíe hacia el contacto/reserva",
    },
    # --- TICKETS GRANDES (~500€: B2B, max prioridad) ---
    "startup_tecnologica": {
        "weight": 10,
        "osm": ["office=it", "office=company", "office=coworking", "office=startup"],
        "label_pt": "startup tecnológica",
        "angulo": "apoyo como equipo de desarrollo externo para construir plataformas o MVPs complejos a gran velocidad",
    },
    "empresa_software": {
        "weight": 10,
        "osm": ["office=telecommunication", "office=it"],
        "label_pt": "empresa de software",
        "angulo": "alianza técnica para desatascar cuellos de botella en desarrollo frontend/backend",
    },
    "agencia_marketing": {
        "weight": 10,
        "osm": ["office=advertising_agency", "office=marketing", "office=company"],
        "label_pt": "agencia de marketing / publicidad",
        "angulo": "desarrollo de webs y apps complejas para sus clientes, externalización rápida y segura",
    },
    "consultora_negocio": {
        "weight": 9,
        "osm": ["office=consulting", "office=accountant", "office=tax_advisor", "office=lawyer"],
        "label_pt": "consultoria / escritório profissional",
        "angulo": "portales de cliente, automatización de documentos y plataformas internas a medida",
    },
    "ecommerce_tienda": {
        "weight": 10,
        # Tiendas de PRODUCTO con potencial de vender online (moda, deco, regalo, gourmet,
        # deporte, electrónica...). Antes apuntaba a mayoristas/oficinas (mal). Ahora a retail real.
        "osm": ["shop=clothes", "shop=shoes", "shop=boutique", "shop=fashion_accessories",
                "shop=gift", "shop=interior_decoration", "shop=houseware", "shop=art",
                "shop=cosmetics", "shop=perfumery", "shop=sports", "shop=bicycle",
                "shop=electronics", "shop=computer", "shop=deli", "shop=wine", "shop=chocolate",
                "shop=second_hand", "shop=variety_store"],
        "label_pt": "loja com potencial de venda online",
        "angulo": "una tienda online a medida (rápida, premium, sin comisiones de plataforma) que convierta visitas en ventas",
    },
    "inmobiliaria_premium": {
        "weight": 9,
        "osm": ["office=estate_agent", "office=financial", "office=insurance"],
        "label_pt": "imobiliária premium / financeira",
        "angulo": "sistemas de gestión interna, automatizaciones CRM y plataformas robustas a medida",
    },
    "hotel_alojamiento": {
        "weight": 8,
        "osm": ["tourism=hotel", "tourism=guest_house", "tourism=hostel"],
        "label_pt": "hotel / alojamento",
        "angulo": "motor de reservas propio sin comisiones y experiencia digital premium para el huésped",
    },
    "gimnasio_academia": {
        "weight": 7,
        "osm": ["leisure=fitness_centre", "leisure=sports_centre", "amenity=gym"],
        "label_pt": "ginásio / academia",
        "angulo": "plataforma de socios, reservas de clases y pagos recurrentes automatizados",
    },

    # --- NICHOS POCO EXPLOTADOS (alto ticket, baja competencia, tags OSM limpios) ---
    "veterinaria": {
        "weight": 8,
        "osm": ["amenity=veterinary"],
        "label_pt": "clínica veterinária",
        "angulo": "recordatorios automáticos de vacunas/desparasitación y reservas por WhatsApp (ingresos recurrentes que hoy pierden)",
    },
    "taller_mecanico": {
        "weight": 8,
        "osm": ["shop=car_repair", "shop=tyres", "shop=car_parts"],
        "label_pt": "oficina mecânica",
        "angulo": "agente que coge las llamadas perdidas mientras trabajan, da cita y avisa cuando el coche está listo",
    },
    "despacho_legal": {
        "weight": 8,
        "osm": ["office=lawyer", "office=notary"],
        "label_pt": "escritório de advogados",
        "angulo": "cualificación de casos 24/7 por WhatsApp y agenda de consulta de pago (filtra la llamada basura)",
    },
    "funeraria": {
        "weight": 8,
        "osm": ["shop=funeral_directors", "office=funeral_directors"],
        "label_pt": "agência funerária",
        "angulo": "primera atención 24/7 con tono cuidado y automatización de trámites repetitivos",
    },
    "optica": {
        "weight": 6,
        "osm": ["shop=optician"],
        "label_pt": "ótica",
        "angulo": "recordatorios de revisión anual, aviso de recogida y recompra de lentillas por WhatsApp",
    },
    "autoescuela": {
        "weight": 6,
        "osm": ["amenity=driving_school", "office=driving_school"],
        "label_pt": "escola de condução",
        "angulo": "bot de WhatsApp que informa precios, gestiona clases prácticas y recuerda exámenes (público joven que no llama, escribe)",
    },

    # --- TICKETS PEQUEÑOS (Mantenidos pero con menor prioridad) ---
    "restaurante": {
        "weight": 5,
        "osm": ["amenity=restaurant", "amenity=fast_food"],
        "label_pt": "restaurante",
        "angulo": "menú digital y automatización",
    },
    "clinica_medica": {
        "weight": 7,
        "osm": ["amenity=clinic", "amenity=doctors", "healthcare=clinic", "healthcare=centre"],
        "label_pt": "clinica",
        "angulo": "sistemas de gestión y reservas automáticas",
    },
    "barberia_peluqueria": {
        "weight": 4,
        "osm": ["shop=hairdresser", "shop=barber"],
        "label_pt": "barbearia/cabeleireiro",
        "angulo": "web sencilla y marcações",
    },
    "estetica_belleza": {
        "weight": 4,
        "osm": ["shop=beauty", "shop=cosmetics", "leisure=spa"],
        "label_pt": "estetica/beleza",
        "angulo": "marcações online e galeria",
    },
    "tatuaje": {
        "weight": 4,
        "osm": ["shop=tattoo"],
        "label_pt": "estudio de tatuagem",
        "angulo": "portfólio online",
    },
}

# ---------------------------------------------------------------------------
# Endpoints publicos y gratuitos (no requieren cuenta).
# ---------------------------------------------------------------------------
NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URLS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
]
# Identificate (buena practica con APIs publicas de OSM).
USER_AGENT = f"AstroNexo-LeadMotor/1.0 ({_creds.get('GMAIL_USER', 'contacto@ejemplo.com')})"
