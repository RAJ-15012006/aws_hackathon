"""Theme styling, risk badges, and reusable UI primitives for FogGuard AI."""

from __future__ import annotations

import streamlit as st

PAGES = [
    "Home / Overview",
    "Journey Planner",
    "Connection Risk Analysis",
    "Weather Intelligence",
    "AI Travel Assistant",
    "Delay Simulator",
    "Alerts and Journey History",
    "About FogGuard AI",
]

RISK_COLORS = {
    "LOW RISK": {"bg": "rgba(16, 185, 129, 0.16)", "border": "#10b981", "text": "#34d399", "light_text": "#047857"},
    "MEDIUM RISK": {"bg": "rgba(245, 158, 11, 0.16)", "border": "#f59e0b", "text": "#fbbf24", "light_text": "#b45309"},
    "HIGH RISK": {"bg": "rgba(249, 115, 22, 0.18)", "border": "#f97316", "text": "#fb923c", "light_text": "#c2410c"},
    "CRITICAL RISK": {"bg": "rgba(239, 68, 68, 0.18)", "border": "#ef4444", "text": "#f87171", "light_text": "#b91c1c"},
}


def apply_theme(dark_mode: bool = True) -> None:
    """Inject accessible dark navy/blue or crisp light theme CSS."""
    if dark_mode:
        bg_app = "#071120"
        bg_sidebar = "#0b172a"
        bg_card = "#0f2038"
        border_card = "#1e3a5f"
        text_primary = "#f1f5f9"
        text_muted = "#94a3b8"
        accent = "#38bdf8"
        input_bg = "#0b172a"
    else:
        bg_app = "#f4f7fb"
        bg_sidebar = "#e8eff8"
        bg_card = "#ffffff"
        border_card = "#cbd5e1"
        text_primary = "#0f172a"
        text_muted = "#475569"
        accent = "#0284c7"
        input_bg = "#ffffff"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
        html, body, [class*="css"] {{
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }}
        .stApp {{
            background-color: {bg_app};
            color: {text_primary};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {bg_sidebar};
            border-right: 1px solid {border_card};
        }}
        section[data-testid="stSidebar"] * {{
            color: {text_primary};
        }}
        .fg-card {{
            background-color: {bg_card};
            border: 1px solid {border_card};
            border-radius: 14px;
            padding: 18px 20px;
            margin-bottom: 14px;
            box-shadow: 0 4px 14px rgba(2, 12, 27, 0.08);
        }}
        .fg-card-title {{
            font-size: 0.82rem;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: {text_muted};
            font-weight: 600;
            margin-bottom: 6px;
        }}
        .fg-card-value {{
            font-size: 1.55rem;
            font-weight: 700;
            color: {text_primary};
            line-height: 1.25;
        }}
        .fg-card-sub {{
            font-size: 0.86rem;
            color: {text_muted};
            margin-top: 6px;
        }}
        .fg-banner {{
            background: linear-gradient(135deg, #0b1f3a 0%, #10325a 100%);
            border: 1px solid #2563eb;
            border-radius: 16px;
            padding: 22px 24px;
            color: #f8fafc;
            margin-bottom: 18px;
        }}
        .fg-banner h1, .fg-banner p {{
            color: #f8fafc !important;
            margin: 0;
        }}
        .fg-pill {{
            display: inline-block;
            padding: 4px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
            border: 1px solid {accent};
            color: {accent};
            background: rgba(56, 189, 248, 0.12);
            margin-right: 6px;
        }}
        [data-testid="stMetric"] {{
            background-color: {bg_card};
            border: 1px solid {border_card};
            border-radius: 12px;
            padding: 12px 14px;
        }}
        [data-testid="stMetricLabel"] {{
            color: {text_muted} !important;
        }}
        [data-testid="stMetricValue"] {{
            color: {text_primary} !important;
        }}
        div[data-baseweb="input"] > div,
        div[data-baseweb="select"] > div {{
            background-color: {input_bg} !important;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_risk_badge(risk_category: str, risk_score: int, dark_mode: bool = True) -> None:
    """Render an accessible high-contrast badge for the connection risk category."""
    palette = RISK_COLORS.get(risk_category, RISK_COLORS["MEDIUM RISK"])
    text_col = palette["text"] if dark_mode else palette["light_text"]
    st.markdown(
        f"""
        <div style="
            background: {palette['bg']};
            border: 1.5px solid {palette['border']};
            border-radius: 12px;
            padding: 14px 18px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 12px;
        ">
            <div>
                <div style="font-size:0.78rem; letter-spacing:0.06em; font-weight:600; color:{text_col};">
                    CONNECTION RISK STATUS
                </div>
                <div style="font-size:1.45rem; font-weight:700; color:{text_col}; margin-top:2px;">
                    {risk_category}
                </div>
            </div>
            <div style="text-align:right;">
                <div style="font-size:0.78rem; color:{text_col}; font-weight:600;">RISK SCORE</div>
                <div style="font-size:1.65rem; font-weight:800; color:{text_col};">{risk_score}/100</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_info_card(title: str, value: str, subtitle: str = "") -> None:
    """Render a clean KPI card."""
    sub_html = f'<div class="fg-card-sub">{subtitle}</div>' if subtitle else ""
    st.markdown(
        f"""
        <div class="fg-card">
            <div class="fg-card-title">{title}</div>
            <div class="fg-card-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )
