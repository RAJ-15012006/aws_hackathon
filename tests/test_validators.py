"""Tests for input validation and overnight journey handling."""

import pytest

from core.validators import (
    ValidationError,
    compute_scheduled_connection_minutes,
    parse_time_hhmm,
    validate_connection_input,
)


def test_overnight_journey_crossover():
    minutes, is_overnight = compute_scheduled_connection_minutes("23:45", "00:45")
    assert is_overnight is True
    assert minutes == 60


def test_same_day_connection():
    minutes, is_overnight = compute_scheduled_connection_minutes("10:15", "11:30")
    assert is_overnight is False
    assert minutes == 75


def test_explicit_multi_day_offset():
    minutes, is_overnight = compute_scheduled_connection_minutes("10:00", "11:30", departure_day_offset=1)
    assert is_overnight is True
    assert minutes == 1530


@pytest.mark.parametrize("bad_time", ["", "25:00", "12:60", "abc", "99:99"])
def test_invalid_time_formats_rejected(bad_time):
    with pytest.raises(ValidationError):
        parse_time_hhmm(bad_time)


def test_missing_and_invalid_journey_inputs():
    with pytest.raises(ValidationError):
        validate_connection_input(
            origin_station="",
            hub_station="Kanpur (CNB)",
            destination_station="Lucknow (LKO)",
            first_train_number="12004",
            first_train_name="Shatabdi",
            first_arrival_time="12:40",
            connecting_train_number="12180",
            connecting_train_name="Intercity",
            connecting_departure_time="13:25",
            transfer_duration_minutes=15,
            expected_delay_minutes=10,
        )

    with pytest.raises(ValidationError):
        validate_connection_input(
            origin_station="Delhi (NDLS)",
            hub_station="Kanpur (CNB)",
            destination_station="Lucknow (LKO)",
            first_train_number="12004",
            first_train_name="Shatabdi",
            first_arrival_time="12:40",
            connecting_train_number="12180",
            connecting_train_name="Intercity",
            connecting_departure_time="13:25",
            transfer_duration_minutes=-5,
            expected_delay_minutes=10,
        )

    with pytest.raises(ValidationError):
        validate_connection_input(
            origin_station="Delhi (NDLS)",
            hub_station="Kanpur (CNB)",
            destination_station="Delhi (NDLS)",
            first_train_number="12004",
            first_train_name="Shatabdi",
            first_arrival_time="12:40",
            connecting_train_number="12180",
            connecting_train_name="Intercity",
            connecting_departure_time="13:25",
            transfer_duration_minutes=15,
            expected_delay_minutes=10,
        )
