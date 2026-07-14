import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import auto_responder_whatsapp
from campaign_store import CampaignStore
from outreach_analytics import (
    classify_response_reason,
    render_whatsapp_learning,
    summarize_whatsapp_outcomes,
)


class OutreachAnalyticsTests(unittest.TestCase):
    def test_groups_whatsapp_responses_by_service_and_grade(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "campaigns.db"
            responses = Path(directory) / "auto_respondidos_wa.json"
            store = CampaignStore(db_path)
            try:
                campaign = store.create_campaign("2026-06-26", target=25, minimum=20)
                candidate_id = store.upsert_candidate(
                    campaign,
                    {
                        "nombre": "Growth Studio",
                        "telefono": "34611111111",
                        "nicho": "consultora_negocio",
                        "service_key": "bot_prospeccion",
                        "service_label": "bot de prospeccion automatica tipo Apollo propio",
                        "closing_grade": "A",
                        "closing_score": 86,
                    },
                )
                store.transition(candidate_id, "approved", "reserved")
                store.transition(candidate_id, "reserved", "browser_opened")
                store.transition(candidate_id, "browser_opened", "submitted")
                store.transition(candidate_id, "submitted", "confirmed")
            finally:
                store.close()
            responses.write_text(
                json.dumps(
                    {
                        "34611111111": {
                            "estado": "CALIENTE",
                            "ultimo_cliente": "Pasame info",
                        }
                    }
                ),
                encoding="utf-8",
            )

            rows = summarize_whatsapp_outcomes(db_path, responses)

        self.assertEqual(rows[0]["service_key"], "bot_prospeccion")
        self.assertEqual(rows[0]["closing_grade"], "A")
        self.assertEqual(rows[0]["sent"], 1)
        self.assertEqual(rows[0]["responded"], 1)
        self.assertEqual(rows[0]["hot"], 1)
        self.assertEqual(rows[0]["response_rate"], 1.0)

    def test_derives_service_for_legacy_payloads(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "campaigns.db"
            responses = Path(directory) / "auto_respondidos_wa.json"
            store = CampaignStore(db_path)
            try:
                campaign = store.create_campaign("2026-06-26", target=25, minimum=20)
                store.upsert_candidate(
                    campaign,
                    {
                        "nombre": "Clinica Norte",
                        "telefono": "34622222222",
                        "nicho": "clinica_medica",
                    },
                )
            finally:
                store.close()
            responses.write_text("{}", encoding="utf-8")

            rows = summarize_whatsapp_outcomes(db_path, responses)
            text = render_whatsapp_learning(rows)

        self.assertEqual(rows[0]["service_key"], "whatsapp_agenda")
        self.assertIn("automatizacion de WhatsApp", text)
        self.assertIn("enviados 0", text)

    def test_classifies_wrong_contact_objection(self):
        reason = classify_response_reason("Buenos dias, no somos la tienda.", "NO")

        self.assertEqual(reason, "contacto_equivocado")

    def test_learning_report_shows_dominant_response_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            db_path = Path(directory) / "campaigns.db"
            responses = Path(directory) / "auto_respondidos_wa.json"
            store = CampaignStore(db_path)
            try:
                campaign = store.create_campaign("2026-06-26", target=25, minimum=20)
                candidate_id = store.upsert_candidate(
                    campaign,
                    {
                        "nombre": "Clinica Norte",
                        "telefono": "34633333333",
                        "nicho": "clinica_medica",
                        "service_key": "whatsapp_agenda",
                        "service_label": "automatizacion de WhatsApp para responder, filtrar y agendar",
                        "closing_grade": "A",
                        "closing_score": 84,
                    },
                )
                store.transition(candidate_id, "approved", "reserved")
                store.transition(candidate_id, "reserved", "browser_opened")
                store.transition(candidate_id, "browser_opened", "submitted")
                store.transition(candidate_id, "submitted", "confirmed")
            finally:
                store.close()
            responses.write_text(
                json.dumps(
                    {
                        "34633333333": {
                            "estado": "NO",
                            "ultimo_cliente": "No somos la clinica, numero equivocado",
                        }
                    }
                ),
                encoding="utf-8",
            )

            rows = summarize_whatsapp_outcomes(db_path, responses)
            text = render_whatsapp_learning(rows)

        self.assertEqual(rows[0]["top_reason"], "contacto_equivocado")
        self.assertIn("contacto equivocado", text)

    def test_whatsapp_responder_stores_response_reason(self):
        with tempfile.TemporaryDirectory() as directory:
            responses = Path(directory) / "auto_respondidos_wa.json"
            with patch.object(auto_responder_whatsapp, "REG_RESP", responses):
                auto_responder_whatsapp._marcar(
                    "34644444444",
                    "Ya tenemos agencia que lleva esto",
                    "OBJECION",
                    1,
                )

            data = json.loads(responses.read_text(encoding="utf-8"))

        self.assertEqual(data["34644444444"]["response_reason"], "ya_tiene_solucion")


if __name__ == "__main__":
    unittest.main()
