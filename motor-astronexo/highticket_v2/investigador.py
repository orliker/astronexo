# -*- coding: utf-8 -*-
"""
INVESTIGADOR PROFUNDO POR LEAD (hechos, no humo).

Para cada negocio, descarga su web REAL (portada + pagina de contacto/sobre si
las encuentra), extrae el TEXTO visible y se lo pasa a la IA para construir un
PERFIL verificado:

  {
    "que_hace":      descripcion real del negocio (de SU texto, no inventada),
    "servicios":     [lista de servicios/productos que ofrecen],
    "publico":       a quien venden (si se deduce del texto),
    "idioma":        idioma real de su web (es/pt/en/...),
    "tono":          como comunican (formal/cercano/tecnico/comercial),
    "nombre_visible":nombre de persona visible (dueno/responsable) o "",
    "gancho_unico":  UN detalle especifico y verificable de SU web que usar
                     en el mensaje (algo que demuestre que la vimos de verdad),
    "confianza":     0-100 cuanto texto real habia para el analisis
  }

REGLA: si la web da poco texto (confianza < 35), el perfil se marca debil y el
redactor cae a la evidencia tecnica del auditor (que siempre es real).
La IA recibe la orden estricta de NO inventar: solo puede usar el texto dado.
"""
import html as _h
import re
import sys
from pathlib import Path
from urllib.parse import urljoin, urlparse

_PADRE = str(Path(__file__).resolve().parent.parent)
if _PADRE not in sys.path:
    sys.path.insert(0, _PADRE)

try:
    from core_log import log
except Exception:  # pragma: no cover
    import logging
    log = logging.getLogger("investigador")

try:
    import ia2 as ia
except Exception:
    ia = None

# Reutilizamos el fetcher robusto del auditor.
from auditor import _fetch

_SYSTEM = (
    "Eres un analista de negocios meticuloso. SOLO puedes usar el texto que se te da; "
    "esta PROHIBIDO inventar o suponer datos que no esten en el texto. Si algo no "
    "aparece, devuelve cadena vacia o lista vacia. Respondes SOLO con JSON valido."
)

_RUTAS_EXTRA = ("contacto", "contact", "contactos", "about", "sobre", "quem-somos",
                "quienes-somos", "nosotros", "servicios", "services", "servicos")


def _texto_visible(html):
    """HTML -> texto visible aproximado (sin scripts/estilos/tags)."""
    if not html:
        return ""
    html = re.sub(r"(?is)<(script|style|noscript|svg|head)[^>]*>.*?</\1>", " ", html)
    html = re.sub(r"(?s)<!--.*?-->", " ", html)
    # conservar algo de estructura con saltos
    html = re.sub(r"(?i)</(p|div|li|h[1-6]|section|article|br)>", "\n", html)
    txt = re.sub(r"<[^>]+>", " ", html)
    txt = _h.unescape(txt)  # &nbsp; &amp; etc -> caracteres reales
    txt = re.sub(r"[ \t\xa0]+", " ", txt)
    txt = re.sub(r"\n\s*\n+", "\n", txt)
    return txt.strip()


def _enlaces_utiles(html, base):
    """Encuentra 1-2 enlaces internos tipo contacto/sobre/servicios."""
    if not html:
        return []
    encontrados = []
    for m in re.finditer(r'href=["\']([^"\'#]+)["\']', html):
        href = m.group(1)
        low = href.lower()
        if any(r in low for r in _RUTAS_EXTRA):
            full = urljoin(base, href)
            if urlparse(full).netloc == urlparse(base).netloc and full not in encontrados:
                encontrados.append(full)
        if len(encontrados) >= 2:
            break
    return encontrados


def recolectar_texto(url, max_chars=4500):
    """Descarga portada + 1-2 paginas internas utiles y devuelve texto unido."""
    if not url:
        return ""
    if not url.startswith("http"):
        url = "https://" + url
    ok, html, _ms, _https, _err = _fetch(url)
    if not ok:
        return ""
    partes = [_texto_visible(html)]
    for extra in _enlaces_utiles(html, url):
        ok2, html2, *_ = _fetch(extra)
        if ok2:
            partes.append(_texto_visible(html2))
    texto = "\n".join(partes)
    return texto[:max_chars]


def _perfil_vacio():
    return {"que_hace": "", "servicios": [], "publico": "", "idioma": "",
            "tono": "", "nombre_visible": "", "gancho_unico": "", "confianza": 0}


def investigar(lead):
    """Construye el perfil verificado del negocio. Nunca lanza.
    V2: cacheado por web (TTL 30 dias) — el perfil no cambia entre rondas y la
    IA es el recurso mas caro del sistema."""
    try:
        from base import cache_get, cache_put
        cacheado = cache_get("perfil", lead.get("web", ""))
        if cacheado and cacheado.get("confianza", 0) >= 35:
            return cacheado
    except Exception:
        cache_put = None
    perfil = _perfil_vacio()
    texto = recolectar_texto(lead.get("web", ""))
    if len(texto) < 200:
        perfil["confianza"] = min(20, len(texto) // 10)
        return perfil
    if ia is None:
        perfil["confianza"] = 30
        return perfil

    prompt = (
        f"Texto REAL extraido de la web del negocio '{lead.get('nombre','')}'\n"
        f"(nicho aproximado: {lead.get('nicho','')}, zona: {lead.get('ciudad','')}):\n"
        f"-----\n{texto}\n-----\n\n"
        "Devuelve JSON con EXACTAMENTE estas claves (solo con datos presentes en el texto):\n"
        '{"que_hace": "1-2 frases de que hace este negocio segun SU texto",\n'
        ' "servicios": ["max 5 servicios/productos mencionados"],\n'
        ' "publico": "a quien vende, si el texto lo deja claro, sino vacio",\n'
        ' "idioma": "codigo del idioma del texto: es|pt|en|fr|it|de|otro",\n'
        ' "tono": "formal|cercano|tecnico|comercial",\n'
        ' "nombre_visible": "nombre de persona responsable si aparece, sino vacio",\n'
        ' "gancho_unico": "UN detalle especifico y citable de su web (un servicio concreto, '
        'una frase suya, un dato) que demuestre que la lei de verdad",\n'
        ' "confianza": numero 0-100 segun cuanta informacion util habia}'
    )
    try:
        out = ia.generar_json(prompt, system=_SYSTEM, temperature=0.2)
    except Exception as e:
        log.warning("Investigador IA fallo en %s: %s", lead.get("nombre"), e)
        out = None
    if isinstance(out, dict):
        for k in perfil:
            if k in out and out[k] is not None:
                perfil[k] = out[k]
        try:
            perfil["confianza"] = max(0, min(100, int(perfil.get("confianza") or 0)))
        except (TypeError, ValueError):
            perfil["confianza"] = 40
        if not isinstance(perfil.get("servicios"), list):
            perfil["servicios"] = []
    else:
        perfil["confianza"] = 25
    try:
        if cache_put and perfil.get("confianza", 0) >= 35:
            cache_put("perfil", lead.get("web", ""), perfil)
    except Exception:
        pass
    return perfil


if __name__ == "__main__":
    import json
    p = json.loads((Path(__file__).parent / "pipeline.json").read_text(encoding="utf-8"))
    activos = [l for l in p if l.get("ht_estado") == "propuesto"][:2]
    for l in activos:
        perfil = investigar(l)
        print("=" * 70)
        print(l.get("nombre"), "|", l.get("web"))
        print(json.dumps(perfil, ensure_ascii=False, indent=2))
