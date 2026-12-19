"""Journey data models, sample scenario loading, and multi-connection orchestration."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd

from config import SAMPLE_JOURNEYS_PATH, THRESHOLDS, RiskThresholds
from core.risk_engine import ConnectionAssessment, assess_connection, assess_multi_leg_journey
from core.validators import validate_connection_input


@dataclass
class JourneyConnectionInput:
    """Validated passenger journey between two trains at an interchange hub."""

    origin_station: str
    hub_station: str
    destination_station: str
    first_train_number: str
    first_train_name: str
    first_arrival_time: str
    connecting_train_number: str
    connecting_train_name: str
    connecting_departure_time: str
    transfer_duration_minutes: int
    expected_delay_minutes: int
    departure_day_offset: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MultiLegJourneyInput:
    """Optional multi-connection itinerary consisting of consecutive connections."""

    connections: list[JourneyConnectionInput]


def load_sample_journeys() -> pd.DataFrame:
    """Load curated winter railway sample journeys from data/sample_journeys.csv."""
    if not SAMPLE_JOURNEYS_PATH.exists():
        return pd.DataFrame()
    return pd.read_csv(SAMPLE_JOURNEYS_PATH, dtype={"first_train_number": str, "connecting_train_number": str})


def plan_and_assess_journey(
    journey: JourneyConnectionInput,
    thresholds: RiskThresholds = THRESHOLDS,
) -> tuple[dict[str, Any], ConnectionAssessment]:
    """Validate a single connection journey and compute its deterministic risk assessment."""
    normalized = validate_connection_input(
        origin_station=journey.origin_station,
        hub_station=journey.hub_station,
        destination_station=journey.destination_station,
        first_train_number=journey.first_train_number,
        first_train_name=journey.first_train_name,
        first_arrival_time=journey.first_arrival_time,
        connecting_train_number=journey.connecting_train_number,
        connecting_train_name=journey.connecting_train_name,
        connecting_departure_time=journey.connecting_departure_time,
        transfer_duration_minutes=journey.transfer_duration_minutes,
        expected_delay_minutes=journey.expected_delay_minutes,
        departure_day_offset=journey.departure_day_offset,
        thresholds=thresholds,
    )
    assessment = assess_connection(
        scheduled_connection_minutes=normalized["scheduled_connection_minutes"],
        expected_delay_minutes=normalized["expected_delay_minutes"],
        transfer_duration_minutes=normalized["transfer_duration_minutes"],
        is_overnight=normalized["is_overnight"],
        thresholds=thresholds,
    )
    return normalized, assessment


def plan_and_assess_multi_leg(
    multi_leg: MultiLegJourneyInput,
    thresholds: RiskThresholds = THRESHOLDS,
) -> dict[str, Any]:
    """Validate and assess all connections in a multi-train itinerary."""
    if not multi_leg.connections:
        raise ValueError("Multi-leg journey must contain at least one connection.")

    normalized_legs: list[dict[str, Any]] = []
    assessments: list[ConnectionAssessment] = []
    for leg in multi_leg.connections:
        norm, assessment = plan_and_assess_journey(leg, thresholds=thresholds)
        normalized_legs.append(norm)
        assessments.append(assessment)

    summary = assess_multi_leg_journey(assessments)
    summary["connections"] = normalized_legs
    return summary
