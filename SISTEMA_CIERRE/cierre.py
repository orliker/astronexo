#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
SISTEMA DE CIERRE — AstroNexo
=============================
NO automatiza el envio. Hace lo contrario: te da, cada dia, la lista exacta
de a QUIEN escribir, QUE decir y POR QUE, y registra lo que pasa de verdad.

El motor frio ya hizo su trabajo (primer contacto). Esto es el trabajo humano
que convierte "contactado" en "cliente": el SEGUIMIENTO y el CIERRE.

Uso:
    python cierre.py            -> genera el tablero del dia (cierre.html)
    python cierre.py responder "Telepiscinas" "interesado"
    python cierre.py responder "CPB-Lab" "no"
    python cierre.py cobrado    "Telepiscinas" 290
    python cierre.py nota       "CPB-Lab" "pidio ver ejemplos"
"""
import json, sys, os, datetime, webbrowser

BASE = os.path.dirname(os.path.abspath(__file__))
ESTADO = os.path.join(BASE, "cierre_estado.json")
PIPELINE = os.path.join(os.path.dirname(BASE), "pipeline.json")
HTML = os.path.join(BASE, "cierre.html")

HOY = datetime.date.today().isoformat()

# --- Plan de toques: dia relativo desde el 1er contacto -> que toque toca ---
# Toque 2 a los 2-3 dias, toque 3 a los 5-6, toque 4 ("cierre suave") a los 9-10.
TOQUES = {
    2: "seguimiento_valor",   # recordatorio + valor, sin presionar
    3: "demo_o_prueba",       # ofrecer ver algo concreto (demo / mockup)
    4: "cierre_suave",        # ultima llamada honesta, sin spam
}

# -------------------- carga / guarda --------------------
def cargar_pipeline():
    with open(PIPELINE, encoding="utf-8") as f:
        return json.load(f)

def cargar_estado():
    if os.path.exists(ESTADO):
        with open(ESTADO, encoding="utf-8") as f:
            return json.load(f)
    return {}

def guardar_estado(e):
    with open(ESTADO, "w", encoding="utf-8") as f:
        json.dump(e, f, indent=2, ensure_ascii=False)

def fecha_primer_contacto(lead):
    for f, _ in lead.get("historial", []):
        return f
    return HOY

def dias_desde(fecha_iso):
    try:
        d = datetime.date.fromisoformat(fecha_iso)
        return (datetime.date.today() - d).days
    except Exception:
        return 0

# -------------------- guiones de seguimiento --------------------
def guion(nombre, idioma, gancho, toque):
    pt = idioma.lower().startswith("portug")
    n = nombre.split("|")[0].strip()
    if toque == "seguimiento_valor":
        if pt:
            return (f"Ola de novo 👋 Sei que andam ocupados, so queria deixar a "
                    f"porta aberta. Se quiserem, faco-vos um pequeno exemplo de "
                    f"como ficaria o site de {n} — sem compromisso. Querem que avance?")
        return (f"Buenas de nuevo 👋 Sé que vais liados, solo dejo la puerta "
                f"abierta. Si te apetece te monto un pequeño ejemplo de cómo "
                f"quedaría la web de {n}, sin compromiso. ¿Le echo un ojo?")
    if toque == "demo_o_prueba":
        if pt:
            return (f"Ja agora — preparei uma ideia visual rapida para {n}. "
                    f"Mando-vos o link para verem? Se nao gostarem, ficamos por aqui, "
                    f"sem problema.")
        return (f"Por cierto — te he preparado una idea visual rápida para {n}. "
                f"¿Te paso el link para que la veas? Si no te encaja, lo dejamos "
                f"sin problema.")
    if toque == "cierre_suave":
        if pt:
            return (f"Ultima coisa e nao incomodo mais 🙂 Se em algum momento "
                    f"quiserem dar uma volta ao site de {n}, falem comigo. "
                    f"Fico por aqui. Um abraco!")
        return (f"Última cosa y no insisto más 🙂 Si en algún momento queréis "
                f"darle una vuelta a la web de {n}, aquí me tenéis. "
                f"Un saludo y a seguir!")
    return ""

# -------------------- generar tablero --------------------
def generar():
    pipe = cargar_pipeline()
    estado = cargar_estado()
    leads = pipe["leads"]

    activos, ganados, perdidos = [], [], []

    for nombre, v in leads.items():
        if v.get("sin_whatsapp"):
            continue  # email aparte, no entra en cierre rapido
        st = estado.get(nombre, {})
        situacion = st.get("situacion", "frio")  # frio|interesado|negociando|ganado|perdido
        if situacion == "ganado":
            ganados.append((nombre, v, st)); continue
        if situacion == "perdido":
            perdidos.append((nombre, v, st)); continue

        d = dias_desde(fecha_primer_contacto(v))
        # que toque toca hoy
        toque_num = None
        for num in sorted(TOQUES):
            ya = st.get(f"toque_{num}")
            objetivo = {2: 2, 3: 5, 4: 9}[num]
            if not ya and d >= objetivo:
                toque_num = num
                break
        activos.append((nombre, v, st, d, toque_num))

    # prioridad: interesados/negociando primero, luego los que toca seguir hoy
    def prio(item):
        nombre, v, st, d, toque = item
        sit = st.get("situacion", "frio")
        rank = {"negociando": 0, "interesado": 1, "frio": 2}.get(sit, 3)
        toca_hoy = 0 if toque else 1
        return (rank, toca_hoy, -d)
    activos.sort(key=prio)

    html = render(activos, ganados, perdidos)
    with open(HTML, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Tablero generado: {HTML}")
    print(f"  Activos: {len(activos)} | Ganados: {len(ganados)} | Perdidos: {len(perdidos)}")
    accion_hoy = [a for a in activos if a[4] or a[2].get('situacion') in ('interesado','negociando')]
    print(f"  ACCIONES HOY: {len(accion_hoy)}")
    try:
        webbrowser.open("file://" + HTML.replace("\\", "/"))
    except Exception:
        pass

def render(activos, ganados, perdidos):
    total_cobrado = sum(g[2].get("importe", 0) for g in ganados)
    filas = []
    for nombre, v, st, d, toque in activos:
        sit = st.get("situacion", "frio")
        wa = "https://wa.me/" + v["telefono"].replace("+", "").replace(" ", "")
        badge = {"frio": "#64748b", "interesado": "#16a34a", "negociando": "#d97706"}.get(sit, "#64748b")
        if sit in ("interesado", "negociando"):
            accion = "📞 RESPONDER / CERRAR — habló contigo, no lo dejes enfriar"
            msg = st.get("ultima_nota", "Continúa la conversación donde la dejasteis.")
        elif toque:
            tnombre = TOQUES[toque]
            accion = f"✍️ TOQUE {toque} ({tnombre}) — lleva {d} días, toca seguir"
            msg = guion(nombre, v.get("idioma", "Espanol"), v.get("gancho", ""), tnombre)
        else:
            accion = f"⏳ Esperar — contactado hace {d} días, aún no toca"
            msg = "(sin acción hoy)"
        nota = st.get("ultima_nota", "")
        filas.append(f"""
        <div class="card" style="border-left:5px solid {badge}">
          <div class="top">
            <div>
              <span class="name">{nombre.split('|')[0].strip()}</span>
              <span class="meta">{v.get('ciudad','')} · {v.get('idioma','')} · gancho: {v.get('gancho','')}</span>
            </div>
            <span class="sit" style="background:{badge}">{sit.upper()}</span>
          </div>
          <div class="accion">{accion}</div>
          <div class="msg">{msg}</div>
          {f'<div class="nota">📝 {nota}</div>' if nota else ''}
          <div class="btns">
            <a class="btn wa" href="{wa}" target="_blank">Abrir WhatsApp</a>
            <code>python cierre.py responder "{nombre}" interesado</code>
            <code>python cierre.py cobrado "{nombre}" 290</code>
          </div>
        </div>""")

    gan_html = "".join(
        f'<li><b>{g[0].split("|")[0].strip()}</b> — {g[2].get("importe",0)}€ 🎉</li>'
        for g in ganados) or "<li>Aún ninguno. Tu primer euro está a unos toques de distancia.</li>"

    return f"""<!doctype html><html lang="es"><meta charset="utf-8">
