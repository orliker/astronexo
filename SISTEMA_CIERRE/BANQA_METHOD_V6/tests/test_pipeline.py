import json
import tempfile
import unittest
from pathlib import Path

from BANQA_METHOD_V6.banqa_method.pipeline import load_snapshot, run_shadow


def strong_lead():
    return {
        "lead_id": "shadow_001",
        "company_name": "Casa Horizonte",
        "country": "ES",
        "email": "contacto@ejemplo.com",
        "website_url": "https://example.com/casa-horizonte",
        "services": ["tienda", "interiorismo", "proyectos"],
        "brand_visual_style": "premium editorial",
        "expansion_note": "La marca anuncia una segunda apertura.",
        "web_gap_note": "La web separa débilmente tienda, proyectos e interiorismo.",
        "contact_role": "owner",
        "testimonials_count": 12,
        "booking_url": "https://example.com/casa-horizonte/contacto",
        "evidence_packets": [
            {
                "kind": "official_web",
                "text": "La web presenta tienda, interiorismo y proyectos.",
                "safe_claim": "La web presenta tienda, interiorismo y proyectos como líneas de negocio.",
                "source_url": "https://example.com/casa-horizonte",
                "confidence": 0.92,
                "observed_at": "2026-06-19T10:00:00+01:00",
                "signals": ["premium_visual_fit", "multi_service_signal"],
            },
            {
                "kind": "expansion",
                "text": "La marca anuncia una segunda apertura.",
                "safe_claim": "La marca anuncia una segunda apertura.",
                "source_url": "https://example.com/casa-horizonte/news",
                "confidence": 0.9,
                "observed_at": "2026-06-19T10:01:00+01:00",
                "signals": ["expansion_signal"],
            },
        ],
    }


class PipelineTests(unittest.TestCase):
    def test_load_snapshot_does_not_modify_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "leads.json"
            original = json.dumps([strong_lead()], ensure_ascii=False, indent=2)
            source.write_text(original, encoding="utf-8")
            rows = load_snapshot(source)
            self.assertEqual(len(rows), 1)
            self.assertEqual(source.read_text(encoding="utf-8"), original)

    def test_run_shadow_writes_only_inside_output_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "leads.json"
            output = root / "shadow_output"
            source.write_text(json.dumps([strong_lead()]), encoding="utf-8")
            paths = run_shadow(source, output, limit=5)
            self.assertTrue(paths["json"].is_file())
            self.assertTrue(paths["csv"].is_file())
            self.assertTrue(paths["markdown"].is_file())
            self.assertTrue(all(output.resolve() in p.resolve().parents for p in paths.values()))
            payload = json.loads(paths["json"].read_text(encoding="utf-8"))
            self.assertEqual(payload["summary"]["ENVIAR_HOY"], 1)
            self.assertEqual(len(payload["results"][0]["drafts"]), 3)

    def test_pipeline_redacts_sensitive_fields_from_outputs(self):
        lead = strong_lead()
        lead.update({"api_key": "secret-value", "token": "secret-token", "password": "secret-pass"})
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "leads.json"
            output = root / "out"
            source.write_text(json.dumps([lead]), encoding="utf-8")
            paths = run_shadow(source, output)
            rendered = paths["json"].read_text(encoding="utf-8")
            self.assertNotIn("secret-value", rendered)
            self.assertNotIn("secret-token", rendered)
            self.assertNotIn("secret-pass", rendered)


if __name__ == "__main__":
    unittest.main()
