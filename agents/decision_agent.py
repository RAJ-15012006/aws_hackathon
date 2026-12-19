"""Agent 5: Decision Support Agent & Conversational Assistant using AWS Strands Agents."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel
from strands import tool

from agents.alternative_agent import AlternativePlanOutput, run_alternative_planning_agent
from agents.delay_agent import DelayRiskOutput, run_delay_risk_agent
from agents.journey_agent import JourneyAnalysisOutput, run_journey_analysis_agent
from agents.runtime import run_strands_agent_with_fallback
from agents.weather_agent import WeatherIntelligenceOutput, run_weather_intelligence_agent
from core.risk_engine import ConnectionAssessment, assess_connection
from services.weather_service import WeatherReport


class FinalDecisionOutput(BaseModel):
    """Unified executive decision synthesized from all 4 specialist Strands Agents."""

    headline_verdict: str
    risk_category: str
    risk_score: int
    executive_recommendation: str
    action_checklist: list[str]
    data_grounding_statement: str


@dataclass
class MultiAgentAnalysisReport:
    """Complete structured output from the 5-agent Strands pipeline + execution traces."""

    journey_analysis: JourneyAnalysisOutput
    delay_risk: DelayRiskOutput
    weather_intelligence: WeatherIntelligenceOutput
    alternative_plan: AlternativePlanOutput
    final_decision: FinalDecisionOutput
    execution_traces: list[dict[str, Any]]


@tool
def synthesize_final_decision_tool(
    risk_category: str,
    risk_score: int,
    connection_feasible: bool,
    safety_margin_minutes: int,
    max_tolerable_delay_minutes: int,
    route_summary: str,
    weather_summary: str,
    primary_strategy: str,
    feasible_actions_json: str,
) -> str:
    """Synthesize deterministic calculation, weather, and contingency plan into a clear passenger verdict."""
    actions = json.loads(feasible_actions_json) if feasible_actions_json else []
    if connection_feasible:
        verdict = f"{risk_category} ({risk_score}/100) — Connection is currently FEASIBLE (+{safety_margin_minutes} min margin)."
    else:
        verdict = f"{risk_category} ({risk_score}/100) — Connection is LIKELY MISSED ({safety_margin_minutes} min margin)."

    exec_rec = (
        f"For {route_summary}: {verdict} {primary_strategy} "
        f"Maximum tolerable delay before missing transfer is {max_tolerable_delay_minutes} min. "
        f"Weather context: {weather_summary}"
    )

    return json.dumps(
        {
            "headline_verdict": verdict,
            "risk_category": risk_category,
            "risk_score": risk_score,
            "executive_recommendation": exec_rec,
            "action_checklist": actions[:4],
            "data_grounding_statement": (
                "Recommendation is 100% grounded in FogGuard AI's deterministic risk engine and retrieved weather metadata. "
                "No train schedules, platform numbers, or live delays were fabricated."
            ),
        }
    )


def run_multi_agent_analysis(
    *,
    journey: dict[str, Any],
    assessment: ConnectionAssessment,
    weather_report: WeatherReport,
    prefer_bedrock: bool = True,
) -> MultiAgentAnalysisReport:
    """Execute the 5-agent Strands workflow sequentially with real tools and traces."""
    traces: list[dict[str, Any]] = []

    journey_out, t1 = run_journey_analysis_agent(journey, prefer_bedrock=prefer_bedrock)
    traces.append(t1)

    delay_out, t2 = run_delay_risk_agent(
        scheduled_connection_minutes=assessment.scheduled_connection_minutes,
        expected_delay_minutes=assessment.expected_delay_minutes,
        transfer_duration_minutes=assessment.transfer_duration_minutes,
        is_overnight=assessment.is_overnight,
        prefer_bedrock=prefer_bedrock,
    )
    traces.append(t2)

    weather_out, t3 = run_weather_intelligence_agent(
        hub_station=journey["hub_station"],
        weather_report=weather_report,
        prefer_bedrock=prefer_bedrock,
    )
    traces.append(t3)

    alt_out, t4 = run_alternative_planning_agent(
        risk_category=delay_out.risk_category,
        safety_margin_minutes=delay_out.safety_margin_minutes,
        max_tolerable_delay_minutes=delay_out.max_tolerable_delay_minutes,
        hub_station=journey["hub_station"],
        fog_alert_level=weather_out.fog_alert_level,
        transfer_duration_minutes=journey["transfer_duration_minutes"],
        prefer_bedrock=prefer_bedrock,
    )
    traces.append(t4)

    def _decision_fallback() -> FinalDecisionOutput:
        raw = synthesize_final_decision_tool(
            risk_category=delay_out.risk_category,
            risk_score=delay_out.risk_score,
            connection_feasible=delay_out.connection_feasible,
            safety_margin_minutes=delay_out.safety_margin_minutes,
            max_tolerable_delay_minutes=delay_out.max_tolerable_delay_minutes,
            route_summary=journey_out.route_summary,
            weather_summary=weather_out.weather_summary,
            primary_strategy=alt_out.primary_strategy,
            feasible_actions_json=json.dumps(alt_out.feasible_actions),
        )
        return FinalDecisionOutput(**json.loads(raw))

    decision_prompt = (
        "Call `synthesize_final_decision_tool` with the exact verified outputs from the 4 specialist agents below:\n"
        f"risk_category='{delay_out.risk_category}', risk_score={delay_out.risk_score}, "
        f"connection_feasible={delay_out.connection_feasible}, safety_margin_minutes={delay_out.safety_margin_minutes}, "
        f"max_tolerable_delay_minutes={delay_out.max_tolerable_delay_minutes}, "
        f"route_summary='{journey_out.route_summary}', weather_summary='{weather_out.weather_summary}', "
        f"primary_strategy='{alt_out.primary_strategy}', "
        f"feasible_actions_json={json.dumps(json.dumps(alt_out.feasible_actions))}"
    )

    decision_out, t5 = run_strands_agent_with_fallback(
        agent_name="DecisionSupportAgent",
        system_prompt=(
            "You are the FogGuard AI Decision Support Agent. Always invoke `synthesize_final_decision_tool` "
            "and never contradict the deterministic risk score or invent schedules."
        ),
        prompt=decision_prompt,
        tools=[synthesize_final_decision_tool],
        output_schema=FinalDecisionOutput,
        deterministic_fallback=_decision_fallback,
        prefer_bedrock=prefer_bedrock,
    )
    traces.append(t5)

    return MultiAgentAnalysisReport(
        journey_analysis=journey_out,
        delay_risk=delay_out,
        weather_intelligence=weather_out,
        alternative_plan=alt_out,
        final_decision=decision_out,
        execution_traces=traces,
    )


class AssistantReply(BaseModel):
    """Structured response from the conversational passenger assistant."""

    answer: str
    used_delay_minutes: int
    simulated_risk_category: str
    grounding_note: str


@tool
def simulate_what_if_delay_tool(
    scheduled_connection_minutes: int,
    transfer_duration_minutes: int,
    hypothetical_delay_minutes: int,
    is_overnight: bool = False,
) -> str:
    """Calculate exact deterministic outcome for a hypothetical delay asked by the passenger."""
    res = assess_connection(
        scheduled_connection_minutes=scheduled_connection_minutes,
        expected_delay_minutes=hypothetical_delay_minutes,
        transfer_duration_minutes=transfer_duration_minutes,
        is_overnight=is_overnight,
    )
    return json.dumps(res.to_dict())


def answer_passenger_question(
    *,
    question: str,
    journey: dict[str, Any],
    assessment: ConnectionAssessment,
    weather_report: WeatherReport,
    multi_agent_report: MultiAgentAnalysisReport | None = None,
    prefer_bedrock: bool = True,
) -> tuple[AssistantReply, dict[str, Any]]:
    """
    Answer passenger questions grounded in the current journey, risk engine, and weather data.
    Dynamically runs `simulate_what_if_delay_tool` when a specific delay (e.g., '30 minutes') is mentioned.
    """
    delay_match = re.search(r"(\d+)\s*(?:min|minute|minutes|m\b)", question.lower())
    queried_delay = int(delay_match.group(1)) if delay_match else assessment.expected_delay_minutes

    def _fallback() -> AssistantReply:
        sim_raw = simulate_what_if_delay_tool(
            scheduled_connection_minutes=assessment.scheduled_connection_minutes,
            transfer_duration_minutes=assessment.transfer_duration_minutes,
            hypothetical_delay_minutes=queried_delay,
            is_overnight=assessment.is_overnight,
        )
        sim = json.loads(sim_raw)
        q_lower = question.lower()

        if delay_match:
            status_word = "FEASIBLE" if sim["connection_feasible"] else "LIKELY MISSED"
            ans = (
                f"If your first train ({journey['first_train_number']}) is delayed by **{queried_delay} minutes**:\n"
                f"- Remaining connection time at {journey['hub_station']}: **{sim['remaining_connection_minutes']} min** "
                f"(out of {sim['scheduled_connection_minutes']} min scheduled).\n"
                f"- Required platform transfer time: **{sim['transfer_duration_minutes']} min**.\n"
                f"- Net safety margin: **{sim['safety_margin_minutes']} min**.\n"
                f"- Outcome: **{sim['risk_category']}** ({sim['risk_score']}/100) — Connection is **{status_word}**."
            )
        elif "transfer" in q_lower or "how much time" in q_lower or "margin" in q_lower:
            ans = (
                f"At **{journey['hub_station']}**, your scheduled layover is **{assessment.scheduled_connection_minutes} min**. "
                f"After your entered delay of **{assessment.expected_delay_minutes} min**, you have "
                f"**{assessment.remaining_connection_minutes} min** remaining. Subtracting your **{assessment.transfer_duration_minutes} min** "
                f"platform transfer time leaves a net safety margin of **{assessment.safety_margin_minutes} min** "
                f"(maximum tolerable delay before missing transfer: **{assessment.max_tolerable_delay_minutes} min**)."
            )
        elif "alternative" in q_lower or "what should i do" in q_lower or "do if" in q_lower:
            if multi_agent_report is not None:
                actions_md = "\n".join(f"- {a}" for a in multi_agent_report.alternative_plan.feasible_actions)
                ans = f"**{multi_agent_report.alternative_plan.primary_strategy}**\n{actions_md}"
            else:
                ans = (
                    f"Your connection is **{assessment.risk_category}** (max tolerable delay: {assessment.max_tolerable_delay_minutes} min). "
                    "Monitor official railway enquiry (NTES), keep luggage ready for fast platform transfer, and identify a later backup train on official schedules."
                )
        elif "weather" in q_lower or "fog" in q_lower or "visibility" in q_lower:
            src = "Simulated" if weather_report.is_simulated else "Live OpenWeatherMap"
            vis = f"{weather_report.visibility_meters} m" if weather_report.visibility_meters is not None else "unavailable"
            ans = (
                f"Weather at **{weather_report.resolved_city}** ({src}): **{weather_report.condition}** "
                f"({weather_report.description}), visibility **{vis}**, fog level **{weather_report.fog_alert_level}**, "
                f"observed at {weather_report.observation_timestamp_utc}."
            )
        else:
            verdict = "SAFE / FEASIBLE" if assessment.connection_feasible else "AT RISK OF BEING MISSED"
            ans = (
                f"Under your current **{assessment.expected_delay_minutes} min** delay assumption, your connection from "
                f"**{journey['first_train_number']}** to **{journey['connecting_train_number']}** at **{journey['hub_station']}** "
                f"is classified as **{assessment.risk_category}** ({assessment.risk_score}/100) — **{verdict}**.\n\n"
                f"- Scheduled connection: {assessment.scheduled_connection_minutes} min\n"
                f"- Remaining after delay: {assessment.remaining_connection_minutes} min\n"
                f"- Platform transfer needed: {assessment.transfer_duration_minutes} min\n"
                f"- Net safety margin: {assessment.safety_margin_minutes} min (max tolerable delay: {assessment.max_tolerable_delay_minutes} min)."
            )

        return AssistantReply(
            answer=ans,
            used_delay_minutes=queried_delay,
            simulated_risk_category=sim["risk_category"],
            grounding_note="Answered using deterministic FogGuard risk calculations and retrieved weather context.",
        )

    prompt = (
        f"Passenger question: {question}\n"
        f"Current journey: {json.dumps(journey)}\n"
        f"Current assessment: {json.dumps(assessment.to_dict())}\n"
        f"Current weather: {json.dumps(weather_report.to_dict())}\n"
        "If the user asks about a specific delay duration, call `simulate_what_if_delay_tool` first. "
        "Never invent train numbers, platforms, or live train running data."
    )

    return run_strands_agent_with_fallback(
        agent_name="PassengerAssistantAgent",
        system_prompt=(
            "You are the FogGuard AI Passenger Travel Assistant. Answer clearly and empathetically for non-technical "
            "travellers. Always ground numbers in `simulate_what_if_delay_tool` and current context; never fabricate train schedules."
        ),
        prompt=prompt,
        tools=[simulate_what_if_delay_tool],
        output_schema=AssistantReply,
        deterministic_fallback=_fallback,
        prefer_bedrock=prefer_bedrock,
    )
