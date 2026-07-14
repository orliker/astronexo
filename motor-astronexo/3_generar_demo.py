# -*- coding: utf-8 -*-
"""
PASO 3 - GENERADOR DE DEMO PERSONALIZADA.
Cuando un lead responde "sim, mostre-me", generas en segundos una demo de su
negocio (nombre, nicho, telefono, ciudad) lista para enviar y cerrar la venta.

Uso:
    python 3_generar_demo.py "Dom Tonho"        # busca por nombre en leads.json
    python 3_generar_demo.py                    # lista los mejores leads para elegir

Salida: demos/<negocio>.html  (abrir con doble clic; subir a Netlify Drop para link)
"""
import json
import sys
import re
import urllib.parse
from pathlib import Path

AQUI = Path(__file__).parent
LEADS = AQUI / "leads.json"
PLANTILLA = AQUI / "plantilla_demo.html"
DEMOS = AQUI / "demos"

# Iconos tipograficos (no emojis) que se ven como iconos de UI en el gradiente.
CONTENIDO = {
    "restaurante": {
        "brand": "#b3261e", "brand2": "#e8743b",
        "eyebrow": "Cozinha local · {ciudad}",
        "h1": "{n}", "sub": "Sabor de sempre, agora também online. Veja o menu e reserve a sua mesa em segundos.",
        "lead_s": "Tudo o que precisa para atrair mais clientes e encher a casa.",
        "serv": [("✦", "Menu digital com QR", "Os clientes veem o menu no telemóvel, sem apps nem papel."),
                 ("✆", "Reservas por WhatsApp", "Recebe reservas e pedidos diretamente, sem comissões."),
                 ("★", "Mais visibilidade", "Apareça quando procuram onde comer perto de si.")],
        "porque_t": "Porquê ter um site próprio", "porque_p": "Hoje, antes de escolher onde comer, as pessoas pesquisam online. Um site simples e rápido transmite confiança e traz clientes novos.",
        "checks": ["Menu sempre atualizado", "Reservas diretas sem intermediários", "Fotos dos vossos pratos", "Localização e horário num clique"],
        "rev": [("Comida excelente e agora reservo pelo WhatsApp num segundo.", "Ana M."),
                ("O menu no telemóvel é super prático. Recomendo.", "João P."),
                ("Atendimento de cinco estrelas, voltarei de certeza.", "Sofia R.")],
    },
    "barberia_peluqueria": {
        "brand": "#111827", "brand2": "#3f4859",
        "eyebrow": "Barbearia · {ciudad}",
        "h1": "{n}", "sub": "Marque o seu corte em segundos. Estilo, rigor e atendimento de confiança.",
        "lead_s": "Marcações simples e uma imagem à altura do vosso trabalho.",
        "serv": [("◷", "Marcações por WhatsApp", "O cliente escolhe e confirma sem ligações nem esperas."),
                 ("✦", "Galeria de cortes", "Mostre os vossos melhores trabalhos e estilos."),
                 ("★", "Fidelização", "Lembretes e promoções para clientes voltarem.")],
        "porque_t": "Porquê uma página própria", "porque_p": "Uma barbearia com presença online enche a agenda. Os clientes marcam sozinhos e veem o vosso estilo antes de chegar.",
        "checks": ["Agenda sempre cheia", "Menos chamadas a interromper o trabalho", "Galeria dos vossos cortes", "Marcações 24 horas por dia"],
        "rev": [("Marco sempre pelo site, super rápido e nunca falho hora.", "Miguel A."),
                ("O melhor corte da zona, sem dúvida.", "Rui F."),
                ("Profissionais e pontuais. Cinco estrelas.", "Tiago L.")],
    },
    "estetica_belleza": {
        "brand": "#be3f7a", "brand2": "#f06595",
        "eyebrow": "Estética & Beleza · {ciudad}",
        "h1": "{n}", "sub": "Cuide de si com quem percebe do assunto. Marque o seu momento em segundos.",
        "lead_s": "Uma presença online tão cuidada como os vossos tratamentos.",
        "serv": [("◷", "Marcações online", "As clientes marcam o tratamento quando lhes der jeito."),
                 ("✦", "Galeria de resultados", "Mostre antes e depois e ganhe confiança."),
                 ("★", "Mais clientes novas", "Apareça nas pesquisas da vossa zona.")],
        "porque_t": "Porquê ter um site", "porque_p": "A beleza entra pelos olhos. Uma página elegante transmite profissionalismo e enche a agenda de clientes novas.",
        "checks": ["Marcações sem telefonemas", "Galeria de trabalhos reais", "Lista de serviços e preços", "Imagem profissional e cuidada"],
        "rev": [("O espaço é lindo e o resultado ainda melhor. Adoro.", "Marta S."),
                ("Marcar online é tão prático. Recomendo a todas.", "Inês C."),
                ("Profissionais atenciosas e cuidadas ao detalhe.", "Beatriz N.")],
    },
    "tatuaje": {
        "brand": "#0f172a", "brand2": "#3b3f5c",
        "eyebrow": "Tattoo Studio · {ciudad}",
        "h1": "{n}", "sub": "A vossa arte na pele. Veja o portfólio e marque a sua sessão.",
        "lead_s": "Um portfólio à altura do vosso trabalho e marcações sem complicações.",
        "serv": [("✦", "Portfólio online", "Mostre os vossos trabalhos e estilos a quem procura."),
                 ("✆", "Marcações por WhatsApp", "Falem sobre a ideia e marquem a sessão diretamente."),
                 ("★", "Mais visibilidade", "Apareça quando procuram tatuador na zona.")],
        "porque_t": "Porquê um site próprio", "porque_p": "O portfólio é o que vende. Uma página dedicada mostra a vossa arte e atrai clientes que valorizam qualidade.",
        "checks": ["Portfólio sempre atualizado", "Marcações organizadas", "Estilos e especialidades", "Contacto direto e rápido"],
        "rev": [("Trabalho impecável, exatamente o que imaginei.", "Diogo R."),
                ("Profissionalismo e higiene de topo. Recomendo.", "Carla M."),
                ("O portfólio convenceu-me logo. Voltarei.", "André S.")],
    },
    "clinica_dental": {
        "brand": "#0e7490", "brand2": "#22b8b0",
        "eyebrow": "Clínica Dentária · {ciudad}",
        "h1": "{n}", "sub": "O seu sorriso em boas mãos. Marque a sua consulta de forma simples e rápida.",
        "lead_s": "Uma imagem que transmite confiança e facilita as marcações.",
        "serv": [("◷", "Marcação de consultas", "Os pacientes marcam online, sem esperas ao telefone."),
                 ("✦", "Informação clara", "Serviços, equipa e instalações num só lugar."),
                 ("★", "Confiança", "Uma imagem profissional que tranquiliza o paciente.")],
        "porque_t": "Porquê uma página profissional", "porque_p": "Na saúde, a confiança decide. Um site cuidado mostra profissionalismo e converte visitas em consultas marcadas.",
        "checks": ["Marcações simples e diretas", "Apresentação da equipa", "Lista clara de serviços", "Localização e contactos"],
        "rev": [("Equipa atenciosa e muito profissional. Recomendo.", "Helena V."),
                ("Marquei online em segundos, super prático.", "Pedro G."),
                ("Senti-me em boas mãos do início ao fim.", "Luísa F.")],
    },
    "clinica_medica": {
        "brand": "#1d6fb8", "brand2": "#2bb0a8",
        "eyebrow": "Clínica · {ciudad}",
        "h1": "{n}", "sub": "Cuidamos de si. Marque a sua consulta de forma simples e rápida.",
        "lead_s": "Informação clara dos serviços e marcações sem complicações.",
        "serv": [("◷", "Marcação de consultas", "Marque online a qualquer hora, sem esperas."),
                 ("✦", "Serviços e especialidades", "Tudo o que oferecem, explicado com clareza."),
                 ("★", "Confiança", "Imagem profissional que transmite segurança.")],
        "porque_t": "Porquê uma página profissional", "porque_p": "Os pacientes procuram informação e confiança online. Um site claro facilita marcações e melhora a vossa imagem.",
        "checks": ["Marcações online", "Serviços bem explicados", "Equipa e instalações", "Contacto e localização"],
        "rev": [("Atendimento humano e profissional. Recomendo.", "Rita A."),
                ("Marcar consulta nunca foi tão fácil.", "Nuno C."),
                ("Equipa competente e instalações excelentes.", "Sara M.")],
    },
    "fisio_estetica_avanzada": {
        "brand": "#0e7490", "brand2": "#34b27b",
        "eyebrow": "Fisioterapia · {ciudad}",
        "h1": "{n}", "sub": "Recupere e sinta-se melhor. Marque a sua sessão em segundos.",
        "lead_s": "Marcações simples e provas de resultados que dão confiança.",
        "serv": [("◷", "Marcações online", "Os clientes marcam a sessão quando precisam."),
                 ("✦", "Resultados reais", "Mostre testemunhos e casos de recuperação."),
                 ("★", "Mais clientes", "Apareça nas pesquisas da vossa área.")],
        "porque_t": "Porquê ter um site", "porque_p": "Quem procura tratamento quer confiança e disponibilidade. Uma página clara transmite ambas e enche a agenda.",
        "checks": ["Marcações diretas", "Serviços explicados", "Testemunhos reais", "Contacto rápido por WhatsApp"],
        "rev": [("Recuperei muito mais rápido do que esperava.", "Carlos M."),
                ("Profissionais excelentes e muito atenciosos.", "Teresa L."),
                ("Marcar é facílimo. Recomendo totalmente.", "Bruno S.")],
    },
    "gimnasio_academia": {
        "brand": "#ea580c", "brand2": "#f59e0b",
        "eyebrow": "Ginásio & Treino · {ciudad}",
        "h1": "{n}", "sub": "Comece hoje. Veja as aulas, os horários e fale connosco em segundos.",
        "lead_s": "Capte mais sócios e mostre tudo o que o ginásio oferece.",
        "serv": [("✦", "Horários e aulas", "Os interessados veem o plano de aulas num instante."),
                 ("✆", "Inscrições por WhatsApp", "Convertem visitas em inscrições diretas."),
                 ("★", "Motivação visual", "Fotos e resultados que inspiram a treinar.")],
        "porque_t": "Porquê uma página própria", "porque_p": "Quem quer treinar pesquisa online primeiro. Uma página com horários e provas converte curiosos em sócios.",
        "checks": ["Horário de aulas atualizado", "Inscrições simples", "Galeria do espaço", "Contacto imediato"],
        "rev": [("Ambiente top e treinos que resultam mesmo.", "Hugo P."),
                ("Inscrevi-me pelo WhatsApp em dois minutos.", "Marta D."),
                ("Os melhores treinadores da zona. Recomendo.", "Filipe R.")],
    },
    "inmobiliaria": {
        "brand": "#1e3a8a", "brand2": "#3b82f6",
        "eyebrow": "Imobiliária · {ciudad}",
        "h1": "{n}", "sub": "Encontre o seu próximo imóvel. Veja as oportunidades e fale connosco.",
        "lead_s": "Mostre imóveis e capte contactos qualificados sem esforço.",
        "serv": [("✦", "Listagem de imóveis", "Apresente imóveis com fotos e detalhes claros."),
                 ("✆", "Contacto rápido", "Os interessados falam consigo num clique."),
                 ("★", "Imagem de confiança", "Profissionalismo que ajuda a fechar negócios.")],
        "porque_t": "Porquê um site moderno", "porque_p": "O imobiliário começa online. Uma página moderna com imóveis e contacto direto gera leads e fecha negócios mais depressa.",
        "checks": ["Imóveis com fotos e detalhes", "Pedidos de visita diretos", "Imagem profissional", "Contacto imediato"],
        "rev": [("Encontrei casa em duas semanas. Excelente acompanhamento.", "Cristina V."),
                ("Profissionais sérios e sempre disponíveis.", "Ricardo M."),
                ("Processo simples e transparente do início ao fim.", "Joana P.")],
    },
    "autoescuela_academia": {
        "brand": "#1d4ed8", "brand2": "#3b82f6",
        "eyebrow": "Escola & Formação · {ciudad}",
        "h1": "{n}", "sub": "Dê o próximo passo. Veja os cursos e inscreva-se em segundos.",
        "lead_s": "Mais inscrições e informação clara de todos os cursos.",
        "serv": [("✦", "Cursos e horários", "Os interessados veem tudo de forma clara."),
                 ("✆", "Inscrições por WhatsApp", "Convertem dúvidas em inscrições rápidas."),
                 ("★", "Credibilidade", "Imagem profissional que gera confiança.")],
        "porque_t": "Porquê uma página própria", "porque_p": "Quem procura formação compara online. Uma página clara com cursos e inscrição direta capta mais alunos.",
        "checks": ["Cursos bem explicados", "Inscrições simples", "Horários atualizados", "Contacto direto"],
        "rev": [("Inscrevi-me online em minutos. Muito prático.", "Daniel S."),
                ("Excelente acompanhamento e professores top.", "Mariana L."),
                ("Recomendo a quem quer aprender a sério.", "Vasco R.")],
    },
    "veterinaria": {
        "brand": "#0e7490", "brand2": "#2bb0a8",
        "eyebrow": "Clínica Veterinária · {ciudad}",
        "h1": "{n}", "sub": "Cuidamos de quem mais ama. Marque a consulta do seu animal em segundos.",
        "lead_s": "Marcações simples e informação clara para tranquilizar donos.",
        "serv": [("◷", "Marcação de consultas", "Marque online a qualquer hora."),
                 ("✦", "Serviços claros", "Tudo o que oferecem num só lugar."),
                 ("★", "Confiança", "Imagem que transmite cuidado e profissionalismo.")],
        "porque_t": "Porquê ter um site", "porque_p": "Os donos procuram confiança para os seus animais. Uma página cuidada facilita marcações e melhora a imagem.",
        "checks": ["Marcações online", "Serviços e urgências", "Equipa e instalações", "Contacto rápido"],
        "rev": [("Trataram o meu cão com imenso carinho.", "Patrícia M."),
                ("Marcar consulta é super fácil. Recomendo.", "Tomás F."),
                ("Profissionais atenciosos e competentes.", "Cláudia R.")],
    },
    "taller_lavado_coches": {
        "brand": "#334155", "brand2": "#0ea5e9",
        "eyebrow": "Auto · {ciudad}",
        "h1": "{n}", "sub": "O seu carro em boas mãos. Peça orçamento e marque em segundos.",
        "lead_s": "Pedidos de orçamento diretos e mais clientes na oficina.",
        "serv": [("✆", "Orçamento por WhatsApp", "Os clientes pedem orçamento sem se deslocar."),
                 ("✦", "Serviços claros", "Tudo o que fazem, explicado com clareza."),
                 ("★", "Mais visibilidade", "Apareça quando procuram oficina na zona.")],
        "porque_t": "Porquê uma página própria", "porque_p": "Quem precisa de oficina pesquisa perto de si. Uma página com serviços e orçamento rápido traz mais trabalho.",
        "checks": ["Pedidos de orçamento diretos", "Lista de serviços", "Localização e horário", "Contacto imediato"],
        "rev": [("Serviço rápido e honesto. Recomendo.", "Sérgio M."),
                ("Pedi orçamento pelo WhatsApp e resolveram tudo.", "Paulo R."),
                ("Profissionais de confiança. Cinco estrelas.", "Nelson F.")],
    },
    "panaderia_floristeria": {
        "brand": "#b45309", "brand2": "#f59e0b",
        "eyebrow": "Loja local · {ciudad}",
        "h1": "{n}", "sub": "O melhor da casa, agora também online. Veja e encomende em segundos.",
        "lead_s": "Um catálogo bonito e encomendas simples por WhatsApp.",
        "serv": [("✦", "Catálogo digital", "Mostre os vossos produtos com fotos apetecíveis."),
                 ("✆", "Encomendas por WhatsApp", "Recebem pedidos diretos, sem complicações."),
                 ("★", "Mais clientes", "Apareça nas pesquisas da vossa zona.")],
        "porque_t": "Porquê ter um site", "porque_p": "Um catálogo online mostra o que têm de melhor e facilita encomendas. Mais visibilidade, mais vendas.",
        "checks": ["Catálogo sempre atualizado", "Encomendas diretas", "Fotos dos produtos", "Localização e horário"],
        "rev": [("Produtos frescos e atendimento simpático.", "Fernanda L."),
                ("Encomendar pelo WhatsApp é tão cómodo.", "Alberto S."),
                ("Os melhores da zona, sem dúvida.", "Rosa M.")],
    },
}

