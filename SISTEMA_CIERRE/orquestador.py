# -*- coding: utf-8 -*-
"""
ORQUESTADOR 24/7 AUTORREPARABLE — AstroNexo
===========================================
La agencia que trabaja sola. Cada día, dentro del horario, ejecuta:
  1) 20 WhatsApp nuevos (alta probabilidad, IA, tono por ticket)
  2) tanda de emails nuevos (50)
  3) follow-ups automáticos (2º/3er toque, SIN botón Telegram)

Principios (aprendidos de los fallos del piloto viejo):
  - VERIFICA el resultado REAL de cada tarea (lee su salida, no asume éxito).
  - AUTORREPARABLE: ninguna tarea puede tumbar el bucle. Si una falla, se registra,
    se reintenta una vez y se sigue. El bucle nunca muere por un error de tarea.
  - Antes de enviar, comprueba que la IA responde. Si no, salta el envío (no manda
    plantillas genéricas) y reintenta en el siguiente ciclo.
  - Estado diario: no repite una tarea ya hecha hoy.

Para que se reinicie solo si el proceso crashea, arráncalo con  INICIAR_24_7.bat
(que lo relanza en bucle). Aquí dentro, además, cada ciclo está protegido.

Uso:
    python orquestador.py            # arranca el bucle 24/7
    python orquestador.py --una-vez  # hace un ciclo y sale (para probar)
"""
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import date, datetime
from pathlib import Path

import cerebro_ia
import ai_team
import health_check
import market_strategy
import wa_lock
from local_paths import AURA_SERVER, MOTOR
from run_result import parse_result
from replenishment import decide_replenishment

AQUI = Path(__file__).resolve().parent
PY = sys.executable
ESTADO = AQUI / "orquestador_estado.json"
LOG = AQUI / "orquestador.log"
INSTANCE_LOCK = AQUI / "orquestador.lock"
_INSTANCE_TOKEN = None

# --- AJUSTES ---
HORA_INI, HORA_FIN = 9, 21          # envío en frío solo entre las 9:00 y 21:00
# PREPARACIÓN PREVIA: entre estas horas se busca, verifica y redacta la tanda del
# día, para que a las 9:00 se EMPIECE A ENVIAR de inmediato (pedido del usuario).
HORA_PREP = 7
import wa_rampa
WHATSAPP_DIA = wa_rampa.tope_diario()  # rampa 8 -> 15 -> 20 (mismo tope que el sender)
EMAILS_DIA = int(os.environ.get("ASTRONEXO_EMAILS_DIA", "60") or "60")
# Instagram (AuraMarketer): APAGADO salvo que pongas ASTRONEXO_IG=1 en el entorno.
# Riesgo de bloqueo de IG alto -> tope conservador. Necesita sesión de IG iniciada.
INSTAGRAM_ACTIVADO = os.environ.get("ASTRONEXO_IG", "0").strip() == "1"
INSTAGRAM_DIA = int(os.environ.get("ASTRONEXO_IG_TOPE", "50") or "50")
# Un DM tarda 1-3 min por las pausas humanas. Ejecutar 50 en un único proceso
# bloqueaba el resto del día; se reparte el mismo objetivo en tandas cortas.
INSTAGRAM_POR_CICLO = int(os.environ.get("ASTRONEXO_IG_POR_CICLO", "10") or "10")
# Cuentas IG semilla (separadas por coma) de tu nicho objetivo: el bot scrapea sus
# seguidores como prospectos. Ej: ASTRONEXO_IG_SEEDS="joalhariasportugal,modaporto"
INSTAGRAM_SEEDS = [s.strip() for s in os.environ.get("ASTRONEXO_IG_SEEDS", "").split(",") if s.strip()]
EMAIL_REQUIRES_LIVE_AI = True
CICLO_MIN = 30                      # minutos entre ciclos
# ---------------

for _s in (sys.stdout, sys.stderr):
    try: _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception: pass


