"""Honest railway schedule template and transfer guidance service (never fabricates live feeds)."""

from __future__ import annotations

from typing import Any

from core.journey_planner import load_sample_journeys

MOBILITY_PROFILES: dict[str, int] = {
    "Standard / Solo Traveller (+0 min)": 0,
    "Family / Heavy Luggage (+10 min)": 10,
    "Senior Citizen / Wheelchair Assistance (+15 min)": 15,
}


def compute_adjusted_transfer_duration(base_transfer_minutes: int, mobility_profile: str) -> int:
    """Apply transparent passenger mobility buffer to base station transfer duration."""
    extra = MOBILITY_PROFILES.get(mobility_profile, 0)
    return max(0, int(base_transfer_minutes) + extra)


def get_sample_corridors() -> list[dict[str, Any]]:
    """Return curated winter railway sample scenarios from CSV."""
    df = load_sample_journeys()
    if df.empty:
        return []
    return df.to_dict(orient="records")


def get_railway_data_disclosure() -> dict[str, str]:
    """Return explicit data integrity metadata about railway schedule inputs."""
    return {
        "source": "USER_ENTERED_AND_SAMPLE_TEMPLATES",
        "live_feed_connected": "No",
        "notice": (
            "FogGuard AI does not fabricate live train running statuses, platform numbers, or "
            "unverified alternative trains. All train timings and delay assumptions come directly "
            "from passenger input or clearly labelled sample winter corridor templates."
        ),
    }
