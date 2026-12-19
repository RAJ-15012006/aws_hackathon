"""Tests for weather API failure handling, Strands agents fallback, alerts, and Lambda handler."""

from __future__ import annotations

import json
import time
from unittest.mock import MagicMock, patch

from agents.decision_agent import answer_passenger_question, run_multi_agent_analysis
from components.charts import build_multi_leg_comparison_chart
from core.journey_planner import JourneyConnectionInput, plan_and_assess_journey
from services.aws_lambda_handler import lambda_handler
from services.aws_service import list_journey_records
from services.notification_service import evaluate_alert_triggers
from services.railway_service import compute_adjusted_transfer_duration
from services.weather_service import fetch_corridor_weather, fetch_weather_for_station


def test_weather_missing_key_uses_honest_simulation_or_unavailable():
    sim_report = fetch_weather_for_station(
        "Kanpur Central (CNB)", api_key="", allow_simulation_fallback=True
    )
    assert sim_report.is_simulated is True
    assert sim_report.data_source == "SIMULATED_WINTER_WEATHER"
    assert sim_report.resolved_city == "Kanpur"

    unavail_report = fetch_weather_for_station(
        "Kanpur Central (CNB)", api_key="", allow_simulation_fallback=False
    )
    assert unavail_report.is_simulated is False
    assert unavail_report.data_source == "API_UNAVAILABLE"
    assert unavail_report.temperature_c is None


def test_weather_api_failure_handled_gracefully():
    with patch("services.weather_service.requests.get", side_effect=RuntimeError("Network timeout")):
        report = fetch_weather_for_station(
            "New Delhi (NDLS)", api_key="dummy-test-key", allow_simulation_fallback=False
        )
        assert report.data_source == "API_UNAVAILABLE"
        assert report.is_stale is True
        assert "Network timeout" in (report.error_message or "")


def test_weather_stale_observation_detected():
    stale_epoch = int(time.time()) - 4000  # > 60 minutes old
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "name": "Kanpur",
        "dt": stale_epoch,
        "visibility": 350,
        "main": {"temp": 7.5, "humidity": 92},
        "weather": [{"main": "Fog", "description": "dense fog"}],
    }
    with patch("services.weather_service.requests.get", return_value=mock_resp):
        report = fetch_weather_for_station(
            "Kanpur Central (CNB)", api_key="dummy-test-key", allow_simulation_fallback=False
        )
        assert report.data_source == "LIVE_OPENWEATHERMAP"
        assert report.is_simulated is False
        assert report.is_stale is True
        assert report.fog_alert_level == "FOG_LOW_VISIBILITY"


def test_multi_agent_strands_pipeline_and_bedrock_failure_fallback():
    inp = JourneyConnectionInput(
        origin_station="New Delhi (NDLS)",
        hub_station="Kanpur Central (CNB)",
        destination_station="Lucknow NR (LKO)",
        first_train_number="12004",
        first_train_name="Swarna Shatabdi",
        first_arrival_time="12:40",
        connecting_train_number="12180",
        connecting_train_name="Agra Intercity",
        connecting_departure_time="13:25",
        transfer_duration_minutes=15,
        expected_delay_minutes=20,
    )
    journey, assessment = plan_and_assess_journey(inp)
    weather = fetch_weather_for_station("Kanpur Central (CNB)", api_key="", allow_simulation_fallback=True)

    # Simulate Bedrock being unavailable or failing -> must fall back cleanly to Strands @tool execution
    with patch("agents.runtime.build_bedrock_model", side_effect=RuntimeError("Bedrock auth unavailable")):
        report = run_multi_agent_analysis(
            journey=journey,
            assessment=assessment,
            weather_report=weather,
            prefer_bedrock=True,
        )

    assert len(report.execution_traces) == 5
    assert report.delay_risk.risk_category == assessment.risk_category
    assert report.delay_risk.safety_margin_minutes == assessment.safety_margin_minutes
    assert report.final_decision.risk_score == assessment.risk_score

    reply, _ = answer_passenger_question(
        question="What happens if my first train is delayed by 30 minutes?",
        journey=journey,
        assessment=assessment,
        weather_report=weather,
        multi_agent_report=report,
        prefer_bedrock=False,
    )
    assert reply.used_delay_minutes == 30
    assert reply.simulated_risk_category == "MEDIUM RISK"


