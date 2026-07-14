# -*- coding: utf-8 -*-
"""Import Gmail delivery failures into the shared email suppression list."""
import email
import imaplib
import json
import re
import sys
from datetime import date, datetime, timedelta
from email import policy
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MOTOR = ROOT / "motor-astronexo"
SECRET = MOTOR / "secreto.env"
SUPPRESSION = HERE / "email_suppression.json"
DIRECT_REGISTRY = HERE / "enviados_directo.json"
LEGACY_REGISTRY = MOTOR / "campana.json"
EMAIL_PAUSE = ROOT / "EMAIL_OUTREACH_PAUSED.flag"

ADDRESS_RE = re.compile(r"[A-Z0-9._%+\-]+@[A-Z0-9.\-]+\.[A-Z]{2,}", re.I)
FAILURE_HINTS = (
    "address not found", "no se encontr", "não foi possível entregar",
    "delivery status notification", "mail delivery subsystem",
    "undeliverable", "delivery incomplete", "550 5.1.1", "550-5.1.1",
    "domain name not found", "recipient address rejected",
)


def credentials():
    text = SECRET.read_text(encoding="utf-8")
    user = re.search(r"^GMAIL_USER=(.+)$", text, re.M)
    password = re.search(r"^GMAIL_APP_PASSWORD=(.+)$", text, re.M)
    return (
        user.group(1).strip() if user else "",
        password.group(1).strip().replace(" ", "") if password else "",
    )


def message_text(message):
    chunks = []
    for part in message.walk():
        if part.get_content_type() not in {"text/plain", "message/delivery-status"}:
            continue
        try:
            content = part.get_content()
        except Exception:
            content = part.get_payload(decode=True)
            if isinstance(content, bytes):
                content = content.decode(part.get_content_charset() or "utf-8", "replace")
        if isinstance(content, list):
            content = "\n".join(str(item) for item in content)
        chunks.append(str(content or ""))
    return "\n".join(chunks)


def failed_addresses(message):
    subject = str(message.get("Subject", ""))
    sender = str(message.get("From", ""))
    text = message_text(message)
    searchable = f"{subject}\n{sender}\n{text}"
    if not any(hint in searchable.lower() for hint in FAILURE_HINTS):
        return set()

    candidates = set()
    for header in ("X-Failed-Recipients", "Final-Recipient", "Original-Recipient"):
        for value in message.get_all(header, []):
            candidates.update(ADDRESS_RE.findall(str(value)))
    patterns = (
        r"(?:Final|Original)-Recipient:\s*(?:rfc822;)?\s*([^\s;<>]+@[^\s;<>]+)",
        r"(?:wasn't delivered to|no se entreg[oó] a|delivery to)\s+<?([^\s<>]+@[^\s<>]+)",
        r"(?:recipient address rejected|unknown user)[:\s]+<?([^\s<>]+@[^\s<>]+)",
    )
    for pattern in patterns:
        candidates.update(re.findall(pattern, searchable, re.I))
    return {address.strip(".,;:<> ").lower() for address in candidates}


def load_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path, data):
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(path)


def mark_registry(path, suppressed, legacy=False):
    data = load_json(path, {})
    changed = 0
    for address in suppressed:
        item = data.get(address)
        if not isinstance(item, dict):
            continue
        state_key = "estado" if legacy else "status"
        if item.get(state_key) == "bounced":
            continue
        item[state_key] = "bounced"
        item["bounced_at"] = datetime.now().isoformat(timespec="seconds")
        changed += 1
    if changed:
        write_json(path, data)
    return changed


def sync(days=3):
    user, password = credentials()
    if not user or not password:
        raise RuntimeError("Missing Gmail credentials")
    since = (date.today() - timedelta(days=days)).strftime("%d-%b-%Y")
    found = set()
    scanned = 0
    mailbox = imaplib.IMAP4_SSL("imap.gmail.com", 993)
    try:
        mailbox.login(user, password)
        mailbox.select("INBOX", readonly=True)
        # Gmail-specific query keeps the periodic sync small. Falling back to a
        # standard IMAP sender query still avoids downloading the whole inbox.
        gmail_query = f"newer_than:{days}d {{from:mailer-daemon from:postmaster}}"
        status, payload = mailbox.search(None, "X-GM-RAW", f'"{gmail_query}"')
        if status != "OK":
            status, payload = mailbox.search(
                None, "SINCE", since, "OR", "FROM", '"mailer-daemon"',
                "FROM", '"postmaster"'
            )
        if status != "OK":
            raise RuntimeError("Gmail IMAP search failed")
        for message_id in payload[0].split()[-300:]:
            status, rows = mailbox.fetch(message_id, "(RFC822)")
            if status != "OK":
                continue
            raw = next((row[1] for row in rows if isinstance(row, tuple)), None)
            if not raw:
                continue
            scanned += 1
            found.update(failed_addresses(email.message_from_bytes(raw, policy=policy.default)))
    finally:
        try:
            mailbox.logout()
        except Exception:
            pass

    document = load_json(SUPPRESSION, {"emails": {}})
    entries = document.setdefault("emails", {})
    now = datetime.now().isoformat(timespec="seconds")
    for address in sorted(found):
        previous = entries.get(address, {}) if isinstance(entries.get(address), dict) else {}
        entries[address] = {**previous, "reason": "hard_bounce", "last_seen": now}
    document["updated_at"] = now
    document["scanned_messages"] = scanned
    write_json(SUPPRESSION, document)
    direct = mark_registry(DIRECT_REGISTRY, found)
    legacy = mark_registry(LEGACY_REGISTRY, found, legacy=True)
    if direct >= 2:
        EMAIL_PAUSE.write_text(
            f"Automatic pause: {direct} newly detected hard bounces at {now}.\n",
            encoding="utf-8",
        )
    return {"scanned": scanned, "suppressed": len(entries), "found": len(found),
            "marked_direct": direct, "marked_legacy": legacy,
            "auto_paused": EMAIL_PAUSE.exists()}


if __name__ == "__main__":
    try:
        result = sync()
        print("ASTRONEXO_BOUNCE_SYNC=" + json.dumps(result, ensure_ascii=False))
    except Exception as exc:
        print(f"ASTRONEXO_BOUNCE_SYNC_ERROR={type(exc).__name__}: {exc}")
        sys.exit(1)
