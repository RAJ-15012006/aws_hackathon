"""FogGuard AI – Winter Travel Intelligence and Railway Connection Safety Platform."""

from __future__ import annotations

import os
import streamlit as st

# Sync Streamlit Cloud secrets into os.environ BEFORE importing config or services
if hasattr(st, "secrets"):
    try:
        for _k in st.secrets:
            if _k not in os.environ and isinstance(st.secrets[_k], (str, int, float, bool)):
                os.environ[_k] = str(st.secrets[_k])
    except Exception:
        pass

import pandas as pd

from agents.decision_agent import (
    MultiAgentAnalysisReport,
    answer_passenger_question,
    run_multi_agent_analysis,
)
from components.charts import (
    build_delay_scenario_chart,
    build_multi_leg_comparison_chart,
    build_risk_gauge_chart,
    build_time_budget_chart,
    build_visibility_chart,
)
from components.dashboard import (
    render_calculation_breakdown,
    render_data_and_aws_badges,
    render_journey_summary_strip,
)
from components.interface import (
    PAGES,
    apply_theme,
    render_how_it_works_strip,
)
from config import CONFIG, THRESHOLDS
from core.journey_planner import (
    JourneyConnectionInput,
    MultiLegJourneyInput,
    plan_and_assess_journey,
    plan_and_assess_multi_leg,
)
from core.scenario_simulator import simulate_delay_scenarios
from core.validators import ValidationError
from services.auth_service import (
    AuthError,
    authenticate_user,
    guest_session,
    register_user,
)
from services.aws_service import (
    get_aws_status,
    list_alert_records,
    list_journey_records,
    save_journey_record,
)
from services.notification_service import dispatch_alerts, evaluate_alert_triggers
from services.railway_service import (
    MOBILITY_PROFILES,
    compute_adjusted_transfer_duration,
    get_railway_data_disclosure,
    get_sample_corridors,
)
from services.weather_service import (
    SIMULATION_PRESETS,
    fetch_corridor_weather,
)

