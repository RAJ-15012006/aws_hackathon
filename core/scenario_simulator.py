"""Deterministic delay scenario simulator for sensitivity analysis."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable

import pandas as pd

from config import THRESHOLDS, RiskThresholds
from core.risk_engine import ConnectionAssessment, assess_connection

DEFAULT_DELAY_SCENARIOS = [0, 15, 30, 45, 60]


@dataclass(frozen=True)
class ScenarioResult:
    """Single simulated delay outcome."""

    delay_minutes: int
    remaining_connection_minutes: int
    safety_margin_minutes: int
    connection_feasible: bool
    risk_category: str
    risk_score: int
    is_custom: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ScenarioSuite:
    """Full comparison suite across standard and custom delay scenarios."""

    scheduled_connection_minutes: int
    transfer_duration_minutes: int
    max_tolerable_delay_minutes: int
    safe_delay_limit_minutes: int
    scenarios: list[ScenarioResult]

    def to_dataframe(self) -> pd.DataFrame:
        return pd.DataFrame([s.to_dict() for s in self.scenarios])


def simulate_delay_scenarios(
    *,
    scheduled_connection_minutes: int,
    transfer_duration_minutes: int,
    is_overnight: bool = False,
    custom_delay_minutes: int | None = None,
    preset_delays: Iterable[int] = DEFAULT_DELAY_SCENARIOS,
    thresholds: RiskThresholds = THRESHOLDS,
) -> ScenarioSuite:
    """Simulate connection outcomes across 0, 15, 30, 45, 60 min + optional custom delay."""
    if custom_delay_minutes is not None and custom_delay_minutes < 0:
        raise ValueError("custom_delay_minutes cannot be negative.")

    preset_set = {int(d) for d in preset_delays if d >= 0}
    all_delays = sorted(preset_set | ({int(custom_delay_minutes)} if custom_delay_minutes is not None else set()))

    results: list[ScenarioResult] = []
    for delay in all_delays:
        assessment: ConnectionAssessment = assess_connection(
            scheduled_connection_minutes=scheduled_connection_minutes,
            expected_delay_minutes=delay,
            transfer_duration_minutes=transfer_duration_minutes,
            is_overnight=is_overnight,
            thresholds=thresholds,
        )
        results.append(
            ScenarioResult(
                delay_minutes=delay,
                remaining_connection_minutes=assessment.remaining_connection_minutes,
                safety_margin_minutes=assessment.safety_margin_minutes,
                connection_feasible=assessment.connection_feasible,
                risk_category=assessment.risk_category,
                risk_score=assessment.risk_score,
                is_custom=(custom_delay_minutes is not None and delay == int(custom_delay_minutes) and delay not in preset_set),
            )
        )

    max_tolerable = max(0, scheduled_connection_minutes - transfer_duration_minutes)
    safe_limit = max(0, scheduled_connection_minutes - transfer_duration_minutes - thresholds.tight_margin_minutes)

    return ScenarioSuite(
        scheduled_connection_minutes=scheduled_connection_minutes,
        transfer_duration_minutes=transfer_duration_minutes,
        max_tolerable_delay_minutes=max_tolerable,
        safe_delay_limit_minutes=safe_limit,
        scenarios=results,
    )