DEFAULT = CONTENIDO["restaurante"]


def slug(s):
    s = re.sub(r"[^\w\s-]", "", s.lower())
    return re.sub(r"[\s_-]+", "-", s).strip("-")[:50] or "demo"


def wa_link(tel, nombre):
    msg = f"Olá! Vi o site do {nombre} e queria mais informação."
    return f"https://wa.me/{tel}?text=" + urllib.parse.quote(msg)


def generar(lead):
    nicho = lead.get("nicho", "restaurante")
    c = CONTENIDO.get(nicho, DEFAULT)
    nombre = lead["nombre"]
    ciudad = lead.get("ciudad", "Porto")
    tel = lead.get("telefono", "")
    tel_vis = lead.get("telefono_visible") or (("+" + tel) if tel else "Consultar por WhatsApp")
    direccion = lead.get("direccion") or ciudad
    horario = lead.get("horario") or "Consultar por WhatsApp"
    wa = wa_link(tel, nombre) if tel else "#"

    rep = {
        "NOMBRE": nombre, "CIUDAD": ciudad, "TAGLINE": c["sub"][:60],
        "BRAND": c["brand"], "BRAND2": c["brand2"],
        "EYEBROW": c["eyebrow"].format(ciudad=ciudad),
        "H1": c["h1"].format(n=nombre), "SUBTITULO": c["sub"],
        "LEAD_SERVICIOS": c["lead_s"],
        "IC1": c["serv"][0][0], "S1T": c["serv"][0][1], "S1D": c["serv"][0][2],
        "IC2": c["serv"][1][0], "S2T": c["serv"][1][1], "S2D": c["serv"][1][2],
        "IC3": c["serv"][2][0], "S3T": c["serv"][2][1], "S3D": c["serv"][2][2],
        "PORQUE_T": c["porque_t"], "PORQUE_P": c["porque_p"],
        "CHK1": c["checks"][0], "CHK2": c["checks"][1], "CHK3": c["checks"][2], "CHK4": c["checks"][3],
        "REV1": c["rev"][0][0], "REV1N": c["rev"][0][1],
        "REV2": c["rev"][1][0], "REV2N": c["rev"][1][1],
        "REV3": c["rev"][2][0], "REV3N": c["rev"][2][1],
        "DIRECCION": direccion, "TEL_VISIBLE": tel_vis, "HORARIO": horario, "WA": wa,
    }
    html = PLANTILLA.read_text(encoding="utf-8")
    for k, v in rep.items():
        html = html.replace("{{" + k + "}}", str(v))
    DEMOS.mkdir(exist_ok=True)
    out = DEMOS / f"{slug(nombre)}.html"
    out.write_text(html, encoding="utf-8")
    return out


def main():
    if not LEADS.exists():
        print("Falta leads.json. Ejecuta antes los pasos 1 y 2.")
        return
    data = json.loads(LEADS.read_text(encoding="utf-8"))
    if len(sys.argv) < 2:
        print("Uso: python 3_generar_demo.py \"Nombre del negocio\"\n")
        print("Algunos leads disponibles (los mejores):")
        for l in data[:15]:
            print(f"  - {l['nombre']}  ({l['nicho']}, score {l['score']})")
        return
    q = " ".join(sys.argv[1:]).lower()
    match = [l for l in data if q in l["nombre"].lower()]
    if not match:
        print(f"No encontre ningun negocio con '{q}'. Prueba parte del nombre exacto.")
        return
    for l in match[:5]:
        out = generar(l)
        print(f"Demo creada: {out}")
    print("\nAbre el archivo con doble clic. Para link publico: arrastra a https://app.netlify.com/drop")


if __name__ == "__main__":
    main()
