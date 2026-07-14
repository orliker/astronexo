# -*- coding: utf-8 -*-
"""Compare current outreach copy against Gemini-enhanced copy without sending."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import enviar_email_directo as email_sender
import enviar_whatsapp_directo as wa_sender
import message_strategy


HERE = Path(__file__).resolve().parent
OUT = HERE / "data" / "simulaciones"


def _load_whatsapp(limit: int) -> list[dict]:
    sent = wa_sender._registro(wa_sender.ENVIADOS)
    return wa_sender.cargar_candidatos(limit, sent)


def _load_email(limit: int) -> list[dict]:
    return email_sender.cargar_candidatos(limit)


def _evaluate_whatsapp(lead: dict, *, use_gemini: bool) -> dict:
    previous = os.environ.get("ASTRONEXO_USE_GEMINI_COPY")
    os.environ["ASTRONEXO_USE_GEMINI_COPY"] = "1" if use_gemini else "0"
    try:
        candidate = dict(lead)
        if use_gemini:
            candidate.pop("mensaje", None)
            candidate.pop("message_engine", None)
        text, profile, engine = wa_sender.construir_mensaje(lead.get("nombre", "negocio"), candidate)
    finally:
        if previous is None:
            os.environ.pop("ASTRONEXO_USE_GEMINI_COPY", None)
        else:
            os.environ["ASTRONEXO_USE_GEMINI_COPY"] = previous
    return {
        "channel": "whatsapp",
        "lead": _lead_public(lead),
        "engine": engine,
        "message": text,
        "profile": {"ticket": profile.get("ticket"), "servicio": profile.get("servicio_label")},
        "score": message_strategy.simulate_customer_reply(text, lead, "whatsapp"),
    }


def _evaluate_email(lead: dict, *, use_gemini: bool) -> dict:
    previous = os.environ.get("ASTRONEXO_USE_GEMINI_COPY")
    os.environ["ASTRONEXO_USE_GEMINI_COPY"] = "1" if use_gemini else "0"
    try:
        subject, body, profile, engine = email_sender.construir(lead.get("nombre", "negocio"), dict(lead))
    finally:
        if previous is None:
            os.environ.pop("ASTRONEXO_USE_GEMINI_COPY", None)
        else:
            os.environ["ASTRONEXO_USE_GEMINI_COPY"] = previous
    combined = f"{subject}\n{body}"
    return {
        "channel": "email",
        "lead": _lead_public(lead),
        "engine": engine,
        "subject": subject,
        "message": body,
        "profile": {"ticket": profile.get("ticket"), "servicio": profile.get("servicio_label")},
        "score": message_strategy.simulate_customer_reply(combined, lead, "email"),
    }


def _lead_public(lead: dict) -> dict:
    return {
        "nombre": lead.get("nombre"),
        "ciudad": lead.get("ciudad") or lead.get("ubicacion"),
        "idioma": lead.get("idioma"),
        "nicho": lead.get("nicho") or lead.get("sector"),
        "web_status": lead.get("web_status") or lead.get("web_estado"),
        "probability_score": lead.get("probability_score"),
        "commercial_priority_score": lead.get("commercial_priority_score"),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--channel", choices=["whatsapp", "email"], default="whatsapp")
    parser.add_argument("--n", type=int, default=5)
    parser.add_argument("--gemini", action="store_true")
    args = parser.parse_args()

    leads = _load_whatsapp(args.n) if args.channel == "whatsapp" else _load_email(args.n)
    rows = []
    for lead in leads[: args.n]:
        current = (
            _evaluate_whatsapp(lead, use_gemini=False)
            if args.channel == "whatsapp"
            else _evaluate_email(lead, use_gemini=False)
        )
        row = {"current": current}
        if args.gemini:
            row["gemini"] = (
                _evaluate_whatsapp(lead, use_gemini=True)
                if args.channel == "whatsapp"
                else _evaluate_email(lead, use_gemini=True)
            )
            row["delta"] = row["gemini"]["score"]["score"] - current["score"]["score"]
        rows.append(row)

    OUT.mkdir(parents=True, exist_ok=True)
    suffix = "gemini" if args.gemini else "current"
    path = OUT / f"{args.channel}_{suffix}_{len(rows)}.json"
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    for index, row in enumerate(rows, 1):
        cur = row["current"]["score"]["score"]
        extra = f" | gemini {row['gemini']['score']['score']} (delta {row['delta']:+})" if "gemini" in row else ""
        print(f"{index}. {row['current']['lead']['nombre']}: actual {cur}{extra}")
    print(f"Informe: {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
