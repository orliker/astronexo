import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import orquestador
from run_result import RunResult


class OrchestratorCompletionTests(unittest.TestCase):
    def test_full_whatsapp_can_continue_immediately_after_confirmed_canary(self):
        state = {"whatsapp_canary": orquestador.date.today().isoformat()}

        self.assertTrue(orquestador.whatsapp_can_continue_after_canary(state))

    @patch("orquestador.health_check.inspect_batch")
    def test_healthy_prepared_batch_does_not_require_live_ai(self, inspect):
        inspect.return_value = {"ok": True, "sendable": 20}

        self.assertTrue(orquestador.whatsapp_ready_without_ai())

    @patch("orquestador.health_check.inspect_batch")
    def test_unhealthy_batch_cannot_bypass_live_ai_gate(self, inspect):
        inspect.return_value = {"ok": False, "sendable": 0}

        self.assertFalse(orquestador.whatsapp_ready_without_ai())

    @patch("orquestador.health_check.inspect_batch")
    @patch("orquestador._run_daily_preparation")
    def test_daily_preparation_is_skipped_when_batch_is_healthy(self, run, inspect):
        inspect.return_value = {"ok": True, "sendable": 20}

        self.assertTrue(orquestador.ensure_daily_whatsapp_batch())
        run.assert_not_called()

    @patch("orquestador.health_check.inspect_batch")
    @patch("orquestador._run_daily_preparation", return_value=True)
    def test_daily_preparation_builds_missing_batch(self, run, inspect):
        inspect.side_effect = [
            {"ok": False, "sendable": 0},
            {"ok": True, "sendable": 35},
        ]

        self.assertTrue(orquestador.ensure_daily_whatsapp_batch())
        run.assert_called_once()

    def _run_task(self, result):
        with tempfile.TemporaryDirectory() as directory:
            state = {}
            state_path = Path(directory) / "state.json"
            log_path = Path(directory) / "orchestrator.log"
            with (
                patch.object(orquestador, "ESTADO", state_path),
                patch.object(orquestador, "LOG", log_path),
                patch.object(
                    orquestador,
                    "_ejecutar",
                    return_value={
                        "ok": True,
                        "enviados": result.confirmed,
                        "cola": result.status,
                        "result": result,
                    },
                ),
                patch.object(orquestador.time, "sleep"),
            ):
                orquestador.tarea(
                    state,
                    "whatsapp",
                    "20 WhatsApp nuevos",
                    "enviar_whatsapp_directo.py",
                    "--enviar",
                    "20",
                )
            return state

    def test_fourteen_confirmed_does_not_mark_day_complete(self):
        state = self._run_task(
            RunResult(
                status="partial",
                target=20,
                minimum=15,
                confirmed=14,
                terminal=30,
                remaining=10,
            )
        )

        self.assertNotIn("whatsapp", state)

    def test_fifteen_confirmed_with_remaining_candidates_keeps_running(self):
        state = self._run_task(
            RunResult(
                status="partial",
                target=20,
                minimum=15,
                confirmed=15,
                terminal=20,
                remaining=20,
            )
        )

        self.assertNotIn("whatsapp", state)

    def test_fifteen_confirmed_with_exhausted_pool_marks_degraded_complete(self):
        state = self._run_task(
            RunResult(
                status="completed_degraded",
                target=20,
                minimum=15,
                confirmed=15,
                terminal=40,
                remaining=0,
                reason_code="candidate_pool_exhausted",
            )
        )

        self.assertEqual(state["whatsapp"], orquestador.date.today().isoformat())

    def test_twenty_confirmed_marks_complete(self):
        state = self._run_task(
            RunResult(
                status="completed",
                target=20,
                minimum=15,
                confirmed=20,
                terminal=20,
                remaining=20,
            )
        )

        self.assertEqual(state["whatsapp"], orquestador.date.today().isoformat())


if __name__ == "__main__":
    unittest.main()