def test_alert_triggers_and_lambda_handler():
    inp = JourneyConnectionInput(
        origin_station="Delhi",
        hub_station="Kanpur",
        destination_station="Lucknow",
        first_train_number="12004",
        first_train_name="Shatabdi",
        first_arrival_time="12:40",
        connecting_train_number="12180",
        connecting_train_name="Intercity",
        connecting_departure_time="13:25",
        transfer_duration_minutes=15,
        expected_delay_minutes=35,
    )
    journey, assessment = plan_and_assess_journey(inp)
    weather = fetch_weather_for_station(
        "Kanpur",
        api_key="",
        force_simulation=True,
        simulation_preset="Dense Winter Fog (Simulated)",
    )
    triggers = evaluate_alert_triggers(
        journey=journey,
        assessment=assessment,
        weather=weather,
        previous_delay_minutes=10,
    )
    reasons = {t.trigger_reason for t in triggers}
    assert "HIGH_CONNECTION_RISK" in reasons
    assert "SIGNIFICANT_DELAY_CHANGE" in reasons
    assert "FOG_VISIBILITY_WARNING" in reasons

    lambda_resp = lambda_handler(inp.to_dict())
    assert lambda_resp["statusCode"] == 200
    body = json.loads(lambda_resp["body"])
    assert body["assessment"]["risk_category"] == "HIGH RISK"


def test_corridor_weather_mobility_profiles_and_multi_leg_chart():
    corridor = fetch_corridor_weather(
        "New Delhi (NDLS)",
        "Kanpur Central (CNB)",
        api_key="",
        force_simulation=True,
        simulation_preset="Dense Winter Fog (Simulated)",
    )
    assert corridor["worst_fog_alert_level"] == "DENSE_FOG"
    assert corridor["advisory_stress_delay_minutes"] == 30

    assert compute_adjusted_transfer_duration(15, "Standard / Solo Traveller (+0 min)") == 15
    assert compute_adjusted_transfer_duration(15, "Family / Heavy Luggage (+10 min)") == 25
    assert compute_adjusted_transfer_duration(15, "Senior Citizen / Wheelchair Assistance (+15 min)") == 30

    fig = build_multi_leg_comparison_chart(
        [{"hub_station": "Kanpur (CNB)"}, {"hub_station": "Patna (PNBE)"}],
        [
            {"safety_margin_minutes": 15, "risk_score": 44, "risk_category": "MEDIUM RISK"},
            {"safety_margin_minutes": -10, "risk_score": 80, "risk_category": "HIGH RISK"},
        ],
    )
    assert len(fig.data) == 2


def test_dynamodb_read_back_when_configured():
    mock_table = MagicMock()
    mock_table.scan.return_value = {
        "Items": [
            {
                "journey_id": "ddb-001",
                "created_at_utc": "2026-12-19 12:00:00 UTC",
                "origin_station": "NDLS",
                "hub_station": "CNB",
                "destination_station": "LKO",
                "risk_category": "MEDIUM RISK",
                "risk_score": 52,
                "expected_delay_minutes": 20,
                "safety_margin_minutes": 10,
                "payload_json": "{}",
            }
        ]
    }
    mock_ddb = MagicMock()
    mock_ddb.Table.return_value = mock_table
    mock_session = MagicMock()
    mock_session.resource.return_value = mock_ddb

    with patch("services.aws_service.CONFIG") as mock_cfg, patch(
        "services.aws_service._create_boto_session", return_value=mock_session
    ):
        mock_cfg.has_aws_credentials = True
        mock_cfg.dynamodb_journeys_table = "FogGuardJourneys"
        rows = list_journey_records(limit=10, use_aws=True)
        assert len(rows) == 1
        assert rows[0]["journey_id"] == "ddb-001"
        assert rows[0]["persistence_backend"] == "AWS_DYNAMODB"
