# -*- coding: utf-8 -*-
"""Build an auditable 50-DM Instagram campaign from previously verified leads."""

from __future__ import annotations

import argparse
import glob
import json
from datetime import date, datetime
from pathlib import Path

import instagram_bridge as ig
import market_strategy
from instagram_research import derive_lead_clue
import message_strategy
from local_paths import MOTOR
from service_intelligence import diagnose_offer


HERE = Path(__file__).resolve().parent
REPORT_PATH = HERE / "data" / f"instagram_batch_report_{date.today().isoformat()}.json"
EXCLUDED_BRANDS = {
    "wortenpt", "nbicla_aauav", "festinoivos.lda", "solincahf",
    "cafetariacapasnegras", "stupendoforno", "wildfoodworld",
    "azulejovegan", "la_frugal",
    "priscilamartinsbeauty",
    "nasmaosdeumanjo",
    "fcm24hub2.0",
    "burgerkingportugal", "mcdonaldsportugal", "burgerranch", "lisbonmarriott",
    "slshotels", "wells_oficial", "canopymadridcastellana", "iconhotels",
}

STRONG_IG_EVIDENCE = {
    "web_caida", "web_mejorable", "web_sin_cta", "sin_web_oficial",
    "sin_reserva_online_visible", "catalogo_sin_checkout", "checkout_manual",
    "reserva_por_dm", "citas_manual", "sin_flujo_whatsapp",
}


def load_verified_leads() -> list[dict]:
    leads: list[dict] = []
    patterns = ("tanda_whatsapp_*.json", "source_primary_*.json")
    files = []
    for pattern in patterns:
        files.extend(glob.glob(str(HERE / "tandas" / pattern)))
    for filename in sorted(set(files), reverse=True):
        try:
            payload = json.loads(Path(filename).read_text(encoding="utf-8"))
        except Exception:
            continue
        batch = payload.get("leads", []) if isinstance(payload, dict) else payload
        for lead in batch or []:
            if isinstance(lead, dict):
                leads.append({**lead, "source_batch": Path(filename).name})
    # The discovery motor has a much larger pool of newly verified public
    # Instagram handles than the daily WhatsApp batches.
    for filename in sorted(MOTOR.glob("leads_candidates_fresh*.json"), reverse=True):
        try:
            payload = json.loads(filename.read_text(encoding="utf-8"))
        except Exception:
            continue
        rows = payload.get("leads", []) if isinstance(payload, dict) else payload
        for lead in rows or []:
            if isinstance(lead, dict):
                leads.append({**lead, "source_batch": filename.name})
    return leads


def _score(lead: dict) -> tuple[int, int, int]:
    evidence = lead.get("evidence") or []
    verified = sum(
        1 for item in evidence
        if any(token in str(item) for token in ("web_oficial:", "slow:", "mobile:", "ficha_publica", "reserva"))
    )
    return (
        verified,
        int(lead.get("commercial_priority_score") or lead.get("probability_score") or 0),
        len(evidence),
    )


def _market(lead: dict) -> str:
    return market_strategy.market_group(market_strategy.detect_country(lead))


def _take_market_balanced(candidates: list[dict], cap: int) -> list[dict]:
    local_quota, intl_quota = market_strategy.instagram_quotas(cap)
    local = [item for item in candidates if _market(item["lead"]) == "local"]
    intl = [item for item in candidates if _market(item["lead"]) == "international"]
    unknown = [item for item in candidates if _market(item["lead"]) == "unknown"]
    selected = local[:local_quota] + intl[:intl_quota]
    remaining = cap - len(selected)
    if remaining > 0:
        selected += (local[local_quota:] + intl[intl_quota:] + unknown)[:remaining]
    return selected[:cap]


_STATUS_TO_MARKER = {"broken": "web_caida", "none": "sin_web_oficial", "needs_refresh": "web_mejorable"}
VERIFIED_CACHE = HERE / "data" / "ig_verified_cache.json"
CACHE_TTL_DAYS = 30


