"""Agent 3: Weather Intelligence Agent using AWS Strands Agents."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel
from strands import tool

from agents.runtime import run_strands_agent_with_fallback
from services.weather_service import WeatherReport, fetch_weather_for_station


class WeatherIntelligenceOutput(BaseModel):
    """Structured interpretation of station weather, fog level, and data freshness."""

    resolved_city: str
    data_source: str
    is_simulated: bool
    is_stale: bool
    fog_alert_level: str
    visibility_meters: int | None
    weather_summary: str
    operational_fog_impact: str


def _interpret_weather_report(report: WeatherReport) -> dict[str, Any]:
    vis_txt = f"{report.visibility_meters} m" if report.visibility_meters is not None else "unavailable"
    temp_txt = f"{report.temperature_c:.1f}°C" if report.temperature_c is not None else "N/A"
    hum_txt = f"{report.humidity_pct}%" if report.humidity_pct is not None else "N/A"
    source_label = "SIMULATED" if report.is_simulated else report.data_source

    if report.data_source == "API_UNAVAILABLE":
        summary = f"Weather data for {report.resolved_city} is unavailable ({report.error_message})."
        impact = "Cannot confirm fog or visibility conditions; rely on passenger delay assumptions and official station alerts."
    else:
        stale_note = " [STALE DATA >30m]" if report.is_stale else ""
        summary = (
            f"[{source_label}{stale_note}] {report.resolved_city}: {report.condition} ({report.description}), "
            f"Temp {temp_txt}, Humidity {hum_txt}, Visibility {vis_txt} at {report.observation_timestamp_utc}."
        )
        if report.fog_alert_level == "DENSE_FOG":
            impact = "Dense fog (<200m visibility): high likelihood of rail speed restrictions and cascading incoming delays."
        elif report.fog_alert_level == "FOG_LOW_VISIBILITY":
            impact = "Low visibility fog (<1000m): expect cautious signal spacing and potential arrival slippage."
        elif report.fog_alert_level == "MODERATE_HAZE_MIST":
            impact = "Moderate winter mist/haze: minor operational caution; monitor train arrival updates."
        else:
            impact = "Clear visibility at interchange hub; weather is not adding extra fog disruption risk."

    return {
        "resolved_city": report.resolved_city,
        "data_source": report.data_source,
        "is_simulated": report.is_simulated,
        "is_stale": report.is_stale,
        "fog_alert_level": report.fog_alert_level,
        "visibility_meters": report.visibility_meters,
        "weather_summary": summary,
        "operational_fog_impact": impact,
    }


@tool
def inspect_station_weather_tool(
    station_name: str,
    simulation_preset: str = "Moderate Mist / Haze (Simulated)",
    force_simulation: bool = False,
) -> str:
    """Retrieve and interpret live or clearly labelled simulated weather and visibility for a railway hub."""
    report = fetch_weather_for_station(
        station_name,
        allow_simulation_fallback=True,
        simulation_preset=simulation_preset,
        force_simulation=force_simulation,
    )
    return json.dumps(_interpret_weather_report(report))


def run_weather_intelligence_agent(
    *,
    hub_station: str,
    weather_report: WeatherReport | None = None,
    simulation_preset: str = "Moderate Mist / Haze (Simulated)",
    force_simulation: bool = False,
    prefer_bedrock: bool = True,
) -> tuple[WeatherIntelligenceOutput, dict[str, Any]]:
    """Run the Weather Intelligence Agent for the interchange hub."""

    def _fallback() -> WeatherIntelligenceOutput:
        if weather_report is not None:
            return WeatherIntelligenceOutput(**_interpret_weather_report(weather_report))
        raw = inspect_station_weather_tool(
            station_name=hub_station,
            simulation_preset=simulation_preset,
            force_simulation=force_simulation,
        )
        return WeatherIntelligenceOutput(**json.loads(raw))

    prompt = (
        f"Call `inspect_station_weather_tool` for station_name='{hub_station}', "
        f"simulation_preset='{simulation_preset}', force_simulation={force_simulation}. "
        "Explicitly preserve whether the source is live or simulated."
    )

    return run_strands_agent_with_fallback(
        agent_name="WeatherIntelligenceAgent",
        system_prompt=(
            "You are the FogGuard AI Weather Intelligence Agent. Never fabricate weather observations. "
            "Always call `inspect_station_weather_tool` and clearly report simulated vs live status."
        ),
        prompt=prompt,
        tools=[inspect_station_weather_tool],
        output_schema=WeatherIntelligenceOutput,
        deterministic_fallback=_fallback,
        prefer_bedrock=prefer_bedrock,
    )
