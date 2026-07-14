# -*- coding: utf-8 -*-
"""Pure replenishment policy for daily outreach campaigns."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ReplenishmentDecision:
    required: bool
    requested: int
    may_finish_degraded: bool
    reason: str


def decide_replenishment(
    *,
    confirmed: int,
    sendable: int,
    source_exhausted: bool,
    target: int = 20,
    minimum: int = 15,
    reserve_size: int = 5,
) -> ReplenishmentDecision:
    confirmed = max(0, int(confirmed))
    sendable = max(0, int(sendable))
    target = max(1, int(target))
    minimum = max(1, min(int(minimum), target))
    reserve_size = max(0, int(reserve_size))

    if confirmed >= target:
        return ReplenishmentDecision(False, 0, False, "target_reached")

    missing_target = target - confirmed
    if source_exhausted and sendable == 0 and confirmed >= minimum:
        return ReplenishmentDecision(False, 0, True, "candidate_pool_exhausted")

    desired_pool = missing_target + (0 if source_exhausted else reserve_size)
    requested = max(0, desired_pool - sendable)
    if confirmed < minimum:
        requested = max(requested, missing_target - sendable)

    if requested:
        reason = "minimum_not_reachable" if confirmed + sendable < minimum else "target_at_risk"
        return ReplenishmentDecision(True, requested, False, reason)
    return ReplenishmentDecision(False, 0, False, "pool_sufficient")
