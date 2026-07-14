# -*- coding: utf-8 -*-
"""
SIMULADOR HONESTO del Motor AstroNexo.

QUE ES (y que NO es):
  - NO te "garantiza" 3.000 EUR/mes. Eso es imposible: nadie puede prometer
    ventas, porque dependen de tu oferta, tu cierre, el mercado y la suerte.
  - SI te dice, con matematica real, QUE CONDICIONES harian falta para llegar
    a 3.000 EUR/mes (cuantos leads/dia, que % de respuesta, que % de interes,
    que % de cierre) y si eso es realista con 70 o 140 comunicaciones/dia.

Dos modos:
  1) CALCULADORA INVERSA: del objetivo (3.000 EUR/mes) hacia atras -> cuantos
     interesados, respuestas y leads necesitas. Tres escenarios.
  2) A/B DE COPY: compara variantes de mensaje con un modelo de respuesta
     parametrizable y las rankea por "win-rate" relativo. El ganador REAL solo
     lo dicen tus envios reales; esto es solo para elegir punto de partida.

Salida: consola + simulacion_resultado.md
Uso:    python simulador.py
"""
import random
import statistics
from pathlib import Path

import config
import ofertas

AQUI = Path(__file__).parent
SALIDA = AQUI / "simulacion_resultado.md"

OBJETIVO_EUR_MES = 3000
DIAS_HABILES_MES = 22


# ===========================================================================
# Ticket medio real (de tu catalogo de ofertas)
# ===========================================================================
def ticket_medio():
    precios = [o["precio_num"] for o in ofertas.OFERTAS.values() if o.get("precio_num")]
    return statistics.mean(precios), min(precios), max(precios)


# ===========================================================================
# 1) CALCULADORA INVERSA
# ===========================================================================
# Embudo:  enviados -> responden (reply) -> interesados -> cierran (venta)
# Rangos de mercado para cold outreach B2B/B2C local (SON SUPUESTOS, no garantias).
ESCENARIOS = {
    "pesimista":  {"reply": 0.04, "interes": 0.20, "cierre": 0.15},
    "realista":   {"reply": 0.08, "interes": 0.30, "cierre": 0.25},
    "optimista":  {"reply": 0.14, "interes": 0.40, "cierre": 0.35},
}


def calculadora_inversa(ticket, lineas):
    out = []
    out.append("## 1) CALCULADORA INVERSA  (objetivo: %d EUR/mes)\n" % OBJETIVO_EUR_MES)
    out.append(f"Ticket medio de tu catalogo: **{ticket:.0f} EUR** "
               f"(rango {min(o['precio_num'] for o in ofertas.OFERTAS.values())}"
               f"-{max(o['precio_num'] for o in ofertas.OFERTAS.values())} EUR).\n")
    ventas_necesarias = OBJETIVO_EUR_MES / ticket
    out.append(f"Para {OBJETIVO_EUR_MES} EUR/mes necesitas **{ventas_necesarias:.1f} ventas/mes** "
               f"(~{ventas_necesarias / 4:.1f}/semana).\n")
    out.append("")

    for nombre, p in ESCENARIOS.items():
        conv_total = p["reply"] * p["interes"] * p["cierre"]
        envios_mes = ventas_necesarias / conv_total
        envios_dia = envios_mes / DIAS_HABILES_MES
        interesados_mes = envios_mes * p["reply"] * p["interes"]
        out.append(f"### Escenario {nombre.upper()}")
        out.append(f"- Supuestos: responden {p['reply']*100:.0f}%, "
                   f"de esos se interesan {p['interes']*100:.0f}%, "
                   f"de esos cierras {p['cierre']*100:.0f}%.")
        out.append(f"- Conversion total envio->venta: **{conv_total*100:.2f}%**")
        out.append(f"- Necesitas ~**{envios_dia:.0f} envios/dia** "
                   f"({envios_mes:.0f}/mes) para {ventas_necesarias:.0f} ventas.")
        out.append(f"- Eso te daria ~**{interesados_mes:.0f} clientes interesados/mes** "
                   f"llegando a tu bandeja (tu solo cierras).")
        veredicto = _veredicto(envios_dia, lineas)
        out.append(f"- Con tu capacidad de {lineas} envios/dia: {veredicto}\n")
    out.append("> NOTA: los % son supuestos de mercado, NO promesas. Tus envios "
               "reales ajustaran estos numeros. El motor maximiza el VOLUMEN y la "
               "CALIDAD del lead; el cierre depende de ti.\n")
    return "\n".join(out)


