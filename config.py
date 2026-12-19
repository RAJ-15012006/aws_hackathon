"""Central configuration and transparent thresholds for FogGuard AI."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
SAMPLE_JOURNEYS_PATH = DATA_DIR / "sample_journeys.csv"
LOCAL_DB_PATH = DATA_DIR / "fogguard_local.db"

# Load .env if present (never overrides already exported environment variables)
load_dotenv(BASE_DIR / ".env", override=False)


def _get_env_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class RiskThresholds:
    """Transparent, configurable thresholds used by the deterministic risk engine."""

    tight_margin_minutes: int = _get_env_int("RISK_TIGHT_MARGIN_MIN", 20)
    comfortable_margin_minutes: int = 45
    max_transfer_minutes: int = 240
    max_delay_minutes: int = 720
    stale_weather_minutes: int = _get_env_int("RISK_STALE_WEATHER_MIN", 30)
    delay_alert_delta_minutes: int = _get_env_int("RISK_DELAY_ALERT_DELTA_MIN", 15)
    low_visibility_meters: int = 1000
    dense_fog_visibility_meters: int = 200


@dataclass(frozen=True)
class AppConfig:
    """Application, weather API, and AWS integration settings (reads env dynamically)."""

    app_name: str = "FogGuard AI"
    app_subtitle: str = "Winter Travel Intelligence & Railway Connection Safety Platform"
    version: str = "1.0.0"
    openweather_base_url: str = "https://api.openweathermap.org/data/2.5/weather"
    weather_timeout_seconds: int = 8

    @property
    def openweather_api_key(self) -> str:
        return os.getenv("OPENWEATHER_API_KEY", "").strip()

    @property
    def aws_region(self) -> str:
        return os.getenv("AWS_REGION", "us-east-1").strip() or "us-east-1"

    @property
    def bedrock_model_id(self) -> str:
        return (
            os.getenv("BEDROCK_MODEL_ID", "us.anthropic.claude-3-5-sonnet-20241022-v2:0").strip()
            or "us.anthropic.claude-3-5-sonnet-20241022-v2:0"
        )

    @property
    def dynamodb_journeys_table(self) -> str:
        return os.getenv("DYNAMODB_JOURNEYS_TABLE", "FogGuardJourneys").strip() or "FogGuardJourneys"

    @property
    def dynamodb_alerts_table(self) -> str:
        return os.getenv("DYNAMODB_ALERTS_TABLE", "FogGuardAlerts").strip() or "FogGuardAlerts"

    @property
    def sns_topic_arn(self) -> str:
        return os.getenv("SNS_TOPIC_ARN", "").strip()

    @property
    def eventbridge_bus_name(self) -> str:
        return os.getenv("EVENTBRIDGE_BUS_NAME", "default").strip() or "default"

    @property
    def has_weather_api_key(self) -> bool:
        return bool(self.openweather_api_key)

    @property
    def has_aws_credentials(self) -> bool:
        # Either explicit keys or shared config/IAM role
        return bool(
            (os.getenv("AWS_ACCESS_KEY_ID") and os.getenv("AWS_SECRET_ACCESS_KEY"))
            or os.getenv("AWS_PROFILE")
            or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE")
        )


THRESHOLDS = RiskThresholds()
CONFIG = AppConfig()
