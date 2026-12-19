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
    """Inject cohesive, accessible Dark Navy/Blue or crisp Light theme CSS."""
    if dark_mode:
        bg_app = "#060f1e"
        bg_sidebar = "#0a1629"
        bg_card = "linear-gradient(145deg, #0e1e36 0%, #0b182c 100%)"
        bg_card_solid = "#0e1e36"
        border_card = "#1d3b63"
        border_hover = "#38bdf8"
        text_primary = "#f1f5f9"
        text_muted = "#94a3b8"
        accent = "#38bdf8"
        input_bg = "#0b182c"
        btn_sec_bg = "#10233f"
        btn_sec_hover = "#173258"
    else:
        bg_app = "#f3f7fc"
        bg_sidebar = "#e6eef9"
        bg_card = "linear-gradient(145deg, #ffffff 0%, #f8fbff 100%)"
        bg_card_solid = "#ffffff"
        border_card = "#cbd5e1"
        border_hover = "#0284c7"
        text_primary = "#0f172a"
        text_muted = "#475569"
        accent = "#0284c7"
        input_bg = "#ffffff"
        btn_sec_bg = "#ffffff"
        btn_sec_hover = "#e2ecf8"

    st.markdown(
        f"""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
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
        /* Cohesive Sky-Blue Primary & Sleek Secondary Buttons */
        .stButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primary"] {{
            background: linear-gradient(135deg, #0284c7 0%, #2563eb 100%) !important;
            border: 1px solid #38bdf8 !important;
            color: #ffffff !important;
            font-weight: 600 !important;
            border-radius: 10px !important;
            transition: all 0.2s ease !important;
            box-shadow: 0 4px 14px rgba(37, 99, 235, 0.28) !important;
        }}
        .stButton > button[kind="primary"]:hover,
        .stFormSubmitButton > button[kind="primary"]:hover {{
            transform: translateY(-1px);
            box-shadow: 0 6px 20px rgba(56, 189, 248, 0.38) !important;
        }}
        .stButton > button[kind="secondary"],
        .stFormSubmitButton > button[kind="secondary"] {{
            background-color: {btn_sec_bg} !important;
            border: 1px solid {border_card} !important;
            color: {text_primary} !important;
            font-weight: 500 !important;
            border-radius: 10px !important;
            transition: all 0.2s ease !important;
        }}
        .stButton > button[kind="secondary"]:hover,
        .stFormSubmitButton > button[kind="secondary"]:hover {{
            background-color: {btn_sec_hover} !important;
            border-color: {border_hover} !important;
        }}
        /* Cards */
        .fg-card {{
            background: {bg_card};
            border: 1px solid {border_card};
            border-radius: 14px;
            padding: 15px 16px;
            margin-bottom: 14px;
            box-shadow: 0 4px 16px rgba(2, 12, 27, 0.12);
            transition: border-color 0.2s ease, transform 0.2s ease;
        }}
        .fg-card:hover {{
            border-color: {border_hover};
        }}
        .fg-card-title {{
            font-size: 0.74rem;
            text-transform: uppercase;
            letter-spacing: 0.04em;
            color: {text_muted};
            font-weight: 600;
            margin-bottom: 6px;
        }}
        .fg-card-value {{
            font-size: 1.4rem;
            font-weight: 700;
            color: {text_primary};
            line-height: 1.25;
        }}
        .fg-card-sub {{
            font-size: 0.85rem;
            color: {text_muted};
            margin-top: 6px;
        }}
        .fg-banner {{
            background: linear-gradient(125deg, #091b34 0%, #0f2f57 55%, #123e73 100%);
            border: 1px solid #2563eb;
            border-radius: 16px;
            padding: 20px 24px;
            color: #f8fafc;
            margin-bottom: 16px;
            box-shadow: 0 8px 26px rgba(15, 47, 87, 0.32);
        }}
        .fg-banner h1, .fg-banner p {{
            color: #f8fafc !important;
            margin: 0;
        }}
        .fg-pill {{
            display: inline-block;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.76rem;
            font-weight: 600;
            border: 1px solid {accent};
            color: {accent};
            background: rgba(56, 189, 248, 0.11);
            margin-right: 6px;
            margin-bottom: 6px;
        }}
        .fg-step-box {{
            background: {bg_card};
            border: 1px solid {border_card};
            border-top: 3px solid {accent};
            border-radius: 12px;
            padding: 12px 14px;
            margin-bottom: 12px;
        }}
        .fg-step-num {{
            font-size: 0.74rem;
            font-weight: 700;
            color: {accent};
            text-transform: uppercase;
            letter-spacing: 0.05em;
        }}
        .fg-step-title {{
            font-size: 0.96rem;
            font-weight: 700;
            color: {text_primary};
            margin: 3px 0;
        }}
        .fg-step-desc {{
            font-size: 0.82rem;
            color: {text_muted};
        }}
        .fg-route-track {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            background: rgba(56, 189, 248, 0.08);
            border: 1px solid {border_card};
            border-radius: 12px;
            padding: 12px 14px;
            margin: 10px 0 14px 0;
        }}
        .fg-route-node {{
            font-weight: 700;
            font-size: 0.88rem;
            color: {text_primary};
        }}
        .fg-route-line {{
            flex: 1;
            height: 2px;
            background: linear-gradient(90deg, #38bdf8, #818cf8);
            margin: 0 6px;
        }}
        [data-testid="stMetric"] {{
            background-color: {bg_card_solid};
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
            border-radius: 14px;
            padding: 14px 18px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 14px;
        ">
            <div>
                <div style="font-size:0.76rem; letter-spacing:0.06em; font-weight:700; color:{text_col};">
                    CONNECTION RISK STATUS
                </div>
                <div style="font-size:1.5rem; font-weight:800; color:{text_col}; margin-top:2px;">
                    {risk_category}
                </div>
            </div>
            <div style="text-align:right;">
                <div style="font-size:0.76rem; color:{text_col}; font-weight:700;">RISK SCORE</div>
                <div style="font-size:1.7rem; font-weight:800; color:{text_col};">{risk_score}/100</div>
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


def render_how_it_works_strip() -> None:
    """Render a clean 3-step onboarding strip for first-time visitors."""
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown(
            """
            <div class="fg-step-box">
                <div class="fg-step-num">Step 1 · Plan</div>
                <div class="fg-step-title">Enter Your 2 Trains</div>
                <div class="fg-step-desc">Pick a winter corridor preset or input your arrival, departure & transfer time.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div class="fg-step-box">
                <div class="fg-step-num">Step 2 · Simulate</div>
                <div class="fg-step-title">Test Fog & Delays</div>
                <div class="fg-step-desc">Check live/simulated hub visibility and see if 15–60 min delays break your transfer.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """
            <div class="fg-step-box">
                <div class="fg-step-num">Step 3 · Decide</div>
                <div class="fg-step-title">5 AWS Strands Agents</div>
                <div class="fg-step-desc">Get grounded transfer margins, risk alerts, and ask the AI Travel Assistant anything.</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
