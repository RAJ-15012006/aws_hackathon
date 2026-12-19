"""Reusable dashboard summary panels for FogGuard AI."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

from components.interface import render_info_card, render_risk_badge
from core.risk_engine import ConnectionAssessment
from services.weather_service import WeatherReport


def render_journey_summary_strip(
    journey: dict[str, Any],
    assessment: ConnectionAssessment,
    weather: WeatherReport,
    dark_mode: bool = True,
) -> None:
    """Render top-level risk badge and 4 clear KPI cards."""
    render_risk_badge(assessment.risk_category, assessment.risk_score, dark_mode=dark_mode)

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_info_card(
            "Scheduled Layover",
            f"{assessment.scheduled_connection_minutes} min",
            "Overnight crossover" if assessment.is_overnight else "Same-day transfer",
        )
    with col2:
        render_info_card(
            "Expected Delay",
            f"{assessment.expected_delay_minutes} min",
            f"Remaining: {assessment.remaining_connection_minutes} min",
        )
    with col3:
        render_info_card(
            "Net Safety Margin",
            f"{assessment.safety_margin_minutes} min",
            f"Transfer time: {assessment.transfer_duration_minutes} min",
        )
    with col4:
        vis_txt = f"{weather.visibility_meters} m" if weather.visibility_meters is not None else "N/A"
        src_badge = "Simulated" if weather.is_simulated else ("Live API" if weather.data_source == "LIVE_OPENWEATHERMAP" else "Unavailable")
        render_info_card(
            f"Hub Weather ({weather.resolved_city})",
            f"{weather.condition} · {vis_txt}",
            f"{src_badge} · {weather.fog_alert_level}",
        )


def render_calculation_breakdown(assessment: ConnectionAssessment) -> None:
    """Display the transparent step-by-step calculation breakdown table."""
    st.subheader("Transparent Calculation Breakdown")
    df = pd.DataFrame(assessment.calculation_breakdown)
    st.dataframe(df, use_container_width=True, hide_index=True)
    st.caption(
        f"Configured thresholds: Tight Margin < {assessment.thresholds_used['tight_margin_minutes']} min | "
        f"Critical Risk = Scheduled Layover < Required Platform Transfer Time."
    )


def render_data_and_aws_badges(aws_status: dict[str, Any], weather: WeatherReport) -> None:
    """Display honest live-vs-simulated status indicators."""
    weather_tag = (
        "Weather: SIMULATED" if weather.is_simulated else (
            "Weather: LIVE (OpenWeatherMap)" if weather.data_source == "LIVE_OPENWEATHERMAP" else "Weather: UNAVAILABLE"
        )
    )
    bedrock_tag = (
        "AI Agents: AWS Bedrock (Strands)"
        if aws_status["bedrock"]["mode"] == "READY_FOR_BEDROCK"
        else "AI Agents: Strands Tool-Grounded Local Mode"
    )
    ddb_tag = (
        "Storage: AWS DynamoDB + Local"
        if aws_status["credentials_configured"]
        else "Storage: Local SQLite Fallback"
    )
    st.markdown(
        f'<span class="fg-pill">{weather_tag}</span>'
        f'<span class="fg-pill">{bedrock_tag}</span>'
        f'<span class="fg-pill">{ddb_tag}</span>'
        '<span class="fg-pill">Railway Schedule: User / Sample Input (No Live Feed Fabricated)</span>',
        unsafe_allow_html=True,
    )
