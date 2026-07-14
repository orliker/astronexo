# -*- coding: utf-8 -*-
"""Transactional campaign state for AstroNexo outreach."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from lead_guard import normalize_phone


ALLOWED_TRANSITIONS = {
    "discovered": {"verified", "rejected"},
    "verified": {"approved", "rejected", "manual_review"},
    "approved": {"reserved", "rejected"},
    "reserved": {"browser_opened", "failed_retryable", "manual_review"},
    "browser_opened": {
        "submitted",
        "failed_retryable",
        "invalid_whatsapp",
        "send_unknown",
    },
    "submitted": {"confirmed", "send_unknown", "failed_retryable"},
    "failed_retryable": {"reserved", "rejected"},
    "send_unknown": {"confirmed", "manual_review"},
}


class InvalidTransition(ValueError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class CampaignStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(
            self.path,
            timeout=30,
            isolation_level=None,
            check_same_thread=False,
        )
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA foreign_keys=ON")
        self.connection.execute("PRAGMA busy_timeout=30000")
        self._create_schema()

    def close(self) -> None:
        self.connection.close()

    def _create_schema(self) -> None:
        self.connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS campaigns (
                id TEXT PRIMARY KEY,
                operational_date TEXT NOT NULL UNIQUE,
                target INTEGER NOT NULL CHECK(target >= 1),
                minimum INTEGER NOT NULL CHECK(minimum >= 1 AND minimum <= target),
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS candidates (
                id TEXT PRIMARY KEY,
                campaign_id TEXT NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
                phone TEXT NOT NULL,
                business_name TEXT NOT NULL,
                state TEXT NOT NULL,
                ranking_score REAL NOT NULL DEFAULT 0,
                ticket TEXT NOT NULL DEFAULT '',
                payload_json TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(campaign_id, phone)
            );

            CREATE TABLE IF NOT EXISTS campaign_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                campaign_id TEXT NOT NULL,
                candidate_id TEXT,
                previous_state TEXT,
                new_state TEXT NOT NULL,
                evidence_json TEXT NOT NULL,
                created_at TEXT NOT NULL
            );

            CREATE INDEX IF NOT EXISTS idx_candidates_campaign_state
            ON candidates(campaign_id, state);
            CREATE UNIQUE INDEX IF NOT EXISTS idx_campaigns_operational_date
            ON campaigns(operational_date);
            """
        )

    def create_campaign(
        self,
        operational_date: str,
        target: int = 20,
        minimum: int = 15,
    ) -> str:
        campaign_id = uuid.uuid4().hex
        now = _now()
        self.connection.execute(
            """
            INSERT INTO campaigns
                (id, operational_date, target, minimum, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'prepared', ?, ?)
            """,
            (campaign_id, operational_date, target, minimum, now, now),
        )
        self.connection.execute(
            """
            INSERT INTO campaign_events
                (campaign_id, candidate_id, previous_state, new_state, evidence_json, created_at)
            VALUES (?, NULL, NULL, 'prepared', '{}', ?)
            """,
            (campaign_id, now),
        )
        return campaign_id

    def get_or_create_campaign(
        self,
        operational_date: str,
        target: int = 20,
        minimum: int = 15,
    ) -> str:
        campaign_id = uuid.uuid4().hex
        now = _now()
        self.connection.execute("BEGIN IMMEDIATE")
        try:
            self.connection.execute(
                """
                INSERT INTO campaigns
                    (id, operational_date, target, minimum, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'prepared', ?, ?)
                ON CONFLICT(operational_date) DO NOTHING
                """,
                (campaign_id, operational_date, target, minimum, now, now),
            )
            row = self.connection.execute(
                "SELECT id FROM campaigns WHERE operational_date = ?",
                (operational_date,),
            ).fetchone()
            self.connection.execute("COMMIT")
        except Exception:
            self.connection.execute("ROLLBACK")
            raise
        if not row:
            raise RuntimeError("No se pudo crear o recuperar la campaña diaria.")
        return str(row["id"])

    def upsert_candidate(self, campaign_id: str, lead: dict) -> str:
        phone = normalize_phone(lead.get("telefono") or lead.get("telefono_visible"))
        if not phone:
            raise ValueError("El candidato necesita teléfono normalizado.")
        name = str(lead.get("nombre") or "").strip()
        if not name:
            raise ValueError("El candidato necesita nombre.")
        existing = self.connection.execute(
            "SELECT id FROM candidates WHERE campaign_id = ? AND phone = ?",
            (campaign_id, phone),
        ).fetchone()
        if existing:
            return str(existing["id"])

        candidate_id = uuid.uuid4().hex
        now = _now()
        try:
            self.connection.execute(
                """
                INSERT INTO candidates
                    (id, campaign_id, phone, business_name, state, ranking_score,
                     ticket, payload_json, created_at, updated_at)
                VALUES (?, ?, ?, ?, 'approved', ?, ?, ?, ?, ?)
                """,
                (
                    candidate_id,
                    campaign_id,
                    phone,
                    name,
                    float(
                        lead.get(
                            "ranking_score",
                            lead.get("closing_score", lead.get("probability_score", 0)),
                        )
                        or 0
                    ),
                    str(lead.get("ticket") or ""),
                    json.dumps(lead, ensure_ascii=False),
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError:
            row = self.connection.execute(
                "SELECT id FROM candidates WHERE campaign_id = ? AND phone = ?",
                (campaign_id, phone),
            ).fetchone()
            if row:
                return str(row["id"])
            raise
        self._record_event(campaign_id, candidate_id, None, "approved", {})
        return candidate_id

    def candidate_by_phone(self, campaign_id: str, phone: str) -> dict | None:
        normalized = normalize_phone(phone)
        row = self.connection.execute(
            """
            SELECT * FROM candidates
            WHERE campaign_id = ? AND phone = ?
            """,
            (campaign_id, normalized),
        ).fetchone()
        return dict(row) if row else None

    def transition(
        self,
        candidate_id: str,
        expected_state: str,
        new_state: str,
        evidence: dict | None = None,
    ) -> bool:
        if new_state not in ALLOWED_TRANSITIONS.get(expected_state, set()):
            raise InvalidTransition(f"{expected_state} -> {new_state}")

        self.connection.execute("BEGIN IMMEDIATE")
        try:
            row = self.connection.execute(
                "SELECT campaign_id, state FROM candidates WHERE id = ?",
                (candidate_id,),
            ).fetchone()
            if not row or row["state"] != expected_state:
                self.connection.execute("ROLLBACK")
                return False
            now = _now()
            changed = self.connection.execute(
                """
                UPDATE candidates
                SET state = ?, updated_at = ?
                WHERE id = ? AND state = ?
                """,
                (new_state, now, candidate_id, expected_state),
            ).rowcount
            if changed != 1:
                self.connection.execute("ROLLBACK")
                return False
            self._record_event(
                str(row["campaign_id"]),
                candidate_id,
                expected_state,
                new_state,
                evidence or {},
            )
            self.connection.execute("COMMIT")
            return True
        except Exception:
            self.connection.execute("ROLLBACK")
            raise

    def _record_event(
        self,
        campaign_id: str,
        candidate_id: str | None,
        previous_state: str | None,
        new_state: str,
        evidence: dict,
    ) -> None:
        self.connection.execute(
            """
            INSERT INTO campaign_events
                (campaign_id, candidate_id, previous_state, new_state,
                 evidence_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (
                campaign_id,
                candidate_id,
                previous_state,
                new_state,
                json.dumps(evidence, ensure_ascii=False),
                _now(),
            ),
        )

    def campaign_summary(self, campaign_id: str) -> dict:
        campaign = self.connection.execute(
            "SELECT * FROM campaigns WHERE id = ?",
            (campaign_id,),
        ).fetchone()
        if not campaign:
            raise KeyError(campaign_id)
        counts = {
            row["state"]: int(row["count"])
            for row in self.connection.execute(
                """
                SELECT state, COUNT(*) AS count
                FROM candidates
                WHERE campaign_id = ?
                GROUP BY state
                """,
                (campaign_id,),
            )
        }
        candidates = sum(counts.values())
        confirmed = counts.get("confirmed", 0)
        return {
            "campaign_id": campaign_id,
            "date": campaign["operational_date"],
            "target": int(campaign["target"]),
            "minimum": int(campaign["minimum"]),
            "status": campaign["status"],
            "candidates": candidates,
            "confirmed": confirmed,
            "remaining_to_target": max(0, int(campaign["target"]) - confirmed),
            "remaining_to_minimum": max(0, int(campaign["minimum"]) - confirmed),
            "states": counts,
        }
