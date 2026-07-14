# -*- coding: utf-8 -*-
"""Structured worker results used by the AstroNexo orchestrator."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass


RESULT_PREFIX = "ASTRONEXO_RESULT:"


@dataclass(frozen=True)
class RunResult:
    status: str
    target: int
    minimum: int
    confirmed: int
    terminal: int
    remaining: int
    reason_code: str = ""
    attempted: int = 0
    invalid: int = 0
    failed: int = 0
    unknown: int = 0

    def is_complete(self) -> bool:
        if self.confirmed >= self.target and self.status == "completed":
            return True
        return bool(
            self.status == "completed_degraded"
            and self.confirmed >= self.minimum
            and self.confirmed < self.target
            and self.remaining == 0
            and self.reason_code == "candidate_pool_exhausted"
        )

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, sort_keys=True)

    @classmethod
    def from_json(cls, value: str) -> "RunResult":
        return cls(**json.loads(value))

    def output_line(self) -> str:
        return RESULT_PREFIX + self.to_json()


def parse_result(output: str) -> RunResult | None:
    for line in reversed(str(output or "").splitlines()):
        if line.startswith(RESULT_PREFIX):
            return RunResult.from_json(line[len(RESULT_PREFIX) :])
    return None
