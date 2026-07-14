import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import enviar_whatsapp_directo as sender
import orquestador
import wa_lock
from enviar_whatsapp_directo import (
    cargar_candidatos,
    load_prepared_batch,
    reserve_contact,
)


class SenderSafetyTests(unittest.TestCase):
    def test_prepared_messages_do_not_require_live_ai(self):
        candidates = [
            {"nombre": "Clínica Norte", "mensaje": "Mensaje aprobado"},
            {"nombre": "Hotel Sur", "mensaje": "Otro mensaje aprobado"},
        ]

        self.assertFalse(sender.requires_live_ai(candidates))

    def test_missing_prepared_message_requires_live_ai(self):
        candidates = [{"nombre": "Clínica Norte", "mensaje": ""}]

        self.assertTrue(sender.requires_live_ai(candidates))

    def test_sender_result_below_minimum_is_partial(self):
        # Rampa 8 / mínimo 5: por debajo del mínimo es parcial (no completo).
        result = sender.build_run_result(
            confirmed=3,
            remaining=0,
            source_exhausted=True,
        )

        self.assertEqual(result.status, "partial")
        self.assertFalse(result.is_complete())

    def test_sender_result_allows_exhausted_minimum_as_degraded(self):
        # Alcanzar el mínimo (5) con la fuente agotada = completo degradado.
        result = sender.build_run_result(
            confirmed=5,
            remaining=0,
            source_exhausted=True,
        )

        self.assertEqual(result.status, "completed_degraded")
        self.assertTrue(result.is_complete())

    def test_outgoing_message_must_be_visible_before_confirmation(self):
        class Bubble:
            def inner_text(self):
                return "Hola Clínica Norte. Tengo una idea concreta."

        class Page:
            def query_selector_all(self, _selector):
                return [Bubble()]

        self.assertTrue(
            sender.confirm_outgoing_message(
                Page(),
                "Hola Clínica Norte. Tengo una idea concreta.",
                baseline_count=0,
                timeout=0,
            )
        )

    def test_missing_outgoing_bubble_is_not_confirmed(self):
        class Page:
            def query_selector_all(self, _selector):
                return []

        self.assertFalse(
            sender.confirm_outgoing_message(
                Page(), "Mensaje", baseline_count=0, timeout=0
            )
        )

    def test_old_matching_bubble_does_not_confirm_new_send(self):
        class Bubble:
            def inner_text(self):
                return "Mensaje exacto"

        class Page:
            def query_selector_all(self, _selector):
                return [Bubble()]

        self.assertFalse(
            sender.confirm_outgoing_message(
                Page(),
                "Mensaje exacto",
                baseline_count=1,
                timeout=0,
            )
        )

    def test_confirmation_uses_current_whatsapp_outgoing_container(self):
        class Bubble:
            def inner_text(self):
                return "Mensaje exacto"

        class Page:
            def query_selector_all(self, selector):
                return [Bubble()] if "msg-container" in selector else []

        self.assertTrue(
            sender.confirm_outgoing_message(
                Page(),
                "Mensaje exacto",
                baseline_count=0,
                timeout=0,
            )
        )

    def test_first_uncertain_send_aborts_batch(self):
        self.assertFalse(sender.must_abort_after_uncertain_send(0))
        self.assertTrue(sender.must_abort_after_uncertain_send(1))

    def test_exception_after_enter_is_never_retryable(self):
        self.assertEqual(sender.exception_send_state(False), "failed_retryable")
        self.assertEqual(sender.exception_send_state(True), "send_unknown")

    def test_test_send_uses_non_reconcilable_log_label(self):
        self.assertEqual(sender.send_log_label(True), "ENVIADO")
        self.assertEqual(sender.send_log_label(False), "ENVIADO_PRUEBA")

    def test_contact_is_reserved_before_navigation(self):
        with tempfile.TemporaryDirectory() as directory:
            registry = Path(directory) / "sent.json"

            self.assertTrue(reserve_contact(registry, "34611763411", "Lead A"))
            self.assertFalse(reserve_contact(registry, "34611763411", "Lead B"))

            data = json.loads(registry.read_text(encoding="utf-8"))
            self.assertEqual(data["enviados"]["34611763411"]["status"], "reserved")

    def test_retryable_contact_can_be_reserved_again(self):
        with tempfile.TemporaryDirectory() as directory:
            registry = Path(directory) / "sent.json"
            registry.write_text(
                json.dumps(
                    {
                        "enviados": {
                            "34611763411": {
                                "nombre": "Lead A",
                                "fecha": date.today().isoformat(),
                                "status": "failed_retryable",
                            }
                        },
                        "por_dia": {},
                    }
                ),
                encoding="utf-8",
            )

            self.assertTrue(reserve_contact(registry, "34611763411", "Lead A"))

    def test_retryable_phones_are_not_treated_as_contacted(self):
        registry = {
            "enviados": {
                "34611111111": {"status": "failed_retryable"},
                "34622222222": {"status": "sent"},
                "34633333333": {"status": "send_unknown"},
            }
        }

        self.assertEqual(
            sender.blocked_registry_phones(registry),
            {"34622222222", "34633333333"},
        )

    def test_prepared_batch_must_be_approved_and_today(self):
        with tempfile.TemporaryDirectory() as directory:
            batch = Path(directory) / "batch.json"
            batch.write_text(
                json.dumps(
                    {
                        "date": date.today().isoformat(),
                        "status": "approved",
                        "leads": [{"nombre": "A", "telefono": "34611763411"}],
                    }
                ),
                encoding="utf-8",
            )

            with patch.object(
                sender.health_check,
                "inspect_batch",
                return_value={"ok": True, "errors": []},
            ) as preflight:
                self.assertEqual(load_prepared_batch(batch)[0]["nombre"], "A")

            preflight.assert_called_once_with(batch, db_path=sender.CAMPAIGN_DB)

    def test_prepared_batch_fails_when_health_preflight_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            batch = Path(directory) / "batch.json"
            batch.write_text(
                json.dumps(
                    {
                        "date": date.today().isoformat(),
                        "status": "approved",
                        "leads": [{"nombre": "A", "telefono": "34611763411"}],
                    }
                ),
                encoding="utf-8",
            )

            with patch.object(
                sender.health_check,
                "inspect_batch",
                return_value={"ok": False, "errors": ["missing_closing_metadata"]},
            ):
                with self.assertRaisesRegex(ValueError, "preflight.*missing_closing_metadata"):
                    load_prepared_batch(batch)

    def test_sender_trusts_all_approved_batch_scores(self):
        approved = [
            {
                "nombre": "Premium",
                "telefono": "34611111111",
                "probability_score": 58,
                "idioma": "Espanol",
            },
            {
                "nombre": "Social local",
                "telefono": "34622222222",
                "probability_score": 31,
                "idioma": "Espanol",
            },
        ]
        with patch.object(sender, "load_prepared_batch", return_value=approved),                 patch.object(sender, "_topup_pool", return_value=[]):
            selected = cargar_candidatos(20, set())

        self.assertEqual([item["nombre"] for item in selected], ["Premium", "Social local"])

    def test_old_batch_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            batch = Path(directory) / "batch.json"
            batch.write_text(
                json.dumps(
                    {
                        "date": "2020-01-01",
                        "status": "approved",
                        "leads": [],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(ValueError):
                load_prepared_batch(batch)

    def test_daily_count_prefers_unique_sent_rows_over_stale_counter(self):
        today = date.today().isoformat()
        registry = {
            "enviados": {
                f"346000000{index:02d}": {
                    "nombre": f"Lead {index}",
                    "fecha": today,
                    "status": "sent",
                }
                for index in range(20)
            },
            "por_dia": {today: 11},
        }

        self.assertEqual(sender._enviados_hoy(registry), 20)

    def test_daily_count_can_decrease_when_counter_is_stale_high(self):
        today = date.today().isoformat()
        registry = {
            "enviados": {
                "34611111111": {"fecha": today, "status": "sent"},
            },
            "por_dia": {today: 20},
        }

        self.assertEqual(sender._enviados_hoy(registry), 1)

    def test_extra_test_batch_does_not_consume_daily_quota(self):
        self.assertEqual(
            sender.available_quota(
                requested=5,
                sent_today=0,
                count_toward_daily=False,
            ),
            5,
        )
        self.assertEqual(
            sender.available_quota(
                requested=20,
                sent_today=3,
                count_toward_daily=True,
            ),
            sender.TOPE_DIA - 3,
        )

    def test_test_send_is_registered_but_not_counted_as_daily(self):
        with tempfile.TemporaryDirectory() as directory:
            registry = Path(directory) / "sent.json"
            registry.write_text(
                json.dumps({"enviados": {}, "por_dia": {}}),
                encoding="utf-8",
            )
            stale_snapshot = {"enviados": {}, "por_dia": {}}
            with patch.object(sender, "ENVIADOS", registry):
                sender._anotar_envio(
                    stale_snapshot,
                    "34611111111",
                    "Lead prueba",
                    "Mensaje",
                    count_toward_daily=False,
                )

            stored = json.loads(registry.read_text(encoding="utf-8"))
            self.assertEqual(stored["enviados"]["34611111111"]["status"], "sent_test")
            self.assertEqual(sender._enviados_hoy(stored), 0)

    def test_record_send_merges_latest_registry_instead_of_overwriting_it(self):
        with tempfile.TemporaryDirectory() as directory:
            registry_path = Path(directory) / "sent.json"
            today = date.today().isoformat()
            registry_path.write_text(
                json.dumps(
                    {
                        "enviados": {
                            "34622222222": {
                                "nombre": "Lead B",
                                "fecha": today,
                                "status": "reserved",
                            }
                        },
                        "por_dia": {today: 0},
                    }
                ),
                encoding="utf-8",
            )
            stale_snapshot = {"enviados": {}, "por_dia": {today: 0}}

            with patch.object(sender, "ENVIADOS", registry_path):
                sender._anotar_envio(
                    stale_snapshot,
                    "34611111111",
                    "Lead A",
                    "Mensaje enviado.",
                )

            stored = json.loads(registry_path.read_text(encoding="utf-8"))
            self.assertIn("34622222222", stored["enviados"])
            self.assertEqual(stored["enviados"]["34611111111"]["status"], "sent")
            self.assertEqual(stored["por_dia"][today], 1)

    def test_only_lock_owner_can_release_the_whatsapp_lock(self):
        with tempfile.TemporaryDirectory() as directory:
            lock_path = Path(directory) / "wa.lock"
            with patch.object(wa_lock, "LOCK", lock_path):
                with patch.object(wa_lock.os, "getpid", return_value=111):
                    self.assertTrue(wa_lock.adquirir("sender"))
                with patch.object(wa_lock.os, "getpid", return_value=222):
                    wa_lock.liberar()
                    self.assertTrue(lock_path.exists())
                    with patch.object(wa_lock, "_pid_alive", return_value=True):
                        self.assertFalse(wa_lock.adquirir("other"))
                with patch.object(wa_lock.os, "getpid", return_value=111):
                    wa_lock.liberar()
                    self.assertFalse(lock_path.exists())

    def test_orchestrator_uses_the_same_daily_limit_as_sender(self):
        self.assertEqual(orquestador.WHATSAPP_DIA, sender.TOPE_DIA)

    def test_orchestrator_does_not_mark_zero_sends_as_completed(self):
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "state.json"
            state = {}
            result = {"ok": True, "enviados": 0, "cola": "lock ocupado"}
            with (
                patch.object(orquestador, "ESTADO", state_path),
                patch.object(orquestador, "_ejecutar", return_value=result),
                patch.object(orquestador.time, "sleep"),
            ):
                orquestador.tarea(
                    state,
                    "whatsapp",
                    "20 WhatsApp nuevos",
                    "enviar_whatsapp_directo.py",
                    "--enviar",
                    "20",
                    minimo_enviados=1,
                )

            self.assertNotIn("whatsapp", state)

    def test_registry_can_be_reconciled_from_unique_log_sends(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            log_path = root / "sender.log"
            registry_path = root / "sent.json"
            today = date.today().isoformat()
            log_path.write_text(
                "\n".join(
                    [
                        f"[{today} 09:00:00] [1/20] ENVIADO a Lead A (+351900000000) [alto | premium]",
                        f"[{today} 09:02:00] [2/20] ENVIADO a Lead B (+351900000000) [medio | premium]",
                        f"[{today} 09:04:00] [3/20] ENVIADO a Lead C (+351900000000) [alto | premium]",
                        f"[{today} 09:06:00] [sin WhatsApp] Lead D (+351900000000): número sin cuenta.",
                    ]
                ),
                encoding="utf-8",
            )
            registry_path.write_text(
                json.dumps({"enviados": {}, "por_dia": {today: 1}}),
                encoding="utf-8",
            )

            summary = sender.reconcile_registry_from_log(
                log_path=log_path,
                registry_path=registry_path,
                day=today,
            )

            stored = json.loads(registry_path.read_text(encoding="utf-8"))
            self.assertEqual(summary["unique_sent"], 2)
            self.assertEqual(summary["duplicate_events"], 1)
            self.assertEqual(stored["por_dia"][today], 2)
            self.assertEqual(stored["enviados"]["34611111111"]["status"], "sent")
            self.assertEqual(
                stored["enviados"]["34611111111"]["historical_names"],
                ["Lead A", "Lead C"],
            )

    def test_only_one_orchestrator_instance_can_run(self):
        with tempfile.TemporaryDirectory() as directory:
            lock_path = Path(directory) / "orquestador.lock"
            with patch.object(orquestador, "INSTANCE_LOCK", lock_path):
                with patch.object(orquestador.os, "getpid", return_value=111):
                    self.assertTrue(orquestador.adquirir_instancia())
                with (
                    patch.object(orquestador.os, "getpid", return_value=222),
                    patch.object(orquestador, "_pid_alive", return_value=True),
                ):
                    self.assertFalse(orquestador.adquirir_instancia())
                    self.assertFalse(orquestador.liberar_instancia())
                with patch.object(orquestador.os, "getpid", return_value=111):
                    self.assertTrue(orquestador.liberar_instancia())
                    self.assertFalse(lock_path.exists())


if __name__ == "__main__":
    unittest.main()