def _veredicto(envios_dia, capacidad):
    if envios_dia <= capacidad * 0.7:
        return f"**ALCANZABLE con holgura** (necesitas {envios_dia:.0f}, tienes {capacidad})."
    if envios_dia <= capacidad:
        return f"**ALCANZABLE, justo** (necesitas {envios_dia:.0f}, tienes {capacidad})."
    if envios_dia <= capacidad * 1.6:
        return (f"**Necesitas subir volumen o cierre** (pide {envios_dia:.0f}, tienes {capacidad}). "
                f"Sube a 140/dia o mejora el % de cierre.")
    return (f"**Dificil solo con volumen** (pide {envios_dia:.0f} vs {capacidad}). "
            f"Hay que mejorar oferta/cierre, no solo enviar mas.")


# ===========================================================================
# 2) A/B DE VARIANTES DE COPY
# ===========================================================================
# Cada variante tiene "factores" que el modelo traduce en probabilidad de
# respuesta. Estos factores reflejan buenas practicas de cold outreach
# (personalizacion real, brevedad, CTA-pregunta de bajo compromiso, sin precio,
# prueba social). NO son datos reales: son un modelo para comparar estructuras.
VARIANTES = {
    "A_observacion_+_pregunta": {
        "desc": "Observacion real de su web + pregunta suave (la actual del motor).",
        "personalizacion": 0.9, "brevedad": 0.8, "cta_pregunta": 1.0,
        "sin_precio": 1.0, "prueba_social": 0.3,
    },
    "B_valor_directo": {
        "desc": "Va al grano con el beneficio concreto + demo gratis.",
        "personalizacion": 0.6, "brevedad": 0.9, "cta_pregunta": 0.7,
        "sin_precio": 1.0, "prueba_social": 0.4,
    },
    "C_prueba_social": {
        "desc": "Menciona casos/resultados con negocios similares + pregunta.",
        "personalizacion": 0.7, "brevedad": 0.6, "cta_pregunta": 0.9,
        "sin_precio": 1.0, "prueba_social": 1.0,
    },
    "D_curiosidad_corta": {
        "desc": "Mensaje muy corto que genera curiosidad, casi sin pitch.",
        "personalizacion": 0.8, "brevedad": 1.0, "cta_pregunta": 0.8,
        "sin_precio": 1.0, "prueba_social": 0.2,
    },
}

# Peso de cada factor en la probabilidad de respuesta (suman ~1). Basado en
# heuristicas de outreach; ajustables.
PESOS = {"personalizacion": 0.32, "brevedad": 0.18, "cta_pregunta": 0.22,
         "sin_precio": 0.10, "prueba_social": 0.18}

# Reply-rate base de referencia (escenario realista) sobre el que modula la variante.
REPLY_BASE = 0.08


def _reply_rate_variante(v):
    score = sum(v[f] * w for f, w in PESOS.items())  # 0..1
    # La variante modula el reply base entre ~0.5x y ~1.6x segun su score.
    factor = 0.5 + 1.1 * score
    return REPLY_BASE * factor