st.set_page_config(
    page_title="FogGuard AI | Winter Railway Connection Safety",
    page_icon="🚆",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _sample_to_journey_dict(sample: dict) -> dict:
    return {
        "origin_station": sample["origin_station"],
        "hub_station": sample["hub_station"],
        "destination_station": sample["destination_station"],
        "first_train_number": str(sample["first_train_number"]),
        "first_train_name": sample["first_train_name"],
        "first_arrival_time": sample["first_arrival_time"],
        "connecting_train_number": str(sample["connecting_train_number"]),
        "connecting_train_name": sample["connecting_train_name"],
        "connecting_departure_time": sample["connecting_departure_time"],
        "transfer_duration_minutes": int(sample["transfer_duration_min"]),
        "expected_delay_minutes": int(sample["expected_delay_min"]),
        "departure_day_offset": None,
    }


def _init_state() -> None:
    if "dark_mode" not in st.session_state:
        st.session_state.dark_mode = True
    if "active_page" not in st.session_state:
        st.session_state.active_page = PAGES[0]
    if "weather_preset" not in st.session_state:
        st.session_state.weather_preset = "Moderate Mist / Haze (Simulated)"
    if "force_weather_sim" not in st.session_state:
        st.session_state.force_weather_sim = not CONFIG.has_weather_api_key
    if "mobility_profile" not in st.session_state:
        st.session_state.mobility_profile = list(MOBILITY_PROFILES.keys())[0]
    if "journey_input_raw" not in st.session_state:
        samples = get_sample_corridors()
        if samples:
            st.session_state.journey_input_raw = _sample_to_journey_dict(samples[0])
        else:
            st.session_state.journey_input_raw = {
                "origin_station": "New Delhi (NDLS)",
                "hub_station": "Kanpur Central (CNB)",
                "destination_station": "Lucknow NR (LKO)",
                "first_train_number": "12004",
                "first_train_name": "Lucknow Swarna Shatabdi",
                "first_arrival_time": "12:40",
                "connecting_train_number": "12180",
                "connecting_train_name": "Agra Fort Intercity",
                "connecting_departure_time": "13:25",
                "transfer_duration_minutes": 15,
                "expected_delay_minutes": 20,
                "departure_day_offset": None,
            }
    if "journey" not in st.session_state or "assessment" not in st.session_state:
        _recalculate_active_journey(run_agents=False, trigger_alerts=False)
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "multi_leg_summary" not in st.session_state:
        st.session_state.multi_leg_summary = None
    if "live_sts_result" not in st.session_state:
        st.session_state.live_sts_result = None
    if "auth_user" not in st.session_state:
        st.session_state.auth_user = guest_session()
    if "show_auth_panel" not in st.session_state:
        st.session_state.show_auth_panel = False


def _render_auth_modal_page() -> None:
    """Render an optional Sign-In / Create Account view when requested from the sidebar."""
    st.markdown(
        """
        <div class="fg-banner" style="max-width: 760px; margin: 12px auto 18px auto; text-align: center;">
            <h1>🚆 FogGuard AI · Passenger Account</h1>
            <p style="margin-top:6px; opacity:0.9;">
                Sign in to save & view your personal winter railway journeys, or return to Guest Demo mode anytime.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, center_col, _ = st.columns([1, 2.2, 1])
    with center_col:
        tab_in, tab_reg = st.tabs(["Sign In", "Create Account"])
        with tab_in:
            with st.form("account_signin_form"):
                si_email = st.text_input("Email Address", placeholder="passenger@example.com")
                si_pwd = st.text_input("Password", type="password", placeholder="Enter your password")
                si_submit = st.form_submit_button("Sign In to FogGuard AI", type="primary", width="stretch")
            if si_submit:
                try:
                    st.session_state.auth_user = authenticate_user(si_email, si_pwd)
                    st.session_state.show_auth_panel = False
                    st.rerun()
                except AuthError as exc:
                    st.error(str(exc))

        with tab_reg:
            with st.form("account_register_form"):
                reg_name = st.text_input("Full Name", placeholder="Raj Kumar")
                reg_email = st.text_input("Email Address", placeholder="raj@example.com")
                reg_pwd = st.text_input("Password (6+ characters)", type="password")
                reg_submit = st.form_submit_button("Create Account & Continue", type="primary", width="stretch")
            if reg_submit:
                try:
                    st.session_state.auth_user = register_user(reg_name, reg_email, reg_pwd)
                    st.session_state.show_auth_panel = False
                    st.rerun()
                except AuthError as exc:
                    st.error(str(exc))

        st.divider()
        if st.button("← Back to Dashboard (Guest Demo)", key="back_to_dashboard_btn", width="stretch"):
            st.session_state.show_auth_panel = False
            st.rerun()

        st.caption(
            "Passwords are stored locally with salted PBKDF2-HMAC-SHA256 hashing. "
            "No external personal data is exposed."
        )


def _recalculate_active_journey(*, run_agents: bool = True, trigger_alerts: bool = True) -> None:
    raw = st.session_state.journey_input_raw
    prev_delay = (
        st.session_state.assessment.expected_delay_minutes
        if "assessment" in st.session_state
        else None
    )
    journey_obj = JourneyConnectionInput(**raw)
    normalized, assessment = plan_and_assess_journey(journey_obj)
    corridor_weather = fetch_corridor_weather(
        normalized["origin_station"],
        normalized["hub_station"],
        allow_simulation_fallback=True,
        simulation_preset=st.session_state.weather_preset,
        force_simulation=st.session_state.force_weather_sim,
    )
    st.session_state.journey = normalized
    st.session_state.assessment = assessment
    st.session_state.corridor_weather = corridor_weather
    st.session_state.weather_report = corridor_weather["hub_weather"]
    st.session_state.origin_weather_report = corridor_weather["origin_weather"]

    if run_agents:
        with st.spinner("Running 5 AWS Strands Agents..."):
            st.session_state.agent_report = run_multi_agent_analysis(
                journey=normalized,
                assessment=assessment,
                weather_report=corridor_weather["hub_weather"],
                prefer_bedrock=CONFIG.has_aws_credentials,
            )
    else:
        st.session_state.agent_report = None

    if trigger_alerts:
        dispatched = dispatch_alerts(
            journey=normalized,
            assessment=assessment,
            weather=corridor_weather["hub_weather"],
            previous_delay_minutes=prev_delay,
            emit_eventbridge=False,
        )
        st.session_state.last_dispatched_alerts = dispatched


def _ensure_agent_report() -> MultiAgentAnalysisReport:
    if st.session_state.get("agent_report") is None:
        st.session_state.agent_report = run_multi_agent_analysis(
            journey=st.session_state.journey,
            assessment=st.session_state.assessment,
            weather_report=st.session_state.weather_report,
            prefer_bedrock=CONFIG.has_aws_credentials,
        )
    return st.session_state.agent_report


_init_state()
if "_pending_page" in st.session_state:
    st.session_state.active_page = st.session_state.pop("_pending_page")
apply_theme(st.session_state.dark_mode)

if st.session_state.show_auth_panel:
    _render_auth_modal_page()
    st.stop()

aws_status = get_aws_status(verify_live_sts=False)

# --- SIDEBAR NAVIGATION ---
with st.sidebar:
    st.markdown("## 🚆 FogGuard AI")
    st.caption("Winter Travel & Railway Connection Safety")

    auth_user = st.session_state.auth_user
    if auth_user["auth_mode"] == "SIGNED_IN_ACCOUNT":
        st.success(f"Signed in: **{auth_user['name']}**")
        if st.button("Sign Out", width="stretch"):
            st.session_state.auth_user = guest_session()
            st.rerun()
    else:
        st.info("Mode: **Guest Demo Traveller**")
        if st.button("Sign In / Create Account", width="stretch"):
            st.session_state.show_auth_panel = True
            st.rerun()

    st.divider()

    selected_page = st.radio(
        "Navigation",
        PAGES,
        key="active_page",
        label_visibility="collapsed",
    )

    st.divider()
    st.session_state.dark_mode = st.toggle("Dark Navy Theme", value=st.session_state.dark_mode)

    st.markdown("### Active Route")
    j = st.session_state.journey
    a = st.session_state.assessment
    st.caption(f"{j['origin_station']} -> {j['hub_station']} -> {j['destination_station']}")
    st.caption(f"Risk: **{a.risk_category}** ({a.risk_score}/100)")
    st.caption(f"Margin: **{a.safety_margin_minutes} min** | Delay: **{a.expected_delay_minutes} min**")

    st.divider()
    st.markdown("### System Status")
    st.caption(f"AWS Credentials: {'Configured' if aws_status['credentials_configured'] else 'Local Fallback Mode'}")
    st.caption(f"Weather API: {'Live Key Set' if CONFIG.has_weather_api_key else 'Simulation Mode'}")
    st.divider()
    st.caption("**Made by Raj** · Winter Hacks 2026")


# --- PAGE 1: HOME / OVERVIEW ---
if selected_page == "Home / Overview":
    st.markdown(
        """
        <div class="fg-banner">
            <h1>🚆 FogGuard AI – Winter Travel Intelligence</h1>
            <p style="margin-top:6px; opacity:0.92; font-size:0.98rem;">
                Know if your train connection is safe before winter fog disrupts your journey.
                &nbsp;|&nbsp; <strong>Made by Raj</strong>
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    render_data_and_aws_badges(aws_status, st.session_state.weather_report)

    # 1-Click Scenario Explorer (makes the landing page immediately interactive & engaging)
    samples = get_sample_corridors()
    if samples:
        st.markdown("**Try a 1-Click Winter Scenario:**")
        s_cols = st.columns(min(4, len(samples)))
        for idx, sample in enumerate(samples[:4]):
            short_name = sample["label"].replace("(", "· ").replace(")", "")
            if s_cols[idx].button(short_name, key=f"home_preset_{idx}", width="stretch"):
                st.session_state.journey_input_raw = _sample_to_journey_dict(sample)
                _recalculate_active_journey(run_agents=True, trigger_alerts=False)
                st.rerun()

    st.write("")
    render_journey_summary_strip(
        st.session_state.journey,
        st.session_state.assessment,
        st.session_state.weather_report,
        dark_mode=st.session_state.dark_mode,
    )

    col_left, col_right = st.columns([1.45, 1])
    with col_left:
        st.markdown("### Current Journey Summary")
        j = st.session_state.journey
        a = st.session_state.assessment
        st.markdown(
            f"""
            <div class="fg-card">
                <div class="fg-card-title">Live Itinerary & Transfer Track</div>
                <div class="fg-route-track">
                    <span class="fg-route-node">🚉 {j['origin_station']}</span>
                    <span class="fg-route-line"></span>
                    <span class="fg-route-node">🔄 {j['hub_station']} ({a.scheduled_connection_minutes}m)</span>
                    <span class="fg-route-line"></span>
                    <span class="fg-route-node">🏁 {j['destination_station']}</span>
                </div>
                <p><strong>Incoming Train:</strong> {j['first_train_number']} — {j['first_train_name']} (Arrives <strong>{j['first_arrival_time']}</strong>)</p>
                <p><strong>Connecting Train:</strong> {j['connecting_train_number']} — {j['connecting_train_name']} (Departs <strong>{j['connecting_departure_time']}</strong>)</p>
                <p><strong>Verdict:</strong> {a.risk_summary} Max tolerable delay before missing transfer: <strong>{a.max_tolerable_delay_minutes} min</strong>.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_right:
        st.markdown("### Quick Actions")
        if st.button("🚆 Plan / Edit Your Journey", width="stretch", type="primary"):
            st.session_state._pending_page = "Journey Planner"
            st.rerun()
        if st.button("🤖 Run 5-Agent Risk & AI Analysis", width="stretch"):
            _ensure_agent_report()
            st.session_state._pending_page = "Connection Risk Analysis"
            st.rerun()
        if st.button("⏱️ Simulate Delay Scenarios (0–60m)", width="stretch"):
            st.session_state._pending_page = "Delay Simulator"
            st.rerun()
        if st.button("💬 Ask AI Travel Assistant", width="stretch"):
            st.session_state._pending_page = "AI Travel Assistant"
            st.rerun()

    render_how_it_works_strip()

    report = st.session_state.get("agent_report")
    if report is not None:
        st.info(f"**AI Decision Summary:** {report.final_decision.executive_recommendation}")


# --- PAGE 2: JOURNEY PLANNER ---
elif selected_page == "Journey Planner":
    st.title("Smart Journey Planner")
    st.caption("Enter your train connection details or load a curated winter corridor template. Overnight crossovers are calculated automatically.")

    samples = get_sample_corridors()
    if samples:
        preset_labels = ["Custom Entry"] + [f"{s['scenario_id']}: {s['label']}" for s in samples]
        chosen_preset = st.selectbox("Load Sample Winter Scenario", preset_labels)
        if chosen_preset != "Custom Entry":
            idx = preset_labels.index(chosen_preset) - 1
            s = samples[idx]
            if st.button("Apply Selected Scenario"):
                st.session_state.journey_input_raw = _sample_to_journey_dict(s)
                _recalculate_active_journey(run_agents=True, trigger_alerts=True)
                st.success(f"Loaded scenario '{s['label']}' and ran risk + Strands agent analysis.")

    raw = st.session_state.journey_input_raw
    with st.form("journey_planner_form"):
        st.subheader("Primary Train Connection")
        c1, c2, c3 = st.columns(3)
        with c1:
            origin_station = st.text_input("Starting Railway Station", value=raw["origin_station"])
            first_train_number = st.text_input("First Train Number", value=raw["first_train_number"])
            first_arrival_time = st.text_input("Expected First Train Arrival (HH:MM)", value=raw["first_arrival_time"])
        with c2:
            hub_station = st.text_input("Interchange / Hub Station", value=raw["hub_station"])
            first_train_name = st.text_input("First Train Name", value=raw["first_train_name"])
            connecting_departure_time = st.text_input("Connecting Train Departure (HH:MM)", value=raw["connecting_departure_time"])
        with c3:
            destination_station = st.text_input("Destination Railway Station", value=raw["destination_station"])
            connecting_train_number = st.text_input("Connecting Train Number", value=raw["connecting_train_number"])
            connecting_train_name = st.text_input("Connecting Train Name", value=raw["connecting_train_name"])

        c4, c5, c6 = st.columns(3)
        with c4:
            base_transfer_minutes = st.number_input(
                "Base Platform Transfer Duration (minutes)",
                min_value=0,
                max_value=THRESHOLDS.max_transfer_minutes,
                value=int(raw["transfer_duration_minutes"]),
                step=5,
            )
        with c5:
            mobility_choice = st.selectbox(
                "Passenger Mobility Profile",
                list(MOBILITY_PROFILES.keys()),
                index=list(MOBILITY_PROFILES.keys()).index(st.session_state.mobility_profile),
            )
        with c6:
            expected_delay_minutes = st.number_input(
                "Expected Incoming Delay (minutes)",
                min_value=0,
                max_value=THRESHOLDS.max_delay_minutes,
                value=int(raw["expected_delay_minutes"]),
                step=5,
            )

        day_offset_options = {
            "Auto-detect overnight crossover": None,
            "Same calendar day (+0 days)": 0,
            "Next day (+1 day)": 1,
            "Two days later (+2 days)": 2,
        }
        day_offset_label = st.selectbox(
            "Connecting Train Day Offset",
            list(day_offset_options.keys()),
            index=0,
        )

        enable_second_leg = st.checkbox("Add Second Connection Leg (Multi-Train Journey)", value=False)
        if enable_second_leg:
            st.markdown("##### Second Connection Leg")
            mc1, mc2, mc3 = st.columns(3)
            with mc1:
                leg2_hub = st.text_input("Second Interchange Station", value="Pt. DD Upadhyaya Jn (DDU)")
                leg2_arr = st.text_input("Train 2 Arrival at Hub 2 (HH:MM)", value="18:10")
            with mc2:
                leg2_dest = st.text_input("Final Destination Station", value="Patna Jn (PNBE)")
                leg2_dep = st.text_input("Train 3 Departure (HH:MM)", value="18:55")
            with mc3:
                leg2_t3_num = st.text_input("Third Train Number", value="12310")
                leg2_t3_name = st.text_input("Third Train Name", value="Tejas Rajdhani")
            mc4, mc5 = st.columns(2)
            with mc4:
                leg2_xfer = st.number_input("Second Transfer Duration (min)", min_value=0, max_value=240, value=15, step=5)
            with mc5:
                leg2_delay = st.number_input("Leg 2 Expected Delay (min)", min_value=0, max_value=720, value=15, step=5)

        col_sub, col_save = st.columns(2)
        submitted = col_sub.form_submit_button("Calculate Risk & Run AI Agents", type="primary", width="stretch")
        save_history = col_save.form_submit_button("Calculate & Save to History (DynamoDB / Local)", width="stretch")

    if submitted or save_history:
        try:
            st.session_state.mobility_profile = mobility_choice
            effective_transfer = compute_adjusted_transfer_duration(int(base_transfer_minutes), mobility_choice)
            st.session_state.journey_input_raw = {
                "origin_station": origin_station,
                "hub_station": hub_station,
                "destination_station": destination_station,
                "first_train_number": first_train_number,
                "first_train_name": first_train_name,
                "first_arrival_time": first_arrival_time,
                "connecting_train_number": connecting_train_number,
                "connecting_train_name": connecting_train_name,
                "connecting_departure_time": connecting_departure_time,
                "transfer_duration_minutes": effective_transfer,
                "expected_delay_minutes": int(expected_delay_minutes),
                "departure_day_offset": day_offset_options[day_offset_label],
            }
            _recalculate_active_journey(run_agents=True, trigger_alerts=True)

            if enable_second_leg:
                leg1 = JourneyConnectionInput(**st.session_state.journey_input_raw)
                leg2 = JourneyConnectionInput(
                    origin_station=hub_station,
                    hub_station=leg2_hub,
                    destination_station=leg2_dest,
                    first_train_number=connecting_train_number,
                    first_train_name=connecting_train_name,
                    first_arrival_time=leg2_arr,
                    connecting_train_number=leg2_t3_num,
                    connecting_train_name=leg2_t3_name,
                    connecting_departure_time=leg2_dep,
                    transfer_duration_minutes=compute_adjusted_transfer_duration(int(leg2_xfer), mobility_choice),
                    expected_delay_minutes=int(leg2_delay),
                )
                st.session_state.multi_leg_summary = plan_and_assess_multi_leg(
                    MultiLegJourneyInput(connections=[leg1, leg2])
                )
            else:
                st.session_state.multi_leg_summary = None

            if save_history:
                saved = save_journey_record(
                    st.session_state.journey,
                    st.session_state.assessment.to_dict(),
                    user_id=st.session_state.auth_user["user_id"],
                )
                st.success(
                    f"Journey evaluated (effective transfer: {effective_transfer} min) and saved "
                    f"(ID: `{saved['journey_id']}`, Backend: `{saved['persistence_backend']}`)."
                )
            else:
                st.success(
                    f"Journey validated (effective transfer: {effective_transfer} min), risk calculated, "
                    "and 5 AWS Strands Agents executed."
                )
        except ValidationError as exc:
            st.error(f"Input Validation Error: {exc}")

    if st.session_state.multi_leg_summary is not None:
        ms = st.session_state.multi_leg_summary
        st.subheader("Multi-Connection Itinerary Summary")
        st.info(
            f"Overall Multi-Leg Risk: **{ms['overall_risk_category']}** ({ms['overall_risk_score']}/100) | "
            f"Bottleneck: Connection #{ms['bottleneck_connection_index']} | "
            f"Minimum Safety Margin: **{ms['minimum_safety_margin_minutes']} min**"
        )

    disclosure = get_railway_data_disclosure()
    st.caption(f"Data Integrity Notice: {disclosure['notice']}")


# --- PAGE 3: CONNECTION RISK ANALYSIS ---
elif selected_page == "Connection Risk Analysis":
    st.title("Connection Risk Analysis & AWS Strands Multi-Agent Engine")
    render_journey_summary_strip(
        st.session_state.journey,
        st.session_state.assessment,
        st.session_state.weather_report,
        dark_mode=st.session_state.dark_mode,
    )

    col_g, col_b = st.columns(2)
    with col_g:
        st.plotly_chart(
            build_risk_gauge_chart(
                st.session_state.assessment.risk_score,
                st.session_state.assessment.risk_category,
                dark_mode=st.session_state.dark_mode,
            ),
            width="stretch",
        )
    with col_b:
        st.plotly_chart(
            build_time_budget_chart(
                scheduled_minutes=st.session_state.assessment.scheduled_connection_minutes,
                delay_minutes=st.session_state.assessment.expected_delay_minutes,
                transfer_minutes=st.session_state.assessment.transfer_duration_minutes,
                safety_margin_minutes=st.session_state.assessment.safety_margin_minutes,
                dark_mode=st.session_state.dark_mode,
            ),
            width="stretch",
        )

    if st.session_state.multi_leg_summary is not None:
        ms = st.session_state.multi_leg_summary
        st.plotly_chart(
            build_multi_leg_comparison_chart(
                ms["connections"],
                ms["leg_assessments"],
                dark_mode=st.session_state.dark_mode,
            ),
            width="stretch",
        )

    render_calculation_breakdown(st.session_state.assessment)

    st.divider()
    col_head, col_btn = st.columns([3, 1])
    with col_head:
        st.subheader("AWS Strands Multi-Agent Reasoning Pipeline")
    with col_btn:
        if st.button("Re-run 5 Strands Agents", width="stretch"):
            st.session_state.agent_report = None

    report = _ensure_agent_report()

    st.success(f"**Final Decision Support Agent Verdict:** {report.final_decision.executive_recommendation}")
    st.markdown("**Action Checklist:**")
    for item in report.final_decision.action_checklist:
        st.markdown(f"- {item}")
    st.caption(report.final_decision.data_grounding_statement)

    tabs = st.tabs(
        [
            "1. Journey Analysis Agent",
            "2. Delay Risk Agent",
            "3. Weather Intelligence Agent",
            "4. Alternative Planning Agent",
            "5. Agent Execution Trace",
        ]
    )
    with tabs[0]:
        st.json(report.journey_analysis.model_dump())
    with tabs[1]:
        st.json(report.delay_risk.model_dump())
    with tabs[2]:
        st.json(report.weather_intelligence.model_dump())
    with tabs[3]:
        st.json(report.alternative_plan.model_dump())
    with tabs[4]:
        st.dataframe(pd.DataFrame(report.execution_traces), width="stretch", hide_index=True)


# --- PAGE 4: WEATHER INTELLIGENCE ---
elif selected_page == "Weather Intelligence":
    st.title("Winter Fog & Weather Intelligence")
    st.caption(
        "Retrieves live origin & hub station weather when OPENWEATHER_API_KEY is configured, or runs in clearly labelled Simulation Mode."
    )

    col_w1, col_w2, col_w3 = st.columns([2, 2, 1])
    with col_w1:
        origin_query = st.text_input("Origin Station / City", value=st.session_state.journey["origin_station"])
        station_query = st.text_input("Interchange Hub Station / City", value=st.session_state.journey["hub_station"])
    with col_w2:
        preset_choice = st.selectbox(
            "Simulation Weather Scenario",
            list(SIMULATION_PRESETS.keys()),
            index=list(SIMULATION_PRESETS.keys()).index(st.session_state.weather_preset),
        )
    with col_w3:
        force_sim = st.checkbox(
            "Simulation Mode",
            value=st.session_state.force_weather_sim,
            help="Force simulation mode even if an API key is configured.",
        )

    if st.button("Refresh Corridor Weather Data", type="primary"):
        st.session_state.weather_preset = preset_choice
        st.session_state.force_weather_sim = force_sim
        corridor = fetch_corridor_weather(
            origin_query,
            station_query,
            allow_simulation_fallback=True,
            simulation_preset=preset_choice,
            force_simulation=force_sim,
        )
        st.session_state.corridor_weather = corridor
        st.session_state.weather_report = corridor["hub_weather"]
        st.session_state.origin_weather_report = corridor["origin_weather"]
        st.session_state.agent_report = None

    w = st.session_state.weather_report
    ow = st.session_state.get("origin_weather_report", w)
    corridor = st.session_state.get("corridor_weather", {"advisory_stress_delay_minutes": 0, "worst_fog_alert_level": w.fog_alert_level})

    if w.is_simulated:
        st.warning(f"**SIMULATION MODE ACTIVE** — {w.error_message}")
    elif w.data_source == "API_UNAVAILABLE":
        st.error(f"**WEATHER API UNAVAILABLE** — {w.error_message}")
    else:
        st.success(f"**LIVE WEATHER DATA** retrieved from OpenWeatherMap for {ow.resolved_city} & {w.resolved_city}.")

    if w.is_stale or ow.is_stale:
        st.warning("One or more weather observations are stale (> 30 minutes old) or missing a timestamp.")

    st.subheader(f"Interchange Hub Weather: {w.resolved_city}")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Temperature", f"{w.temperature_c:.1f} °C" if w.temperature_c is not None else "N/A")
    m2.metric("Humidity", f"{w.humidity_pct}%" if w.humidity_pct is not None else "N/A")
    m3.metric("Visibility", f"{w.visibility_meters} m" if w.visibility_meters is not None else "N/A")
    m4.metric("Fog Alert Level", w.fog_alert_level)

    st.plotly_chart(build_visibility_chart(w.visibility_meters, dark_mode=st.session_state.dark_mode), width="stretch")

    st.subheader(f"Origin Station Weather: {ow.resolved_city}")
    om1, om2, om3, om4 = st.columns(4)
    om1.metric("Origin Temp", f"{ow.temperature_c:.1f} °C" if ow.temperature_c is not None else "N/A")
    om2.metric("Origin Humidity", f"{ow.humidity_pct}%" if ow.humidity_pct is not None else "N/A")
    om3.metric("Origin Visibility", f"{ow.visibility_meters} m" if ow.visibility_meters is not None else "N/A")
    om4.metric("Origin Fog Level", ow.fog_alert_level)

    stress_min = corridor.get("advisory_stress_delay_minutes", 0)
    if stress_min > 0:
        st.info(
            f"**Advisory Fog Stress-Test:** Because corridor fog level is `{corridor.get('worst_fog_alert_level')}`, "
            f"consider testing an extra `+{stress_min} min` delay in the **Delay Simulator**."
        )

    st.caption(
        f"Data Source: `{w.data_source}` | Observation Timestamp: `{w.observation_timestamp_utc}` | "
        f"Condition: `{w.condition} ({w.description})`"
    )


# --- PAGE 5: AI TRAVEL ASSISTANT ---
elif selected_page == "AI Travel Assistant":
    st.title("Intelligent Passenger Travel Assistant")
    st.caption(
        "Ask questions about your active journey. Powered by AWS Strands Agents grounded in the deterministic risk engine."
    )

    quick_questions = [
        "Will I miss my connecting train?",
        "What happens if my first train is delayed by 30 minutes?",
        "How much transfer time do I have?",
        "What should I do if my train is delayed?",
        "Is my connection safe?",
        "What alternative actions are available?",
    ]
    st.markdown("**Quick Questions:**")
    q_cols = st.columns(3)
    selected_quick = None
    for idx, q_text in enumerate(quick_questions):
        if q_cols[idx % 3].button(q_text, key=f"quick_q_{idx}", width="stretch"):
            selected_quick = q_text

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg.get("meta"):
                st.caption(msg["meta"])

    user_prompt = st.chat_input("Ask anything about your connection risk, delay impact, or transfer plan...")
    active_question = selected_quick or user_prompt

    if active_question:
        st.session_state.chat_history.append({"role": "user", "content": active_question})
        with st.chat_message("user"):
            st.markdown(active_question)

        with st.chat_message("assistant"):
            with st.spinner("Checking risk engine and Strands assistant..."):
                reply, trace = answer_passenger_question(
                    question=active_question,
                    journey=st.session_state.journey,
                    assessment=st.session_state.assessment,
                    weather_report=st.session_state.weather_report,
                    multi_agent_report=st.session_state.get("agent_report"),
                    prefer_bedrock=CONFIG.has_aws_credentials,
                )
            st.markdown(reply.answer)
            meta_txt = (
                f"Mode: {trace['execution_mode']} | Delay Evaluated: {reply.used_delay_minutes} min | "
                f"Outcome: {reply.simulated_risk_category}"
            )
            st.caption(meta_txt)
            st.session_state.chat_history.append(
                {"role": "assistant", "content": reply.answer, "meta": meta_txt}
            )


# --- PAGE 6: DELAY SIMULATOR ---
elif selected_page == "Delay Simulator":
    st.title("Delay Scenario Simulator")
    st.caption("Compare connection feasibility across 0, 15, 30, 45, 60 minutes, plus any custom winter fog delay.")

    corridor = st.session_state.get("corridor_weather", {})
    fog_advisory_extra = int(corridor.get("advisory_stress_delay_minutes", 0))

    col_s1, col_s2 = st.columns([2.5, 1])
    with col_s1:
        custom_delay = st.slider(
            "Custom Incoming Train Delay (minutes)",
            min_value=0,
            max_value=180,
            value=int(st.session_state.assessment.expected_delay_minutes),
            step=5,
        )
    with col_s2:
        apply_fog_stress = st.checkbox(
            f"Add Advisory Fog Stress (+{fog_advisory_extra} min)",
            value=False,
            disabled=(fog_advisory_extra == 0),
        )
    effective_custom_delay = custom_delay + (fog_advisory_extra if apply_fog_stress else 0)

    suite = simulate_delay_scenarios(
        scheduled_connection_minutes=st.session_state.assessment.scheduled_connection_minutes,
        transfer_duration_minutes=st.session_state.assessment.transfer_duration_minutes,
        is_overnight=st.session_state.assessment.is_overnight,
        custom_delay_minutes=effective_custom_delay,
    )
    df_sim = suite.to_dataframe()

    c1, c2, c3 = st.columns(3)
    c1.metric("Scheduled Connection", f"{suite.scheduled_connection_minutes} min")
    c2.metric("Safe Delay Limit (Low Risk)", f"{suite.safe_delay_limit_minutes} min")
    c3.metric("Max Tolerable Delay (Feasible)", f"{suite.max_tolerable_delay_minutes} min")

    st.plotly_chart(build_delay_scenario_chart(df_sim, dark_mode=st.session_state.dark_mode), width="stretch")
    st.subheader("Scenario Comparison Matrix")
    st.dataframe(df_sim, width="stretch", hide_index=True)


# --- PAGE 7: ALERTS AND JOURNEY HISTORY ---
elif selected_page == "Alerts and Journey History":
    st.title("Passenger Alerts, AWS Integrations & Journey History")

    col_aws_h, col_aws_btn = st.columns([3, 1])
    with col_aws_h:
        st.subheader("AWS Cloud Integration Status (Honest Runtime Check)")
    with col_aws_btn:
        if st.button("Verify Live AWS STS", width="stretch"):
            st.session_state.live_sts_result = get_aws_status(verify_live_sts=True)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Amazon Bedrock", aws_status["bedrock"]["mode"])
    c2.metric("Amazon DynamoDB", aws_status["dynamodb"]["mode"])
    c3.metric("Amazon SNS", aws_status["sns"]["mode"])
    c4.metric("Amazon EventBridge", aws_status["eventbridge"]["mode"])

    if st.session_state.live_sts_result is not None:
        sts_res = st.session_state.live_sts_result
        if sts_res["sts_verified"]:
            st.success(f"Live AWS STS Verified: `{sts_res['identity_arn']}`")
        else:
            st.warning(f"AWS STS Not Connected: {sts_res.get('sts_error') or 'No AWS credentials configured.'}")

    if not aws_status["credentials_configured"]:
        st.info(
            "AWS credentials are not currently configured, so cloud persistence and SNS/EventBridge alerts "
            "run in transparent **Local SQLite / Simulated Alert Mode**. Note: on Streamlit Community Cloud, local "
            "SQLite storage is ephemeral across container restarts—configure **Amazon DynamoDB** in Secrets for durable persistence."
        )

    st.divider()
    st.subheader("Evaluate & Dispatch Alerts for Current Journey")
    prev_delay_sim = st.number_input(
        "Previous Delay Assumption (min) — to test delay-change alerts",
        min_value=0,
        max_value=720,
        value=0,
        step=5,
    )
    if st.button("Evaluate & Trigger Alert Check Now", type="primary"):
        dispatched = dispatch_alerts(
            journey=st.session_state.journey,
            assessment=st.session_state.assessment,
            weather=st.session_state.weather_report,
            previous_delay_minutes=int(prev_delay_sim),
            emit_eventbridge=True,
        )
        if dispatched:
            st.warning(f"Triggered {len(dispatched)} alert(s). Delivery mode: `{dispatched[0]['delivery_mode']}`.")
        else:
            st.success("No High/Critical risk, major delay jump, or fog warning alerts triggered for current state.")

    active_triggers = evaluate_alert_triggers(
        journey=st.session_state.journey,
        assessment=st.session_state.assessment,
        weather=st.session_state.weather_report,
        previous_delay_minutes=int(prev_delay_sim),
    )
    if active_triggers:
        st.markdown("**Currently Matching Alert Rules:**")
        for t in active_triggers:
            st.warning(f"**[{t.severity}] {t.trigger_reason}:** {t.message}")

    st.divider()
    col_a, col_j = st.columns(2)
    with col_a:
        st.subheader("Alert Delivery Log")
        alerts = list_alert_records(limit=20)
        if alerts:
            st.dataframe(pd.DataFrame(alerts).drop(columns=["payload_json"], errors="ignore"), width="stretch", hide_index=True)
        else:
            st.caption("No alerts recorded yet.")
    with col_j:
        st.subheader("Saved Journey History")
        uid = st.session_state.auth_user["user_id"]
        journeys = list_journey_records(limit=20, user_id=None if uid == "guest" else uid)
        if journeys:
            st.dataframe(pd.DataFrame(journeys).drop(columns=["payload_json"], errors="ignore"), width="stretch", hide_index=True)
        else:
            st.caption("No saved journeys yet. Use 'Calculate & Save to History' in the Journey Planner.")


# --- PAGE 8: ABOUT FOGGUARD AI ---
elif selected_page == "About FogGuard AI":
    st.title("About FogGuard AI")
    st.markdown(
        """
        ### Mission
        **FogGuard AI** is a Winter Travel Intelligence and Railway Connection Safety Platform **Made by Raj**
        (Raj Samrendra Kumar) for **Winter Hacks 2026 (WeMakeDevs × AWS Builder Center)**.

        During northern winter fog seasons, incoming trains frequently lose 30–120+ minutes, causing passengers
        to miss onward connecting trains. FogGuard AI replaces guesswork with transparent deterministic math,
        honest weather visibility tracking, and a 5-agent **AWS Strands Agents** workflow.

        ### Transparent Risk Calculation Rules
        - **Remaining Connection Time** = `Scheduled Connection Time - Expected Delay`
        - **Net Safety Margin** = `Remaining Connection Time - Platform Transfer Duration`
        - **CRITICAL RISK**: `Scheduled Connection Time < Platform Transfer Duration` (infeasible even at 0 delay)
        - **HIGH RISK**: `Net Safety Margin < 0` under entered delay
        - **MEDIUM RISK**: `0 <= Net Safety Margin < 20 min` (tight transfer, prepare early)
        - **LOW RISK**: `Net Safety Margin >= 20 min` (safe buffer)

        ### AWS Architecture
        1. **AWS Strands Agents (`strands-agents`)**: 5 specialized agents (`JourneyAnalysisAgent`, `DelayRiskAgent`,
           `WeatherIntelligenceAgent`, `AlternativePlanningAgent`, `DecisionSupportAgent`) using real `@tool` functions
           and Pydantic structured outputs.
        2. **Amazon Bedrock**: Configured via `BedrockModel` for live LLM reasoning when AWS credentials are set, with a
           deterministic tool-grounded local fallback when credentials are absent.
        3. **Amazon DynamoDB / SNS / EventBridge / AWS Lambda**: Optional cloud persistence, real-time alert delivery,
           and scheduled monitoring handler (`services/aws_lambda_handler.py` + `template.yaml` AWS SAM deployment).

        ### Data Integrity Guarantee
        FogGuard AI never fabricates live railway statuses, platform numbers, or live weather observations. Simulated
        weather and local fallback modes are always clearly labelled.
        """
    )