def reg(m):
    linea = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {m}"
    print(linea)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(linea + "\n")
    except Exception:
        pass


def _pid_alive(pid):
    return wa_lock._pid_alive(pid)


def _read_instance_lock():
    try:
        return json.loads(INSTANCE_LOCK.read_text(encoding="utf-8"))
    except Exception:
        return {}


def adquirir_instancia():
    global _INSTANCE_TOKEN
    for _ in range(2):
        token = uuid.uuid4().hex
        try:
            fd = os.open(
                str(INSTANCE_LOCK),
                os.O_CREAT | os.O_EXCL | os.O_WRONLY,
            )
        except FileExistsError:
            current = _read_instance_lock()
            if _pid_alive(current.get("pid")):
                return False
            try:
                INSTANCE_LOCK.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                return False
            continue
        except OSError:
            return False
        try:
            os.write(
                fd,
                json.dumps(
                    {
                        "pid": os.getpid(),
                        "ts": time.time(),
                        "token": token,
                    }
                ).encode("utf-8"),
            )
        finally:
            os.close(fd)
        _INSTANCE_TOKEN = token
        return True
    return False


def liberar_instancia():
    global _INSTANCE_TOKEN
    current = _read_instance_lock()
    if (
        current.get("pid") != os.getpid()
        or not _INSTANCE_TOKEN
        or current.get("token") != _INSTANCE_TOKEN
    ):
        return False
    try:
        INSTANCE_LOCK.unlink()
    except FileNotFoundError:
        pass
    except OSError:
        return False
    _INSTANCE_TOKEN = None
    return True


