# -*- coding: utf-8 -*-
import unittest
from unittest.mock import patch

import instagram_bridge as ig


class HandleNormalizationTests(unittest.TestCase):
    def test_strips_url_at_and_query(self):
        self.assertEqual(ig._norm_handle("https://instagram.com/Joalharia_Aurora/?hl=es"), "joalharia_aurora")
        self.assertEqual(ig._norm_handle("@Clinica.Sorriso"), "clinica.sorriso")
        self.assertEqual(ig._norm_handle("  coimbra_growth "), "coimbra_growth")

    def test_rejects_invalid_or_reserved(self):
        self.assertEqual(ig._norm_handle(""), "")
        self.assertEqual(ig._norm_handle("instagram.com/p/AbC123"), "")  # reservado p
        self.assertEqual(ig._norm_handle("nombre con espacios"), "")
        self.assertEqual(ig._norm_handle("a" * 40), "")  # demasiado largo


class BuildQueueTests(unittest.TestCase):
    def _lead(self, nombre, handle=None, mensaje="hola"):
        d = {"nombre": nombre, "mensaje": mensaje, "message_engine": "gemini:test"}
        if handle is not None:
            d["instagram"] = handle
        return d

    def test_only_leads_with_handle_and_message(self):
        leads = [
            self._lead("A", "@uno"),
            self._lead("B", None),          # sin handle
            self._lead("C", "@tres", ""),  # sin mensaje
        ]
        queue = ig.build_queue(leads, already_sent=set(), cap=10)
        self.assertEqual(queue, [{"username": "uno", "message": "hola"}])

    def test_dedup_against_already_sent_and_within_batch(self):
        leads = [self._lead("A", "@uno"), self._lead("A2", "@uno"), self._lead("B", "@dos")]
        queue = ig.build_queue(leads, already_sent={"dos"}, cap=10)
        self.assertEqual([q["username"] for q in queue], ["uno"])  # dos ya enviado, uno una vez

    def test_cap_limits_queue(self):
        leads = [self._lead(f"N{i}", f"@user{i}") for i in range(20)]
        queue = ig.build_queue(leads, already_sent=set(), cap=5)
        self.assertEqual(len(queue), 5)

    def test_url_handles_are_extracted(self):
        leads = [self._lead("A", "https://www.instagram.com/Mi_Negocio/")]
        queue = ig.build_queue(leads, already_sent=set(), cap=10)
        self.assertEqual(queue[0]["username"], "mi_negocio")


class ProspectToMessageTests(unittest.TestCase):
    def setUp(self):
        self.gemini = patch("instagram_bridge.message_strategy.generate_with_gemini").start()
        self.addCleanup(patch.stopall)
        self.gemini.return_value = {
            "ok": True,
            "text": "Olá, vi as marcações no perfil e uma oportunidade específica. Posso mostrar uma preview pensada para o negócio?",
            "model": "test",
        }

    def test_infer_niche_from_bio(self):
        self.assertEqual(ig.infer_niche("Joalharia artesanal no Porto"), "joyeria")
        self.assertEqual(ig.infer_niche("Clínica dentária | marcações"), "clinica_medica")
        self.assertEqual(ig.infer_niche("Barbearia & cortes"), "barberia_peluqueria")
        self.assertEqual(ig.infer_niche("amante de gatos"), "")  # sin nicho claro

    def test_prospect_with_link_is_treated_as_having_web(self):
        lead = ig.prospect_to_lead({"u": "joalharia_x", "meta": "Joalharia", "hasExternalLink": True})
        self.assertEqual(lead["web_status"], "good")  # nunca diremos "no tienes web"
        self.assertEqual(lead["nicho"], "joyeria")
        self.assertEqual(lead["instagram"], "joalharia_x")

    def test_prospect_carries_profile_evidence_and_visible_clue(self):
        lead = ig.prospect_to_lead(
            {
                "u": "studio_luz",
                "meta": 'Studio Luz (@studio_luz): "Estética em Lisboa | Marcações por DM"',
                "header": "Studio Luz | Estética em Lisboa | Marcações por DM",
                "hasExternalLink": False,
            }
        )
        self.assertIn("reserva_por_dm", lead["evidence"])
        self.assertEqual(lead["profile_clue"], "Estética em Lisboa")

    def test_portuguese_queue_message_does_not_mix_spanish_offer_copy(self):
        queue = ig.build_queue_from_prospects(
            [{
                "u": "studio_luz",
                "meta": 'Studio Luz (@studio_luz): "Estética em Lisboa | Marcações por DM"',
                "header": "Studio Luz | Estética em Lisboa | Marcações por DM",
                "hasExternalLink": False,
            }],
            already_sent=set(),
        )
        text = queue[0]["message"].lower()
        self.assertNotIn("las consultas", text)
        self.assertNotIn("creamos automatizacion", text)
        self.assertIn("marcações", text)

    def test_build_queue_generates_personalized_message(self):
        prospects = [
            {"u": "joalharia_aurora", "meta": "Joalharia artesanal", "header": "Joalharia Aurora", "hasExternalLink": True},
            {"u": "tasca_do_ze", "meta": "restaurante tradicional", "header": "Tasca do Ze", "hasExternalLink": False},
        ]
        queue = ig.build_queue_from_prospects(prospects, already_sent=set(), cap=10)
        # ambos generan mensaje: restaurantes RE-INCLUIDOS (web/visibilidad)
        usernames = [q["username"] for q in queue]
        self.assertIn("joalharia_aurora", usernames)
        self.assertIn("tasca_do_ze", usernames)
        for q in queue:
            self.assertGreater(len(q["message"]), 40)
            self.assertNotIn("[", q["message"])  # sin placeholders
            self.assertIn("profile_clue", q)
            self.assertIn("diagnosis", q)

    def test_queue_respects_cap_and_dedup(self):
        prospects = [{"u": f"loja_{i}", "meta": "loja online de moda", "hasExternalLink": True} for i in range(12)]
        queue = ig.build_queue_from_prospects(prospects, already_sent={"loja_0"}, cap=5)
        self.assertEqual(len(queue), 5)
        self.assertNotIn("loja_0", [q["username"] for q in queue])


if __name__ == "__main__":
    unittest.main()
