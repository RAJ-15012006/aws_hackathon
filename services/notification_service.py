"""Passenger alert rule engine and notification dispatcher."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

from config import THRESHOLDS
from core.risk_engine import ConnectionAssessment, RiskCategory
from services.aws_service import (
    emit_eventbridge_risk_event,
    publish_sns_alert,
    save_alert_record,
)
from services.weather_service import WeatherReport


@dataclass(frozen=True)
class AlertTrigger:
    """Evaluated alert condition for a journey."""

    severity: str
    trigger_reason: str
    message: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def evaluate_alert_triggers(
    *,
    journey: dict[str, Any],
    assessment: ConnectionAssessment,
    weather: WeatherReport | None = None,
    previous_delay_minutes: int | None = None,
) -> list[AlertTrigger]:
    """Evaluate deterministic rules for passenger alerts."""
    triggers: list[AlertTrigger] = []
    route_label = (
        f"{journey.get('first_train_number', '')} -> {journey.get('connecting_train_number', '')} "
        f"at {journey.get('hub_station', 'Interchange')}"
    )

    if assessment.risk_category == RiskCategory.CRITICAL.value:
        triggers.append(
            AlertTrigger(
                severity="CRITICAL",
                trigger_reason="CRITICAL_CONNECTION_RISK",
                message=(
                    f"CRITICAL ALERT for {route_label}: Scheduled layover ({assessment.scheduled_connection_minutes} min) "
                    f"is shorter than required platform transfer ({assessment.transfer_duration_minutes} min) even at 0 delay."
                ),
            )
        )
    elif assessment.risk_category == RiskCategory.HIGH.value:
        triggers.append(
            AlertTrigger(
                severity="HIGH",
                trigger_reason="HIGH_CONNECTION_RISK",
                message=(
                    f"HIGH RISK ALERT for {route_label}: With {assessment.expected_delay_minutes} min delay, "
                    f"net safety margin is {assessment.safety_margin_minutes} min. Connection may be missed."
                ),
            )
        )

    if previous_delay_minutes is not None:
        delta = assessment.expected_delay_minutes - previous_delay_minutes
        if abs(delta) >= THRESHOLDS.delay_alert_delta_minutes:
            direction = "increased" if delta > 0 else "decreased"
            triggers.append(
                AlertTrigger(
                    severity="WARNING" if delta > 0 else "INFO",
                    trigger_reason="SIGNIFICANT_DELAY_CHANGE",
                    message=(
                        f"Delay assumption {direction} by {abs(delta)} min "
                        f"({previous_delay_minutes} -> {assessment.expected_delay_minutes} min) for {route_label}."
                    ),
                )
            )

    if weather is not None and weather.fog_alert_level in ("DENSE_FOG", "FOG_LOW_VISIBILITY"):
        vis_str = f"{weather.visibility_meters} m" if weather.visibility_meters is not None else "low visibility"
        source_tag = "SIMULATED" if weather.is_simulated else "LIVE"
        triggers.append(
            AlertTrigger(
                severity="WARNING",
                trigger_reason="FOG_VISIBILITY_WARNING",
                message=(
                    f"Weather Alert ({source_tag}) near {weather.resolved_city}: {weather.fog_alert_level} "
                    f"(Visibility: {vis_str}, Condition: {weather.description})."
                ),
            )
        )

    return triggers


def dispatch_alerts(
    *,
    journey: dict[str, Any],
    assessment: ConnectionAssessment,
    weather: WeatherReport | None = None,
    previous_delay_minutes: int | None = None,
    emit_eventbridge: bool = False,
) -> list[dict[str, Any]]:
    """Evaluate triggers, attempt SNS/EventBridge delivery when configured, and persist records."""
    triggers = evaluate_alert_triggers(
        journey=journey,
        assessment=assessment,
        weather=weather,
        previous_delay_minutes=previous_delay_minutes,
    )

    dispatched: list[dict[str, Any]] = []
    for trig in triggers:
        sns_res = publish_sns_alert(
            subject=f"[FogGuard AI - {trig.severity}] {trig.trigger_reason}",
            message=trig.message,
            metadata={"risk_category": assessment.risk_category, "trigger": trig.trigger_reason},
        )
        saved = save_alert_record(
            severity=trig.severity,
            trigger_reason=trig.trigger_reason,
            message=trig.message,
            delivery_mode=sns_res["delivery_mode"],
            payload={
                "journey": journey,
                "risk_category": assessment.risk_category,
                "risk_score": assessment.risk_score,
                "sns_result": sns_res,
            },
        )
        saved["sns_note"] = sns_res.get("error")
        dispatched.append(saved)

    if emit_eventbridge and triggers:
        eb_res = emit_eventbridge_risk_event(
            {
                "hub_station": journey.get("hub_station"),
                "risk_category": assessment.risk_category,
                "risk_score": assessment.risk_score,
                "trigger_count": len(triggers),
            }
        )
        for item in dispatched:
            item["eventbridge_mode"] = eb_res.get("mode")

    return dispatched