def cargar_estado():
    if ESTADO.exists():
        try:
            return json.loads(ESTADO.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def guardar_estado(e):
    temp = ESTADO.with_suffix(ESTADO.suffix + ".tmp")
    temp.write_text(json.dumps(e, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(ESTADO)


def hecho_hoy(estado, clave):
    return estado.get(clave) == date.today().isoformat()


def marcar_hoy(estado, clave):
    estado[clave] = date.today().isoformat()
    guardar_estado(estado)


# Días en que SÍ se hace envío en frío. weekday(): lunes=0 ... domingo=6.
# El filtro de preparación exige apertura explícita en sábado y domingo, por lo
# que ambos días son seguros para negocios con horario público confirmado.
DIAS_ENVIO_FRIO = {0, 1, 2, 3, 4, 5, 6}


def en_horario():
    """True si AHORA es buen momento para envío en frío: dentro de la franja horaria
    Y en un día permitido. En fin de semana la tanda exige apertura confirmada."""
    ahora = datetime.now()
    if ahora.weekday() not in DIAS_ENVIO_FRIO:
        return False
    return HORA_INI <= ahora.hour < HORA_FIN


def _ejecutar(script, *args, timeout=2400):
    """Ejecuta una tarea y DEVUELVE su resultado real (éxito, nº enviados, salida).
    No asume nada: parsea la salida buscando la línea de resumen 'HECHO: N'."""
    ruta = AQUI / script
    try:
        r = subprocess.run([PY, str(ruta), *args], cwd=str(AQUI),
                           capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        salida = (r.stdout or "") + (r.stderr or "")
        # extraer "HECHO: N" o "ENVIADO" para saber cuánto se hizo de verdad
        import re
        m = re.search(r"HECHO:\s*(\d+)", salida)
        enviados = int(m.group(1)) if m else salida.count("ENVIADO a")
        structured = parse_result(salida)
        if structured is not None:
            enviados = structured.confirmed
        ultimas = "\n     ".join(salida.strip().splitlines()[-4:])
        return {
            "ok": r.returncode == 0,
            "enviados": enviados,
            "cola": ultimas,
            "result": structured,
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "enviados": 0, "cola": "TIMEOUT (la tarea tardó demasiado)"}
    except Exception as e:
        return {"ok": False, "enviados": 0, "cola": f"EXCEPCIÓN: {str(e)[:120]}"}


def tarea(estado, clave, descr, script, *args, timeout=2400, minimo_enviados=0):
    """Ejecuta una tarea diaria con verificación y 1 reintento. Autorreparable."""
    if hecho_hoy(estado, clave):
        return
    reg(f"▶ {descr}...")
    for intento in (1, 2):
        res = _ejecutar(script, *args, timeout=timeout)
        structured = res.get("result")
        complete = (
            structured.is_complete()
            if structured is not None
            else res["enviados"] >= minimo_enviados
        )
        if res["ok"] and complete:
            reg(f"  ✓ {descr}: {res['enviados']} enviados. ({res['cola']})")
            marcar_hoy(estado, clave)
            return
        motivo = (
            res["cola"]
            if not res["ok"]
            else (
                f"resultado incompleto: {res['enviados']} confirmados; "
                f"estado {structured.status}"
                if structured is not None
                else f"resultado incompleto: {res['enviados']} enviados; mínimo {minimo_enviados}"
            )
        )
        reg(f"  ✗ {descr} falló (intento {intento}): {motivo}")
        if intento == 1:
            time.sleep(20)
    reg(f"  ⚠ {descr}: no se pudo esta vez. Reintento en el próximo ciclo.")


def ia_ok():
    # Con cuota, redacta Gemini; al agotarse, entra el compositor aprobado. La
    # clave debe existir para distinguir agotamiento real de una mala instalación.
    return ai_team.gemini_configured()


def whatsapp_ready_without_ai():
    try:
        report = health_check.inspect_batch()
    except Exception:
        return False
    return bool(report.get("ok") and int(report.get("sendable", 0)) >= WHATSAPP_DIA)


def whatsapp_can_continue_after_canary(state):
    return hecho_hoy(state, "whatsapp_canary")


def instagram_sent_today():
    """Cuenta solo envíos confirmados de HOY, nunca el historial completo."""
    path = AURA_SERVER / "sent_dms.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return 0
    today = date.today().isoformat()
    return sum(
        1
        for item in (data.get("enviados", {}) or {}).values()
        if isinstance(item, dict)
        and item.get("fecha") == today
        and item.get("status") == "sent"
    )


# Pool amplio ES/PT para el descubrimiento local de WhatsApp. Las 10 grandes de
# siempre ya están exprimidas (re-rascarlas a diario daba 0-1 leads nuevos y
# bloqueaba la tanda); rotamos ciudades medianas vírgenes para traer leads
# NUEVOS reales cada día, manteniendo 2 anclas grandes por volumen.
CIUDADES_ANCLA = [
    "Lisboa, Portugal", "Madrid, Espana", "Porto, Portugal", "Barcelona, Espana",
    "Valencia, Espana", "Sevilla, Espana",
]
CIUDADES_ROTACION = [
    # Portugal (medianas)
    "Viana do Castelo, Portugal", "Vila Real, Portugal", "Covilha, Portugal",
    "Castelo Branco, Portugal", "Santarem, Portugal", "Torres Vedras, Portugal",
    "Caldas da Rainha, Portugal", "Maia, Portugal", "Gondomar, Portugal",
    "Povoa de Varzim, Portugal", "Vila do Conde, Portugal", "Penafiel, Portugal",
    "Ovar, Portugal", "Agueda, Portugal", "Figueira da Foz, Portugal",
    "Pombal, Portugal", "Tomar, Portugal", "Beja, Portugal", "Loule, Portugal",
    "Olhao, Portugal", "Tavira, Portugal", "Amadora, Portugal", "Odivelas, Portugal",
    "Barreiro, Portugal", "Braganca, Portugal", "Guarda, Portugal",
    # Espana (medianas)
    "Oviedo, Espana", "Gijon, Espana", "Santiago de Compostela, Espana",
    "Pontevedra, Espana", "Ourense, Espana", "Lugo, Espana", "Leon, Espana",
    "Burgos, Espana", "Logrono, Espana", "Pamplona, Espana", "Vitoria, Espana",
    "San Sebastian, Espana", "Huesca, Espana", "Lleida, Espana", "Girona, Espana",
    "Tarragona, Espana", "Reus, Espana", "Castellon de la Plana, Espana",
    "Gandia, Espana", "Elche, Espana", "Cartagena, Espana", "Almeria, Espana",
    "Jaen, Espana", "Cordoba, Espana", "Cadiz, Espana", "Jerez de la Frontera, Espana",
    "Huelva, Espana", "Badajoz, Espana", "Caceres, Espana", "Toledo, Espana",
    "Albacete, Espana", "Ciudad Real, Espana", "Segovia, Espana", "Salamanca, Espana",
    "Marbella, Espana", "Estepona, Espana", "Benidorm, Espana", "Ibiza, Espana",
    "Las Palmas de Gran Canaria, Espana", "Santa Cruz de Tenerife, Espana",
]


def _ciudades_de_hoy_local():
    """2 anclas grandes + 6 medianas, rotando cada día por el pool completo."""
    dia = date.today().toordinal()
    anclas = [CIUDADES_ANCLA[(dia * 2 + i) % len(CIUDADES_ANCLA)] for i in range(2)]
    inicio = (dia * 6) % len(CIUDADES_ROTACION)
    medianas = [CIUDADES_ROTACION[(inicio + i) % len(CIUDADES_ROTACION)] for i in range(6)]
    return anclas + medianas


def _run_daily_preparation():
    env = os.environ.copy()
    env["ASTRONEXO_FORCE_FRESH"] = "1"
    env["ASTRONEXO_CITIES"] = "|".join(_ciudades_de_hoy_local())
    commands = [
        ([PY, str(MOTOR / "1_buscar_leads.py")], MOTOR, 3600),
        (
            [
                PY,
                str(AQUI / "preparar_tanda_premium.py"),
                "--objetivo",
                str(WHATSAPP_DIA),
                "--minimo",
                "5",
                "--reservas",
                "25",
                "--max-verify",
                "320",
            ],
            AQUI,
            3600,
        ),
    ]
    for command, cwd, timeout in commands:
        try:
            result = subprocess.run(
                command,
                cwd=str(cwd),
                env=env,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
        except Exception as error:
            reg(f"  ✗ Preparación diaria falló: {str(error)[:160]}")
            return False
        if result.returncode != 0:
            tail = (result.stdout + "\n" + result.stderr).strip()[-500:]
            reg(f"  ✗ Preparación diaria devolvió {result.returncode}: {tail}")
            return False
    return True


def _run_international_discovery():
    """Descubre email leads internacionales sin tocar los archivos locales."""
    env = os.environ.copy()
    env["ASTRONEXO_FORCE_FRESH"] = "1"
    env["ASTRONEXO_CAMPAIGN_SCOPE"] = "international"
    env["ASTRONEXO_CITIES"] = "|".join(market_strategy.international_cities_for_date())
    env["ASTRONEXO_TARGET_DIARIO"] = "100"
    env["ASTRONEXO_MAX_VERIFY_WEBS"] = "220"
    try:
        result = subprocess.run(
            [PY, str(MOTOR / "1_buscar_leads.py")],
            cwd=str(MOTOR),
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=3600,
        )
    except Exception as error:
        reg(f"  ✗ Descubrimiento internacional falló: {str(error)[:160]}")
        return False
    if result.returncode != 0:
        tail = (result.stdout + "\n" + result.stderr).strip()[-500:]
        reg(f"  ✗ Descubrimiento internacional devolvió {result.returncode}: {tail}")
        return False
    return True


def ensure_daily_whatsapp_batch():
    report = health_check.inspect_batch()
    if report.get("ok") and int(report.get("sendable", 0)) >= WHATSAPP_DIA:
        return True
    decision = decide_replenishment(
        confirmed=int(report.get("confirmed", 0) or 0),
        sendable=int(report.get("campaign_sendable", 0) or 0),
        source_exhausted=False,
        target=int(report.get("target", WHATSAPP_DIA) or WHATSAPP_DIA),
        minimum=max(WHATSAPP_DIA, int(report.get("minimum", WHATSAPP_DIA) or WHATSAPP_DIA)),
        reserve_size=25,
    )
    reg(
        "▶ Preparando descubrimiento fresco y tanda WhatsApp con reservas "
        f"({decision.requested} candidatos requeridos)..."
    )
    if not _run_daily_preparation():
        return False
    ready = whatsapp_ready_without_ai()
    reg("  ✓ Tanda diaria saludable." if ready else "  ✗ La tanda generada no pasó el preflight.")
    return ready


def _ciclo_instagram(estado):
    """Encola los leads con Instagram de la tanda de hoy y dispara el bot IG.

    Autorreparable: cualquier problema (sin node, sin sesión, sin handles) se
    registra y se sigue. No toca WhatsApp ni email.
    """
    try:
        import instagram_bridge as ig
    except Exception as e:
        reg(f"  (Instagram omitido: no pude cargar el puente: {str(e)[:80]})")
        return
    try:
        already = ig.load_sent_handles()
        restantes = max(0, INSTAGRAM_DIA - instagram_sent_today())
        cycle_cap = min(INSTAGRAM_POR_CICLO, restantes)
        if cycle_cap <= 0:
            marcar_hoy(estado, "instagram")
            return
        # 1) Prospectos IG: si hay semillas configuradas, scrapea seguidores de cuentas
        #    del nicho (fuente real de @usuarios). Si no, usa los leads de la tanda que
        #    tengan handle de Instagram.
        if INSTAGRAM_SEEDS:
            reg(f"▶ Instagram: buscando prospectos (semillas: {INSTAGRAM_SEEDS})...")
            prospects = ig.scrape_prospects(INSTAGRAM_SEEDS)
            reg(f"  Instagram: {len(prospects)} prospectos encontrados.")
            queue = ig.build_queue_from_prospects(prospects, already_sent=already, cap=cycle_cap)
        else:
            leads = ig.load_batch()
            queue = ig.build_queue(leads, already_sent=already, cap=cycle_cap)
            if len(queue) < cycle_cap:
                try:
                    import prepare_instagram_40 as ig_prep

                    queue, report = ig_prep.build_campaign(
                        ig_prep.load_verified_leads(),
                        already_sent=already,
                        cap=cycle_cap,
                    )
                    if queue:
                        reg(
                            f"  Instagram: cola ampliada desde histórico verificado "
                            f"({len(queue)}/{cycle_cap} en este ciclo)."
                        )
                except Exception as e:
                    reg(f"  Instagram: no pude ampliar cola histórica ({str(e)[:80]}).")
        if not queue:
            # NO se marca el día como hecho: el descubrimiento de cada ciclo trae
            # candidatos nuevos y hay que reintentar hasta cumplir el cupo diario.
            reg("  Instagram: sin prospectos nuevos personalizables ESTE ciclo. "
                "Reintento en el próximo.")
            return
        ig.write_queue(queue)
        send_dms = AURA_SERVER / "send_dms.js"
        if not send_dms.exists():
            reg(f"  Instagram: cola escrita ({len(queue)}) pero no encuentro el bot "
                f"AuraMarketer. Lánzalo a mano cuando quieras.")
            return
        reg(f"▶ Instagram: enviando {len(queue)} DMs personalizados (AuraMarketer)...")
        r = subprocess.run(
            ["node", str(send_dms), str(len(queue))],
            cwd=str(AURA_SERVER), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=1500,
        )
        salida = ((r.stdout or "") + (r.stderr or "")).strip()
        enviados = salida.count("DM enviado")
        reg(f"  {'✓' if r.returncode == 0 else '✗'} Instagram: ~{enviados} DMs. "
            f"{salida.splitlines()[-1] if salida else ''}")
        if r.returncode == 0 and instagram_sent_today() >= INSTAGRAM_DIA:
            marcar_hoy(estado, "instagram")
    except FileNotFoundError:
        reg("  Instagram omitido: 'node' no está instalado o no está en PATH.")
    except subprocess.TimeoutExpired:
        reg("  Instagram: el envío tardó demasiado, lo retomo en el próximo ciclo.")
    except Exception as e:
        reg(f"  (Instagram omitido por error, sigo con todo lo demás: {str(e)[:100]})")


def ciclo(estado):
    ai_available = ia_ok()
    # 0) AUTO-RESPONDERS: lo PRIMERO y SIEMPRE (responder a un lead que escribió es lo más
    #    urgente; no depende del horario de envío en frío). 'El pescador' nunca se duerme.
    # SEGUIMIENTO DESACTIVADO (decisión del usuario): no follow-ups sin respuesta, no bot que
    # responde chats. Todo el esfuerzo va al PRIMER contacto. El bot solo AVISA a Telegram
    # cuando alguien responde por email, para que ALEX gestione/cierre (no responde el bot).
    reg("▶ Avisando de respuestas por email (sin responder, solo aviso)...")
    res = _ejecutar("auto_responder_ia.py", "--solo-avisar", timeout=600)
    reg(f"  {'✓' if res['ok'] else '✗'} Aviso respuestas: {res['cola']}")

    ahora = datetime.now()
    if not en_horario():
        # VENTANA DE PREPARACIÓN (7-9h): buscar, verificar y redactar la tanda del
        # día ANTES de las 9:00, para que a las 9:00 se envíe de inmediato.
        if HORA_PREP <= ahora.hour < HORA_INI and ahora.weekday() in DIAS_ENVIO_FRIO:
            if not hecho_hoy(estado, "prep_whatsapp"):
                reg("▶ PREPARACIÓN previa (7-9h): descubrimiento + tanda del día...")
                if ensure_daily_whatsapp_batch():
                    marcar_hoy(estado, "prep_whatsapp")
                    reg("  ✓ Tanda del día lista ANTES de las 9:00.")
            if INSTAGRAM_ACTIVADO and not hecho_hoy(estado, "prep_instagram"):
                try:
                    import prepare_instagram_40 as ig_prep
                    import instagram_bridge as ig
                    verificados = ig_prep.prewarm_verifications(
                        ig_prep.load_verified_leads(),
                        already_sent=ig.load_sent_handles(),
                        budget=150,
                    )
                    marcar_hoy(estado, "prep_instagram")
                    reg(f"  ✓ Instagram pre-verificado: {verificados} webs comprobadas y cacheadas.")
                except Exception as e:
                    reg(f"  (pre-verificación IG falló, sigo: {str(e)[:80]})")
        else:
            reg(f"Fuera de horario de envío en frío ({HORA_INI}-{HORA_FIN}h). En pausa.")
        return

    # Prioridad absoluta: WhatsApp NUEVO. Nunca se reutilizan contactos
    # históricos para rellenar el cupo diario.

    # Si los WhatsApp del día ya están hechos, NO re-escanees leads (el scraper de
    # ~1h corría cada ciclo en balde toda la tarde). Saltamos la preparación pesada.
    if hecho_hoy(estado, "whatsapp"):
        prepared_whatsapp = True
    else:
        prepared_whatsapp = ensure_daily_whatsapp_batch()
    if not ai_available and not prepared_whatsapp:
        reg("⚠ IA no disponible y no existe una tanda WhatsApp saludable. "
            "Los envíos comerciales quedan bloqueados este ciclo.")
    # 1) WhatsApp del día. El CUPO NO ES NEGOCIABLE (pedido del usuario): aunque la
    # tanda venga corta o no exista, el sender tiene top-up del pool fresco y sus
    # guards de calidad por mensaje. Solo el canary (1 envío real) sigue siendo
    # requisito: si la sesión de WhatsApp está rota, no se fuerza nada.
    if not prepared_whatsapp:
        reg("  ⚠ Tanda corta o sin preparar: WhatsApp seguirá con top-up del pool "
            "fresco (guards de calidad por mensaje siguen activos).")
    if not hecho_hoy(estado, "whatsapp_canary"):
        tarea(
            estado,
            "whatsapp_canary",
            "Canary WhatsApp",
            "canary_whatsapp.py",
            timeout=600,
            minimo_enviados=1,
        )
        if hecho_hoy(estado, "whatsapp_canary"):
            reg("  ✓ Canary confirmado. Continúo con la tanda diaria.")
        else:
            reg("  ✗ Canary no confirmado. La tanda completa queda bloqueada.")
    if whatsapp_can_continue_after_canary(estado):
        tarea(estado, "whatsapp", f"{WHATSAPP_DIA} WhatsApp nuevos", "enviar_whatsapp_directo.py",
              "--enviar", str(WHATSAPP_DIA), timeout=7200, minimo_enviados=5)

    # Prioridad del usuario: 1º WhatsApp, 2º Instagram, 3º correo.
    if INSTAGRAM_ACTIVADO and not hecho_hoy(estado, "instagram"):
        _ciclo_instagram(estado)

    if EMAILS_DIA <= 0:
        reg("  Emails fríos omitidos: cupo diario desactivado.")
    elif ai_available or not EMAIL_REQUIRES_LIVE_AI:
        tarea(estado, "emails", f"{EMAILS_DIA} emails nuevos", "enviar_email_directo.py",
              "--enviar", str(EMAILS_DIA), minimo_enviados=EMAILS_DIA)
    else:
        reg("  ⚠ Emails omitidos: requieren IA activa.")

    # 2.5) Reserva internacional independiente. Se ejecuta una vez al día y no
    # sustituye ni bloquea la preparación local de WhatsApp.
    if EMAILS_DIA > 0 and not hecho_hoy(estado, "international_discovery"):
        reg("▶ Descubriendo leads US/CA/GB en reserva independiente...")
        if _run_international_discovery():
            marcar_hoy(estado, "international_discovery")
            reg("  ✓ Reserva internacional actualizada.")

    # 4) Resumen a Telegram (1 vez al día, cuando ya se hicieron los envíos)
    if hecho_hoy(estado, "whatsapp") and (EMAILS_DIA <= 0 or hecho_hoy(estado, "emails")) and not hecho_hoy(estado, "resumen"):
        try:
            import notificador
            if notificador.resumen_diario():
                reg("  ✓ Resumen del día enviado a tu Telegram.")
                marcar_hoy(estado, "resumen")
        except Exception as e:
            reg(f"  (no pude enviar resumen Telegram: {str(e)[:60]})")


def main():
    una_vez = "--una-vez" in sys.argv
    if not adquirir_instancia():
        reg("Ya hay un orquestador activo. Esta instancia termina sin duplicar tareas.")
        return
    reg("=" * 50)
    reg("ORQUESTADOR 24/7 AstroNexo arrancado." + (" [UNA VEZ]" if una_vez else ""))
    reg(f"Horario {HORA_INI}-{HORA_FIN}h | {WHATSAPP_DIA} WA + {EMAILS_DIA} emails/día | "
        f"ciclo {CICLO_MIN}min")
    try:
        while True:
            try:
                estado = cargar_estado()
                ciclo(estado)
            except KeyboardInterrupt:
                reg("Detenido por el usuario."); break
            except Exception as e:
                # AUTORREPARABLE: cualquier error inesperado se registra pero NO mata el bucle
                reg(f"⚠ Error en el ciclo (recuperado, sigo): {str(e)[:150]}")
            if una_vez:
                reg("Ciclo único hecho. Salgo."); break
            time.sleep(CICLO_MIN * 60)
    finally:
        liberar_instancia()


if __name__ == "__main__":
    main()
