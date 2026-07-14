import unittest
from unittest.mock import patch

import canary_whatsapp
from run_result import parse_result


class CanaryTests(unittest.TestCase):
    def test_canary_prefers_verified_high_ticket_clinic(self):
        phone = canary_whatsapp.select_canary_phone(
            [
                {
                    "telefono": "351911111111",
                    "mensaje": "A",
                    "ticket": "alto",
                    "nicho": "inmobiliaria_premium",
                    "web_status": "needs_refresh",
                    "web_confidence": 0.92,
                    "commercial_priority_score": 52,
                },
                {
                    "telefono": "34622222222",
                    "mensaje": "B",
                    "ticket": "alto",
                    "nicho": "clinica_medica",
                    "web_status": "needs_refresh",
                    "web_confidence": 0.92,
                    "commercial_priority_score": 51,
                },
            ]
        )

        self.assertEqual(phone, "34622222222")

    @patch(
        "canary_whatsapp.sender.load_prepared_batch",
        return_value=[{"telefono": "34622222222", "mensaje": "Mensaje"}],
    )
    @patch("canary_whatsapp.sender.enviar_tanda")
    @patch("canary_whatsapp.sender._registro", return_value={})
    @patch("canary_whatsapp.sender._enviados_hoy", side_effect=[0, 1])
    def test_one_new_confirmation_completes_canary(
        self, _count, _registry, _send, _batch
    ):
        with patch("builtins.print") as output:
            code = canary_whatsapp.main()

        self.assertEqual(code, 0)
        result = parse_result(output.call_args_list[-1].args[0])
        self.assertTrue(result.is_complete())
        self.assertEqual(result.target, 1)

    @patch(
        "canary_whatsapp.sender.load_prepared_batch",
        return_value=[{"telefono": "34622222222", "mensaje": "Mensaje"}],
    )
    @patch("canary_whatsapp.sender.enviar_tanda")
    @patch("canary_whatsapp.sender._registro", return_value={})
    @patch("canary_whatsapp.sender._enviados_hoy", side_effect=[0, 0])
    def test_no_new_confirmation_blocks_canary(
        self, _count, _registry, _send, _batch
    ):
        with patch("builtins.print"):
            code = canary_whatsapp.main()

        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
