"""Fog and weather intelligence module with live API support and honest simulation mode."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

import requests

from config import CONFIG, THRESHOLDS

SIMULATION_PRESETS: dict[str, dict[str, Any]] = {
    "Clear Winter Day (Simulated)": {
        "temperature_c": 16.5,
        "humidity_pct": 52,
        "visibility_meters": 6000,
        "condition": "Clear",
        "description": "clear sky (simulated winter baseline)",
    },
    "Moderate Mist / Haze (Simulated)": {
        "temperature_c": 10.2,
        "humidity_pct": 84,
        "visibility_meters": 800,
        "condition": "Mist",
        "description": "morning mist reducing station approach visibility (simulated)",
    },
    "Dense Winter Fog (Simulated)": {
        "temperature_c": 6.4,
        "humidity_pct": 96,
        "visibility_meters": 150,
        "condition": "Fog",
        "description": "dense northern plains winter fog (simulated)",
    },
}

_STATION_CITY_ALIASES: dict[str, str] = {
    "ndls": "New Delhi",
    "new delhi": "New Delhi",
    "dli": "Delhi",
    "cnb": "Kanpur",
    "kanpur central": "Kanpur",
    "lko": "Lucknow",
    "lucknow nr": "Lucknow",
    "ddu": "Mughalsarai",
    "pt. dd upadhyaya jn": "Varanasi",
    "pnbe": "Patna",
    "patna jn": "Patna",
    "umb": "Ambala",
    "ambala cantt": "Ambala",
    "jp": "Jaipur",
    "agc": "Agra",
    "agra cantt": "Agra",
    "vglj": "Jhansi",
    "jhansi jn": "Jhansi",
    "bpl": "Bhopal",
    "asr": "Amritsar",
    "hwh": "Kolkata",
    "howrah jn": "Kolkata",
}


@dataclass(frozen=True)
class WeatherReport:
    """Structured weather and fog visibility report with source and freshness metadata."""

    station_query: str
    resolved_city: str
    temperature_c: float | None
    humidity_pct: int | None
    visibility_meters: int | None
    condition: str
    description: str
    fog_alert_level: str
    observation_timestamp_utc: str
    age_minutes: float | None
    is_stale: bool
    data_source: str
    is_simulated: bool
    error_message: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def extract_city_from_station(station_name: str) -> str:
    """Extract a weather-searchable city name from a railway station string."""
    cleaned = station_name.strip()
    if not cleaned:
        return "New Delhi"

    code_match = re.search(r"\(([A-Za-z0-9]+)\)", cleaned)
    if code_match:
        code = code_match.group(1).lower()
        if code in _STATION_CITY_ALIASES:
            return _STATION_CITY_ALIASES[code]

    base = re.sub(r"\([^)]*\)", "", cleaned).strip()
    base_lower = base.lower()
    if base_lower in _STATION_CITY_ALIASES:
        return _STATION_CITY_ALIASES[base_lower]

    for suffix in (" jn", " junction", " cantt", " central", " nr", " terminus"):
        if base_lower.endswith(suffix):
            base = base[: -len(suffix)].strip()
            break
    return base or cleaned


def classify_fog_level(visibility_meters: int | None, condition: str) -> str:
    """Classify fog risk strictly from observed visibility and condition."""
    cond_lower = (condition or "").lower()
    if visibility_meters is None:
        if "fog" in cond_lower:
            return "FOG_LOW_VISIBILITY"
        if "mist" in cond_lower or "haze" in cond_lower:
            return "MODERATE_HAZE_MIST"
        return "UNAVAILABLE"

    if visibility_meters <= THRESHOLDS.dense_fog_visibility_meters:
        return "DENSE_FOG"
    if visibility_meters <= THRESHOLDS.low_visibility_meters or "fog" in cond_lower:
        return "FOG_LOW_VISIBILITY"
    if visibility_meters <= 2500 or "mist" in cond_lower or "haze" in cond_lower:
        return "MODERATE_HAZE_MIST"
    return "NONE"


def build_simulated_weather(
    station_query: str,
    preset_name: str = "Moderate Mist / Haze (Simulated)",
    reason: str = "Simulation mode selected (no live weather API key configured or simulation requested).",
) -> WeatherReport:
    """Create a clearly labelled simulated winter weather report (never disguised as live)."""
    preset = SIMULATION_PRESETS.get(preset_name, SIMULATION_PRESETS["Moderate Mist / Haze (Simulated)"])
    city = extract_city_from_station(station_query)
    now_utc = datetime.now(timezone.utc)
    fog_level = classify_fog_level(preset["visibility_meters"], preset["condition"])

    return WeatherReport(
        station_query=station_query,
        resolved_city=city,
        temperature_c=preset["temperature_c"],
        humidity_pct=preset["humidity_pct"],
        visibility_meters=preset["visibility_meters"],
        condition=preset["condition"],
        description=preset["description"],
        fog_alert_level=fog_level,
        observation_timestamp_utc=now_utc.strftime("%Y-%m-%d %H:%M:%S UTC"),
        age_minutes=0.0,
        is_stale=False,
        data_source="SIMULATED_WINTER_WEATHER",
        is_simulated=True,
        error_message=reason,
    )


def fetch_weather_for_station(
    station_query: str,
    *,
    api_key: str | None = None,
    allow_simulation_fallback: bool = True,
    simulation_preset: str = "Moderate Mist / Haze (Simulated)",
    force_simulation: bool = False,
) -> WeatherReport:
    """
    Fetch live weather from OpenWeatherMap when configured, or fail safely / simulate explicitly.

    Never invents live weather conditions. When live API is unconfigured or fails:
    - If `allow_simulation_fallback` is True, returns `SIMULATED_WINTER_WEATHER` with `is_simulated=True`.
    - Otherwise returns `API_UNAVAILABLE` with None weather values and an error message.
    """
    resolved_key = (api_key if api_key is not None else CONFIG.openweather_api_key).strip()
    city = extract_city_from_station(station_query)

    if force_simulation:
        return build_simulated_weather(
            station_query,
            preset_name=simulation_preset,
            reason="User enabled Simulation Mode for weather scenario testing.",
        )

    if not resolved_key:
        if allow_simulation_fallback:
            return build_simulated_weather(
                station_query,
                preset_name=simulation_preset,
                reason="OPENWEATHER_API_KEY is not configured; displaying clearly labelled simulated data.",
            )
        return WeatherReport(
            station_query=station_query,
            resolved_city=city,
            temperature_c=None,
            humidity_pct=None,
            visibility_meters=None,
            condition="Unavailable",
            description="Live weather API key not configured.",
            fog_alert_level="UNAVAILABLE",
            observation_timestamp_utc="Unavailable",
            age_minutes=None,
            is_stale=True,
            data_source="API_UNAVAILABLE",
            is_simulated=False,
            error_message="OPENWEATHER_API_KEY is missing.",
        )

    try:
        resp = requests.get(
            CONFIG.openweather_base_url,
            params={"q": f"{city},IN", "appid": resolved_key, "units": "metric"},
            timeout=CONFIG.weather_timeout_seconds,
        )
        if resp.status_code == 404:
            resp = requests.get(
                CONFIG.openweather_base_url,
                params={"q": city, "appid": resolved_key, "units": "metric"},
                timeout=CONFIG.weather_timeout_seconds,
            )
        if resp.status_code != 200:
            raise RuntimeError(f"Weather API returned HTTP {resp.status_code}: {resp.text[:160]}")

        payload = resp.json()
        main = payload.get("main", {})
        weather_list = payload.get("weather", [])
        weather_item = weather_list[0] if weather_list else {}

        temp_c = main.get("temp")
        humidity = main.get("humidity")
        visibility = payload.get("visibility")
        condition = str(weather_item.get("main") or "Unknown")
        description = str(weather_item.get("description") or "No description returned")

        dt_epoch = payload.get("dt")
        now_utc = datetime.now(timezone.utc)
        if isinstance(dt_epoch, (int, float)):
            obs_dt = datetime.fromtimestamp(dt_epoch, tz=timezone.utc)
            age_min = round(max(0.0, (now_utc - obs_dt).total_seconds() / 60.0), 1)
            obs_str = obs_dt.strftime("%Y-%m-%d %H:%M:%S UTC")
            is_stale = age_min > THRESHOLDS.stale_weather_minutes
        else:
            age_min = None
            obs_str = "Missing timestamp"
            is_stale = True

        fog_level = classify_fog_level(
            int(visibility) if visibility is not None else None,
            condition,
        )

        return WeatherReport(
            station_query=station_query,
            resolved_city=str(payload.get("name") or city),
            temperature_c=float(temp_c) if temp_c is not None else None,
            humidity_pct=int(humidity) if humidity is not None else None,
            visibility_meters=int(visibility) if visibility is not None else None,
            condition=condition,
            description=description,
            fog_alert_level=fog_level,
            observation_timestamp_utc=obs_str,
            age_minutes=age_min,
            is_stale=is_stale,
            data_source="LIVE_OPENWEATHERMAP",
            is_simulated=False,
            error_message=None,
        )

    except Exception as exc:
        err = f"Live weather request failed: {exc}"
        if allow_simulation_fallback:
            return build_simulated_weather(
                station_query,
                preset_name=simulation_preset,
                reason=f"{err} Falling back to labelled Simulation Mode.",
            )
        return WeatherReport(
            station_query=station_query,
            resolved_city=city,
            temperature_c=None,
            humidity_pct=None,
            visibility_meters=None,
            condition="Unavailable",
            description="Weather API request failed.",
            fog_alert_level="UNAVAILABLE",
            observation_timestamp_utc="Unavailable",
            age_minutes=None,
            is_stale=True,
            data_source="API_UNAVAILABLE",
            is_simulated=False,
            error_message=err,
        )


_FOG_SEVERITY_RANK: dict[str, int] = {
    "UNAVAILABLE": 0,
    "NONE": 1,
    "MODERATE_HAZE_MIST": 2,
    "FOG_LOW_VISIBILITY": 3,
    "DENSE_FOG": 4,
}

_FOG_ADVISORY_STRESS_DELAY_MIN: dict[str, int] = {
    "UNAVAILABLE": 0,
    "NONE": 0,
    "MODERATE_HAZE_MIST": 5,
    "FOG_LOW_VISIBILITY": 15,
    "DENSE_FOG": 30,
}


def fetch_corridor_weather(
    origin_station: str,
    hub_station: str,
    *,
    api_key: str | None = None,
    allow_simulation_fallback: bool = True,
    simulation_preset: str = "Moderate Mist / Haze (Simulated)",
    force_simulation: bool = False,
) -> dict[str, Any]:
    """Retrieve weather for both starting and interchange stations plus advisory fog stress-test delta."""
    origin_report = fetch_weather_for_station(
        origin_station,
        api_key=api_key,
        allow_simulation_fallback=allow_simulation_fallback,
        simulation_preset=simulation_preset,
        force_simulation=force_simulation,
    )
    hub_report = fetch_weather_for_station(
        hub_station,
        api_key=api_key,
        allow_simulation_fallback=allow_simulation_fallback,
        simulation_preset=simulation_preset,
        force_simulation=force_simulation,
    )
    worst_level = max(
        [origin_report.fog_alert_level, hub_report.fog_alert_level],
        key=lambda lvl: _FOG_SEVERITY_RANK.get(lvl, 0),
    )
    return {
        "origin_weather": origin_report,
        "hub_weather": hub_report,
        "worst_fog_alert_level": worst_level,
        "advisory_stress_delay_minutes": _FOG_ADVISORY_STRESS_DELAY_MIN.get(worst_level, 0),
    }
