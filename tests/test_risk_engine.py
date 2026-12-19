"""Tests for the deterministic Python connection risk engine."""

from core.risk_engine import RiskCategory, assess_connection, assess_multi_leg_journey


def test_safe_connection_low_risk():
    res = assess_connection(
        scheduled_connection_minutes=95,
        expected_delay_minutes=15,
        transfer_duration_minutes=20,
    )
    assert res.remaining_connection_minutes == 80
    assert res.safety_margin_minutes == 60
    assert res.connection_feasible is True
    assert res.risk_category == RiskCategory.LOW.value
    assert 5 <= res.risk_score <= 34


def test_tight_connection_medium_risk():
    res = assess_connection(
        scheduled_connection_minutes=45,
        expected_delay_minutes=20,
        transfer_duration_minutes=15,
    )
    assert res.remaining_connection_minutes == 25
    assert res.safety_margin_minutes == 10
    assert res.connection_feasible is True
    assert res.risk_category == RiskCategory.MEDIUM.value
    assert 35 <= res.risk_score <= 69


def test_missed_connection_high_risk():
    res = assess_connection(
        scheduled_connection_minutes=60,
        expected_delay_minutes=50,
        transfer_duration_minutes=20,
    )
    assert res.remaining_connection_minutes == 10
    assert res.safety_margin_minutes == -10
    assert res.connection_feasible is False
    assert res.risk_category == RiskCategory.HIGH.value
    assert 70 <= res.risk_score <= 94


def test_insufficient_transfer_duration_critical_risk():
    res = assess_connection(
        scheduled_connection_minutes=10,
        expected_delay_minutes=0,
        transfer_duration_minutes=15,
    )
    assert res.connection_feasible is False
    assert res.risk_category == RiskCategory.CRITICAL.value
    assert 95 <= res.risk_score <= 100


def test_zero_delay_and_large_delay_determinism():
    zero_res = assess_connection(
        scheduled_connection_minutes=50,
        expected_delay_minutes=0,
        transfer_duration_minutes=15,
    )
    assert zero_res.risk_category == RiskCategory.LOW.value
    assert zero_res.safety_margin_minutes == 35

    large_a = assess_connection(
        scheduled_connection_minutes=50,
        expected_delay_minutes=180,
        transfer_duration_minutes=15,
    )
    large_b = assess_connection(
        scheduled_connection_minutes=50,
        expected_delay_minutes=180,
        transfer_duration_minutes=15,
    )
    assert large_a == large_b
    assert large_a.risk_category == RiskCategory.HIGH.value
    assert large_a.safety_margin_minutes == -145


def test_multi_leg_journey_uses_worst_bottleneck():
    leg1 = assess_connection(scheduled_connection_minutes=90, expected_delay_minutes=10, transfer_duration_minutes=15)
    leg2 = assess_connection(scheduled_connection_minutes=40, expected_delay_minutes=30, transfer_duration_minutes=20)
    summary = assess_multi_leg_journey([leg1, leg2])
    assert summary["total_connections"] == 2
    assert summary["overall_feasible"] is False
    assert summary["overall_risk_category"] == RiskCategory.HIGH.value
    assert summary["bottleneck_connection_index"] == 2
