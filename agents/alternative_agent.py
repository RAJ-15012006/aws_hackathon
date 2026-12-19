"""Agent 4: Alternative Planning Agent using AWS Strands Agents."""

from __future__ import annotations

import json
from typing import Any

from pydantic import BaseModel
from strands import tool

from agents.runtime import run_strands_agent_with_fallback
from core.risk_engine import RiskCategory


class AlternativePlanOutput(BaseModel):
    """Grounded contingency recommendations without fabricating train schedules."""

    primary_strategy: str
    feasible_actions: list[str]
    data_grounding_notice: str


@tool
def generate_feasible_action_plan_tool(
    risk_category: str,
    safety_margin_minutes: int,
    max_tolerable_delay_minutes: int,
    hub_station: str,
    fog_alert_level: str,
    transfer_duration_minutes: int,
) -> str:
    """Generate grounded contingency actions based strictly on risk margins and fog conditions."""
    actions: list[str] = []

    if risk_category == RiskCategory.CRITICAL.value:
        strategy = "Re-plan itinerary before departure: scheduled layover is shorter than platform transfer time."
        actions = [
            f"Do not rely on this connection at {hub_station}; scheduled connection time cannot cover the {transfer_duration_minutes} min transfer even with 0 delay.",
            "Search official railway booking channels (IRCTC / NTES) for an earlier first train or a later connecting train with at least 45–60 min buffer in winter.",
            "Consider a direct train between origin and destination if available on official schedules.",
        ]
    elif risk_category == RiskCategory.HIGH.value:
        strategy = "Activate missed-connection contingency plan before boarding."
        actions = [
            f"Under current delay assumptions, safety margin is {safety_margin_minutes} min (connection missed). Identify a later backup train from {hub_station} on official enquiry portals before starting.",
            "If travelling with family or heavy luggage, avoid tight winter transfers and add at least 30–45 min extra buffer.",
            "Verify whether tickets are eligible for TDR / alternative boarding rules under railway guidelines if the incoming train is running late.",
        ]
    elif risk_category == RiskCategory.MEDIUM.value:
        strategy = "Proceed with active preparation and rapid transfer readiness."
        actions = [
            f"Keep luggage compact and position near coach doors 10 minutes before reaching {hub_station} (safety margin is +{safety_margin_minutes} min; max tolerable delay is {max_tolerable_delay_minutes} min).",
            "Check official NTES live arrival and platform announcements prior to arrival (do not assume platform numbers in advance).",
            "Set an alert threshold so if expected delay exceeds the remaining margin, you switch to your backup plan early.",
        ]
    else:
        strategy = "Proceed as planned while monitoring winter fog updates."
        actions = [
            f"Current safety margin is +{safety_margin_minutes} min (tolerates up to {max_tolerable_delay_minutes} min delay).",
            f"Continue monitoring incoming train progress before reaching {hub_station} in case fog worsens.",
        ]

    if fog_alert_level in ("DENSE_FOG", "FOG_LOW_VISIBILITY"):
        actions.append(
            f"Fog advisory ({fog_alert_level}) at {hub_station}: expect cascading slowdowns across northern/winter corridors and allow extra transfer cushion."
        )

    notice = (
        "All recommendations are grounded in deterministic margin calculations. FogGuard AI does not invent "
        "unverified alternative train numbers, seat availability, or platform assignments."
    )
    return json.dumps(
        {
            "primary_strategy": strategy,
            "feasible_actions": actions,
            "data_grounding_notice": notice,
        }
    )


def run_alternative_planning_agent(
    *,
    risk_category: str,
    safety_margin_minutes: int,
    max_tolerable_delay_minutes: int,
    hub_station: str,
    fog_alert_level: str,
    transfer_duration_minutes: int,
    prefer_bedrock: bool = True,
) -> tuple[AlternativePlanOutput, dict[str, Any]]:
    """Run the Alternative Planning Agent to produce safe, non-hallucinated contingency steps."""

    def _fallback() -> AlternativePlanOutput:
        raw = generate_feasible_action_plan_tool(
            risk_category=risk_category,
            safety_margin_minutes=safety_margin_minutes,
            max_tolerable_delay_minutes=max_tolerable_delay_minutes,
            hub_station=hub_station,
            fog_alert_level=fog_alert_level,
            transfer_duration_minutes=transfer_duration_minutes,
        )
        return AlternativePlanOutput(**json.loads(raw))

    prompt = (
        "Call `generate_feasible_action_plan_tool` using these exact inputs. Never invent train numbers, platforms, or live availability: "
        f"risk_category='{risk_category}', safety_margin_minutes={safety_margin_minutes}, "
        f"max_tolerable_delay_minutes={max_tolerable_delay_minutes}, hub_station='{hub_station}', "
        f"fog_alert_level='{fog_alert_level}', transfer_duration_minutes={transfer_duration_minutes}."
    )

    return run_strands_agent_with_fallback(
        agent_name="AlternativePlanningAgent",
        system_prompt=(
            "You are the FogGuard AI Alternative Planning Agent. Always call `generate_feasible_action_plan_tool` "
            "and strictly avoid inventing train schedules, platforms, or unverified alternatives."
        ),
        prompt=prompt,
        tools=[generate_feasible_action_plan_tool],
        output_schema=AlternativePlanOutput,
        deterministic_fallback=_fallback,
        prefer_bedrock=prefer_bedrock,
    )
