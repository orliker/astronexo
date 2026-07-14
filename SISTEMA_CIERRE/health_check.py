# -*- coding: utf-8 -*-
"""Fail-closed preflight checks for AstroNexo WhatsApp campaigns."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import message_guard
from campaign_store import CampaignStore
from lead_guard import normalize_phone
from lead_intent import assess_closing_intent, eligible_for_daily_outreach


AQUI = Path(__file__).resolve().parent
DEFAULT_DB = AQUI / "data" / "campaigns.db"


def minimum_required(data: dict) -> int:
    configured = max(1, int(data.get("minimum", 15) or 15))
    has_objective = data.get("objective") not in (None, "")
    target = max(1, int(data.get("objective", configured) or configured))
    try:
        batch_day = date.fromisoformat(str(data.get("date") or ""))
    except ValueError:
        batch_day = None
    if data.get("weekend_partial") is True and batch_day and batch_day.weekday() >= 5:
        return configured
    if has_objective and target < 15:
        return min(target, configured)
    return max(15, configured)


def default_batch_path() -> Path:
    return AQUI / "tandas" / f"tanda_whatsapp_{date.today().isoformat()}.json"


def inspect_batch(
    path: str | Path | None = None,
    *,
    db_path: str | Path = DEFAULT_DB,
) -> dict:
    path = Path(path) if path else default_batch_path()
    errors: list[str] = []
    details: list[dict] = []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as error:
        return {"ok": False, "errors": ["batch_unreadable"], "detail": str(error)}

    if data.get("date") != date.today().isoformat():
        errors.append("stale_batch")
    if data.get("status") != "approved":
        errors.append("batch_not_approved")
    minimum = minimum_required(data)
    target = int(data.get("objective", 20) or 20)
    weekend_partial = data.get("weekend_partial") is True
    batch_weekday = date.fromisoformat(str(data.get("date"))).weekday() if data.get("date") else -1
    weekend_field = "opens_saturday" if batch_weekday == 5 else "opens_sunday"
    campaign_id = str(data.get("campaign_id") or "")
    if not campaign_id:
        errors.append("missing_campaign_id")
    leads = data.get("leads")
    if not isinstance(leads, list):
        return {"ok": False, "errors": errors + ["invalid_lead_list"], "sendable": 0}

    seen: set[str] = set()
    valid_phones: set[str] = set()
    for index, lead in enumerate(leads):
        if not isinstance(lead, dict):
            details.append({"index": index, "errors": ["invalid_lead"]})
            continue
        phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
        lead_errors: list[str] = []
        if not phone:
            lead_errors.append("missing_phone")
        elif phone in seen:
            lead_errors.append("duplicate_phone")
            errors.append("duplicate_phone")
        else:
            seen.add(phone)
        message = str(lead.get("mensaje") or "")
        lead_errors.extend(message_guard.validate_message(message, lead))
        if weekend_partial and lead.get(weekend_field) is not True:
            lead_errors.append("weekend_opening_not_confirmed")
        lead_errors.extend(_closing_preflight_errors(lead))
        if lead.get("quality_errors"):
            lead_errors.append("stored_quality_error")
        if lead_errors:
            details.append(
                {
                    "index": index,
                    "name": lead.get("nombre"),
                    "errors": sorted(set(lead_errors)),
                }
            )
        else:
            valid_phones.add(phone)

    confirmed = 0
    sendable = 0
    campaign_sendable = 0
    if campaign_id:
        try:
            store = CampaignStore(db_path)
            try:
                summary = store.campaign_summary(campaign_id)
                confirmed = int(summary.get("confirmed", 0))
                for lead in leads:
                    phone = normalize_phone(
                        lead.get("telefono") or lead.get("telefono_visible")
                    )
                    if not phone:
                        continue
                    candidate = store.candidate_by_phone(campaign_id, phone)
                    if not candidate:
                        errors.append("candidate_missing_from_campaign")
                        break
                    if (
                        phone in valid_phones
                        and candidate.get("state") in {"approved", "failed_retryable"}
                    ):
                        sendable += 1
                campaign_sendable = sendable
            finally:
                store.close()
        except Exception:
            errors.append("campaign_store_unavailable")

    if confirmed < target and confirmed + sendable < minimum:
        errors.append("below_daily_minimum")
    if campaign_id and confirmed + campaign_sendable < target:
        errors.append("target_not_reachable")
    return {
        "ok": not errors,
        "errors": sorted(set(errors)),
        "sendable": sendable,
        "minimum": minimum,
        "target": target,
        "confirmed": confirmed,
        "campaign_sendable": campaign_sendable,
        "campaign_id": campaign_id,
        "details": details,
    }


def _closing_preflight_errors(lead: dict) -> list[str]:
    errors: list[str] = []
    required = ("service_key", "service_label", "commercial_pain", "closing_grade", "closing_score")
    missing = [field for field in required if lead.get(field) in (None, "", [])]
    if missing:
        errors.append("missing_closing_metadata")
    assessed = assess_closing_intent({**lead, "_channel": "whatsapp"})
    if not eligible_for_daily_outreach(assessed, "whatsapp"):
        errors.append("not_closing_sendable")
    if assessed.get("closing_blocks"):
        errors.extend(str(item) for item in assessed.get("closing_blocks", []))
    return list(dict.fromkeys(errors))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", type=Path, default=None)
    args = parser.parse_args(argv)
    report = inspect_batch(args.batch)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
