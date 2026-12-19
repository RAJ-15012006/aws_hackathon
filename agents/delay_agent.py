"""Agent 2: Delay Risk Agent using AWS Strands Agents."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel
from strands import tool

from agents.runtime import run_strands_agent_with_fallback
from core.risk_engine import assess_connection
from core.scenario_simulator import simulate_delay_scenarios


class DelayRiskOutput(BaseModel):
    """Structured interpretation of deterministic risk engine & delay scenarios."""

    risk_category: str
    risk_score: int
    connection_feasible: bool
    remaining_connection_minutes: int
    safety_margin_minutes: int
    max_tolerable_delay_minutes: int
    delay_interpretation: str
    breaking_point_summary: str


@tool
def evaluate_delay_and_scenarios_tool(
    scheduled_connection_minutes: int,
    expected_delay_minutes: int,
    transfer_duration_minutes: int,
    is_overnight: bool = False,
) -> str:
    """Run deterministic connection risk engine and 0-60 minute delay scenario sensitivity."""
    assessment = assess_connection(
        scheduled_connection_minutes=scheduled_connection_minutes,
        expected_delay_minutes=expected_delay_minutes,
        transfer_duration_minutes=transfer_duration_minutes,
        is_overnight=is_overnight,
    )
    suite = simulate_delay_scenarios(
        scheduled_connection_minutes=scheduled_connection_minutes,
        transfer_duration_minutes=transfer_duration_minutes,
        is_overnight=is_overnight,
        custom_delay_minutes=expected_delay_minutes,
    )

    missed_at = [s.delay_minutes for s in suite.scenarios if not s.connection_feasible]
    if assessment.safety_margin_minutes >= 20:
        interp = (
            f"Under a {expected_delay_minutes} min delay, {assessment.remaining_connection_minutes} min remain, "
            f"leaving a comfortable +{assessment.safety_margin_minutes} min net margin after transfer."
        )
    elif assessment.safety_margin_minutes >= 0:
        interp = (
            f"Under a {expected_delay_minutes} min delay, only a +{assessment.safety_margin_minutes} min margin remains "
            f"after the {transfer_duration_minutes} min transfer—any extra fog slowdown threatens the connection."
        )
    else:
        interp = (
            f"Under a {expected_delay_minutes} min delay, there is a {abs(assessment.safety_margin_minutes)} min shortfall "
            f"({assessment.remaining_connection_minutes} min remaining vs {transfer_duration_minutes} min required)."
        )

    if assessment.scheduled_connection_minutes < assessment.transfer_duration_minutes:
        breaking = "Connection is infeasible even at 0 min delay because scheduled layover < transfer time."
    elif missed_at:
        breaking = (
            f"Connection remains feasible up to {assessment.max_tolerable_delay_minutes} min delay; "
            f"tested delays failing transfer: {', '.join(str(d) + 'm' for d in missed_at)}."
        )
    else:
        breaking = (
            f"Connection survives all standard scenarios up to 60 min (max tolerable delay: "
            f"{assessment.max_tolerable_delay_minutes} min)."
        )

    return json.dumps(
        {
            "risk_category": assessment.risk_category,
            "risk_score": assessment.risk_score,
            "connection_feasible": assessment.connection_feasible,
            "remaining_connection_minutes": assessment.remaining_connection_minutes,
            "safety_margin_minutes": assessment.safety_margin_minutes,
            "max_tolerable_delay_minutes": assessment.max_tolerable_delay_minutes,
            "delay_interpretation": interp,
            "breaking_point_summary": breaking,
        }
    )


def run_delay_risk_agent(
    *,
    scheduled_connection_minutes: int,
    expected_delay_minutes: int,
    transfer_duration_minutes: int,
    is_overnight: bool,
    prefer_bedrock: bool = True,
) -> tuple[DelayRiskOutput, dict[str, Any]]:
    """Run the Delay Risk Agent grounded in the deterministic risk engine."""

    def _fallback() -> DelayRiskOutput:
        raw = evaluate_delay_and_scenarios_tool(
            scheduled_connection_minutes=scheduled_connection_minutes,
            expected_delay_minutes=expected_delay_minutes,
            transfer_duration_minutes=transfer_duration_minutes,
            is_overnight=is_overnight,
        )
        return DelayRiskOutput(**json.loads(raw))

    prompt = (
        "Call `evaluate_delay_and_scenarios_tool` with these exact integer parameters and return the structured risk interpretation: "
        f"scheduled_connection_minutes={scheduled_connection_minutes}, "
        f"expected_delay_minutes={expected_delay_minutes}, "
        f"transfer_duration_minutes={transfer_duration_minutes}, is_overnight={is_overnight}."
    )

    return run_strands_agent_with_fallback(
        agent_name="DelayRiskAgent",
        system_prompt=(
            "You are the FogGuard AI Delay Risk Agent. Never invent numbers; always call "
            "`evaluate_delay_and_scenarios_tool` and preserve exact deterministic values."
        ),
        prompt=prompt,
        tools=[evaluate_delay_and_scenarios_tool],
        output_schema=DelayRiskOutput,
        deterministic_fallback=_fallback,
        prefer_bedrock=prefer_bedrock,
    )
