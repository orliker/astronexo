import unittest
from pathlib import Path

import orquestador


class OrchestratorScheduleTests(unittest.TestCase):
    def test_sunday_is_an_allowed_outreach_day(self):
        self.assertIn(6, orquestador.DIAS_ENVIO_FRIO)

    def test_orchestrator_never_runs_whatsapp_followup_sender(self):
        source = Path(orquestador.__file__).read_text(encoding="utf-8")
        self.assertNotIn('"enviar_whatsapp_followup_hoy.py"', source)


if __name__ == "__main__":
    unittest.main()
