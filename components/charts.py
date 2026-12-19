"""Interactive Plotly charts for FogGuard AI."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go


def _plotly_template(dark_mode: bool) -> dict:
    return {
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(15,32,56,0.35)" if dark_mode else "rgba(255,255,255,0.85)",
        "font": {"color": "#f1f5f9" if dark_mode else "#0f172a", "family": "Inter, sans-serif"},
    }


def build_risk_gauge_chart(risk_score: int, risk_category: str, dark_mode: bool = True) -> go.Figure:
    """Gauge visualization of the 0-100 deterministic connection risk score."""
    theme = _plotly_template(dark_mode)
    bar_color = {
        "LOW RISK": "#10b981",
        "MEDIUM RISK": "#f59e0b",
        "HIGH RISK": "#f97316",
        "CRITICAL RISK": "#ef4444",
    }.get(risk_category, "#38bdf8")

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=risk_score,
            number={"suffix": "/100"},
            title={"text": f"Risk Score ({risk_category})", "font": {"size": 14}},
            gauge={
                "axis": {"range": [0, 100], "tickwidth": 1},
                "bar": {"color": bar_color},
                "steps": [
                    {"range": [0, 34], "color": "rgba(16, 185, 129, 0.22)"},
                    {"range": [34, 69], "color": "rgba(245, 158, 11, 0.22)"},
                    {"range": [69, 94], "color": "rgba(249, 115, 22, 0.24)"},
                    {"range": [94, 100], "color": "rgba(239, 68, 68, 0.26)"},
                ],
            },
        )
    )
    fig.update_layout(height=270, margin=dict(l=20, r=20, t=45, b=15), **theme)
    return fig


def build_time_budget_chart(
    *,
    scheduled_minutes: int,
    delay_minutes: int,
    transfer_minutes: int,
    safety_margin_minutes: int,
    dark_mode: bool = True,
) -> go.Figure:
    """Show how the scheduled layover is consumed by incoming delay and transfer time."""
    theme = _plotly_template(dark_mode)
    margin_color = "#10b981" if safety_margin_minutes >= 20 else ("#f59e0b" if safety_margin_minutes >= 0 else "#ef4444")

    categories = ["Scheduled Layover", "Expected Delay", "Platform Transfer", "Net Safety Margin"]
    values = [scheduled_minutes, delay_minutes, transfer_minutes, safety_margin_minutes]
    colors = ["#38bdf8", "#f97316", "#6366f1", margin_color]

    fig = go.Figure(
        go.Bar(
            x=categories,
            y=values,
            marker_color=colors,
            text=[f"{v} min" for v in values],
            textposition="outside",
        )
    )
    fig.add_hline(y=0, line_dash="dash", line_color="#94a3b8")
    fig.update_layout(
        title="Time Budget Breakdown (min)",
        yaxis_title="Minutes",
        height=310,
        margin=dict(l=20, r=20, t=45, b=20),
        **theme,
    )
    return fig


def build_delay_scenario_chart(df: pd.DataFrame, dark_mode: bool = True) -> go.Figure:
    """Interactive dual-view chart comparing safety margin and risk score across delay scenarios."""
    theme = _plotly_template(dark_mode)
    colors = [
        "#10b981" if cat == "LOW RISK" else (
            "#f59e0b" if cat == "MEDIUM RISK" else (
                "#f97316" if cat == "HIGH RISK" else "#ef4444"
            )
        )
        for cat in df["risk_category"]
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=[f"{d} min" for d in df["delay_minutes"]],
            y=df["safety_margin_minutes"],
            name="Net Safety Margin (min)",
            marker_color=colors,
            text=[f"{m} min<br>({c.replace(' RISK', '')})" for m, c in zip(df["safety_margin_minutes"], df["risk_category"])],
            textposition="auto",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=[f"{d} min" for d in df["delay_minutes"]],
            y=df["risk_score"],
            name="Risk Score (0-100)",
            yaxis="y2",
            mode="lines+markers",
            line=dict(color="#38bdf8", width=3),
            marker=dict(size=8),
        )
    )
    fig.add_hline(y=0, line_dash="dash", line_color="#ef4444", annotation_text="Missed Connection Threshold (0 min)")

    fig.update_layout(
        title="Delay Scenario Comparison: Net Safety Margin vs Risk Score",
        xaxis_title="Simulated Incoming Train Delay",
        yaxis=dict(title="Net Safety Margin (minutes)"),
        yaxis2=dict(title="Risk Score (0-100)", overlaying="y", side="right", range=[0, 105]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=390,
        margin=dict(l=20, r=20, t=65, b=25),
        **theme,
    )
    return fig


def build_visibility_chart(visibility_meters: int | None, dark_mode: bool = True) -> go.Figure:
    """Visualize current visibility relative to railway fog warning thresholds."""
    theme = _plotly_template(dark_mode)
    vis = visibility_meters if visibility_meters is not None else 0
    capped = min(vis, 6000)
    color = "#ef4444" if vis <= 200 else ("#f97316" if vis <= 1000 else ("#f59e0b" if vis <= 2500 else "#10b981"))

    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=capped,
            number={"suffix": " m"},
            title={"text": "Station Approach Visibility (meters, capped at 6000m)", "font": {"size": 14}},
            gauge={
                "axis": {"range": [0, 6000]},
                "bar": {"color": color},
                "steps": [
                    {"range": [0, 200], "color": "rgba(239, 68, 68, 0.25)"},
                    {"range": [200, 1000], "color": "rgba(249, 115, 22, 0.22)"},
                    {"range": [1000, 2500], "color": "rgba(245, 158, 11, 0.18)"},
                    {"range": [2500, 6000], "color": "rgba(16, 185, 129, 0.18)"},
                ],
            },
        )
    )
    fig.update_layout(height=250, margin=dict(l=20, r=20, t=45, b=10), **theme)
    return fig


def build_multi_leg_comparison_chart(
    connections: list[dict],
    leg_assessments: list[dict],
    dark_mode: bool = True,
) -> go.Figure:
    """Visualize net safety margin and risk score across all legs of a multi-train journey."""
    theme = _plotly_template(dark_mode)
    labels = [
        f"Leg {idx + 1}: {c['hub_station'].split('(')[0].strip()}"
        for idx, c in enumerate(connections)
    ]
    margins = [leg["safety_margin_minutes"] for leg in leg_assessments]
    scores = [leg["risk_score"] for leg in leg_assessments]
    colors = [
        "#10b981" if leg["risk_category"] == "LOW RISK" else (
            "#f59e0b" if leg["risk_category"] == "MEDIUM RISK" else (
                "#f97316" if leg["risk_category"] == "HIGH RISK" else "#ef4444"
            )
        )
        for leg in leg_assessments
    ]

    fig = go.Figure()
    fig.add_trace(
        go.Bar(
            x=labels,
            y=margins,
            name="Net Safety Margin (min)",
            marker_color=colors,
            text=[f"{m} min" for m in margins],
            textposition="auto",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=labels,
            y=scores,
            name="Risk Score (0-100)",
            yaxis="y2",
            mode="lines+markers",
            line=dict(color="#38bdf8", width=3),
            marker=dict(size=9),
        )
    )
    fig.add_hline(y=0, line_dash="dash", line_color="#ef4444")
    fig.update_layout(
        title="Multi-Connection Leg Comparison: Safety Margin vs Risk Score",
        yaxis=dict(title="Net Safety Margin (min)"),
        yaxis2=dict(title="Risk Score (0-100)", overlaying="y", side="right", range=[0, 105]),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        height=330,
        margin=dict(l=20, r=20, t=60, b=20),
        **theme,
    )
    return fig
