"""Input validation and overnight time parsing for FogGuard AI."""

from __future__ import annotations

import re
from datetime import datetime, time, timedelta
from typing import Any

from config import THRESHOLDS, RiskThresholds

_TIME_PATTERN = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")


class ValidationError(ValueError):
    """Raised when journey or connection inputs fail validation."""


def parse_time_hhmm(value: str, field_name: str = "Time") -> time:
    """Parse a 24-hour HH:MM string into a datetime.time object."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_name} is required in HH:MM (24-hour) format.")
    cleaned = value.strip()
    match = _TIME_PATTERN.match(cleaned)
    if not match:
        raise ValidationError(
            f"{field_name} '{cleaned}' is invalid. Use 24-hour HH:MM format (e.g., 08:30 or 23:45)."
        )
    hour = int(match.group(1))
    minute = int(match.group(2))
    return time(hour=hour, minute=minute)


def compute_scheduled_connection_minutes(
    first_arrival_hhmm: str,
    connecting_departure_hhmm: str,
    departure_day_offset: int | None = None,
) -> tuple[int, bool]:
    """
    Compute scheduled connection time in minutes, handling overnight crossovers.

    If `departure_day_offset` is None and connecting departure clock time is earlier
    than first arrival clock time (e.g. arrival 23:45, departure 00:45), the departure
    is treated as occurring on the next calendar day (+1 day).
    """
    arr_t = parse_time_hhmm(first_arrival_hhmm, "First train arrival time")
    dep_t = parse_time_hhmm(connecting_departure_hhmm, "Connecting train departure time")

    base_date = datetime(2026, 1, 1)
    arr_dt = datetime.combine(base_date, arr_t)

    if departure_day_offset is None:
        is_overnight = dep_t < arr_t
        offset_days = 1 if is_overnight else 0
    else:
        if not isinstance(departure_day_offset, int) or departure_day_offset < 0 or departure_day_offset > 3:
            raise ValidationError("Departure day offset must be between 0 and 3 days.")
        offset_days = departure_day_offset
        is_overnight = offset_days > 0

    dep_dt = datetime.combine(base_date + timedelta(days=offset_days), dep_t)
    diff_minutes = int((dep_dt - arr_dt).total_seconds() // 60)

    if diff_minutes < 0:
        raise ValidationError(
            "Connecting train departure cannot be earlier than first train arrival on the same day."
        )

    return diff_minutes, is_overnight


def _require_non_empty_text(value: Any, field_name: str, min_len: int = 2, max_len: int = 120) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field_name} must be text.")
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < min_len:
        raise ValidationError(f"{field_name} must be at least {min_len} characters long.")
    if len(cleaned) > max_len:
        raise ValidationError(f"{field_name} must be at most {max_len} characters long.")
    return cleaned


def _validate_non_negative_int(
    value: Any, field_name: str, max_value: int
) -> int:
    if isinstance(value, bool) or value is None:
        raise ValidationError(f"{field_name} must be an integer >= 0.")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be a whole number (integer).") from exc
    if parsed < 0:
        raise ValidationError(f"{field_name} cannot be negative ({parsed}).")
    if parsed > max_value:
        raise ValidationError(f"{field_name} ({parsed} min) exceeds supported maximum of {max_value} min.")
    return parsed


def validate_connection_input(
    *,
    origin_station: str,
    hub_station: str,
    destination_station: str,
    first_train_number: str,
    first_train_name: str,
    first_arrival_time: str,
    connecting_train_number: str,
    connecting_train_name: str,
    connecting_departure_time: str,
    transfer_duration_minutes: int,
    expected_delay_minutes: int,
    departure_day_offset: int | None = None,
    thresholds: RiskThresholds = THRESHOLDS,
) -> dict[str, Any]:
    """Validate and normalize all inputs for a single train-to-train connection."""
    clean_origin = _require_non_empty_text(origin_station, "Starting railway station")
    clean_hub = _require_non_empty_text(hub_station, "Interchange / transfer station")
    clean_dest = _require_non_empty_text(destination_station, "Destination railway station")

    if clean_origin.lower() == clean_dest.lower():
        raise ValidationError("Starting station and destination station cannot be the same.")

    clean_t1_num = _require_non_empty_text(first_train_number, "First train number", min_len=1, max_len=20)
    clean_t1_name = _require_non_empty_text(first_train_name, "First train name", min_len=2, max_len=80)
    clean_t2_num = _require_non_empty_text(connecting_train_number, "Connecting train number", min_len=1, max_len=20)
    clean_t2_name = _require_non_empty_text(connecting_train_name, "Connecting train name", min_len=2, max_len=80)

    if clean_t1_num.lower() == clean_t2_num.lower():
        raise ValidationError("First train and connecting train numbers should be distinct.")

    scheduled_minutes, is_overnight = compute_scheduled_connection_minutes(
        first_arrival_time,
        connecting_departure_time,
        departure_day_offset=departure_day_offset,
    )

    transfer_min = _validate_non_negative_int(
        transfer_duration_minutes,
        "Expected platform transfer duration",
        thresholds.max_transfer_minutes,
    )
    delay_min = _validate_non_negative_int(
        expected_delay_minutes,
        "Expected delay",
        thresholds.max_delay_minutes,
    )

    return {
        "origin_station": clean_origin,
        "hub_station": clean_hub,
        "destination_station": clean_dest,
        "first_train_number": clean_t1_num,
        "first_train_name": clean_t1_name,
        "first_arrival_time": parse_time_hhmm(first_arrival_time, "First train arrival time").strftime("%H:%M"),
        "connecting_train_number": clean_t2_num,
        "connecting_train_name": clean_t2_name,
        "connecting_departure_time": parse_time_hhmm(
            connecting_departure_time, "Connecting train departure time"
        ).strftime("%H:%M"),
        "scheduled_connection_minutes": scheduled_minutes,
        "is_overnight": is_overnight,
        "departure_day_offset": (1 if is_overnight and departure_day_offset is None else (departure_day_offset or 0)),
        "transfer_duration_minutes": transfer_min,
        "expected_delay_minutes": delay_min,
    }
