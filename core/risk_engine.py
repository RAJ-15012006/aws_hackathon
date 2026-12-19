"""Deterministic Python Connection Risk Engine for FogGuard AI."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from enum import Enum
from typing import Any

from config import THRESHOLDS, RiskThresholds


class RiskCategory(str, Enum):
    """Transparent railway connection risk categories."""

    LOW = "LOW RISK"
    MEDIUM = "MEDIUM RISK"
    HIGH = "HIGH RISK"
    CRITICAL = "CRITICAL RISK"


RISK_CATEGORY_DESCRIPTIONS: dict[RiskCategory, str] = {
    RiskCategory.LOW: "The passenger has sufficient time for the transfer.",
    RiskCategory.MEDIUM: "The connection is tight and requires preparation.",
    RiskCategory.HIGH: "The connection may be missed under the entered delay scenario.",
    RiskCategory.CRITICAL: (
        "The available transfer time is insufficient even before considering additional delay."
    ),
}


@dataclass(frozen=True)
class ConnectionAssessment:
    """Deterministic connection risk calculation output with full math breakdown."""

    scheduled_connection_minutes: int
    expected_delay_minutes: int
    remaining_connection_minutes: int
    transfer_duration_minutes: int
    safety_margin_minutes: int
    max_tolerable_delay_minutes: int
    connection_feasible: bool
    risk_category: str
    risk_score: int
    risk_summary: str
    is_overnight: bool
    calculation_breakdown: list[dict[str, Any]]
    thresholds_used: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _compute_deterministic_risk_score(
    *,
    category: RiskCategory,
    scheduled_connection_minutes: int,
    transfer_duration_minutes: int,
    safety_margin_minutes: int,
    tight_margin_minutes: int,
) -> int:
    """Compute an exact, repeatable 0-100 risk score from deterministic margins."""
    if category == RiskCategory.CRITICAL:
        deficit = max(0, transfer_duration_minutes - scheduled_connection_minutes)
        return min(100, 95 + min(5, deficit))

    if category == RiskCategory.HIGH:
        deficit = abs(safety_margin_minutes)
        return min(94, 70 + min(24, deficit))

    if category == RiskCategory.MEDIUM:
        span = max(1, tight_margin_minutes)
        ratio = min(1.0, max(0.0, safety_margin_minutes / span))
        return int(round(69 - ratio * 34))

    # LOW RISK: margin >= tight_margin_minutes
    surplus = max(0, safety_margin_minutes - tight_margin_minutes)
    return max(5, int(round(34 - min(29.0, surplus * 0.65))))


def assess_connection(
    *,
    scheduled_connection_minutes: int,
    expected_delay_minutes: int,
    transfer_duration_minutes: int,
    is_overnight: bool = False,
    thresholds: RiskThresholds = THRESHOLDS,
) -> ConnectionAssessment:
    """
    Evaluate railway connection feasibility and risk deterministically.

    Rules:
    - remaining_connection_minutes = scheduled_connection_minutes - expected_delay_minutes
    - safety_margin_minutes = remaining_connection_minutes - transfer_duration_minutes
    - CRITICAL RISK: scheduled_connection_minutes < transfer_duration_minutes
      (insufficient even at 0 delay)
    - HIGH RISK: scheduled_connection_minutes >= transfer_duration_minutes and safety_margin_minutes < 0
    - MEDIUM RISK: 0 <= safety_margin_minutes < thresholds.tight_margin_minutes
    - LOW RISK: safety_margin_minutes >= thresholds.tight_margin_minutes
    """
    if scheduled_connection_minutes < 0:
        raise ValueError("scheduled_connection_minutes must be >= 0")
    if expected_delay_minutes < 0:
        raise ValueError("expected_delay_minutes must be >= 0")
    if transfer_duration_minutes < 0:
        raise ValueError("transfer_duration_minutes must be >= 0")

    remaining = scheduled_connection_minutes - expected_delay_minutes
    safety_margin = remaining - transfer_duration_minutes
    max_tolerable_delay = max(0, scheduled_connection_minutes - transfer_duration_minutes)

    if scheduled_connection_minutes < transfer_duration_minutes:
        category = RiskCategory.CRITICAL
        feasible = False
    elif safety_margin < 0:
        category = RiskCategory.HIGH
        feasible = False
    elif safety_margin < thresholds.tight_margin_minutes:
        category = RiskCategory.MEDIUM
        feasible = True
    else:
        category = RiskCategory.LOW
        feasible = True

    risk_score = _compute_deterministic_risk_score(
        category=category,
        scheduled_connection_minutes=scheduled_connection_minutes,
        transfer_duration_minutes=transfer_duration_minutes,
        safety_margin_minutes=safety_margin,
        tight_margin_minutes=thresholds.tight_margin_minutes,
    )

    breakdown = [
        {
            "step": 1,
            "metric": "Scheduled Connection Time",
            "formula": "Connecting Departure - First Arrival" + (" (+24h overnight)" if is_overnight else ""),
            "value": f"{scheduled_connection_minutes} min",
            "notes": "Overnight midnight crossover applied." if is_overnight else "Same-day schedule.",
        },
        {
            "step": 2,
            "metric": "Expected Incoming Delay",
            "formula": "User / Scenario Delay Assumption",
            "value": f"{expected_delay_minutes} min",
            "notes": "Applied to first train arrival.",
        },
        {
            "step": 3,
            "metric": "Remaining Connection Time",
            "formula": f"{scheduled_connection_minutes} - {expected_delay_minutes}",
            "value": f"{remaining} min",
            "notes": "Time left before connecting train departs." if remaining >= 0 else "First train arrives after connecting departure.",
        },
        {
            "step": 4,
            "metric": "Required Platform Transfer Time",
            "formula": "Station Footbridge / Escalator / Luggage Transfer",
            "value": f"{transfer_duration_minutes} min",
            "notes": "Minimum transfer time needed at interchange station.",
        },
        {
            "step": 5,
            "metric": "Net Safety Margin",
            "formula": f"{remaining} - {transfer_duration_minutes}",
            "value": f"{safety_margin} min",
            "notes": (
                f"Buffer >= {thresholds.tight_margin_minutes} min threshold (Safe)"
                if safety_margin >= thresholds.tight_margin_minutes
                else (
                    f"Tight buffer (0 to {thresholds.tight_margin_minutes - 1} min)"
                    if safety_margin >= 0
                    else f"Shortfall of {abs(safety_margin)} min"
                )
            ),
        },
        {
            "step": 6,
            "metric": "Risk Classification & Score",
            "formula": f"Tight Threshold = {thresholds.tight_margin_minutes} min",
            "value": f"{category.value} ({risk_score}/100)",
            "notes": RISK_CATEGORY_DESCRIPTIONS[category],
        },
    ]

    return ConnectionAssessment(
        scheduled_connection_minutes=scheduled_connection_minutes,
        expected_delay_minutes=expected_delay_minutes,
        remaining_connection_minutes=remaining,
        transfer_duration_minutes=transfer_duration_minutes,
        safety_margin_minutes=safety_margin,
        max_tolerable_delay_minutes=max_tolerable_delay,
        connection_feasible=feasible,
        risk_category=category.value,
        risk_score=risk_score,
        risk_summary=RISK_CATEGORY_DESCRIPTIONS[category],
        is_overnight=is_overnight,
        calculation_breakdown=breakdown,
        thresholds_used={
            "tight_margin_minutes": thresholds.tight_margin_minutes,
            "comfortable_margin_minutes": thresholds.comfortable_margin_minutes,
        },
    )


def assess_multi_leg_journey(
    leg_assessments: list[ConnectionAssessment],
) -> dict[str, Any]:
    """Aggregate deterministic risk across multiple train-to-train connections."""
    if not leg_assessments:
        raise ValueError("At least one connection leg assessment is required.")

    severity_rank = {
        RiskCategory.LOW.value: 1,
        RiskCategory.MEDIUM.value: 2,
        RiskCategory.HIGH.value: 3,
        RiskCategory.CRITICAL.value: 4,
    }

    worst_leg_idx = max(
        range(len(leg_assessments)),
        key=lambda idx: (
            severity_rank.get(leg_assessments[idx].risk_category, 0),
            leg_assessments[idx].risk_score,
        ),
    )
    worst = leg_assessments[worst_leg_idx]
    overall_feasible = all(leg.connection_feasible for leg in leg_assessments)

    return {
        "total_connections": len(leg_assessments),
        "overall_feasible": overall_feasible,
        "overall_risk_category": worst.risk_category,
        "overall_risk_score": worst.risk_score,
        "bottleneck_connection_index": worst_leg_idx + 1,
        "minimum_safety_margin_minutes": min(leg.safety_margin_minutes for leg in leg_assessments),
        "leg_assessments": [leg.to_dict() for leg in leg_assessments],
    }