def _verify_on_the_fly(lead: dict) -> dict:
    """Corre la verificación web real (sin IA) sobre un lead con Instagram que aún
    no tiene evidencia comercial. Es lo que desbloquea el pool de IG: miles de
    leads del motor traen handle pero nunca pasaron por verify_candidate."""
    from preparar_tanda_premium import verify_candidate

    verified = verify_candidate(dict(lead), set())
    marker = _STATUS_TO_MARKER.get(str(verified.get("web_status") or ""))
    if marker:
        evidence = list(verified.get("evidence") or [])
        evidence.append(marker)
        verified["evidence"] = list(dict.fromkeys(evidence))
    return verified


def _load_verified_cache() -> dict:
    try:
        return json.loads(VERIFIED_CACHE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _save_verified_cache(cache: dict) -> None:
    VERIFIED_CACHE.parent.mkdir(parents=True, exist_ok=True)
    temp = VERIFIED_CACHE.with_suffix(".tmp")
    temp.write_text(json.dumps(cache, indent=2, ensure_ascii=False), encoding="utf-8")
    temp.replace(VERIFIED_CACHE)


def _cache_entry_fresh(entry: dict) -> bool:
    try:
        verified = date.fromisoformat(str(entry.get("verified_at") or ""))
    except ValueError:
        return False
    return (date.today() - verified).days <= CACHE_TTL_DAYS


def prewarm_verifications(leads: list[dict], *, already_sent: set[str], budget: int = 150) -> int:
    """Pre-verifica webs de candidatos IG y cachea el resultado (SIN gastar IA).

    Se ejecuta en la ventana de preparación (7-9h) para que a las 9:00 el armado
    de campañas apruebe al instante desde caché y el día empiece ENVIANDO."""
    cache = _load_verified_cache()
    done = 0
    seen: set[str] = set()
    for original in sorted(leads, key=_score, reverse=True):
        if done >= budget:
            break
        handle = ig._lead_handle(original)
        if not handle or handle in EXCLUDED_BRANDS or handle in already_sent or handle in seen:
            continue
        seen.add(handle)
        lead = market_strategy.enrich_lead(dict(original))
        evidence = set(lead.get("evidence") or [])
        if evidence & STRONG_IG_EVIDENCE:
            continue
        cached = cache.get(handle)
        if cached is not None and _cache_entry_fresh(cached):
            continue
        try:
            lead = _verify_on_the_fly(lead)
            evidence = set(lead.get("evidence") or [])
        except Exception:
            continue
        cache[handle] = {
            "verified_at": date.today().isoformat(),
            "strong": bool(evidence & STRONG_IG_EVIDENCE),
            "web_status": lead.get("web_status"),
            "web_confidence": lead.get("web_confidence"),
            "web_url_verified": lead.get("web_url_verified"),
            "evidence": [str(e) for e in (lead.get("evidence") or [])][:12],
        }
        done += 1
        if done % 25 == 0:
            _save_verified_cache(cache)
    _save_verified_cache(cache)
    return done


def build_campaign(
    leads: list[dict], *, already_sent: set[str], cap: int = 50, verify_budget: int = 40
) -> tuple[list[dict], dict]:
    queue: list[dict] = []
    candidates: list[dict] = []
    approved: list[dict] = []
    rejected: list[dict] = []
    seen: set[str] = set()
    fingerprints: set[str] = set()
    generation_attempts = 0
    # Gemini es el recurso de pago. Buscamos un pequeño colchón para equilibrar
    # mercados, pero nunca permitimos que una tanda mala consuma el pool entero.
    candidate_target = cap + max(5, cap // 5)
    max_generation_attempts = max(cap + 10, cap * 2)
    # CACHÉ PERSISTENTE: sin ella, cada ciclo re-verificaba las MISMAS webs sin
    # evidencia del principio de la lista y el presupuesto nunca llegaba a leads
    # nuevos (por eso salían tandas de 1-4 en vez de 10).
    verified_cache = _load_verified_cache()
    cache_dirty = False

    for original in sorted(leads, key=_score, reverse=True):
        if len(candidates) >= candidate_target or generation_attempts >= max_generation_attempts:
            break
        handle = ig._lead_handle(original)
        if not handle:
            continue
        if handle in EXCLUDED_BRANDS:
            rejected.append({"username": handle, "reason": "excluded_brand"})
            continue
        if handle in already_sent or handle in seen:
            rejected.append({"username": handle, "reason": "sent_or_duplicate"})
            continue
        lead = market_strategy.enrich_lead(dict(original))
        evidence = set(lead.get("evidence") or [])
        if not evidence.intersection(STRONG_IG_EVIDENCE):
            cached = verified_cache.get(handle)
            if cached is not None and _cache_entry_fresh(cached):
                if not cached.get("strong"):
                    rejected.append({"username": handle, "reason": "no_strong_commercial_evidence"})
                    continue
                for key in ("web_status", "web_confidence", "web_url_verified"):
                    if cached.get(key) is not None:
                        lead[key] = cached[key]
                lead["evidence"] = list(dict.fromkeys(
                    (lead.get("evidence") or []) + list(cached.get("evidence") or [])
                ))
                evidence = set(lead["evidence"])
            elif verify_budget > 0:
                # El pool del motor trae miles de handles SIN verificar (0 evidencia).
                # Verificamos aquí un cupo por llamada: es HTTP puro, no gasta IA.
                verify_budget -= 1
                try:
                    lead = _verify_on_the_fly(lead)
                    evidence = set(lead.get("evidence") or [])
                except Exception:
                    pass
                verified_cache[handle] = {
                    "verified_at": date.today().isoformat(),
                    "strong": bool(evidence & STRONG_IG_EVIDENCE),
                    "web_status": lead.get("web_status"),
                    "web_confidence": lead.get("web_confidence"),
                    "web_url_verified": lead.get("web_url_verified"),
                    "evidence": [str(e) for e in (lead.get("evidence") or [])][:12],
                }
                cache_dirty = True
            if not evidence.intersection(STRONG_IG_EVIDENCE):
                rejected.append({"username": handle, "reason": "no_strong_commercial_evidence"})
                continue
        clue = derive_lead_clue(lead)
        lead["profile_clue"] = clue["text"]
        lead["clue_source"] = clue["source"]
        diagnosis = diagnose_offer(lead)
        if diagnosis.get("diagnosis_service_key") == "no_target":
            rejected.append({"username": handle, "reason": "no_target"})
            continue
        generation_attempts += 1
        generated = message_strategy.generate_with_gemini(lead, "instagram")
        if not generated.get("ok"):
            rejected.append({
                "username": handle,
                "reason": "gemini_or_quality_rejected",
                "detail": generated.get("error"),
            })
            continue
        message = generated["text"].strip()
        fingerprint = " ".join(message.lower().split())
        if len(message) < 100 or len(message) > 650 or fingerprint in fingerprints:
            rejected.append({"username": handle, "reason": "message_quality"})
            continue
        seen.add(handle)
        fingerprints.add(fingerprint)
        queue_item = {
            "username": handle,
            "message": message,
            "message_engine": message_strategy.engine_label(generated),
        }
        audit = {
            **queue_item,
            "business_name": lead.get("nombre"),
            "niche": lead.get("nicho"),
            "city": lead.get("ciudad") or lead.get("ubicacion"),
            "observed_evidence": lead.get("evidence") or [],
            "clue": clue,
            "diagnosis": diagnosis,
            "source_batch": lead.get("source_batch"),
        }
        candidates.append({"queue_item": queue_item, "audit": audit, "lead": lead})

    if cache_dirty:
        try:
            _save_verified_cache(verified_cache)
        except Exception:
            pass
    selected = _take_market_balanced(candidates, cap)
    queue = [item["queue_item"] for item in selected]
    approved = [item["audit"] for item in selected]
    return queue, {
        "created_at": datetime.now().astimezone().isoformat(),
        "requested": cap,
        "generation_attempts": generation_attempts,
        "generation_budget": max_generation_attempts,
        "approved_count": len(approved),
        "approved": approved,
        "rejected": rejected,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cap", type=int, default=50)
    parser.add_argument("--build", action="store_true")
    args = parser.parse_args()
    queue, report = build_campaign(
        load_verified_leads(), already_sent=ig.load_sent_handles(), cap=args.cap
    )
    print(f"Aprobados: {len(queue)}/{args.cap}")
    if args.build:
        if len(queue) != args.cap:
            print("No se escribe la cola: no se alcanzó el objetivo exacto.")
            return 2
        ig.write_queue(queue)
        REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
        REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Cola: {ig.DM_QUEUE}")
        print(f"Informe: {REPORT_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
