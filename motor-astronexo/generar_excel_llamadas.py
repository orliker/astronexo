# -*- coding: utf-8 -*-
"""
Genera UN solo Excel (.xlsx) con TODO para el dia de llamadas:
  - Hoja "Llamadas": los 30 leads + columnas para anotar el resultado.
  - Hoja "Guion": que decir, 3 aperturas, frases de oro, objeciones.
Reusa LISTA_LLAMADAS_HOY.csv (si no existe, lo genera antes).
"""
import csv
import subprocess
import sys
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

AQUI = Path(__file__).parent
CSV = AQUI / "LISTA_LLAMADAS_HOY.csv"
SALIDA = AQUI / "LLAMADAS_HOY.xlsx"

# Estilos
AZUL = PatternFill("solid", fgColor="1F4E78")
GRIS = PatternFill("solid", fgColor="D9E1F2")
VERDE = PatternFill("solid", fgColor="C6EFCE")
BLANCO_BOLD = Font(bold=True, color="FFFFFF")
BOLD = Font(bold=True)
WRAP = Alignment(wrap_text=True, vertical="top")
CENTER = Alignment(horizontal="center", vertical="center")
BORDE = Border(*[Side(style="thin", color="BFBFBF")] * 4)


def cargar_filas():
    if not CSV.exists():
        subprocess.run([sys.executable, str(AQUI / "generar_lista_llamadas.py")], check=False)
    with open(CSV, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def hoja_llamadas(wb, filas):
    ws = wb.active
    ws.title = "Llamadas"
    cols = ["Orden", "Hora sugerida", "Empresa", "WhatsApp", "Ciudad", "Idioma",
            "Tipo de negocio", "Ticket estimado", "Estado web", "Que ofrecer",
            "Gancho (su problema)", "Score", "Resultado", "Notas"]
    ws.append(cols)
    for c in range(1, len(cols) + 1):
        cell = ws.cell(1, c)
        cell.fill = AZUL
        cell.font = BLANCO_BOLD
        cell.alignment = CENTER
        cell.border = BORDE
    for fila in filas:
        ws.append([
            fila.get("Orden", ""), fila.get("Hora sugerida", ""), fila.get("Empresa", ""),
            fila.get("WhatsApp", ""), fila.get("Ciudad", ""), fila.get("Idioma", ""),
            fila.get("Tipo de negocio", ""), fila.get("Ticket estimado", ""),
            fila.get("Estado web", ""), fila.get("Que ofrecer", ""),
            fila.get("Gancho (su problema)", ""), fila.get("Score", ""),
            "", "",  # Resultado y Notas para que escribas tu
        ])
    anchos = [7, 13, 30, 16, 14, 11, 20, 16, 12, 24, 42, 7, 18, 28]
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
        for cell in row:
            cell.border = BORDE
            cell.alignment = WRAP
        # Resaltar la columna Resultado para que sea facil de rellenar
        row[12].fill = VERDE
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def _bloque(ws, titulo, lineas, fila):
    ws.cell(fila, 1, titulo).font = Font(bold=True, size=12, color="1F4E78")
    fila += 1
    for ln in lineas:
        ws.cell(fila, 1, ln).alignment = WRAP
        fila += 1
    return fila + 1  # linea en blanco


def hoja_guion(wb):
    ws = wb.create_sheet("Guion - Que decir")
    ws.column_dimensions["A"].width = 120
    f = 1
    f = _bloque(ws, "ANTES DE MARCAR (10s)", [
        "1. Mira en la hoja Llamadas: empresa, tipo, estado de su web y el gancho.",
        "2. Abre su web/Instagram 5 segundos (suelta un detalle real = confianza al instante).",
        "3. Sonrie antes de hablar (se nota en la voz). Eres un profesional que AYUDA, no un teleoperador.",
        "LLAMA POR WHATSAPP (icono telefono dentro del chat) para no pagar roaming a Espana.",
    ], f)
    f = _bloque(ws, "PSICOLOGIA (por que funciona)", [
        "- Reciprocidad: da valor primero (una observacion util gratis) y querran devolverte atencion.",
        "- No vender en los primeros 30s: si no hueles a venta, el dueno baja la guardia.",
        "- Pregunta > afirmacion: que hablen de SU negocio; tu eres asesor, no pedigueno.",
        "- Autoridad tranquila: tono pausado, sin disculparte por llamar, sin hablar rapido.",
        "- EL PRECIO NUNCA en la primera llamada. Objetivo = un micro-si ('mandame eso').",
    ], f)
    f = _bloque(ws, "ESTRUCTURA (4 momentos)", [
        "1. Apertura honesta (10s): quien eres y por que llamas. Pide 30 segundos.",
        "2. Valor primero (20s): suelta la observacion real sobre SU negocio (el gancho).",
        "3. Pregunta abierta: como captan clientes / como llevan su presencia online hoy.",
        "4. Micro-cierre: propon el siguiente paso pequeno (demo gratis / mandar idea). Sin precio.",
    ], f)
    f = _bloque(ws, "APERTURA A - 'El que noto algo' (web caida/mejorable o sin web)", [
        "'Hola, hablo con alguien de [EMPRESA]? Te llamo de forma espontanea, soy Alex, tengo un pequeno",
        "estudio de desarrollo en Portugal. Estaba viendo lo que haceis y me fije en un detalle de vuestra",
        "presencia online que igual os esta costando clientes sin daros cuenta. Tienes 30 segundos?'",
        "-> Cuando dicen si: 'Vi que [DETALLE: vuestra web no carga en movil / no aparecen en Google / no",
        "tienen web]. Hoy mucha gente que os buscaria, no os encuentra. Como captais clientes nuevos ahora?'",
    ], f)
    f = _bloque(ws, "APERTURA B - 'El socio tecnico' (agencias, software, startups, consultoras)", [
        "'Hola, que tal? Soy Alex, de AstroNexo, un estudio de desarrollo. Te llamo directo: trabajo con",
        "empresas como la vuestra echando una mano con desarrollo y automatizaciones cuando van saturados o",
        "necesitan sacar algo rapido. No se si es vuestro caso ahora - como llevais la parte tecnica?'",
    ], f)
    f = _bloque(ws, "APERTURA C - 'El curioso genuino' (clinicas, estudios, restaurantes con dueno)", [
        "'Hola, buenas, hablo con el responsable de [EMPRESA]? No te robo tiempo, soy Alex, ayudo a negocios",
        "a tener una presencia online que de verdad les traiga clientes. Me cruce con el vuestro y me gusto.",
        "Os llegan clientes por internet o es mas boca a boca?'",
    ], f)
    f = _bloque(ws, "FRASES DE ORO", [
        "Bajar guardia: 'No te llamo para venderte hoy, te llamo porque vi algo que igual os sirve.'",
        "Crear valor: 'Te preparo una demo/idea sin coste y sin compromiso, y si no encaja, no pasa nada.'",
        "Micro-si: 'Te parece si te lo preparo y te lo mando por aqui mismo, por WhatsApp?'",
        "Si preguntan precio: 'Depende de lo que necesiteis; prefiero ensenarte algo concreto primero.'",
    ], f)
    f = _bloque(ws, "OBJECIONES", [
        "'Ya tengo web' -> 'Perfecto, justo por eso: que esa web os TRAIGA clientes, no solo que exista. Os los trae?'",
        "'No tengo tiempo' -> 'Te entiendo, por eso son 30 segundos. Si no encaja, colgamos.'",
        "'Mandame info por email' -> 'El email se pierde. Te mando una idea concreta por WhatsApp y la ves cuando puedas?'",
        "'Cuanto cuesta?' -> nunca des cifra en frio (usa la frase de oro de precio).",
        "'No me interesa' -> 'Sin problema, gracias por atenderme. Que vaya muy bien.' (cuelga con clase)",
    ], f)
    f = _bloque(ws, "MENTAL (no quemarse)", [
        "- De 30, lo normal es que 20-25 digan no o no contesten. Es el juego, no es personal.",
        "- Con 2-4 'mandame eso', el dia fue un exito. Anota esos en la columna Resultado.",
        "- Descansa cada 10 llamadas. La voz cansada vende menos.",
        "- El bot trae el lead; el cierre lo haces tu. Ve con calma y confianza.",
    ], f)
    ws.cell(f, 1, "Nota honesta: el numero es el de la empresa (en pymes PT/ES suele llegar al dueno, "
                  "a veces a recepcion). La pregunta 'hablo con el responsable?' te ayuda a saltar eso.").alignment = WRAP


def main():
    filas = cargar_filas()
    wb = Workbook()
    hoja_llamadas(wb, filas)
    hoja_guion(wb)
    wb.save(SALIDA)
    print(f"Excel generado: {SALIDA}")
    print(f"  Hoja 1 'Llamadas': {len(filas)} empresas + columnas Resultado/Notas")
    print(f"  Hoja 2 'Guion - Que decir': aperturas, psicologia, objeciones")


if __name__ == "__main__":
    main()