def simular_ab(envios_por_variante=2000, semilla=42):
    random.seed(semilla)
    resultados = []
    for nombre, v in VARIANTES.items():
        rr = _reply_rate_variante(v)
        # Monte Carlo: simulamos los envios como Bernoulli con prob rr.
        respuestas = sum(1 for _ in range(envios_por_variante) if random.random() < rr)
        resultados.append({
            "variante": nombre, "desc": v["desc"],
            "reply_rate_modelo": rr,
            "respuestas_sim": respuestas,
            "reply_rate_sim": respuestas / envios_por_variante,
        })
    resultados.sort(key=lambda r: -r["reply_rate_sim"])
    return resultados


def render_ab(resultados, envios):
    out = ["## 2) A/B DE VARIANTES DE COPY\n",
           f"Simulacion Monte Carlo de {envios} envios por variante. "
           "Compara ESTRUCTURAS de mensaje (no es dato real).\n"]
    ganadora = resultados[0]
    out.append(f"**Ganadora del modelo: `{ganadora['variante']}`** "
               f"(reply-rate simulado {ganadora['reply_rate_sim']*100:.2f}%).\n")
    out.append("| # | Variante | Reply-rate sim | Respuestas | Descripcion |")
    out.append("|---|----------|----------------|------------|-------------|")
    for i, r in enumerate(resultados, 1):
        out.append(f"| {i} | `{r['variante']}` | {r['reply_rate_sim']*100:.2f}% | "
                   f"{r['respuestas_sim']} | {r['desc']} |")
    out.append("\n> El ganador REAL solo lo deciden tus envios reales. Usa esta "
               "variante como punto de partida y prueba 2 a la vez en la realidad.\n")
    return "\n".join(out)


# ===========================================================================
# MAIN
# ===========================================================================
def main():
    ticket, _, _ = ticket_medio()
    bloques = ["# Simulacion del Motor AstroNexo\n",
               "*Generado por simulador.py. Honesto: no garantiza ingresos; "
               "calcula condiciones necesarias y compara copys.*\n"]

    # Calculadora inversa para un dia tipico (70) y para el objetivo lleno (162).
    bloques.append(calculadora_inversa(ticket, lineas=70))
    bloques.append("\n---\n")
    bloques.append(f"### Y si llenas las 2 tandas ({config.OBJETIVO_DIARIO_TOTAL} envios/dia):\n")
    bloques.append(calculadora_inversa(ticket, lineas=config.OBJETIVO_DIARIO_TOTAL))
    bloques.append("\n---\n")

    # A/B
    envios_ab = 3000
    res = simular_ab(envios_por_variante=envios_ab)
    bloques.append(render_ab(res, envios_ab))

    texto = "\n".join(bloques)
    SALIDA.write_text(texto, encoding="utf-8")

    # Resumen por consola.
    print("=" * 60)
    print(" SIMULACION ASTRONEXO (honesta)")
    print("=" * 60)
    print(f"Ticket medio: {ticket:.0f} EUR | Objetivo: {OBJETIVO_EUR_MES} EUR/mes")
    ventas = OBJETIVO_EUR_MES / ticket
    print(f"Ventas necesarias: {ventas:.1f}/mes (~{ventas/4:.1f}/semana)\n")
    for nombre, p in ESCENARIOS.items():
        conv = p["reply"] * p["interes"] * p["cierre"]
        ed = (ventas / conv) / DIAS_HABILES_MES
        print(f"  {nombre:10s}: ~{ed:5.0f} envios/dia  ->  {_veredicto(ed, config.OBJETIVO_DIARIO_TOTAL)}")
    print()
    print("A/B copy (reply-rate simulado, mayor = mejor punto de partida):")
    for i, r in enumerate(res, 1):
        print(f"  {i}. {r['variante']:28s} {r['reply_rate_sim']*100:5.2f}%")
    print()
    print(f"Informe completo guardado en: {SALIDA.name}")
    print("\nRECORDATORIO: el motor te trae leads de calidad y clientes interesados")
    print("a la bandeja. El cierre de la venta depende de ti. Nadie puede")
    print("garantizar 3000 EUR/mes; esto te dice si el plan es realista.")


if __name__ == "__main__":
    main()