<title>Sistema de Cierre — AstroNexo</title>
<style>
  body{{font-family:-apple-system,Segoe UI,Roboto,sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:24px}}
  h1{{font-size:22px;margin:0 0 4px}}
  .sub{{color:#94a3b8;margin:0 0 20px;font-size:14px}}
  .stats{{display:flex;gap:16px;margin-bottom:24px;flex-wrap:wrap}}
  .stat{{background:#1e293b;border-radius:12px;padding:14px 20px;min-width:120px}}
  .stat b{{display:block;font-size:26px}}
  .stat span{{color:#94a3b8;font-size:12px}}
  .card{{background:#1e293b;border-radius:12px;padding:16px 18px;margin-bottom:14px}}
  .top{{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}}
  .name{{font-weight:700;font-size:16px}}
  .meta{{color:#94a3b8;font-size:12px;margin-left:8px}}
  .sit{{font-size:11px;padding:3px 9px;border-radius:20px;color:#fff;font-weight:700}}
  .accion{{font-size:13px;color:#fbbf24;margin-bottom:8px;font-weight:600}}
  .msg{{background:#0f172a;border-radius:8px;padding:12px;font-size:14px;line-height:1.5;white-space:pre-wrap}}
  .nota{{margin-top:8px;font-size:12px;color:#7dd3fc}}
  .btns{{display:flex;gap:10px;align-items:center;margin-top:10px;flex-wrap:wrap}}
  .btn{{text-decoration:none;padding:8px 16px;border-radius:8px;font-size:13px;font-weight:600}}
  .wa{{background:#25d366;color:#062e0f}}
  code{{background:#0f172a;color:#64748b;padding:4px 8px;border-radius:6px;font-size:11px}}
  .ganados{{background:#14532d;border-radius:12px;padding:16px 20px;margin-top:24px}}
  .ganados ul{{margin:8px 0 0;padding-left:20px}}
</style>
<h1>🎯 Sistema de Cierre — {HOY}</h1>
<p class="sub">El motor ya contactó en frío. Esto es lo que cierra: el seguimiento humano. Trabaja de arriba abajo.</p>
<div class="stats">
  <div class="stat"><b>{len(activos)}</b><span>en juego</span></div>
  <div class="stat"><b>{len(ganados)}</b><span>clientes</span></div>
  <div class="stat"><b>{total_cobrado}€</b><span>cobrado</span></div>
  <div class="stat"><b>{len(perdidos)}</b><span>descartados</span></div>
</div>
{''.join(filas)}
<div class="ganados"><b>💰 Clientes cerrados</b><ul>{gan_html}</ul></div>
</html>"""

# -------------------- comandos --------------------
def cmd_responder(nombre, situacion):
    e = cargar_estado()
    e.setdefault(nombre, {})["situacion"] = situacion
    e[nombre]["actualizado"] = HOY
    guardar_estado(e)
    print(f"OK: {nombre} -> {situacion}")

def cmd_cobrado(nombre, importe):
    e = cargar_estado()
    e.setdefault(nombre, {})["situacion"] = "ganado"
    e[nombre]["importe"] = int(importe)
    e[nombre]["cerrado"] = HOY
    guardar_estado(e)
    print(f"🎉 CLIENTE CERRADO: {nombre} -> {importe}€")

def cmd_nota(nombre, texto):
    e = cargar_estado()
    e.setdefault(nombre, {})["ultima_nota"] = texto
    guardar_estado(e)
    print(f"Nota guardada en {nombre}")

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        generar()
    elif a[0] == "responder" and len(a) >= 3:
        cmd_responder(a[1], a[2])
    elif a[0] == "cobrado" and len(a) >= 3:
        cmd_cobrado(a[1], a[2])
    elif a[0] == "nota" and len(a) >= 3:
        cmd_nota(a[1], " ".join(a[2:]))
    else:
        print(__doc__)
