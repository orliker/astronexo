from __future__ import annotations

import csv
import hashlib
import json
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .enrichment import enrich_lead
from .messaging import generate_email, generate_instagram, generate_whatsapp
from .models import MessageDraft, ShadowResult
from .scoring import score_profile
from .validation import validate_batch

_SENSITIVE_KEYS = {
    "api_key",
    "apikey",
    "password",
    "secret",
    "token",
    "access_token",
    "refresh_token",
    "authorization",
    "credential",
    "credentials",
    "sheet_id",
    "telegram_chat_id",
}


def _safe_id(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _scrub(item)
            for key, item in value.items()
            if key.lower() not in _SENSITIVE_KEYS
        }
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def load_snapshot(path: str | Path) -> list[dict[str, Any]]:
    source = Path(path)
    if source.suffix.lower() == ".csv":
        with source.open("r", encoding="utf-8-sig", newline="") as handle:
            return [dict(row) for row in csv.DictReader(handle)]
    payload = json.loads(source.read_text(encoding="utf-8"))
    if isinstance(payload, list):
        rows = payload
    elif isinstance(payload, dict):
        rows = payload.get("leads") or payload.get("results") or payload.get("rows") or []
    else:
        raise ValueError("snapshot must contain a list of leads")
    if not isinstance(rows, list):
        raise ValueError("snapshot rows must be a list")
    return [deepcopy(row) for row in rows if isinstance(row, dict)]


def _language(lead: dict[str, Any]) -> str:
    country = str(lead.get("country") or lead.get("pais") or lead.get("ubicacion") or "").lower()
    return "pt-pt" if "portugal" in country or country == "pt" else "es"


def _drafts_for(profile, language: str) -> tuple[MessageDraft, ...]:
    if profile.state != "ENVIAR_HOY":
        return ()
    drafts = (
        generate_email(profile, language),
        generate_whatsapp(profile, language),
        generate_instagram(profile, language),
    )
    validation = validate_batch(drafts, profile)
    failures = {channel: errors for channel, errors in validation.items() if errors}
    if failures:
        raise ValueError(f"draft validation failed: {failures}")
    return drafts


def _result_row(result: ShadowResult) -> dict[str, Any]:
    profile = result.profile
    drafts = {draft.channel: draft for draft in result.drafts}
    return {
        "lead_id": result.lead_id,
        "company_name": profile.company_name,
        "banqa_fit_score": profile.score,
        "state": profile.state,
        "suggested_channel": profile.suggested_channel or profile.recommended_channel,
        "preview_candidate": profile.preview_recommended,
        "outreach_angle": profile.outreach_angle or profile.angle,
        "reason_for_contact": profile.reason_for_contact or "",
        "personalization_evidence": profile.personalization_evidence or "",
        "recommended_offer": profile.recommended_offer or "",
        "email_subject": drafts.get("email").subject if drafts.get("email") else "",
        "email_body": drafts.get("email").body if drafts.get("email") else "",
        "whatsapp_body": drafts.get("whatsapp").body if drafts.get("whatsapp") else "",
        "instagram_body": drafts.get("instagram").body if drafts.get("instagram") else "",
        "sent_at": "",
        "response_at": "",
        "conversation_started": False,
        "call_booked": False,
        "proposal_sent": False,
        "closed_won": False,
        "closed_value": 0,
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def _write_markdown(path: Path, rows: list[dict[str, Any]], summary: Counter) -> None:
    lines = [
        "# BANQA Method V6 — Shadow Report",
        "",
        f"- ENVIAR_HOY: {summary['ENVIAR_HOY']}",
        f"- GUARDAR: {summary['GUARDAR']}",
        f"- DESCARTAR: {summary['DESCARTAR']}",
        "",
    ]
    for index, row in enumerate(rows, 1):
        lines.extend(
            [
                f"## {index}. {row['company_name']} — {row['state']} ({row['banqa_fit_score']})",
                "",
                f"- Ángulo: {row['outreach_angle']}",
                f"- Canal sugerido: {row['suggested_channel']}",
                f"- Preview: {'sí' if row['preview_candidate'] else 'no'}",
                f"- Evidencia: {row['personalization_evidence']}",
                "",
            ]
        )
        channel = row["suggested_channel"]
        if channel == "email" and row["email_body"]:
            lines.extend(
                [
                    f"**Email — {row['email_subject']}**",
                    "",
                    row["email_body"],
                    "",
                ]
            )
        elif channel == "instagram" and row["instagram_body"]:
            lines.extend(["**Instagram**", "", row["instagram_body"], ""])
        elif row["whatsapp_body"]:
            lines.extend(["**WhatsApp**", "", row["whatsapp_body"], ""])
    path.write_text("\n".join(lines), encoding="utf-8")


def run_shadow(
    source_path: str | Path,
    output_dir: str | Path,
    *,
    limit: int | None = None,
) -> dict[str, Path]:
    output = Path(output_dir).resolve()
    output.mkdir(parents=True, exist_ok=True)
    leads = load_snapshot(source_path)
    results: list[ShadowResult] = []
    generated_at = datetime.now(timezone.utc).isoformat()
    for raw in leads:
        clean = _scrub(deepcopy(raw))
        if not clean.get("lead_id"):
            seed = str(clean.get("company_name") or clean.get("nombre") or json.dumps(clean, sort_keys=True))
            clean["lead_id"] = f"shadow_{_safe_id(seed)}"
        if not clean.get("company_name") and clean.get("nombre"):
            clean["company_name"] = clean["nombre"]
        profile = score_profile(enrich_lead(clean))
        drafts = _drafts_for(profile, _language(clean))
        results.append(
            ShadowResult(
                lead_id=profile.lead_id,
                state=profile.state,
                profile=profile,
                generated_at=generated_at,
                drafts=drafts,
            )
        )
    results.sort(key=lambda item: (item.state == "ENVIAR_HOY", item.profile.score), reverse=True)
    if limit is not None:
        results = results[: max(0, int(limit))]
    rows = [_result_row(item) for item in results]
    summary = Counter(item.state for item in results)
    payload = {
        "mode": "shadow",
        "generated_at": generated_at,
        "summary": {state: summary[state] for state in ("ENVIAR_HOY", "GUARDAR", "DESCARTAR")},
        "results": [_scrub(item.to_dict()) for item in results],
    }
    paths = {
        "json": output / "banqa_shadow_results.json",
        "csv": output / "banqa_shadow_results.csv",
        "markdown": output / "banqa_shadow_report.md",
    }
    paths["json"].write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    _write_csv(paths["csv"], rows)
    _write_markdown(paths["markdown"], rows, summary)
    return paths


__all__ = ["load_snapshot", "run_shadow"]
