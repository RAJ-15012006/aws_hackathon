"""
Deployable AWS Lambda handler for scheduled connection risk monitoring via Amazon EventBridge.

Trigger: EventBridge Scheduler / Rule -> AWS Lambda -> FogGuard Core Engine + Weather + Amazon SNS
"""

from __future__ import annotations

import json
from typing import Any

from core.journey_planner import JourneyConnectionInput, plan_and_assess_journey
from services.notification_service import dispatch_alerts
from services.weather_service import fetch_weather_for_station


def lambda_handler(event: dict[str, Any], context: Any = None) -> dict[str, Any]:
    """
    AWS Lambda entrypoint for automated winter railway connection checks.

    Expects an EventBridge/API event payload containing journey fields.
    """
    try:
        journey_input = JourneyConnectionInput(
            origin_station=event["origin_station"],
            hub_station=event["hub_station"],
            destination_station=event["destination_station"],
            first_train_number=str(event["first_train_number"]),
            first_train_name=event["first_train_name"],
            first_arrival_time=event["first_arrival_time"],
            connecting_train_number=str(event["connecting_train_number"]),
            connecting_train_name=event["connecting_train_name"],
            connecting_departure_time=event["connecting_departure_time"],
            transfer_duration_minutes=int(event["transfer_duration_minutes"]),
            expected_delay_minutes=int(event.get("expected_delay_minutes", 0)),
        )
        normalized, assessment = plan_and_assess_journey(journey_input)
        weather = fetch_weather_for_station(
            normalized["hub_station"],
            allow_simulation_fallback=True,
        )
        alerts = dispatch_alerts(
            journey=normalized,
            assessment=assessment,
            weather=weather,
            emit_eventbridge=False,
        )
        return {
            "statusCode": 200,
            "body": json.dumps(
                {
                    "journey": normalized,
                    "assessment": assessment.to_dict(),
                    "weather": weather.to_dict(),
                    "alerts_dispatched": alerts,
                }
            ),
        }
    except Exception as exc:
        return {
            "statusCode": 400,
            "body": json.dumps({"error": str(exc)}),
        }
