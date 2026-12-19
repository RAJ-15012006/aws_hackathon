"""Tests for delay scenario simulator and end-to-end journey planner."""

from core.journey_planner import JourneyConnectionInput, plan_and_assess_journey
from core.risk_engine import RiskCategory
from core.scenario_simulator import simulate_delay_scenarios


def test_delay_scenarios_standard_and_custom():
    suite = simulate_delay_scenarios(
        scheduled_connection_minutes=60,
        transfer_duration_minutes=15,
        custom_delay_minutes=52,
    )
    delays = [s.delay_minutes for s in suite.scenarios]
    assert delays == [0, 15, 30, 45, 52, 60]
    assert suite.max_tolerable_delay_minutes == 45

    by_delay = {s.delay_minutes: s for s in suite.scenarios}
    assert by_delay[0].risk_category == RiskCategory.LOW.value
    assert by_delay[30].risk_category == RiskCategory.MEDIUM.value
    assert by_delay[45].connection_feasible is True
    assert by_delay[52].connection_feasible is False
    assert by_delay[52].is_custom is True
    assert by_delay[60].risk_category == RiskCategory.HIGH.value


def test_overnight_journey_end_to_end():
    inp = JourneyConnectionInput(
        origin_station="New Delhi (NDLS)",
        hub_station="Pt. DD Upadhyaya Jn (DDU)",
        destination_station="Patna Jn (PNBE)",
        first_train_number="12302",
        first_train_name="Howrah Rajdhani",
        first_arrival_time="23:45",
        connecting_train_number="12310",
        connecting_train_name="Tejas Rajdhani",
        connecting_departure_time="00:45",
        transfer_duration_minutes=20,
        expected_delay_minutes=45,
    )
    norm, assessment = plan_and_assess_journey(inp)
    assert norm["is_overnight"] is True
    assert assessment.scheduled_connection_minutes == 60
    assert assessment.safety_margin_minutes == -5
    assert assessment.risk_category == RiskCategory.HIGH.value
