"""Agent 1: Journey Analysis Agent using AWS Strands Agents."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel, Field
from strands import tool

from agents.runtime import run_strands_agent_with_fallback
from core.validators import validate_connection_input


class JourneyAnalysisOutput(BaseModel):
    """Structured analysis of the passenger's schedule and transfer structure."""

    route_summary: str = Field(description="Concise description of origin, hub, and destination.")
    scheduled_connection_minutes: int
    transfer_duration_minutes: int
    is_overnight: bool
    schedule_structure_assessment: str
    key_schedule_observations: list[str]


@tool
def analyze_journey_schedule_tool(
    origin_station: str,
    hub_station: str,
    destination_station: str,
    first_train_number: str,
    first_train_name: str,
    first_arrival_time: str,
    connecting_train_number: str,
    connecting_train_name: str,
    connecting_departure_time: str,
    transfer_duration_minutes: int,
    expected_delay_minutes: int,
) -> str:
    """Validate and inspect schedule geometry, overnight crossovers, and layover budget."""
    normalized = validate_connection_input(
        origin_station=origin_station,
        hub_station=hub_station,
        destination_station=destination_station,
        first_train_number=first_train_number,
        first_train_name=first_train_name,
        first_arrival_time=first_arrival_time,
        connecting_train_number=connecting_train_number,
        connecting_train_name=connecting_train_name,
        connecting_departure_time=connecting_departure_time,
        transfer_duration_minutes=transfer_duration_minutes,
        expected_delay_minutes=expected_delay_minutes,
    )
    sched = normalized["scheduled_connection_minutes"]
    xfer = normalized["transfer_duration_minutes"]
    observations = [
        f"First train {normalized['first_train_number']} ({normalized['first_train_name']}) arrives at {normalized['hub_station']} at {normalized['first_arrival_time']}.",
        f"Connecting train {normalized['connecting_train_number']} ({normalized['connecting_train_name']}) departs at {normalized['connecting_departure_time']}.",
        f"Total scheduled layover is {sched} min against a {xfer} min platform transfer requirement.",
    ]
    if normalized["is_overnight"]:
        observations.append("Midnight crossover detected: connecting departure occurs on the next calendar day (+24h logic applied).")
    if sched < xfer:
        structure = "Structurally infeasible schedule: layover is shorter than required platform transfer time."
    elif sched - xfer < 20:
        structure = "Structurally tight schedule: minimal zero-delay buffer before winter delays."
    else:
        structure = "Structurally sound baseline layover with buffer above transfer requirements."

    return json.dumps(
        {
            "route_summary": (
                f"{normalized['origin_station']} -> {normalized['hub_station']} -> {normalized['destination_station']}"
            ),
            "scheduled_connection_minutes": sched,
            "transfer_duration_minutes": xfer,
            "is_overnight": normalized["is_overnight"],
            "schedule_structure_assessment": structure,
            "key_schedule_observations": observations,
        }
    )


def run_journey_analysis_agent(
    journey: dict[str, Any],
    *,
    prefer_bedrock: bool = True,
) -> tuple[JourneyAnalysisOutput, dict[str, Any]]:
    """Run the Journey Analysis Agent on validated journey data."""

    def _fallback() -> JourneyAnalysisOutput:
        raw = analyze_journey_schedule_tool(
            origin_station=journey["origin_station"],
            hub_station=journey["hub_station"],
            destination_station=journey["destination_station"],
            first_train_number=journey["first_train_number"],
            first_train_name=journey["first_train_name"],
            first_arrival_time=journey["first_arrival_time"],
            connecting_train_number=journey["connecting_train_number"],
            connecting_train_name=journey["connecting_train_name"],
            connecting_departure_time=journey["connecting_departure_time"],
            transfer_duration_minutes=int(journey["transfer_duration_minutes"]),
            expected_delay_minutes=int(journey["expected_delay_minutes"]),
        )
        return JourneyAnalysisOutput(**json.loads(raw))

    prompt = (
        "Analyze this railway connection schedule by calling `analyze_journey_schedule_tool` with the exact fields below. "
        "Do not invent train timings, platforms, or routes.\n"
        f"Journey JSON: {json.dumps(journey)}"
    )

    return run_strands_agent_with_fallback(
        agent_name="JourneyAnalysisAgent",
        system_prompt=(
            "You are the FogGuard AI Journey Analysis Agent. Always call `analyze_journey_schedule_tool` "
            "and return strictly grounded structured schedule analysis without inventing external railway data."
        ),
        prompt=prompt,
        tools=[analyze_journey_schedule_tool],
        output_schema=JourneyAnalysisOutput,
        deterministic_fallback=_fallback,
        prefer_bedrock=prefer_bedrock,
    )
