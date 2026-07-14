# -*- coding: utf-8 -*-
"""Send five confirmed WhatsApp test messages without consuming the daily 20."""

from __future__ import annotations

from datetime import date

import enviar_whatsapp_directo as sender
from run_result import RunResult


TARGET = 5


def sent_test_today(registry=None):
    registry = registry if registry is not None else sender._registro()
    today = date.today().isoformat()
    return sum(
        1
        for item in registry.get("enviados", {}).values()
        if isinstance(item, dict)
        and item.get("fecha") == today
        and item.get("status") == "sent_test"
    )


def main() -> int:
    before = sent_test_today()
    requested = max(0, TARGET - before)
    if requested:
        sender.enviar_tanda(
            "enviar",
            requested,
            count_toward_daily=False,
        )
    confirmed = sent_test_today()
    complete = confirmed >= TARGET
    result = RunResult(
        status="completed" if complete else "partial",
        target=TARGET,
        minimum=TARGET,
        confirmed=confirmed,
        terminal=confirmed,
        remaining=max(0, TARGET - confirmed),
        reason_code="test_batch_confirmed" if complete else "more_test_sends_required",
        attempted=requested,
    )
    print(result.output_line())
    return 0 if complete else 2


if __name__ == "__main__":
    raise SystemExit(main())
